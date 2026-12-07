# Core/Entities/Elementos/Simples/Bot/ADN/Gramatica/epigenetica_gramatica.py

"""
Nodos gramaticales para la capa de epigenética de AGEA.

Se conectan con el runtime `epi` inyectado desde `inyeccion.py`.
El número de canales (`NUM_CANALES`) y los stats regulables se leen
directamente de `epigenetica.py` para ampliar a futuro desde un único sitio.
"""

from Core.Entities.Elementos.Simples.Bot.ADN.epigenetica import (
    NUM_CANALES,
    STATS_REGULABLES,
)
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.elementos import Nodo


def _canalEpigenetico():
    """Consume 1 entrada del ADN para elegir un canal epigenético (0..NUM_CANALES-1)."""
    return Nodo(
        "_canalEpigenetico",
        [Nodo.Eleccion([str(i) for i in range(NUM_CANALES)])],
    )


def _statEpigenetico():
    """Consume 1 entrada del ADN para elegir un stat físico regulable."""
    return Nodo(
        "_statEpigenetico",
        [Nodo.Eleccion([f'"{stat}"' for stat in STATS_REGULABLES])],
    )


def _condicionEpigenetica():
    """Expresión booleana para usar dentro de `_condicion`."""
    return Nodo(
        "_condicionEpigenetica",
        [
            "epi.activo(",
            _canalEpigenetico,
            ")",
        ],
    )


def _bloqueEpigenetico():
    """
    Bloque de código regulado epigenéticamente por un canal.
    Si el canal está silenciado, todo el subárbol interior se salta sin coste operativo.
    """
    from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.base_gramatica import (
        _codigo,
    )

    return Nodo(
        "_bloqueEpigenetico",
        [
            "if epi.activo(",
            _canalEpigenetico,
            "):\n",
            Nodo.Tab(_codigo),
            "\n",
        ],
    )


def _accionEpigenetica():
    """Herramientas activas para que el propio bot gestione su epigenoma."""
    return Nodo(
        "_accionEpigenetica",
        [
            Nodo.Eleccion(
                [
                    ["epi.activar(", _canalEpigenetico, ")\n"],
                    ["epi.silenciar(", _canalEpigenetico, ")\n"],
                    ["epi.activar_stat(", _statEpigenetico, ")\n"],
                    ["epi.silenciar_stat(", _statEpigenetico, ")\n"],
                    ["epi.reprogramar()\n"],
                ]
            )
        ],
    )


def _epigenetica():
    """Nodo agrupador para enchufar la epigenética en `_codigo` de `base_gramatica.py`."""
    return Nodo(
        "_epigenetica",
        [
            Nodo.Eleccion(
                [
                    _bloqueEpigenetico,
                    _accionEpigenetica,
                ]
            )
        ],
    )


def envolver_codigo_hgt(codigo: str, id_bloque: int) -> str:
    """
    Envuelve un fragmento de código recién recibido por infección (HGT) en una
    guarda de cuarentena (`epi.bloque_hgt_activo(id_bloque)`), indentando cada
    línea no vacía sin modificar el ADN original.
    """
    lineas = codigo.splitlines()
    cuerpo = [f"\t{linea}" if linea.strip() else "" for linea in lineas]
    if not any(linea.strip() for linea in cuerpo):
        cuerpo = ["\tpass"]
    return f"if epi.bloque_hgt_activo({int(id_bloque)}):\n" + "\n".join(cuerpo) + "\n"
