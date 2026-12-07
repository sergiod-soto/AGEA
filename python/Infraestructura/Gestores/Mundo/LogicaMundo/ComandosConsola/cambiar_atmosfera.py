# Infraestructura/Gestores/Mundo/LogicaMundo/ComandosConsola/cambiar_atmosfera.py

import json
import logging
from Infraestructura.Gestores.Mundo.LogicaMundo.logica_mundo import LogicaMundo

TIPO = "CambiarAtmosfera"
logger = logging.getLogger(__name__)


async def handle(logica: LogicaMundo, payload: bytes) -> bytes:
    try:
        req = json.loads(payload.decode("utf-8"))
        pos = req.get("pos")
        max_pos = req.get("max_pos")
        patch = req.get("patch", {})
        todo_el_mapa = req.get("todo_el_mapa", False) or (pos is None and max_pos is None)

        celdas_actualizadas = 0
        if todo_el_mapa:
            async with logica._lock:
                for pos_atm in list(logica.mundo.malla_atmosfera.keys()):
                    logica.mundo.actualizar_atmosfera(pos_atm, patch)
                    celdas_actualizadas += 1
            zona_str = "todo el mapa"
        elif max_pos is not None:
            max_pos = tuple(max_pos)
            pos = tuple(pos)
            pos_atm_0 = logica._pos_atmosfera(pos)
            pos_atm_1 = logica._pos_atmosfera(max_pos)
            min_ax = min(pos_atm_0[0], pos_atm_1[0])
            max_ax = max(pos_atm_0[0], pos_atm_1[0])
            min_ay = min(pos_atm_0[1], pos_atm_1[1])
            max_ay = max(pos_atm_0[1], pos_atm_1[1])

            async with logica._lock:
                for ax in range(min_ax, max_ax + 1):
                    for ay in range(min_ay, max_ay + 1):
                        pos_atm = (ax, ay)
                        if logica.mundo.obtener_atmosfera(pos_atm) is not None:
                            logica.mundo.actualizar_atmosfera(pos_atm, patch)
                            celdas_actualizadas += 1
            if celdas_actualizadas == 0:
                return json.dumps({
                    "ok": False,
                    "error": f"No se encontraron celdas de atmósfera en la región ({pos} - {max_pos}).",
                    "celdas_actualizadas": 0,
                }).encode("utf-8")
            zona_str = f"casillas {pos} a {max_pos}"
        else:
            pos = tuple(pos)
            ok, err = await logica.actualizar_atmosfera(pos, patch)
            if not ok:
                return json.dumps({
                    "ok": False,
                    "error": err,
                    "celdas_actualizadas": 0,
                }).encode("utf-8")
            celdas_actualizadas = 1
            zona_str = f"casilla {pos}"

        print(
            f"\n[ATMOSFERA] Cambio aplicado en {zona_str} ({celdas_actualizadas} celdas de atmósfera):\n"
            f"             Parámetros: {patch}",
            flush=True,
        )
        logger.info(
            "Cambio de atmósfera aplicado en %s (%d celdas): %s",
            zona_str,
            celdas_actualizadas,
            patch,
        )

        return json.dumps({
            "ok": True,
            "error": "",
            "celdas_actualizadas": celdas_actualizadas,
        }).encode("utf-8")
    except Exception as exc:
        logger.exception("Error al procesar CambiarAtmosfera")
        return json.dumps({
            "ok": False,
            "error": str(exc),
            "celdas_actualizadas": 0,
        }).encode("utf-8")
