# Infraestructura/Gestores/Consola/Acciones/cambiar_atmosfera.py
"""
cambiar_atmosfera.py — Modifica valores atmosféricos en una celda
o en una región del mundo. Permite aplicar preajustes climáticos
o modificar parámetros individuales (temperatura, nubes, lluvia,
humedad, viento, radiación, presión).
"""

import asyncio
from typing import Optional

from Infraestructura.Gestores.Consola.accion_consola import AccionConsola
from Infraestructura.Gestores.Comunicacion.Local.comunicaciones_local import (
    ComunicacionesLocal,
)

PREAJUSTES = {
    "1": {
        "nombre": "Despejado",
        "patch": {
            "nube": 0.0,
            "lluvia": 0.0,
            "radiacion": 900.0,
            "humedad_relativa": 40.0,
            "humedad_absoluta": 0.007,
            "viento_intensidad": 2.0,
        },
    },
    "2": {
        "nombre": "Nublado",
        "patch": {
            "nube": 0.00008,
            "lluvia": 0.0,
            "radiacion": 300.0,
            "humedad_relativa": 85.0,
            "humedad_absoluta": 0.0147,
            "viento_intensidad": 4.0,
        },
    },
    "3": {
        "nombre": "Lluvia",
        "patch": {
            "nube": 0.0004,
            "lluvia": 0.001,
            "radiacion": 100.0,
            "humedad_relativa": 100.0,
            "humedad_absoluta": 0.018,
            "viento_intensidad": 6.0,
        },
    },
    "4": {
        "nombre": "Tormenta",
        "patch": {
            "nube": 0.0012,
            "lluvia": 0.003,
            "radiacion": 20.0,
            "humedad_relativa": 100.0,
            "humedad_absoluta": 0.022,
            "viento_intensidad": 15.0,
        },
    },
}

ALIAS_PREAJUSTES = {
    "despejado": "1",
    "soleado": "1",
    "sol": "1",
    "nublado": "2",
    "nubes": "2",
    "lluvia": "3",
    "llover": "3",
    "tormenta": "4",
    "tempestad": "4",
}


async def _pedir_texto(prompt: str) -> str | None:
    try:
        texto = await asyncio.to_thread(input, prompt)
        return texto.strip()
    except EOFError:
        return None


async def _pedir_coordenadas(prompt: str, obligatorio: bool = True) -> tuple[int, int] | None:
    texto = await _pedir_texto(prompt)
    if texto is None:
        return None
    if not texto:
        return None if not obligatorio else None
    partes = texto.replace("(", "").replace(")", "").split(",")
    if len(partes) != 2:
        print("Formato inválido. Usa 'x,y' (ej: 0,0).")
        return None
    try:
        return int(partes[0].strip()), int(partes[1].strip())
    except ValueError:
        print("Las coordenadas deben ser números enteros.")
        return None


async def _handler(
    comunicaciones: ComunicacionesLocal,
    pos: tuple[int, int] | None = None,
    patch: dict | None = None,
    max_pos: tuple[int, int] | None = None,
    todo_el_mapa: bool = False,
) -> str:
    if comunicaciones is None:
        return "Comunicaciones no inicializadas."

    # Si se pasan directamente (p. ej. en tests o llamadas programáticas):
    if patch is not None and (todo_el_mapa or pos is not None):
        ok, error, celdas = await comunicaciones.cambiar_atmosfera(
            pos=pos, patch=patch, max_pos=max_pos, todo_el_mapa=todo_el_mapa
        )
        if not ok:
            return f"Error cambiando atmósfera: {error}"
        zona_txt = "todo el mapa" if todo_el_mapa else (f"{pos} - {max_pos}" if max_pos else f"{pos}")
        return f"Atmósfera actualizada en {celdas} celda(s) ({zona_txt})."

    # Modo interactivo:
    print("\n--- Modificar Valores Atmosféricos ---")
    prompt_ambito = (
        "¿Dónde aplicar el cambio?\n"
        "  1. Todo el mapa (Enter o 1)\n"
        "  2. Casilla o región (escribe 2 o las coordenadas x,y directamente)\n"
        "Opción / Coordenada [Enter = Todo el mapa]: "
    )
    entrada = await _pedir_texto(prompt_ambito)
    if entrada is None:
        return "Operación cancelada."

    entrada_norm = entrada.strip().lower()
    todo_el_mapa = False
    pos_ini = None
    pos_fin = None

    if entrada_norm in ("", "1", "todo", "all", "mapa", "t"):
        todo_el_mapa = True
    elif entrada_norm == "2":
        pos_ini = await _pedir_coordenadas("Posición o esquina inicial de casilla (x,y) [ej: 0,0]: ")
        if pos_ini is None:
            return "Operación cancelada."
        pos_fin = await _pedir_coordenadas(
            "Posición esquina final para región (Enter para solo una casilla) [ej: 10,10]: ",
            obligatorio=False,
        )
    else:
        partes = entrada_norm.replace("(", "").replace(")", "").split(",")
        if len(partes) == 2:
            try:
                pos_ini = (int(partes[0].strip()), int(partes[1].strip()))
                pos_fin = await _pedir_coordenadas(
                    "Posición esquina final para región (Enter para solo una casilla) [ej: 10,10]: ",
                    obligatorio=False,
                )
            except ValueError:
                return f"Opción o coordenada inválida: '{entrada}'."
        else:
            return f"Opción o coordenada inválida: '{entrada}'." 

    menu = (
        "\n¿Qué deseas modificar?\n"
        "  1. Preajuste de clima (Despejado, Nublado, Lluvia, Tormenta)\n"
        "  2. Temperatura (°C)\n"
        "  3. Nubes (kg/m³)\n"
        "  4. Lluvia (kg/m²)\n"
        "  5. Humedad relativa (%)\n"
        "  6. Viento (m/s)\n"
        "  7. Radiación solar (W/m²)\n"
        "  8. Presión (Pa)\n"
        "Opción (1-8): "
    )
    opcion = await _pedir_texto(menu)
    if not opcion:
        return "Operación cancelada."

    opcion_norm = opcion.lower()
    patch_aplicar = {}

    if opcion_norm in ("1", "preajuste", "clima"):
        menu_pre = (
            "\nElige un preajuste:\n"
            "  1. Despejado\n"
            "  2. Nublado\n"
            "  3. Lluvia\n"
            "  4. Tormenta\n"
            "Opción (1-4): "
        )
        sub_opc = await _pedir_texto(menu_pre)
        if not sub_opc:
            return "Operación cancelada."
        sub_key = ALIAS_PREAJUSTES.get(sub_opc.lower(), sub_opc)
        if sub_key not in PREAJUSTES:
            return f"Preajuste desconocido: '{sub_opc}'."
        patch_aplicar = dict(PREAJUSTES[sub_key]["patch"])
        nombre_pre = PREAJUSTES[sub_key]["nombre"]
        print(f"Aplicando preajuste: {nombre_pre}")

    elif opcion_norm in ("2", "temperatura", "temp"):
        val_txt = await _pedir_texto("Temperatura en °C [ej: 21.5]: ")
        if not val_txt:
            return "Operación cancelada."
        try:
            celsius = float(val_txt)
            kelvin = round(celsius + 273.15, 2)
            patch_aplicar = {"temperatura": kelvin, "temperatura_suelo": kelvin}
        except ValueError:
            return f"Valor de temperatura inválido: '{val_txt}'."

    elif opcion_norm in ("3", "nubes", "nube"):
        val_txt = await _pedir_texto("Cantidad de nubes en kg/m³ [ej: 0.0002]: ")
        if not val_txt:
            return "Operación cancelada."
        try:
            nube = float(val_txt)
            if nube < 0:
                return "La cantidad de nubes no puede ser negativa."
            patch_aplicar = {"nube": nube}
        except ValueError:
            return f"Valor de nubes inválido: '{val_txt}'."

    elif opcion_norm in ("4", "lluvia"):
        val_txt = await _pedir_texto("Lluvia en kg/m² [ej: 0.001]: ")
        if not val_txt:
            return "Operación cancelada."
        try:
            lluvia = float(val_txt)
            if lluvia < 0:
                return "La lluvia no puede ser negativa."
            patch_aplicar = {"lluvia": lluvia}
        except ValueError:
            return f"Valor de lluvia inválido: '{val_txt}'."

    elif opcion_norm in ("5", "humedad", "humedad_relativa"):
        val_txt = await _pedir_texto("Humedad relativa en % (0-100) [ej: 60]: ")
        if not val_txt:
            return "Operación cancelada."
        try:
            hr = float(val_txt)
            if not (0.0 <= hr <= 100.0):
                return "La humedad relativa debe estar entre 0 y 100%."
            patch_aplicar = {"humedad_relativa": hr}
        except ValueError:
            return f"Valor de humedad relativa inválido: '{val_txt}'."

    elif opcion_norm in ("6", "viento"):
        val_txt = await _pedir_texto("Intensidad del viento en m/s [ej: 5.0]: ")
        if not val_txt:
            return "Operación cancelada."
        try:
            intensidad = float(val_txt)
            if intensidad < 0:
                return "La intensidad del viento no puede ser negativa."
            dir_txt = await _pedir_texto(
                "Dirección del viento (x,y) [Enter para mantener o (1,0)]: "
            )
            patch_aplicar = {"viento_intensidad": intensidad}
            if dir_txt:
                partes = dir_txt.replace("(", "").replace(")", "").split(",")
                if len(partes) == 2:
                    patch_aplicar["viento_direccion"] = (
                        float(partes[0].strip()),
                        float(partes[1].strip()),
                    )
        except ValueError:
            return f"Valor de viento inválido."

    elif opcion_norm in ("7", "radiacion", "sol"):
        val_txt = await _pedir_texto("Radiación solar en W/m² (0-1000) [ej: 800]: ")
        if not val_txt:
            return "Operación cancelada."
        try:
            rad = float(val_txt)
            if rad < 0:
                return "La radiación no puede ser negativa."
            patch_aplicar = {"radiacion": rad}
        except ValueError:
            return f"Valor de radiación inválido: '{val_txt}'."

    elif opcion_norm in ("8", "presion"):
        val_txt = await _pedir_texto("Presión atmosférica en Pa [ej: 101325]: ")
        if not val_txt:
            return "Operación cancelada."
        try:
            presion = float(val_txt)
            if presion <= 0:
                return "La presión debe ser positiva."
            patch_aplicar = {"presion": presion}
        except ValueError:
            return f"Valor de presión inválido: '{val_txt}'."
    else:
        return f"Opción desconocida: '{opcion}'."

    ok, error, celdas = await comunicaciones.cambiar_atmosfera(
        pos=pos_ini, patch=patch_aplicar, max_pos=pos_fin, todo_el_mapa=todo_el_mapa
    )
    if not ok:
        return f"Error al cambiar atmósfera: {error}"

    zona_txt = "todo el mapa" if todo_el_mapa else (f"{pos_ini} - {pos_fin}" if pos_fin else f"{pos_ini}")
    return (
        f"✓ Atmósfera actualizada con éxito en {celdas} celda(s) ({zona_txt}).\n"
        f"  Parámetros aplicados: {patch_aplicar}"
    )


ACCION = AccionConsola(
    num=3,
    nombre="cambiar_atmosfera",
    descripcion="Modifica valores atmosféricos (preajustes, temperatura, nubes, lluvia...).",
    handler=_handler,
)
