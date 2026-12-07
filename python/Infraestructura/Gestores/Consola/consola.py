# Infraestructura/Gestores/Consola/consola.py
"""
consola.py — Bucle interactivo de administración.

Corre en su propio hilo con su propio event loop (ver
bootstrap.py::ejecutar_modo_local), hablando con la MISMA instancia de
ComunicacionesLocal que usa el resto del stack local — nunca abre su
propio canal gRPC, ver docstring de ComunicacionesLocal ("único módulo
local con permiso para hablar con AWS").
"""

from __future__ import annotations

import asyncio
import logging

from Core.Entities.Comportamiento.registry import COMPORTAMIENTOS
from Core.Entities.Elementos.registry import ELEMENTOS
from Infraestructura.Gestores.Comunicacion.Local.comunicaciones_local import (
    ComunicacionesLocal,
)
from Infraestructura.Gestores.Consola.cuestionario import ejecutar_cuestionario
from Infraestructura.Gestores.Consola.registry import (
    ACCIONES,
    ACCIONES_POR_NUMERO,
    buscar_accion,
)

logger = logging.getLogger("consola")


def _buscar_clase_elemento(nombre: str):
    """
    Busca en ELEMENTOS sin distinguir mayúsculas -- las claves del
    registry son "Piedra", "Suelo_Arena"... pero teclear 'ayuda piedra'
    en minúsculas es lo natural desde consola.
    """
    nombre_lower = nombre.lower()
    for clave, clase in ELEMENTOS.items():
        if clave.lower() == nombre_lower:
            return clase
    return None


def _buscar_por_nombre(diccionario: dict, nombre: str):
    nombre_lower = nombre.lower()
    for clave, valor in diccionario.items():
        if clave.lower() == nombre_lower:
            return valor
    return None


def _mostrar_ayuda_elemento(clase) -> None:
    try:
        print(f"\n{clase.__name__}: {clase.ayuda_creacion()}")
    except NotImplementedError as exc:
        print(f"\n{clase.__name__}: {exc}")

    try:
        nombres = clase.campos_para_creacion()
    except NotImplementedError:
        print(
            "  (este tipo todavía no implementa campos_para_creacion(); "
            "no se puede crear desde consola)\n"
        )
        return

    if not nombres:
        print("  (sin campos preguntables)\n")
        return

    print()


def _mostrar_ayuda_comportamiento(comportamiento) -> None:
    try:
        print(f"\n{comportamiento.__name__}: {comportamiento.ayuda_creacion()}")
    except NotImplementedError as exc:
        print(f"\n{comportamiento.__name__}: {exc}")
    print()


def _mostrar_ayuda(argumento: str | None = None) -> None:
    if argumento is None:
        print("\nComandos disponibles:")
        acciones_ordenadas = sorted(ACCIONES.values(), key=lambda a: a.num)
        for accion in acciones_ordenadas:
            print(f"  {accion.num}. {accion.nombre:<15} {accion.descripcion}")
        print(
            "  ayuda             Muestra este listado ('ayuda <comando|número|tipo|comportamiento>' para detalle)."
        )
        print(
            "  salir             Cierra la consola (el resto del stack sigue corriendo).\n"
        )
        return

    accion = buscar_accion(argumento)
    if accion is not None:
        print(f"\n[{accion.num}] {accion.nombre} — {accion.descripcion}")
        if accion.campos:
            print("Campos:")
            for campo in accion.campos:
                tipo_nombre = getattr(campo.tipo, "__name__", str(campo.tipo))
                sufijo = " (opcional)" if campo.opcional else ""
                print(f"  {campo.nombre} [{tipo_nombre}]{sufijo}: {campo.prompt}")
        print()
        return

    clase = _buscar_por_nombre(ELEMENTOS, argumento)
    if clase is not None:
        _mostrar_ayuda_elemento(clase)
        return

    comportamiento = _buscar_por_nombre(COMPORTAMIENTOS, argumento)
    if comportamiento is not None:
        _mostrar_ayuda_comportamiento(comportamiento)
        return

    print(
        f"\n'{argumento}' no es un comando, tipo de elemento ni comportamiento conocido.\n"
    )


async def iniciar(comunicaciones: ComunicacionesLocal) -> None:
    print("=== Consola de administración ===")
    _mostrar_ayuda()

    while True:
        try:
            linea = await asyncio.to_thread(input, "> ")
        except EOFError:
            logger.info("Consola: stdin cerrado, terminando.")
            return

        texto_limpio = linea.strip()
        if not texto_limpio:
            continue

        partes = texto_limpio.split(maxsplit=1)
        comando = partes[0]
        argumento = partes[1].strip() if len(partes) > 1 else None

        if comando in ("salir", "exit", "quit"):
            print("Cerrando consola (el stack local sigue corriendo).")
            return
        if comando in (
            "ayuda",
            "help",
            "h",
            "?",
        ):
            _mostrar_ayuda(argumento)
            continue

        # Permitir seleccionar por número o nombre (incluso con espacios como 'crear elemento')
        accion = buscar_accion(texto_limpio)
        if accion is None and len(partes) > 1:
            accion = buscar_accion(comando)

        if accion is None:
            print(
                f"Comando desconocido: '{texto_limpio}'. Escribe 'ayuda' para ver la lista."
            )
            continue

        try:
            valores = await ejecutar_cuestionario(accion.campos)
            resultado = await accion.handler(comunicaciones, **valores)
            print(resultado)
        except Exception as exc:
            logger.error("Error ejecutando '%s': %s", accion.nombre, exc)
            print(f"Error ejecutando '{accion.nombre}': {exc}")
