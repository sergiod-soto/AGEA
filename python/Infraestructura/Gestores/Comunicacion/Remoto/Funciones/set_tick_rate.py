# Infraestructura/Gestores/Comunicacion/Remoto/Funciones/set_tick_rate.py
import json
import logging
from Infraestructura.Gestores.Transporte.Proto_Generated import common_pb2
from Infraestructura.Gestores.Transporte.Proto_Generated.Sectores import (
    gestor_mundo_service_pb2 as pb,
)

logger = logging.getLogger(__name__)

COMPONENTE = "GESTOR_MUNDO"
OPERACION = "SetTickRate"


async def handle(clientes, payload: bytes) -> bytes:
    req = pb.SetTickRateRequest()
    if payload:
        try:
            req.ParseFromString(payload)
        except Exception:
            try:
                data = json.loads(payload.decode("utf-8"))
                req.ticks_per_second = int(
                    data.get("ticks_per_second", data.get("TicksPerSecond", 1))
                )
            except Exception as exc:
                logger.warning("No se pudo parsear payload de SetTickRate: %s", exc)

    if hasattr(clientes, "foco") and clientes.foco is not None:
        clientes.foco.set_maxima_velocidad(req.ticks_per_second == 0)

    ok, error = await clientes.gestor_mundo.set_tick_rate(req.ticks_per_second)
    resp = common_pb2.Ack(ok=ok, error=error)
    return resp.SerializeToString()
