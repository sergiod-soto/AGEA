from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.elementos import Nodo


# CAMBIO (Árbol de nodos - nombre exacto): el nombre del Nodo coincide con la
# función `_importsHardCoded` (antes `"_importsBasicos"`).
def _importsHardCoded():
    return Nodo(
        "_importsHardCoded",
        [
            #
            # _Control epigenetico________________________________________
            
            
            
            #
            # _Tipos y estructuras________________________________________
            Nodo.Import("functools", ["reduce"]),
            Nodo.Import(
                "collections",
                ["defaultdict", "Counter", "deque", "OrderedDict", "namedtuple"],
            ),
            Nodo.Import(
                "itertools", ["chain", "combinations", "permutations", "product"]
            ),
            "\n",
            #
            # _Strings y texto____________________________________________
            Nodo.Import(None, ["string"]),
            "\n",
            #
            # _Sistema básico_____________________________________________
            Nodo.Import(None, ["os"]),
            Nodo.Import(None, ["sys"]),
            Nodo.Import(None, ["math"]),
            Nodo.Import(None, ["time"]),
            Nodo.Import(None, ["copy"]),
            Nodo.Import(None, ["json"]),
            "\n",
            #
            # _Utilidades de código_______________________________________
            Nodo.Import(
                "typing", ["List", "Dict", "Tuple", "Optional", "Any", "Union"]
            ),
            "\n",
            #
            # _Estructuras adicionales____________________________________
            Nodo.Import("functools", ["wraps", "partial", "lru_cache"]),
            "\n",
            #
            # _Números____________________________________________________
            Nodo.Import(None, ["statistics"]),
            "\n",
            #
            # _Control del programa_______________________________________
            Nodo.Import(None, ["warnings"]),
            Nodo.Import("abc", ["ABC", "abstractmethod"]),
            "\n",
            #
            # _Inspección básica__________________________________________
            Nodo.Import(None, ["inspect"]),
            Nodo.Import("enum", ["Enum", "auto"]),
            "\n",
            #
            # _Epigenética________________________________________________
            Nodo.Import(
                "Core.Entities.Elementos.Simples.Bot.ADN.epigenetica",
                ["Epigenoma"],
            ),
            #
            #
            # ____________________________________________________________
            # Nodo.Import(None, None),
            # ____________________________________________________________
            #
            #
        ],
    )


class _NodoEpigenomaInicial(Nodo):
    """
    Emite la inicializacion de `epi` sin consumir ADN.
    Si el Genoma trae un estado heredado (`madre.epi.heredar(...)`), la hija
    nace con ese estado; si no, arranca en estado basal.
    """

    def __init__(self):
        super().__init__("_epigenomaInicial", [])

    # CAMBIO (Árbol de nodos - sin consumo de ADN): offsets en (-1, -1) porque no consume ADN.
    def compilar(self, genoma) -> str:
        self.adn_offset_min = -1
        self.adn_offset_max = -1
        estado = getattr(genoma.contexto, "estado_epigenetico", None)
        if estado is None:
            return "epi = Epigenoma()\n"
        return f"epi = Epigenoma.desde_estado({estado!r})\n"


def _codigoInyectado():
    """
    Codigo escrito 100% a mano.
    No puede depender de nada contenido en Base_Gramatica.py

    Se ejecuta despues de _importsHardCoded y antes de _funciones
    """

    return Nodo(
        "_codigoInyectado",
        [
            _NodoEpigenomaInicial,
        ],
    )
