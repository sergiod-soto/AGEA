# Infraestructura/Gestores/Consola/registry.py
"""
registry.py — Registro de acciones disponibles en la consola. Añadir
una acción nueva no requiere tocar consola.py: basta crear el módulo
en Acciones/ (con una variable ACCION: AccionConsola) y darlo de alta
aquí.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from Infraestructura.Gestores.Consola.accion_consola import AccionConsola

from Infraestructura.Gestores.Consola.Acciones import (
    crear_elemento,
    datos,
    cambiar_atmosfera,
    obtener_elemento,
    avanzar_tick,
    modo_paso,
    salida_unity,
    tick_rate,
    pausar,
    reanudar,
)

_MODULOS = (
    crear_elemento,
    datos,
    cambiar_atmosfera,
    obtener_elemento,
    avanzar_tick,
    modo_paso,
    salida_unity,
    tick_rate,
    pausar,
    reanudar,
)

ACCIONES = {modulo.ACCION.nombre: modulo.ACCION for modulo in _MODULOS}
ACCIONES_POR_NUMERO = {modulo.ACCION.num: modulo.ACCION for modulo in _MODULOS}


def buscar_accion(identificador: str | int | None) -> AccionConsola | None:
    """
    Busca una acción por:
    - Número (ej: '1', 1, '2')
    - Nombre exacto (ej: 'crear_elemento', 'datos')
    - Nombre con espacios (ej: 'crear elemento', 'modo paso')
    - Alias comunes
    """
    if identificador is None:
        return None
    ident = str(identificador).strip().lower()
    if not ident:
        return None

    if ident.isdigit():
        num = int(ident)
        if num in ACCIONES_POR_NUMERO:
            return ACCIONES_POR_NUMERO[num]

    norm = ident.replace(" ", "_")
    if norm in ACCIONES:
        return ACCIONES[norm]

    alias = {
        "crear": "crear_elemento",
        "crear_elemento": "crear_elemento",
        "obtener_elemento": "id",
        "obtener": "id",
        "paso": "modo_paso",
        "avanzar_tick": "tick",
        "avanzar": "tick",
        "atmosfera": "cambiar_atmosfera",
        "clima": "cambiar_atmosfera",
        "modificar_atmosfera": "cambiar_atmosfera",
    }
    if norm in alias:
        return ACCIONES.get(alias[norm])

    return None
