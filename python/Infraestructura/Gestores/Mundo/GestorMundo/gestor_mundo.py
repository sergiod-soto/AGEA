# Infraestructura/Gestores/Mundo/GestorMundo/gestor_mundo.py


import asyncio
import datetime
import json
import logging
import math
import os
import time
from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path
from typing import Optional

import grpc

from Config.settings import (
    ATMOSFERA_ESCALA,
    DEEP_SAVE_INTERVAL_TICKS,
    FALLOS_CONSECUTIVOS_SECTOR_CAIDO,
    GESTOR_BOTS_ADDRESS,
    GRID_HEIGHT,
    GRID_WIDTH,
    MAX_SOUND_DISTANCE,
    MAX_VISION_DISTANCE,
    SECTOR_BASE_PORT,
    SECTOR_HOST,
    SECTOR_SIZE,
    SNAPSHOT_DIR,
    SNAPSHOT_INTERVAL_TICKS,
    SNAPSHOT_MAX,
    SOUND_MAP_CELL_SIZE,
    TICK_TIMEOUT_MS,
    TICKS_PROCESADOS_SEGUNDO,
)
from Infraestructura.Gestores.Mundo.Sector.sector_mode import SectorMode
from Infraestructura.Gestores.Transporte.Proto_Generated.Sectores import (
    sector_service_pb2_grpc as sector_grpc,
)
from Infraestructura.Gestores.Transporte.Proto_Generated.Bots import (
    gestor_bots_service_pb2_grpc as bots_grpc,
)

from Infraestructura.Gestores.Transporte.Proto_Generated.Bots import (
    gestor_bots_service_pb2 as bots_pb,
)
from Infraestructura.Gestores.Transporte.Proto_Generated.Sectores import (
    sector_service_pb2 as sector_pb,
)
from Infraestructura.Gestores.Transporte.Proto_Generated import common_pb2 as common_pb
from Core.Entities.Elementos.registry import ELEMENTOS
from Infraestructura.Gestores.Mundo.Hidrologia import (
    GestorHidrografico,
    DatosAtmosferaHidro,
    ResultadoTickHidro,
)
from Config.parametros_simulacion import (
    ALTURA_CAPA_AIRE,
    CALOR_LATENTE_VAPORIZACION,
    TAMANHO_CELDA_ATMOSFERICA,
)
from Core.Entities.Mundo.Suelo.suelo_agua import INERCIA_TERMICA_AGUA

logger = logging.getLogger(__name__)


class ErrorFatal(RuntimeError):
    """Tras esto el proceso DEBE apagarse: seguir dejaría la simulación
    divergiendo en silencio. Nadie la captura salvo para escalarla."""


class ErrorCargaSector(ErrorFatal):
    """Un sector no pudo cargar su estado (gRPC, LoadState ok=False...)."""


class ErrorSincronizacion(ErrorFatal):
    """Un Sector no completó o no entregó el tick (StartTick o GetDelta
    fallido, timeout), o Logica_Mundo no pudo aplicar el delta.
    Los Sectores pueden tener cambios que Logica (el gold) no tiene.
    """


class SystemState(Enum):
    RUNNING = auto()
    PAUSING = auto()
    PAUSED = auto()
    RESUMING = auto()


@dataclass
class SectorInfo:
    """Metadata de un sector conocido por el Gestor_Mundo."""

    col: int
    row: int
    address: str
    mode: SectorMode = SectorMode.INACTIVO
    channel: Optional[grpc.aio.Channel] = field(default=None, repr=False)
    stub: Optional[object] = field(default=None, repr=False)
    ticks_sin_actividad: int = 0  # para anti-thrashing
    fallos_consecutivos: int = 0


class GestorMundo:

    def __init__(
        self,
        logica_client,
        gestor_hidrografico: Optional[GestorHidrografico] = None,
    ):
        self.COLS = math.ceil(GRID_WIDTH / SECTOR_SIZE)
        self.ROWS = math.ceil(GRID_HEIGHT / SECTOR_SIZE)

        self._sectores: dict[tuple[int, int], SectorInfo] = {}

        self._logica_client = logica_client
        self.gestor_hidrografico: Optional[GestorHidrografico] = gestor_hidrografico
        self._ultimo_delta_hidro: Optional[ResultadoTickHidro] = None
        self._estado_atmosfera: dict[tuple[int, int], DatosAtmosferaHidro] = {}

        self._tick_id: int = 0
        self._snapshot_id: str = ""

        self._state: SystemState = SystemState.RUNNING
        self._modo_paso: bool = False
        self._step_event: asyncio.Event = asyncio.Event()
        self._pause_event: asyncio.Event = asyncio.Event()
        self._pause_event.set()
        self._tick_rate: int = TICKS_PROCESADOS_SEGUNDO
        self._tick_interval: float = self._calcular_intervalo(self._tick_rate)
        self.fatal_event: asyncio.Event = asyncio.Event()
        self.error_fatal: Optional[ErrorFatal] = None
        self._tick_lock: asyncio.Lock = asyncio.Lock()

        self._bots_channel: Optional[grpc.aio.Channel] = None
        self._bots_stub = None

        self._consolidacion_lock: asyncio.Lock = asyncio.Lock()

        self._pending_sounds = {}

        self._modos_previos_freeze: dict[tuple[int, int], SectorMode] = {}

        self._tareas_fondo: set[asyncio.Task] = set()

    def _delta_tiene_actividad(self, delta) -> bool:
        return bool(
            delta.changed_cells
            or delta.movimientos_salientes
            or delta.emitted_sounds
            or delta.dead_bot_ids
            or delta.eventos
        )

    def vincular_gestor_hidrografico(self, gestor: GestorHidrografico) -> None:
        """Asocia o actualiza el subsistema hidrográfico desacoplado."""
        self.gestor_hidrografico = gestor

    async def start(self, fresh: bool = False) -> None:
        SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)

        import Config.settings as config

        habilitar_bots = getattr(config, "HABILITAR_BOTS", True)
        if habilitar_bots and GESTOR_BOTS_ADDRESS:
            self._bots_channel = grpc.aio.insecure_channel(GESTOR_BOTS_ADDRESS)
            self._bots_stub = bots_grpc.GestorBotsServiceStub(self._bots_channel)
        else:
            self._bots_channel = None
            self._bots_stub = None

        if fresh:
            await self._init_fresh()
        else:
            await self._restore_from_snapshot()

        logger.info(
            "GestorMundo arrancado. Sectores: %d. Tick: %d. Snapshot: %s",
            len(self._sectores),
            self._tick_id,
            self._snapshot_id,
        )

    async def _asegurar_mundo_generado(self) -> None:
        """Comprueba el estado de generación en LogicaMundo; si no está iniciada, la dispara y espera."""
        try:
            from Infraestructura.Gestores.Transporte.Proto_Generated.Comunicacion import (
                logica_mundo_service_pb2 as pb_logica,
            )

            await self._logica_client._ensure_channel()
            resp = await self._logica_client._stub.EstadoGeneracionMundo(
                pb_logica.EstadoGeneracionMundoRequest(),
                timeout=self._logica_client._t(None),
            )
            estado = pb_logica.EstadoGeneracion.Name(resp.estado)
            if estado == "NO_INICIADA":
                logger.info(
                    "El mundo no está generado en LogicaMundo. Disparando generación..."
                )
                await self._logica_client.generar_mundo()
                await self._logica_client.esperar_generacion_mundo()
            elif estado == "EN_CURSO":
                logger.info("Generación del mundo en curso en LogicaMundo. Esperando...")
                await self._logica_client.esperar_generacion_mundo()
            elif estado == "ERROR":
                raise ErrorCargaSector(
                    f"Generación del mundo en LogicaMundo en estado ERROR: {resp.error_generacion}"
                )
        except Exception as exc:
            logger.warning(
                "No se pudo verificar o generar el mundo automáticamente: %s", exc
            )

    async def _inicializar_gestor_hidrografico(self) -> None:
        """Obtiene red fluvial, alturas e hidrología de LogicaMundo e inicializa GestorHidrografico."""
        if self.gestor_hidrografico is not None:
            return
        try:
            red, alturas, hidrologia = (
                await self._logica_client.obtener_datos_hidrograficos()
            )
            gestor_hidro = GestorHidrografico()
            gestor_hidro.inicializar(red=red, alturas=alturas, hidrologia=hidrologia)
            self.vincular_gestor_hidrografico(gestor_hidro)
            logger.info(
                "GestorHidrografico vinculado con éxito (%d ríos, %d lagos).",
                len(red.get("rios", {})),
                len(red.get("lagos", {})),
            )
        except Exception as exc:
            logger.warning(
                "No se pudo inicializar GestorHidrografico desde LogicaMundo: %s", exc
            )

    async def _init_fresh(self) -> None:
        """Arranque limpio: conecta todos los sectores, les carga el estado
        gold que tenga Logica (la generación del mundo debe haber terminado
        antes) y los activa."""
        await self._asegurar_mundo_generado()
        await self._inicializar_gestor_hidrografico()

        logger.info("Inicio limpio. Creando %d×%d sectores.", self.COLS, self.ROWS)
        for col in range(self.COLS):
            for row in range(self.ROWS):
                info = SectorInfo(
                    col=col, row=row, address=self._sector_address(col, row)
                )
                self._sectores[(col, row)] = info
                await self._connect_sector(info)
        await self._distribute_gold_to_sectors()
        await self._activar_todos()

    async def _restore_from_snapshot(self) -> None:
        snapshot_path = self._latest_snapshot_path()
        if snapshot_path is None:
            logger.warning("No se encontró snapshot. Iniciando limpio.")
            await self._init_fresh()
            return

        logger.info("Restaurando desde %s", snapshot_path)
        data = json.loads(snapshot_path.read_text())
        self._tick_id = data["tick_id"]
        self._snapshot_id = data["snapshot_id"]

        for s in data["sectores"]:
            info = SectorInfo(col=s["col"], row=s["row"], address=s["address"])
            self._sectores[(info.col, info.row)] = info
            await self._connect_sector(info)

        # load_state PROPAGA (RuntimeError si ok=False, AioRpcError si falla la
        # red): no devuelve tupla. Cualquier fallo es fatal: arrancar con la
        # atmósfera o el terreno a medio restaurar divergiría en silencio.
        try:
            await self._logica_client.load_state(self._snapshot_id)
        except Exception as exc:
            raise ErrorCargaSector(
                f"Logica no pudo restaurar '{self._snapshot_id}': {exc!r}"
            ) from exc

        if self.gestor_hidrografico is not None and "gestor_hidrografico" in data:
            self.gestor_hidrografico.deserializar(data["gestor_hidrografico"])
        elif "gestor_hidrografico" in data:
            gestor_hidro = GestorHidrografico()
            gestor_hidro.deserializar(data["gestor_hidrografico"])
            self.vincular_gestor_hidrografico(gestor_hidro)

        await self._distribute_gold_to_sectors()
        # El "mode" guardado en el snapshot se IGNORA a propósito:
        # la hibernación está deshabilitada y todos arrancan ACTIVO.
        await self._activar_todos()

    async def _activar_todos(self) -> None:
        """_set_sector_mode solo loguea si falla: un sector que no pasa a
        ACTIVO no ticaría nunca y nadie se enteraría. Aquí se comprueba."""
        await asyncio.gather(
            *(
                self._set_sector_mode(i, SectorMode.ACTIVO)
                for i in self._sectores.values()
            )
        )
        no_activos = [
            (i.col, i.row)
            for i in self._sectores.values()
            if i.mode != SectorMode.ACTIVO
        ]
        if no_activos:
            raise ErrorCargaSector(f"Sectores que no pasaron a ACTIVO: {no_activos}")

    async def _activar_sector(self, info: SectorInfo) -> None:

        if info.mode == SectorMode.ACTIVO:
            return
        if info.mode == SectorMode.INACTIVO:
            await self._load_sector_state(info)
        # Sin resetear esto, un sector que llevaba mucho tiempo sin actividad
        # volvería a DORMIDO en cuanto acabase este mismo tick.
        info.ticks_sin_actividad = 0
        await self._set_sector_mode(info, SectorMode.ACTIVO)

    @staticmethod
    def _exigir_ok(resp, rpc: str, sector: SectorInfo) -> None:
        """Un ok=False de un Sector en la fase 0 es fatal, igual que en las fases 1 y 2."""
        if not resp.ok:
            raise ErrorSincronizacion(
                f"{rpc} rechazado en ({sector.col},{sector.row}): {resp.error}"
            )

    async def run_loop(self) -> None:
        while True:
            await self._pause_event.wait()

            if self._modo_paso:
                await self._step_event.wait()
                self._step_event.clear()

            t0 = time.monotonic()
            # Sin try/except: CUALQUIER excepción del tick es fatal. Si un tick
            # falla a medias, los Sectores pueden haber aplicado cambios que
            # Logica no tiene, y seguir los dejaría divergiendo en silencio.
            # La excepción mata la tarea del bucle y serve() sale con código 1.
            async with self._tick_lock:
                await self._run_tick()
            elapsed = time.monotonic() - t0

            self._tick_id += 1

            if self._tick_id % SNAPSHOT_INTERVAL_TICKS == 0:
                self._lanzar_en_segundo_plano(self._save_snapshot())

            if self._tick_id % DEEP_SAVE_INTERVAL_TICKS == 0:
                await self._deep_save()

            logger.debug("Tick %d completado en %.3fs", self._tick_id, elapsed)
            if self._tick_interval > 0:
                sobrante = self._tick_interval - elapsed
                if sobrante > 0:
                    await asyncio.sleep(sobrante)
            else:
                await asyncio.sleep(0)

    def _escalar_fatal(self, exc: ErrorFatal) -> None:
        """Para caminos fuera de run_loop (resume() desde el servicer, tareas
        de fondo): ahí una excepción no mata el proceso, así que se avisa."""
        if self.error_fatal is None:
            self.error_fatal = exc
            logger.critical("ERROR FATAL: %r", exc)
        self.fatal_event.set()

    async def _run_tick(self) -> None:
        await self._fase_0()
        await self._fase_1()
        await self._fase_2()

    async def _fase_0(self) -> None:
        """
        Prepara el tick: envía a cada sector su ghost zone (terreno y atmósfera),
        los sonidos pendientes y el progreso de los ciclos globales.
        CUALQUIER fallo (excepción gRPC, ok=False, error al leer de Logica) es
        fatal: un sector con datos del tick anterior calcularía con información
        vieja y la simulación divergiría sin avisar.
        """
        sectores = [
            s
            for s in self._sectores.values()
            if s.mode in (SectorMode.ACTIVO, SectorMode.DORMIDO)
        ]

        # Si falla, propaga la excepción: no hay valor neutro para los ciclos.
        (
            progreso_solar,
            progreso_lunar,
            progreso_anual,
        ) = await self._logica_client.obtener_progreso_ciclos()

        parches = await self._logica_client.tomar_parches_atmosfera()

        if self.gestor_hidrografico is not None:
            # Si hay parches de atmósfera manuales, sobreescribir sus datos en el estado actual
            for cell in parches:
                pos_clima = (cell.pos.x, cell.pos.y)
                self._estado_atmosfera[pos_clima] = DatosAtmosferaHidro(
                    pos_clima=pos_clima,
                    precipitacion_kg_m2=float(getattr(cell, "lluvia", 0.0)),
                    temperatura_aire=float(getattr(cell, "temperatura", 293.15)),
                    temperatura_suelo=float(getattr(cell, "temperatura_suelo", 293.15)),
                    humedad_absoluta=float(getattr(cell, "humedad_absoluta", 0.005)),
                    viento_intensidad=float(getattr(cell, "viento_intensidad", 0.0)),
                )
            self.gestor_hidrografico.preparar_tick(
                tick_id=self._tick_id,
                datos_atmosfera=self._estado_atmosfera,
            )

        if parches:
            resumen = ", ".join(f"({c.pos.x},{c.pos.y})" for c in parches[:5])
            if len(parches) > 5:
                resumen += f" ... (+{len(parches)-5} más)"
            print(
                f"[GESTOR_MUNDO] Tick {self._tick_id}: Distribuyendo {len(parches)} parches de atmósfera a sectores: {resumen}",
                flush=True,
            )
            logger.info(
                "Tick %d, fase 0: distribuyendo %d parches de atmósfera en %s",
                self._tick_id,
                len(parches),
                resumen,
            )

        parches_por_sector: dict[tuple[int, int], list] = {}
        for cell in parches:
            clave = (
                (cell.pos.x * ATMOSFERA_ESCALA) // SECTOR_SIZE,
                (cell.pos.y * ATMOSFERA_ESCALA) // SECTOR_SIZE,
            )
            parches_por_sector.setdefault(clave, []).append(cell)
        claves_activas = {(s.col, s.row) for s in sectores}
        ausentes = set(parches_por_sector) - claves_activas
        if ausentes:
            raise ErrorSincronizacion(
                f"Tick {self._tick_id}, fase 0: parches de atmósfera para sectores "
                f"no activos {sorted(ausentes)}."
            )

        tareas, etiquetas = [], []
        for s in sectores:
            clave = f"({s.col},{s.row})"
            # Cada tarea y su etiqueta se añaden en el MISMO orden: el zip de
            # abajo las empareja por posición.
            tareas += [
                self._enviar_ghost_zone(s),
                self._enviar_ghost_zone_atmosfera(s),
                self._enviar_sonidos(s),
                self._enviar_ciclos_globales(
                    s, progreso_solar, progreso_lunar, progreso_anual
                ),
            ]
            etiquetas += [
                f"ghost{clave}",
                f"ghost_atm{clave}",
                f"sonidos{clave}",
                f"ciclos{clave}",
            ]
            if (s.col, s.row) in parches_por_sector:
                tareas.append(
                    self._enviar_parches_atmosfera(
                        s, parches_por_sector[(s.col, s.row)]
                    )
                )
                etiquetas.append(f"parches_atm{clave}")

        # return_exceptions=True: se esperan todas las tareas y se reúnen todos
        # los fallos en un único mensaje, en vez de perder los que lleguen después.
        resultados = await asyncio.gather(*tareas, return_exceptions=True)
        fallos = [
            f"{etiqueta}: {r!r}"
            for etiqueta, r in zip(etiquetas, resultados)
            if isinstance(r, Exception)
        ]
        if fallos:
            raise ErrorSincronizacion(
                f"Tick {self._tick_id}, fase 0: " + "; ".join(fallos)
            )

    async def _enviar_ghost_zone(self, sector: SectorInfo) -> None:
        ghost_cells = await self._calcular_ghost_zone(sector)
        resp = await sector.stub.SetGhostZone(
            sector_pb.SetGhostZoneRequest(
                tick_id=self._tick_id, ghost_cells=ghost_cells
            )
        )
        self._exigir_ok(resp, "SetGhostZone", sector)

    async def _enviar_ghost_zone_atmosfera(self, sector: SectorInfo) -> None:
        ghost_cells = await self._calcular_ghost_zone_atmosfera(sector)
        resp = await sector.stub.SetAtmosphereGhostZone(
            sector_pb.SetAtmosphereGhostZoneRequest(
                tick_id=self._tick_id, ghost_cells=ghost_cells
            )
        )
        self._exigir_ok(resp, "SetAtmosphereGhostZone", sector)

    async def _enviar_parches_atmosfera(self, sector: SectorInfo, cells: list) -> None:
        resp = await sector.stub.AplicarParchesAtmosfera(
            sector_pb.AplicarParchesAtmosferaRequest(tick_id=self._tick_id, cells=cells)
        )
        self._exigir_ok(resp, "AplicarParchesAtmosfera", sector)

    async def _enviar_ciclos_globales(
        self,
        sector: SectorInfo,
        progreso_solar: float,
        progreso_lunar: float,
        progreso_anual: float,
    ) -> None:
        """Progreso (igual para todos los sectores) de los ciclos solar/lunar/anual."""
        resp = await sector.stub.SetGlobalCycles(
            sector_pb.SetGlobalCyclesRequest(
                tick_id=self._tick_id,
                progreso_solar=progreso_solar,
                progreso_lunar=progreso_lunar,
                progreso_anual=progreso_anual,
            )
        )
        self._exigir_ok(resp, "SetGlobalCycles", sector)

    async def _enviar_sonidos(self, sector: SectorInfo) -> None:
        sounds = self._pending_sounds.get((sector.col, sector.row), [])
        if not sounds:
            return
        resp = await sector.stub.SetSounds(
            sector_pb.SetSoundsRequest(tick_id=self._tick_id, sounds=sounds)
        )
        self._exigir_ok(resp, "SetSounds", sector)

    async def _fase_1(self) -> None:
        """Ordena a todos los sectores ACTIVOS que computen en paralelo,
        junto con el GestorHidrografico (Fase 1 concurrente).
        CUALQUIER fallo (excepción gRPC, ok=False, timeout) es fatal: el
        Sector pudo aplicar cambios a su copia que Logica nunca recibirá."""
        activos = [s for s in self._sectores.values() if s.mode == SectorMode.ACTIVO]
        tareas = [self._start_tick_sector(s) for s in activos]

        hidro_idx = -1
        if self.gestor_hidrografico is not None:
            hidro_idx = len(tareas)
            tareas.append(self.gestor_hidrografico.avanzar_tick(self._tick_id))

        resultados = await asyncio.gather(*tareas, return_exceptions=True)

        fallos = []
        if hidro_idx != -1:
            res_hidro = resultados[hidro_idx]
            sectores_resultados = resultados[:hidro_idx]
            if isinstance(res_hidro, Exception):
                fallos.append(f"GestorHidrografico: excepción {res_hidro!r}")
            else:
                self._ultimo_delta_hidro = res_hidro
        else:
            self._ultimo_delta_hidro = None
            sectores_resultados = resultados

        for sector, r in zip(activos, sectores_resultados):
            clave = f"({sector.col},{sector.row})"
            if isinstance(r, Exception):
                fallos.append(f"{clave}: excepción {r!r}")
            elif not r.ok:
                fallos.append(f"{clave}: compute_tick falló: {r.error}")
            elif r.timed_out:
                fallos.append(f"{clave}: timeout ({TICK_TIMEOUT_MS} ms)")
        if fallos:
            raise ErrorSincronizacion(
                f"Tick {self._tick_id}, StartTick: " + "; ".join(fallos)
            )

    async def _start_tick_sector(self, sector: SectorInfo):
        req = sector_pb.StartTickRequest(
            tick_id=self._tick_id,
            timeout_ms=TICK_TIMEOUT_MS,
        )
        return await sector.stub.StartTick(req)

    async def _resolver_movimientos(self, movimientos: list) -> list:
        """
        Resuelve los movimientos entre sectores, de uno en uno y en orden de
        id_elemento (determinista: si dos elementos quieren la misma casilla,
        gana el de menor id y el otro ve el slot ocupado).

        Para cada uno: RecibirElemento al sector destino (pregunta y crea en
        un solo RPC) y, solo si lo aceptó, ConfirmarSalida al origen, que lo
        elimina. Devuelve las celdas resultantes (destino y origen) para que
        Logica las reciba.

        - Rechazo normal (destino fuera del mapa, slot ocupado, sector no
          activo): el elemento SE QUEDA en su origen.
        - Fallo de RPC, o ConfirmarSalida fallido tras un "sí" del destino:
          ErrorSincronizacion (el elemento estaría duplicado o perdido).
        """
        celdas: list = []
        for origen, mov in sorted(movimientos, key=lambda om: om[1].id_elemento):
            destino = self._sector_para_posicion(mov.pos_destino.x, mov.pos_destino.y)
            if destino is None:
                logger.warning(
                    "Movimiento de %s rechazado: %s fuera del mapa.",
                    mov.id_elemento,
                    (mov.pos_destino.x, mov.pos_destino.y),
                )
                continue
            if destino.mode != SectorMode.ACTIVO:
                # Con la hibernación deshabilitada no debería ocurrir. Cargar
                # ahora su estado desde Logica lo dejaría desfasado (Logica
                # aún no tiene los cambios de este tick), así que se rechaza.
                logger.warning(
                    "Movimiento de %s rechazado: sector (%d,%d) no está ACTIVO.",
                    mov.id_elemento,
                    destino.col,
                    destino.row,
                )
                continue

            try:
                resp = await destino.stub.RecibirElemento(
                    sector_pb.RecibirElementoRequest(
                        tick_id=self._tick_id, movimiento=mov
                    )
                )
            except Exception as exc:
                raise ErrorSincronizacion(
                    f"RecibirElemento({mov.id_elemento}) falló: {exc!r}"
                ) from exc
            if not resp.ok:
                raise ErrorSincronizacion(
                    f"RecibirElemento({mov.id_elemento}) en "
                    f"({destino.col},{destino.row}): {resp.error}"
                )
            if not resp.aceptado:
                logger.info(
                    "Movimiento de %s rechazado por (%d,%d): %s",
                    mov.id_elemento,
                    destino.col,
                    destino.row,
                    resp.motivo_rechazo,
                )
                continue

            try:
                resp_o = await origen.stub.ConfirmarSalida(
                    sector_pb.ConfirmarSalidaRequest(
                        tick_id=self._tick_id,
                        id_elemento=mov.id_elemento,
                        pos_origen=mov.pos_origen,
                    )
                )
            except Exception as exc:
                raise ErrorSincronizacion(
                    f"ConfirmarSalida({mov.id_elemento}) falló: {exc!r}"
                ) from exc
            if not resp_o.ok:
                raise ErrorSincronizacion(
                    f"ConfirmarSalida({mov.id_elemento}) en "
                    f"({origen.col},{origen.row}): {resp_o.error}"
                )

            celdas.append(resp.celda_destino)
            celdas.append(resp_o.celda_origen)
        return celdas

    async def _fase_2(self) -> None:
        """
        Fase 2 (consolidación): recoge el delta de cada sector, resuelve los
        movimientos entre sectores, sincroniza Logica_Mundo y avanza el tiempo
        del mundo.

        CUALQUIER fallo de comunicación con un sector, o al aplicar el delta en
        Logica, es fatal (ErrorSincronizacion): los Sectores ya aplicaron los
        cambios del tick en su copia y Logica (el gold) no los tendría.
        """
        activos = [s for s in self._sectores.values() if s.mode == SectorMode.ACTIVO]
        resultados = await asyncio.gather(
            *(self._get_delta_sector(s) for s in activos), return_exceptions=True
        )

        fallos = []
        for sector, r in zip(activos, resultados):
            clave = f"({sector.col},{sector.row})"
            if isinstance(r, Exception):
                fallos.append(f"{clave}: excepción {r!r}")
            elif not r.ok:
                fallos.append(f"{clave}: {r.error}")
        if fallos:
            raise ErrorSincronizacion(
                f"Tick {self._tick_id}, GetDelta: " + "; ".join(fallos)
            )

        # Los sonidos de este tick se entregan en la fase 0 del siguiente.
        self._pending_sounds = {}
        celdas_cambiadas: list = []
        celdas_atmosfera_cambiadas: list = []
        movimientos: list = []  # (SectorInfo origen, MovimientoSaliente)
        bots_muertos: list[int] = []
        eventos: list = []  # EventoMundo, en orden de sector y de emisión

        async with self._consolidacion_lock:
            for sector, delta in zip(activos, resultados):
                celdas_cambiadas.extend(delta.changed_cells)
                celdas_atmosfera_cambiadas.extend(delta.changed_atmosphere_cells)
                bots_muertos.extend(delta.dead_bot_ids)
                eventos.extend(delta.eventos)
                movimientos.extend((sector, m) for m in delta.movimientos_salientes)
                for sound in delta.emitted_sounds:
                    self._distribuir_sonido(sound)
                if self._delta_tiene_actividad(delta):
                    sector.ticks_sin_actividad = 0

            # Movimientos entre sectores. Sus celdas van DESPUÉS de las del
            # tick: Logica aplica las celdas en orden y gana la última, así
            # que la celda final de cada posición es la que ya refleja el
            # movimiento.
            celdas_cambiadas.extend(await self._resolver_movimientos(movimientos))

            # Incorporar mutaciones discretas del sistema hidrográfico
            if (
                self._ultimo_delta_hidro is not None
                and self._ultimo_delta_hidro.changed_cells
            ):
                for cambio in self._ultimo_delta_hidro.changed_cells:
                    if isinstance(cambio, common_pb.Cell):
                        celdas_cambiadas.append(cambio)
                    elif isinstance(cambio, dict) and "pos" in cambio and "suelo" in cambio:
                        pos = cambio["pos"]
                        suelo_nombre = cambio["suelo"]
                        clase_suelo = ELEMENTOS.get(suelo_nombre)
                        if clase_suelo is not None:
                            elem_suelo = clase_suelo(id_elemento=0, casilla=pos)
                            slot_bytes = json.dumps(elem_suelo.serializar()).encode()
                            celdas_cambiadas.append(
                                common_pb.Cell(
                                    pos=common_pb.Position(x=pos[0], y=pos[1]),
                                    suelo=slot_bytes,
                                )
                            )

            if (
                self._ultimo_delta_hidro is not None
                and self._ultimo_delta_hidro.eventos
            ):
                eventos.extend(self._ultimo_delta_hidro.eventos)

            if celdas_cambiadas:
                try:
                    await self._logica_client.actualizar_celdas(celdas_cambiadas)
                except Exception as exc:
                    raise ErrorSincronizacion(
                        f"actualizar_celdas falló en el tick {self._tick_id}: {exc!r}"
                    ) from exc

            if eventos:
                try:
                    await self._logica_client.emitir_eventos(eventos)
                except Exception as exc:
                    raise ErrorSincronizacion(
                        f"emitir_eventos falló en el tick {self._tick_id}: {exc!r}"
                    ) from exc

            if celdas_atmosfera_cambiadas:
                # 1. Actualizar el estado de atmósfera en caché para la Fase 0 del siguiente tick
                for cell in celdas_atmosfera_cambiadas:
                    pos_clima = (cell.pos.x, cell.pos.y)
                    self._estado_atmosfera[pos_clima] = DatosAtmosferaHidro(
                        pos_clima=pos_clima,
                        precipitacion_kg_m2=float(getattr(cell, "lluvia", 0.0)),
                        temperatura_aire=float(getattr(cell, "temperatura", 293.15)),
                        temperatura_suelo=float(getattr(cell, "temperatura_suelo", 293.15)),
                        humedad_absoluta=float(getattr(cell, "humedad_absoluta", 0.005)),
                        viento_intensidad=float(getattr(cell, "viento_intensidad", 0.0)),
                    )

                # 2. Retroalimentación de evaporación fluvial a la atmósfera
                if (
                    self._ultimo_delta_hidro is not None
                    and self._ultimo_delta_hidro.evaporacion_atmosfera
                ):
                    area_celda_atmo = TAMANHO_CELDA_ATMOSFERICA**2
                    mapa_celdas_atmo = {
                        (c.pos.x, c.pos.y): c for c in celdas_atmosfera_cambiadas
                    }
                    for pos_clima, kg_evap in self._ultimo_delta_hidro.evaporacion_atmosfera.items():
                        if kg_evap <= 0:
                            continue
                        kg_m2_celda = kg_evap / area_celda_atmo
                        delta_humedad = kg_m2_celda / ALTURA_CAPA_AIRE
                        delta_temp = (CALOR_LATENTE_VAPORIZACION * kg_m2_celda) / INERCIA_TERMICA_AGUA

                        cell_proto = mapa_celdas_atmo.get(pos_clima)
                        if cell_proto is not None:
                            cell_proto.humedad_absoluta += delta_humedad
                            cell_proto.temperatura_suelo = max(0.0, cell_proto.temperatura_suelo - delta_temp)

                        if pos_clima in self._estado_atmosfera:
                            atmo_local = self._estado_atmosfera[pos_clima]
                            atmo_local.humedad_absoluta += delta_humedad
                            atmo_local.temperatura_suelo = max(0.0, atmo_local.temperatura_suelo - delta_temp)

                # NO fatal: cada tick reenvía el estado completo. Pero tampoco
                # debe abortar el resto de la fase.
                try:
                    await self._logica_client.actualizar_celdas_atmosfera(
                        celdas_atmosfera_cambiadas
                    )
                except Exception:
                    logger.exception(
                        "Tick %d: no se pudo actualizar la atmósfera.", self._tick_id
                    )

            # Fuera del if anterior: la muerte de un bot no depende de la atmósfera.
            for bot_id in bots_muertos:
                # Fatal: si el script del bot no se termina, sigue ejecutándose
                # sin avatar y la simulación diverge sin avisar.
                try:
                    ok, error = await self._logica_client.matar_bot(
                        bot_id, "avatar eliminado en sector", self._tick_id
                    )
                except Exception as exc:
                    raise ErrorSincronizacion(
                        f"matar_bot({bot_id}) falló en el tick {self._tick_id}: {exc!r}"
                    ) from exc
                if not ok:
                    raise ErrorSincronizacion(
                        f"matar_bot({bot_id}) rechazado en el tick {self._tick_id}: {error}"
                    )

            await self._actualizar_modos_sector()
            await self._logica_client.avanzar_tick(self._tick_id)

        await self._reset_budgets()

    async def _get_delta_sector(self, sector: SectorInfo):
        req = sector_pb.GetDeltaRequest(tick_id=self._tick_id)
        return await sector.stub.GetDelta(req)

    def activar_modo_paso(self, activar: bool) -> tuple[bool, str]:
        """
        Activa/desactiva el modo tick a tick.

        No toca freeze()/resume(): si el sistema está congelado,
        activar esto no hace avanzar nada — _pause_event sigue
        bloqueando el bucle antes de llegar siquiera a mirar _modo_paso.
        """
        self._modo_paso = activar
        if activar:
            self._step_event.clear()
        else:
            self._step_event.set()
        logger.info("Modo tick a tick %s.", "activado" if activar else "desactivado")
        return True, ""

    def avanza_tick(self) -> tuple[bool, str]:
        """
        Autoriza avanzar EXACTAMENTE un tick, solo si el modo paso ya
        está activo. Deliberadamente NO activa el modo paso por su
        cuenta si está desactivado — así la consola no puede "entrar"
        en modo paso sin que quien llama lo haya pedido explícitamente
        con activar_modo_paso(True).
        """
        if not self._modo_paso:
            return False, "No se puede avanzar: modo_paso está desactivado."
        self._step_event.set()
        return True, ""

    async def close(self) -> None:
        """Cancela tareas de fondo y cierra los canales gRPC."""
        for t in list(self._tareas_fondo):
            t.cancel()
        if self._tareas_fondo:
            await asyncio.gather(*self._tareas_fondo, return_exceptions=True)
        canales = [i.channel for i in self._sectores.values() if i.channel is not None]
        if self._bots_channel is not None:
            canales.append(self._bots_channel)
        await asyncio.gather(*(c.close() for c in canales), return_exceptions=True)

    def _distribuir_sonido(self, sound: common_pb.SoundEvent) -> None:
        lx = sound.origin.x // SOUND_MAP_CELL_SIZE
        ly = sound.origin.y // SOUND_MAP_CELL_SIZE

        radio_lr = math.ceil(MAX_SOUND_DISTANCE / SOUND_MAP_CELL_SIZE)

        for col in range(self.COLS):
            for row in range(self.ROWS):
                sx = (col * SECTOR_SIZE) // SOUND_MAP_CELL_SIZE
                sy = (row * SECTOR_SIZE) // SOUND_MAP_CELL_SIZE
                if abs(sx - lx) <= radio_lr and abs(sy - ly) <= radio_lr:
                    key = (col, row)
                    self._pending_sounds.setdefault(key, []).append(sound)

    async def _actualizar_modos_sector(self) -> None:
        """
        DESHABILITADO a propósito: todos los sectores tienen suelo y atmósfera
        que procesar, así que ninguno se duerme por inactividad. SectorMode,
        set_mode, _vecinos, ticks_sin_actividad y _modos_previos_freeze se
        conservan para reactivarlo; la lógica original está en el historial de git.
        """

        """
        Codigo encargado de dormir a los sectores.
        Al todos tener suelo y atmosfera que procesar, ha
        sido aparcado.
        Potencialmente se le puede dar otro uso en el futuro.
        """
        # for info in self._sectores.values():
        #     if info.mode == SectorMode.ACTIVO:
        #         info.ticks_sin_actividad += 1
        #         if info.ticks_sin_actividad >= TICKS_ANTES_DE_DORMIR:
        #             await self._set_sector_mode(info, SectorMode.DORMIDO)
        #         else:
        #             for vecino in self._vecinos(info):
        #                 if vecino.mode == SectorMode.INACTIVO:
        #                     await self._set_sector_mode(vecino, SectorMode.DORMIDO)

    async def _set_sector_mode(self, info: SectorInfo, mode: SectorMode) -> None:
        if info.mode == mode:
            return
        req = sector_pb.SetSectorModeRequest(mode=mode.value)
        try:
            resp = await info.stub.SetSectorMode(req)
            if resp.ok:
                info.mode = mode
                logger.debug("Sector (%d,%d) → %s", info.col, info.row, mode.name)
            else:
                logger.warning(
                    "SetSectorMode falló en (%d,%d): %s", info.col, info.row, resp.error
                )
        except grpc.aio.AioRpcError as e:
            logger.error("gRPC error SetSectorMode (%d,%d): %s", info.col, info.row, e)

    def activar_sector_en_posicion(self, x: int, y: int) -> None:
        info = self._sector_para_posicion(x, y)
        if info and info.mode != SectorMode.ACTIVO:
            self._lanzar_en_segundo_plano(self._activar_sector(info))

    def _lanzar_en_segundo_plano(self, coro) -> None:
        tarea = asyncio.create_task(coro)
        self._tareas_fondo.add(tarea)

        def _al_terminar(t: asyncio.Task) -> None:
            self._tareas_fondo.discard(t)
            if t.cancelled():
                return
            exc = t.exception()
            if isinstance(exc, ErrorFatal):
                self._escalar_fatal(exc)
            elif exc is not None:
                logger.error("Tarea en segundo plano falló: %r", exc)

        tarea.add_done_callback(_al_terminar)

    def sectores_caidos(self) -> list[str]:
        """
        Devuelve los identificadores "col_row" de sectores con
        fallos_consecutivos >= FALLOS_CONSECUTIVOS_SECTOR_CAIDO —
        probable spot terminado. No hace ping adicional: reusa los
        fallos que ya se observan en _fase_1/_fase_2 durante el tick
        normal.
        """
        return [
            f"{info.col}_{info.row}"
            for info in self._sectores.values()
            if info.fallos_consecutivos >= FALLOS_CONSECUTIVOS_SECTOR_CAIDO
        ]

    async def freeze(self) -> None:
        if self._state != SystemState.RUNNING:
            return

        logger.info("FREEZE iniciado (tick %d)", self._tick_id)
        self._state = SystemState.PAUSING
        self._pause_event.clear()

        async with self._tick_lock:  # espera a que acabe el tick en curso
            try:
                await self._traer_estado_de_sectores()
            except ErrorFatal as exc:
                # freeze() puede venir de la consola: ahí la excepción no mata el proceso.
                self._escalar_fatal(exc)
                raise

        if self._bots_stub is not None:
            try:
                await self._bots_stub.FreezeAll(bots_pb.FreezeAllRequest())
            except grpc.aio.AioRpcError as e:
                logger.error("Error al congelar Gestor_Bots: %s", e)

        self._modos_previos_freeze = {
            (info.col, info.row): info.mode
            for info in self._sectores.values()
            if info.mode in (SectorMode.ACTIVO, SectorMode.DORMIDO)
        }
        tareas = [
            self._set_sector_mode(self._sectores[clave], SectorMode.INACTIVO)
            for clave in self._modos_previos_freeze
        ]
        if tareas:
            await asyncio.gather(*tareas, return_exceptions=True)

        self._state = SystemState.PAUSED
        logger.info("Sistema completamente congelado.")

    async def resume(self) -> None:
        if self._state != SystemState.PAUSED:
            return

        logger.info("RESUME (tick %d)", self._tick_id)
        self._state = SystemState.RESUMING

        try:
            await self._distribute_gold_to_sectors()
        except Exception as exc:
            self._state = SystemState.PAUSED
            if isinstance(exc, ErrorFatal):
                self._escalar_fatal(exc)
            raise

        for clave, modo in self._modos_previos_freeze.items():
            await self._set_sector_mode(self._sectores[clave], modo)
        self._modos_previos_freeze = {}

        if self._bots_stub is not None:
            try:
                await self._bots_stub.ResumeAll(bots_pb.ResumeAllRequest())
            except grpc.aio.AioRpcError as e:
                logger.error("Error al reanudar Gestor_Bots: %s", e)

        self._state = SystemState.RUNNING
        self._pause_event.set()
        logger.info("Sistema reanudado.")

    @staticmethod
    def _calcular_intervalo(ticks_per_second: int) -> float:
        return (1.0 / ticks_per_second) if ticks_per_second > 0 else 0.0

    async def set_tick_rate(self, ticks_per_second: int) -> None:

        self._tick_rate = ticks_per_second
        self._tick_interval = self._calcular_intervalo(ticks_per_second)
        logger.info(
            "Cadencia de ticks cambiada a %s",
            "sin límite" if ticks_per_second <= 0 else f"{ticks_per_second}/s",
        )

    def _escribir_snapshot_mundo(self, snapshot_id: str) -> Path:
        """
        Escribe mundo_<id>.json (sectores y tick). Único sitio que construye
        este dict: antes estaba repetido en _save_snapshot y _deep_save.
        Escritura atómica (temporal + rename): si el proceso muere a mitad
        queda el snapshot anterior intacto, no un JSON truncado que
        _latest_snapshot_path elegiría al arrancar. Síncrono y sin awaits, así
        que nada puede modificar _sectores mientras se construye.
        """
        path = SNAPSHOT_DIR / f"mundo_{snapshot_id}.json"
        data = {
            "tick_id": int(self._tick_id),
            "snapshot_id": snapshot_id,
            "fecha": datetime.datetime.now().isoformat(),
            "sectores": [
                {
                    "col": info.col,
                    "row": info.row,
                    "address": info.address,
                    "mode": info.mode.value,
                }
                for info in self._sectores.values()
            ],
        }
        if self.gestor_hidrografico is not None:
            data["gestor_hidrografico"] = self.gestor_hidrografico.serializar()

        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False))
        tmp.replace(path)
        return path

    async def _save_snapshot(self) -> None:
        """
        Snapshot periódico. Se hace con el _tick_lock: así se toma ENTRE dos
        ticks y el estado de Logica (terreno, atmósfera, reloj) corresponde a
        todos los ticks < _tick_id. Se guarda primero el de Logica y solo si
        tuvo éxito se escribe el mundo_*.json: no puede existir un snapshot del
        Gestor sin su pareja de Logica.
        """
        async with self._tick_lock:
            snapshot_id = f"{self._tick_id:010d}"
            await self._traer_estado_de_sectores()
            ok, error = await self._logica_client.save_snapshot(snapshot_id)
            if not ok:
                logger.error(
                    "Snapshot %s abortado: Logica falló: %s", snapshot_id, error
                )
                return

            path = self._escribir_snapshot_mundo(snapshot_id)
            self._snapshot_id = snapshot_id

        logger.info("Snapshot guardado: %s", path)
        self._purgar_snapshots_antiguos()

    def _purgar_snapshots_antiguos(self) -> None:
        snapshots = sorted(
            SNAPSHOT_DIR.glob("mundo_*.json"),
            key=lambda p: p.stem.removeprefix("mundo_"),
        )
        sobrantes = max(0, len(snapshots) - SNAPSHOT_MAX)
        for path in snapshots[:sobrantes]:
            path.unlink(missing_ok=True)
            logger.debug("Snapshot antiguo purgado: %s", path)

    async def _deep_save(self) -> None:
        logger.info("Guardado profundo iniciado (tick %d)", self._tick_id)

        estaba_corriendo = self._state == SystemState.RUNNING

        await self.freeze()
        try:

            snapshot_id = f"{self._tick_id:010d}_deep"

            # Primero Logica: sin su pareja, el mundo_*.json no debe existir.
            # El `return` dentro del try ejecuta igualmente el finally (resume).
            ok, error = await self._logica_client.save_snapshot(snapshot_id)
            if not ok:
                logger.error(
                    "Guardado profundo %s abortado: Logica falló: %s",
                    snapshot_id,
                    error,
                )
                return
            self._snapshot_id = snapshot_id
            self._escribir_snapshot_mundo(snapshot_id)

            if self._bots_stub is not None:
                try:
                    await self._bots_stub.SaveSnapshot(
                        bots_pb.SaveSnapshotRequest(snapshot_id=snapshot_id)
                    )
                except grpc.aio.AioRpcError as e:
                    logger.error("Error al pedir snapshot a Gestor_Bots: %s", e)

            tareas_sectores = []
            for info in self._sectores.values():
                if info.stub is not None:
                    tareas_sectores.append(
                        info.stub.SaveSnapshot(
                            sector_pb.SaveSnapshotRequest(snapshot_id=snapshot_id)
                        )
                    )
            resultados = await asyncio.gather(*tareas_sectores, return_exceptions=True)
            for info, res in zip(self._sectores.values(), resultados):
                if isinstance(res, Exception):
                    logger.error(
                        "SaveSnapshot falló en sector (%d,%d): %s",
                        info.col,
                        info.row,
                        res,
                    )
                elif not res.ok:
                    logger.warning(
                        "SaveSnapshot error en sector (%d,%d): %s",
                        info.col,
                        info.row,
                        res.error,
                    )

            logger.info("Guardado profundo completado. snapshot_id=%s", snapshot_id)
        finally:
            if estaba_corriendo:
                await self.resume()

    def _latest_snapshot_path(self) -> Optional[Path]:
        snapshots = sorted(SNAPSHOT_DIR.glob("mundo_*.json"))
        return snapshots[-1] if snapshots else None

    async def _distribute_gold_to_sectors(self) -> None:
        """Carga el estado gold en todos los sectores en paralelo. Espera a
        TODOS y relanza el primer fallo (antes se ignoraban los resultados)."""
        infos = [i for i in self._sectores.values() if i.stub is not None]
        resultados = await asyncio.gather(
            *(self._load_sector_state(i) for i in infos), return_exceptions=True
        )
        for r in resultados:
            if isinstance(r, Exception):
                raise r

    async def _traer_estado_de_sectores(self) -> None:
        """
        Copia el estado COMPLETO de los elementos de cada Sector a Logica (gold).
        Los deltas solo llevan celdas con mutaciones; el estado propio de un
        elemento (cuentas, franjas de Transformable...) cambia sin mutación y,
        si no se vuelca aquí, se pierde en el snapshot y en resume() (que
        recarga los Sectores desde Logica). Se llama con _tick_lock tomado y
        los Sectores quietos. Todo fallo es fatal.
        """
        infos = [i for i in self._sectores.values() if i.stub is not None]
        resultados = await asyncio.gather(
            *(i.stub.GetState(sector_pb.GetStateRequest()) for i in infos),
            return_exceptions=True,
        )
        for info, r in zip(infos, resultados):
            clave = f"({info.col},{info.row})"
            if isinstance(r, Exception):
                raise ErrorSincronizacion(f"GetState de {clave} falló: {r!r}") from r
            if not r.ok:
                raise ErrorSincronizacion(f"GetState rechazado en {clave}: {r.error}")
            if not r.cells:
                continue
            # Un ActualizarCeldas POR SECTOR (regiones disjuntas, el orden no
            # importa): un único mensaje con todos superaría el límite de gRPC.
            try:
                await self._logica_client.actualizar_celdas(list(r.cells))
            except Exception as exc:
                raise ErrorSincronizacion(
                    f"actualizar_celdas (volcado de {clave}) falló: {exc!r}"
                ) from exc

    async def _load_sector_state(self, info: SectorInfo) -> None:
        x0, y0 = info.col * SECTOR_SIZE, info.row * SECTOR_SIZE
        x1, y1 = x0 + SECTOR_SIZE, y0 + SECTOR_SIZE
        # Rectángulo en espacio de atmósfera: exacto porque
        # Sector._validar_escala_atmosfera exige que ATMOSFERA_ESCALA divida SECTOR_SIZE.
        ax0, ay0 = x0 // ATMOSFERA_ESCALA, y0 // ATMOSFERA_ESCALA
        ax1, ay1 = x1 // ATMOSFERA_ESCALA, y1 // ATMOSFERA_ESCALA
        try:
            cells = await self._logica_client.obtener_celdas_en_region(
                min_pos=(x0, y0), max_pos=(x1, y1)
            )
            atmosphere_cells = (
                await self._logica_client.obtener_celdas_atmosfera_en_region(
                    min_pos=(ax0, ay0), max_pos=(ax1, ay1)
                )
            )
            bots = await self._logica_client.obtener_bots_en_region(
                min_pos=(x0, y0), max_pos=(x1, y1)
            )
            resp = await info.stub.LoadState(
                sector_pb.LoadStateRequest(
                    cells=cells, atmosphere_cells=atmosphere_cells, bots=bots
                )
            )
        except Exception as exc:
            raise ErrorCargaSector(
                f"LoadState de ({info.col},{info.row}) falló: {exc!r}"
            ) from exc
        if not resp.ok:
            raise ErrorCargaSector(
                f"LoadState rechazado en ({info.col},{info.row}): {resp.error}"
            )

    async def _reset_budgets(self) -> None:
        if self._bots_stub is None:
            return
        try:
            await self._bots_stub.ResetBudgets(bots_pb.ResetBudgetsRequest())
        except grpc.aio.AioRpcError as e:
            logger.error("Error al resetear presupuestos: %s", e)

    async def _calcular_ghost_zone(self, info: SectorInfo) -> list:
        x0 = info.col * SECTOR_SIZE
        y0 = info.row * SECTOR_SIZE
        x1 = x0 + SECTOR_SIZE
        y1 = y0 + SECTOR_SIZE
        gx0 = x0 - MAX_VISION_DISTANCE
        gy0 = y0 - MAX_VISION_DISTANCE
        gx1 = x1 + MAX_VISION_DISTANCE
        gy1 = y1 + MAX_VISION_DISTANCE

        return await self._logica_client.obtener_celdas_en_region(
            min_pos=(gx0, gy0),
            max_pos=(gx1, gy1),
            excluir_min=(x0, y0),
            excluir_max=(x1, y1),
        )

    async def _calcular_ghost_zone_atmosfera(self, info: SectorInfo) -> list:
        """
        Análogo a _calcular_ghost_zone, pero en espacio de atmósfera y con
        margen 1: la atmósfera solo mira a sus 4 vecinos cardinales. El
        rectángulo pedido incluye las 4 esquinas del anillo, que no se usan
        (4 celdas por sector; quitarlas exigiría 4 peticiones en tiras y no
        compensa). El rectángulo propio es exacto gracias a
        Sector._validar_escala_atmosfera.
        """
        ax0 = (info.col * SECTOR_SIZE) // ATMOSFERA_ESCALA
        ay0 = (info.row * SECTOR_SIZE) // ATMOSFERA_ESCALA
        ax1 = ((info.col + 1) * SECTOR_SIZE) // ATMOSFERA_ESCALA
        ay1 = ((info.row + 1) * SECTOR_SIZE) // ATMOSFERA_ESCALA

        return await self._logica_client.obtener_celdas_atmosfera_en_region(
            min_pos=(ax0 - 1, ay0 - 1),
            max_pos=(ax1 + 1, ay1 + 1),
            excluir_min=(ax0, ay0),
            excluir_max=(ax1, ay1),
        )

    def _sector_para_posicion(self, x: int, y: int) -> Optional[SectorInfo]:
        col = x // SECTOR_SIZE
        row = y // SECTOR_SIZE
        return self._sectores.get((col, row))

    def _vecinos(self, info: SectorInfo) -> list[SectorInfo]:
        resultado = []
        for dc in (-1, 0, 1):
            for dr in (-1, 0, 1):
                if dc == 0 and dr == 0:
                    continue
                vecino = self._sectores.get((info.col + dc, info.row + dr))
                if vecino:
                    resultado.append(vecino)
        return resultado

    async def _connect_sector(self, info: SectorInfo) -> None:
        info.channel = grpc.aio.insecure_channel(
            info.address,
            options=[
                ("grpc.max_send_message_length", -1),
                ("grpc.max_receive_message_length", -1),
            ],
        )
        info.stub = sector_grpc.SectorServiceStub(info.channel)

    def _sector_address(self, col: int, row: int) -> str:
        env_key = f"SECTOR_ADDR_C{col}_R{row}"
        addr = os.getenv(env_key)
        if addr:
            return addr
        port = SECTOR_BASE_PORT + col * self.ROWS + row
        return f"{SECTOR_HOST}:{port}"
