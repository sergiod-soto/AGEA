# Infraestructura/Gestores/Consola/Acciones/datos.py
"""
datos.py — Acción de consola "datos": punto único para consultar
información del mundo en modo lectura.

Diseño: un diccionario SUBCOMANDOS mapea el tipo de dato elegido (ej.
"terreno", "bots", "atmosfera") a una función que define SU PROPIO
cuestionario (lista de CampoCuestionario) y hace la consulta. Añadir
una consulta nueva es:

    1. Escribir una función  async def _datos_xxx(comunicaciones) -> str
       que declara sus propios campos y llama a ejecutar_cuestionario.
    2. Añadirla a SUBCOMANDOS y MAPEO_NUMEROS_DATOS.

Sin tocar el dispatcher, sin tocar accion_consola.py, sin tocar el
.proto -- igual que ComandosConsola/registry_consola.py hace para los
comandos de escritura hacia Gestor_Mundo.

Flujo en consola:
    > 2  (o > datos)
    ¿Qué datos? Disponibles:
      1. Terreno
      2. Bots
      3. Atmosfera
    : 1
    Coordenada esquina izquierda (ej: 0,0):
    Coordenada esquina derecha (ej: 5,5):
    Comportamientos a incluir (opcional, Enter para omitir):
"""

from __future__ import annotations

import json
from Infraestructura.Gestores.Consola.accion_consola import AccionConsola
from Infraestructura.Gestores.Consola.cuestionario import (
    CampoCuestionario,
    ejecutar_cuestionario,
    parse_posicion,
)
from Infraestructura.Gestores.Comunicacion.Local.comunicaciones_local import (
    ComunicacionesLocal,
)


def parse_lista_comportamientos(texto: str) -> list[str]:
    """'Peso,Rastreable' -> ['Peso', 'Rastreable']. Cadena vacía -> []."""
    return [c.strip() for c in texto.split(",") if c.strip()]


async def _datos_terreno(comunicaciones: ComunicacionesLocal) -> str:
    """
    'terreno' -> pide las dos esquinas y los comportamientos a incluir,
    cada uno como campo propio de cuestionario, y consulta esa región
    vía LogicaMundoService.
    """
    campos = [
        CampoCuestionario(
            nombre="min_pos",
            prompt="Coordenada esquina izquierda (ej: 0,0)",
            tipo=parse_posicion,
        ),
        CampoCuestionario(
            nombre="max_pos",
            prompt="Coordenada esquina derecha (ej: 5,5)",
            tipo=parse_posicion,
        ),
        CampoCuestionario(
            nombre="incluir",
            prompt="Comportamientos a incluir (ej: Peso,Rastreable)",
            tipo=parse_lista_comportamientos,
            opcional=True,
            valor_por_defecto=[],
        ),
    ]
    valores = await ejecutar_cuestionario(campos)

    resp = await comunicaciones.consultar_representar(
        min_pos=valores["min_pos"],
        max_pos=valores["max_pos"],
        incluir=valores["incluir"],
    )
    if not resp.ok:
        return f"Error consultando terreno: {resp.error}"
    return (
        f"Terreno {valores['min_pos']} - {valores['max_pos']} "
        f"(incluir={valores['incluir'] or '[]'}):\n{resp.datos!r}"
    )


async def _datos_bots(comunicaciones: ComunicacionesLocal) -> str:
    """
    'bots' -> número de bots vivos, sumando el 'current_load' de cada
    hipervisor (GestorBotsService.ListHypervisors -> HypervisorList).
    Sin campos propios: no necesita preguntar nada más.
    """
    resp = await comunicaciones.list_hypervisors()

    online = [h for h in resp.hypervisors if h.online]
    total_bots = sum(h.current_load for h in online)
    total_capacidad = sum(h.capacity for h in online)

    return (
        f"Bots activos: {total_bots}/{total_capacidad} "
        f"(en {len(online)}/{len(resp.hypervisors)} hipervisores online)"
    )


def _formatear_atmosfera_celda(titulo: str, atm: dict, tiempo: dict | None = None) -> str:
    temp_aire_k = atm.get("temperatura_aire", 0.0)
    temp_aire_c = temp_aire_k - 273.15
    temp_suelo_k = atm.get("temperatura_suelo", 0.0)
    temp_suelo_c = temp_suelo_k - 273.15

    rad = atm.get("radiacion", 0.0)
    sol = atm.get("porcentaje_sol", 0.0)
    nube = atm.get("nube", 0.0)
    lluvia = atm.get("lluvia", 0.0)
    pct_lluvia = atm.get("porcentaje_lluvia", 0.0)
    presion = atm.get("presion", 0.0)
    hum_rel = atm.get("humedad_relativa", 0.0)
    hum_abs = atm.get("humedad_absoluta", 0.0)

    viento = atm.get("viento") or {}
    v_int = viento.get("intensidad", 0.0)
    v_dir = viento.get("direccion") or {}
    v_x = v_dir.get("x", 0.0)
    v_y = v_dir.get("y", 0.0)

    lineas = [
        f"=== Atmósfera {titulo} ===",
    ]
    if tiempo:
        lineas.append(
            f"  Tiempo: Día {tiempo.get('dia', 1)} | "
            f"{tiempo.get('hora', 0):02d}:{tiempo.get('minuto', 0):02d}:{tiempo.get('segundo', 0):02d}"
        )
    lineas.extend([
        f"  • Sol / Radiación: {sol:.1f}% ({rad:.1f} W/m²)",
        f"  • Nubes: {nube:.5f} kg/m³ | Lluvia: {pct_lluvia:.1f}% ({lluvia:.5f} kg/m²)",
        f"  • Temp. Aire: {temp_aire_c:.1f}°C ({temp_aire_k:.1f} K) | Temp. Suelo: {temp_suelo_c:.1f}°C ({temp_suelo_k:.1f} K)",
        f"  • Humedad: {hum_rel:.1f}% (absoluta: {hum_abs:.5f} kg/m³)",
        f"  • Presión: {presion:.1f} Pa",
        f"  • Viento: {v_int:.2f} m/s (dir: {v_x:.2f}, {v_y:.2f})",
    ])
    return "\n".join(lineas)


async def _datos_atmosfera(comunicaciones: ComunicacionesLocal) -> str:
    """
    'atmosfera' -> pide una coordenada (y opcionalmente una segunda si se
    desea consultar una región) y devuelve el estado atmosférico detallado.
    """
    campos = [
        CampoCuestionario(
            nombre="posicion",
            prompt="Coordenada a consultar (ej: 0,0)",
            tipo=parse_posicion,
        ),
        CampoCuestionario(
            nombre="max_pos",
            prompt="Segunda coordenada si desea región (ej: 5,5)",
            tipo=parse_posicion,
            opcional=True,
            valor_por_defecto=None,
        ),
    ]
    valores = await ejecutar_cuestionario(campos)

    min_pos = valores["posicion"]
    max_pos = valores["max_pos"]
    es_region = max_pos is not None

    if max_pos is None:
        max_pos = (min_pos[0] + 1, min_pos[1] + 1)

    resp = await comunicaciones.consultar_representar(
        min_pos=min_pos,
        max_pos=max_pos,
        incluir=[],
    )
    if not resp.ok:
        return f"Error consultando atmósfera: {resp.error}"

    try:
        datos_json = json.loads(resp.datos.decode("utf-8"))
    except Exception:
        return f"Atmósfera en {min_pos}:\n{resp.datos!r}"

    tiempo = datos_json.get("tiempo")
    atmosferas_map = datos_json.get("atmosferas") or {}
    atm_central = datos_json.get("atmosfera")

    if not es_region:
        if atm_central is not None:
            return _formatear_atmosfera_celda(f"({min_pos[0]}, {min_pos[1]})", atm_central, tiempo)
        elif atmosferas_map:
            primera_clave = next(iter(atmosferas_map))
            return _formatear_atmosfera_celda(
                f"({min_pos[0]}, {min_pos[1]}) [Región {primera_clave}]",
                atmosferas_map[primera_clave],
                tiempo,
            )
        else:
            return f"Sin datos de atmósfera para la posición ({min_pos[0]}, {min_pos[1]})."
    else:
        lineas = [f"=== Atmósfera en región {min_pos} - {max_pos} ==="]
        if tiempo:
            lineas.append(
                f"Tiempo: Día {tiempo.get('dia', 1)} | "
                f"{tiempo.get('hora', 0):02d}:{tiempo.get('minuto', 0):02d}:{tiempo.get('segundo', 0):02d}"
            )

        if atmosferas_map:
            for clave_reg, atm_reg in sorted(atmosferas_map.items()):
                lineas.append("")
                lineas.append(_formatear_atmosfera_celda(f"Región [{clave_reg}]", atm_reg, None))
        elif atm_central is not None:
            lineas.append(_formatear_atmosfera_celda(f"Centro ({min_pos[0]}, {min_pos[1]})", atm_central, None))
        else:
            lineas.append("Sin datos atmosféricos registrados en la región.")

        return "\n".join(lineas)


# Mapeo de subcomandos y opciones numéricas / alias
MAPEO_ALIAS_DATOS = {
    "1": "terreno",
    "zona": "terreno",
    "2": "bots",
    "3": "atmosfera",
    "clima": "atmosfera",
}

SUBCOMANDOS = {
    "terreno": _datos_terreno,
    "bots": _datos_bots,
    "atmosfera": _datos_atmosfera,
}


def _parse_tipo_dato(texto: str) -> str:
    tipo = texto.strip().lower()
    if tipo in MAPEO_ALIAS_DATOS:
        return MAPEO_ALIAS_DATOS[tipo]
    if tipo in SUBCOMANDOS:
        return tipo
    raise ValueError(
        f"'{texto}' no es una consulta conocida. "
        "Disponibles: 1 (Terreno), 2 (Bots), 3 (Atmosfera)."
    )


async def _handler(comunicaciones: ComunicacionesLocal, tipo_dato: str) -> str:
    return await SUBCOMANDOS[tipo_dato](comunicaciones)


ACCION = AccionConsola(
    num=2,
    nombre="datos",
    descripcion="Consulta información del mundo (terreno, bots, atmosfera...).",
    campos=[
        CampoCuestionario(
            nombre="tipo_dato",
            prompt=(
                "¿Qué datos? Disponibles:\n"
                "  1. Terreno\n"
                "  2. Bots\n"
                "  3. Atmosfera\n"
            ),
            tipo=_parse_tipo_dato,
        )
    ],
    handler=_handler,
)
