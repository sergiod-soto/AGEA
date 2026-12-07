# Infraestructura/Gestores/Comunicacion/Remoto/vista_foco.py
"""
vista_foco.py — FocoBroadcaster: un único vigilante del tick de
Logica_Mundo que reparte (broadcast) la misma actualización a todos
los que estén suscritos, sean el Unity master o cualquier espectador.

Por qué existe como clase con estado y no como función generadora
suelta: la idea de negocio es "una sola conexión lógica a
Logica_Mundo, N Unitys escuchando" — eso obliga a separar quién
FIJA el foco (el master, vía actualizar_foco) de quién lo RECIBE
(cualquier suscriptor, vía suscribirse), y a que solo haya UNA tarea
de fondo vigilando el tick, no una por suscriptor.

Vive junto a comunicaciones_remoto.py para no mezclar esta lógica de
estado/streaming con el dispatch de ejecutar().
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import AsyncIterator, Callable, Optional

from Infraestructura.Gestores.Comunicacion.Remoto.clientes_remotos import (
    ClientesRemotos,
)
from Infraestructura.Gestores.Transporte.Proto_Generated.Comunicacion import (
    comunicacion_remota_service_pb2 as pb,
)

logger = logging.getLogger(__name__)

# Cada cuánto comprueba el vigilante si Logica_Mundo avanzó de tick.
# No es el ritmo de envío (eso lo marca el tick real): es solo la
# frecuencia de "¿ya cambió?".
_POLL_INTERVAL_SEGUNDOS = 0.05

# Frecuencias de refresco durante la simulación a velocidad máxima (sin límite).
# Se salta el streaming visual pesado (consultar_representar), emitiendo la
# representación completa solo 1 vez cada 3 segundos reales, y actualizaciones
# ligeras (representacion = b"") cada 0.25 segundos para el contador de ticks.
_INTERVALO_VISUAL_MAX_VEL: float = 3.0
_INTERVALO_LIVIANO_MAX_VEL: float = 0.25


@dataclass
class _FocoParams:
    """Los datos que el master fija con ActualizarFoco."""

    min_pos: tuple[int, int]
    max_pos: tuple[int, int]
    incluir: list[str]


class FocoBroadcaster:
    """
    Estado compartido de "qué se está mostrando ahora mismo". Una
    instancia vive dentro de ComunicacionesRemoto (una por proceso,
    no una por suscriptor).
    """

    def __init__(
        self,
        clientes: ClientesRemotos,
        reloj: Optional[Callable[[], float]] = None,
    ):
        self._clientes = clientes
        self._reloj = reloj or time.monotonic
        self._foco: Optional[_FocoParams] = None
        self._ultimo_tick: Optional[int] = None
        self._suscriptores: set[asyncio.Queue] = set()
        self._tarea_vigilante: Optional[asyncio.Task] = None
        self._maxima_velocidad: bool = False
        self._ultimo_envio_visual: float = 0.0
        self._ultimo_envio_liviano: float = 0.0

    def set_maxima_velocidad(self, activa: bool) -> None:
        """
        Activa o desactiva el modo de máxima velocidad de simulación.
        En máxima velocidad, la emisión visual pesada se reduce a
        1 vez cada 3 segundos reales, complementada con actualizaciones
        ligeras (representacion vacía) cada 0.25s para refrescar los
        contadores de ticks en el cliente.
        Al desactivarse, se fuerza un envío visual inmediato en el
        siguiente tick para sincronizar Unity con el estado actual.
        """
        self._maxima_velocidad = activa
        if not activa:
            self._ultimo_envio_visual = 0.0
            self._ultimo_envio_liviano = 0.0

    def actualizar_foco(
        self,
        min_pos: tuple[int, int],
        max_pos: tuple[int, int],
        incluir: list[str],
        *args,
        **kwargs,
    ) -> None:
        """
        Llamado desde ComunicacionesRemoto.actualizar_foco() cuando el
        master manda ActualizarFoco. Solo cambia qué región/filtro se
        usará en el PRÓXIMO tick que se detecte — no dispara un push
        inmediato (el disparo sigue siendo únicamente "hubo tick
        nuevo", según lo decidido).
        """
        self._foco = _FocoParams(min_pos, max_pos, incluir)

    async def suscribirse(self) -> AsyncIterator["pb.ActualizacionFoco"]:
        """
        Un suscriptor nuevo (master o espectador, da igual: reciben
        todos lo mismo). Se le asigna una cola propia donde el
        vigilante deposita cada actualización; este generador solo
        va leyendo de ahí y cediendo al llamador (que es quien
        alimenta el `stream` de gRPC).
        """
        self._asegurar_vigilante()

        cola: asyncio.Queue = asyncio.Queue()
        self._suscriptores.add(cola)
        try:
            while True:
                actualizacion = await cola.get()
                yield actualizacion
        finally:
            # Se ejecuta cuando el cliente gRPC se desconecta (el
            # `async for` de fuera deja de iterar): quitamos su cola
            # para no seguir acumulando actualizaciones para nadie.
            self._suscriptores.discard(cola)

    def _asegurar_vigilante(self) -> None:
        """
        Arranca la única tarea de fondo la primera vez que hace falta
        (primer suscriptor). Si ya está corriendo, no hace nada — así
        no importa cuántos Unitys se conecten, la vigilancia contra
        Logica_Mundo sigue siendo una sola.
        """
        if self._tarea_vigilante is None or self._tarea_vigilante.done():
            self._tarea_vigilante = asyncio.create_task(self._vigilar())

    async def _obtener_representacion(self, foco: _FocoParams) -> bytes:
        if hasattr(self._clientes.logica_mundo, "consultar_representar"):
            return await self._clientes.logica_mundo.consultar_representar(
                foco.min_pos, foco.max_pos, foco.incluir
            )
        return await self._clientes.logica_mundo.consultar_representacion(
            foco.min_pos, foco.max_pos, foco.incluir, "completo"
        )

    async def _vigilar(self) -> None:
        """
        Bucle único: mientras haya algún suscriptor y un foco fijado,
        comprueba el tick de Logica_Mundo; si cambió, pide los datos
        del foco UNA vez y los reparte a todas las colas activas.

        FIX: esta tarea es crítica -- si muere, nadie vuelve a recibir
        nada hasta que un cliente nuevo se suscriba (ver
        _asegurar_vigilante). Por eso el cuerpo entero va protegido: un
        fallo puntual (timeout contra Logica_Mundo, dato inesperado en
        un pulso concreto) se loguea y el bucle sigue, en vez de matar
        la tarea para siempre.
        """
        while True:
            try:
                if not self._suscriptores or self._foco is None:
                    await asyncio.sleep(_POLL_INTERVAL_SEGUNDOS)
                    continue

                globales_resp = (
                    await self._clientes.logica_mundo.get_elementos_globales()
                )
                if not globales_resp.ok:
                    logger.warning(
                        "Vista_Foco: GetElementosGlobales devolvió error: %s",
                        globales_resp.error,
                    )
                    await asyncio.sleep(_POLL_INTERVAL_SEGUNDOS)
                    continue

                if globales_resp.tick_actual == self._ultimo_tick:
                    await asyncio.sleep(_POLL_INTERVAL_SEGUNDOS)
                    continue

                self._ultimo_tick = globales_resp.tick_actual
                foco = self._foco
                ahora = self._reloj()

                if not self._maxima_velocidad:
                    # Modo normal: enviar representación visual completa cada tick
                    representacion = await self._obtener_representacion(foco)
                    actualizacion = pb.ActualizacionFoco(
                        ok=True,
                        representacion=representacion,
                        elementos_globales=globales_resp.elementos_globales,
                        tick_actual=self._ultimo_tick,
                    )
                    for cola in list(self._suscriptores):
                        cola.put_nowait(actualizacion)
                else:
                    # Velocidad máxima: saltarse el streaming visual pesado
                    # Emitir representación visual solo 1 vez cada 3 segundos reales
                    if (ahora - self._ultimo_envio_visual) >= _INTERVALO_VISUAL_MAX_VEL:
                        self._ultimo_envio_visual = ahora
                        self._ultimo_envio_liviano = ahora
                        representacion = await self._obtener_representacion(foco)
                        actualizacion = pb.ActualizacionFoco(
                            ok=True,
                            representacion=representacion,
                            elementos_globales=globales_resp.elementos_globales,
                            tick_actual=self._ultimo_tick,
                        )
                        for cola in list(self._suscriptores):
                            cola.put_nowait(actualizacion)
                    elif (ahora - self._ultimo_envio_liviano) >= _INTERVALO_LIVIANO_MAX_VEL:
                        # Emisión ligera sin consultar_representar para el contador de ticks del HUD
                        self._ultimo_envio_liviano = ahora
                        actualizacion = pb.ActualizacionFoco(
                            ok=True,
                            representacion=b"",
                            elementos_globales=globales_resp.elementos_globales,
                            tick_actual=self._ultimo_tick,
                        )
                        for cola in list(self._suscriptores):
                            cola.put_nowait(actualizacion)

                    # Durante velocidad máxima, dar un respiro para no saturar el lock de LogicaMundo
                    await asyncio.sleep(_POLL_INTERVAL_SEGUNDOS)

            except asyncio.CancelledError:
                # Cancelación real (shutdown del proceso, etc.): no es un
                # fallo, hay que dejarla propagar para no bloquear el cierre.
                raise
            except Exception as exc:
                # Cualquier otro fallo: se loguea con el foco actual (clave
                # para reproducir) y el bucle continúa en el siguiente
                # ciclo de poll, en vez de morir para siempre.
                logger.exception(
                    "Vista_Foco: fallo en el vigilante (foco=%s): %s", self._foco, exc
                )
                await asyncio.sleep(_POLL_INTERVAL_SEGUNDOS)
