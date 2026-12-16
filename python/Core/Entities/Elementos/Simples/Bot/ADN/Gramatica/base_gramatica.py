from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.Capacidades.Capacidades import (
    _capacidad,
)
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.elementos import Nodo
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.librerias import _libreria
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.strings_pool import _stringsPool
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.inyeccion import (
    _codigoInyectado,
    _importsHardCoded,
)
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.epigenetica_gramatica import (
    _condicionEpigenetica,
    _epigenetica,
)


# CAMBIO (Contexto de variables en _programa): abre el `ContextoVariables` raíz
# con `epi` pre-registrado desde `inyeccion.py`.
def _programa():
    return Nodo(
        "_programa",
        [
            Nodo.ContextoVariables(
                [
                    "#---------------------------------\n",
                    _importsHardCoded,  # ----------------------    Imports que todos los bots disponen sin coste
                    "\n",
                    "#---------------------------------\n",
                    "# Codigo Inyectado\n",
                    "#---------------------------------\n",
                    _codigoInyectado,  # -----------------------   Codigo inyectado a mano
                    "\n",
                    "#---------------------------------\n",
                    "# Funciones:\n",
                    "#---------------------------------\n",
                    _funciones,
                    "\n",
                    "#---------------------------------\n",
                    "# Codigo:\n",
                    "#---------------------------------\n",
                    _codigo,
                ],
                iniciales=("epi",),
            )
        ],
    )


# CAMBIO (Contexto de variables en _asignacion): el lado izquierdo de la asignación
# simple se registra con `_definirVariable`.
def _asignacion():
    return Nodo(
        "_asignacion",
        [
            Nodo.Eleccion(
                [
                    [
                        _definirVariable,
                        " = ",
                        Nodo.Eleccion(
                            [
                                _dato,
                                _operacion,
                            ]
                        ),
                        "\n",
                    ],
                    _asignacionIndice,
                    _asignacionDesempaquetado,
                    _asignacionAumentada,
                ]
            )
        ],
    )


def _controlAsincrono():
    return Nodo(
        "_controlAsincrono",
        [
            Nodo.Eleccion(
                [
                    _bucleAsincrono,
                    _condicional,
                    _control,
                    _controlEstructural,
                    _declaracionEstructural,
                    _withAsincrono,
                ]
            )
        ],
    )


def _codigoBucleAsincrono():
    return Nodo(
        "_codigoBucleAsincrono",
        [
            Nodo.Eleccion(
                [
                    _operacion,
                    _asignacion,
                    _controlAsincrono,
                    _ejecucion,
                    _comentario,
                    _return,
                    _await,
                    _break,
                    _continue,
                    _epigenetica,
                ]
            ),
            Nodo.Eleccion([["\n", _codigoBucleAsincrono], _stop]),
        ],
    )


def _whileAsincrono():
    return Nodo(
        "_whileAsincrono",
        [
            "while ",
            _condicion,
            ":",
            "\n",
            Nodo.Tab(_codigoBucleAsincrono),
            "\n",
            Nodo.Eleccion([["\n", _else], _stop]),
            "\n",
        ],
    )


def _bucleAsincrono():
    return Nodo(
        "_bucleAsincrono",
        [
            Nodo.Eleccion(
                [
                    _forAsincrono,
                    _whileAsincrono,
                ]
            )
        ],
    )


# CAMBIO (Contexto de variables en _forAsincrono y _withAsincrono):
# variable de bucle/contexto con `_definirVariable` e iterable con `_usarVariable`.
def _forAsincrono():
    return Nodo(
        "_forAsincrono",
        [
            "async for ",
            _definirVariable,
            " in ",
            Nodo.Eleccion(
                [
                    _usarVariable,
                    _llamadaFuncion,
                ]
            ),
            ":\n",
            Nodo.Tab(_codigoBucleAsincrono),
            "\n",
        ],
    )


def _withAsincrono():
    return Nodo(
        "_withAsincrono",
        [
            "async with ",
            _llamadaFuncion,
            " as ",
            _definirVariable,
            ":\n",
            Nodo.Tab(_codigoFuncionAsincrona),
            "\n",
        ],
    )


def _control():
    return Nodo(
        "_control",
        [
            Nodo.Eleccion(
                [
                    _bucle,
                    _condicional,
                    _controlEstructural,
                    _declaracionEstructural,
                ]
            )
        ],
    )


def _bucle():
    return Nodo("_bucle", [Nodo.Eleccion([_for, _while])])


def _for():
    return Nodo(
        "_for", [Nodo.Eleccion([_forLista, _forIndice, _forNumerico, _forDict])]
    )


def _condicional():
    return Nodo("_condicional", [Nodo.Eleccion([_if, _match])])


def _if():
    return Nodo(
        "_if",
        [
            "if ",
            _condicion,
            ":\n",
            Nodo.Tab(_codigo),
            "\n",
            Nodo.Eleccion([[Nodo.Eleccion([_else, _elif])], _stop]),
        ],
    )


def _elif():
    return Nodo(
        "_elif",
        [
            "elif ",
            _condicion,
            ":\n",
            Nodo.Tab(_codigo),
            "\n",
            Nodo.Eleccion([Nodo.Eleccion([_else, _elif]), _stop]),
            "\n",
        ],
    )


def _else():
    return Nodo("_else", ["else:\n", Nodo.Tab(_codigo), "\n"])


# CAMBIO (Contexto de variables en _condicion): lectura mediante `_usarVariable`.
def _condicion():
    return Nodo(
        "_condicion",
        [
            Nodo.Eleccion(
                [
                    _comparacion,
                    _comparacionMembership,
                    _comparacionIdentidad,
                    _operacionLogica,
                    _bool,
                    _none,
                    _usarVariable,
                    _llamadaFuncion,
                    _condicionEpigenetica,
                    _indexacion,
                    _invocarMetodo,
                    _leerAtributoClase,
                    _operacionParentesis,
                ]
            )
        ],
    )


def _comparacionMembership():
    return Nodo(
        "_comparacionMembership",
        [
            _dato,
            Nodo.Eleccion([" in ", " not in "]),
            _dato,
        ],
    )


def _comparacionIdentidad():
    return Nodo(
        "_comparacionIdentidad",
        [
            _dato,
            Nodo.Eleccion([" is ", " is not "]),
            _dato,
        ],
    )


# CAMBIO (Ampliación Bloque 1 - _return): se añade `_operacion` al final para
# permitir `return <operacion>` directo sin `next(iter([...]))`.
def _return():
    return Nodo(
        "_return",
        [
            "return ",
            Nodo.Eleccion(
                [
                    [
                        Nodo.Eleccion(
                            [
                                _dato,
                                _llamadaFuncion,
                                _operacion,
                            ]
                        ),
                    ],
                    _stop,
                ]
            ),
            "\n",
        ],
    )


def _yield():
    return Nodo(
        "_yield", ["yield ", " ", Nodo.Eleccion([_dato, _llamadaFuncion]), "\n"]
    )


# CAMBIO (Contexto de variables en _await y _with): uso y definición de variables.
def _await():
    return Nodo(
        "_await",
        [
            Nodo.Eleccion(
                [
                    [
                        "await ",
                        Nodo.Eleccion(
                            [
                                _llamadaFuncion,
                                _usarVariable,
                            ]
                        ),
                        "\n",
                    ],
                    _asignacionAwait,
                ]
            )
        ],
    )


def _controlEstructural():
    return Nodo(
        "_controlEstructural",
        [
            Nodo.Eleccion(
                [
                    _try,
                    _with,
                ]
            )
        ],
    )


# CAMBIO (Sección B - B.5 en _try): se usa `_clausulaExcept` para soportar
# `except:`, `except Exc:` y `except Exc as e:` sin generar `except as e:`.
def _try():
    return Nodo(
        "_try",
        [
            "try:",
            "\n",
            Nodo.Tab(_codigo),
            "\n",
            _clausulaExcept,
            Nodo.Tab(_codigo),
            "\n",
            Nodo.Eleccion(
                [
                    Nodo.Eleccion(
                        [
                            _else,
                            _finally,
                            [
                                _else,
                                _finally,
                            ],
                        ]
                    ),
                    _stop,
                ]
            ),
        ],
    )


def _finally():
    return Nodo("_finally", ["finally:\n", Nodo.Tab(_codigo), "\n"])


def _with():
    return Nodo(
        "_with",
        [
            "with ",
            Nodo.Eleccion(
                [
                    _llamadaFuncion,
                    _usarVariable,
                    _invocarMetodo,
                ]
            ),
            Nodo.Eleccion([[" as ", _definirVariable], _stop]),
            ":\n",
            Nodo.Tab(_codigo),
            "\n",
        ],
    )


def _declaracionEstructural():
    return Nodo(
        "_declaracionEstructural",
        [
            Nodo.Eleccion(
                [
                    _llamadaFuncion,
                    _clase,
                ]
            )
        ],
    )


def _argumentosPosicionales():
    return Nodo(
        "_argumentosPosicionales",
        [
            _dato,
            Nodo.Eleccion(
                [
                    [
                        ", ",
                        _argumentosPosicionales,
                    ],
                    _stop,
                ]
            ),
        ],
    )


def _argumentosKeyword():
    return Nodo(
        "_argumentosKeyword",
        [
            Nodo.NombreUnico(_variable),
            "=",
            _dato,
            Nodo.Eleccion([[", ", _argumentosKeyword], _stop]),
        ],
    )


# CAMBIO (Sección B - B.4 en _argumentos): se usan `_argumentosPosicionalesLlamada`
# (permite `*dato`) y `_argumentosKeywordLlamada` (permite `**dato`) respetando
# las dos fases para impedir `SyntaxError` de orden y duplicados en llamadas.
def _argumentos():
    return Nodo(
        "_argumentos",
        [
            Nodo.Eleccion(
                [
                    [
                        _argumentosPosicionalesLlamada,
                        Nodo.Eleccion(
                            [
                                [", ", Nodo.AmbitoNombres(_argumentosKeywordLlamada)],
                                _stop,
                            ]
                        ),
                    ],
                    Nodo.AmbitoNombres(_argumentosKeywordLlamada),
                ]
            )
        ],
    )


def _parametrosCuerpo():
    return Nodo(
        "_parametrosCuerpo",
        [
            Nodo.Eleccion(
                [
                    _parametrosPosicionales,
                    _parametrosDesdeDefault,
                ]
            )
        ],
    )


def _parametros():
    return Nodo("_parametros", [Nodo.AmbitoNombres(_parametrosCuerpo)])


def _parametrosConSelf():
    return Nodo(
        "_parametrosConSelf",
        [Nodo.AmbitoNombres(_parametrosCuerpo, reservados=("self",))],
    )


def _parametrosConCls():
    return Nodo(
        "_parametrosConCls",
        [Nodo.AmbitoNombres(_parametrosCuerpo, reservados=("cls",))],
    )


def _parametrosPosicionales():
    return Nodo(
        "_parametrosPosicionales",
        [
            Nodo.Eleccion([_parametroNormal, _parametroAnotado]),
            Nodo.Eleccion(
                [
                    [", ", _parametrosPosicionales],
                    [", ", _parametrosDesdeDefault],
                    _stop,
                ]
            ),
        ],
    )


def _parametrosDesdeDefault():
    return Nodo(
        "_parametrosDesdeDefault",
        [
            Nodo.Eleccion(
                [
                    _parametrosDefault,
                    _parametrosDesdeArgs,
                ]
            )
        ],
    )


def _parametrosDefault():
    return Nodo(
        "_parametrosDefault",
        [
            Nodo.Eleccion([_parametroDefault, _parametroAnotadoDefault]),
            Nodo.Eleccion(
                [
                    [", ", _parametrosDefault],
                    [", ", _parametrosDesdeArgs],
                    _stop,
                ]
            ),
        ],
    )


def _parametrosDesdeArgs():
    return Nodo(
        "_parametrosDesdeArgs",
        [
            Nodo.Eleccion(
                [
                    [
                        _parametroArgs,
                        Nodo.Eleccion([[", ", _parametroKwargs], _stop]),
                    ],
                    _parametroKwargs,
                ]
            )
        ],
    )


# CAMBIO (Contexto de variables en parámetros): registran el nombre único
# resultante en el `PaginaContexto` de la función/método.
def _parametroNormal():
    return Nodo("_parametroNormal", [Nodo.DefinirVariable(Nodo.NombreUnico(_variable))])


def _parametroDefault():
    return Nodo("_parametroDefault", [Nodo.DefinirVariable(Nodo.NombreUnico(_variable)), "=", _dato])


def _parametroAnotado():
    return Nodo("_parametroAnotado", [Nodo.DefinirVariable(Nodo.NombreUnico(_variable)), ": ", _builtinTipos])


def _parametroAnotadoDefault():
    return Nodo(
        "_parametroAnotadoDefault",
        [Nodo.DefinirVariable(Nodo.NombreUnico(_variable)), ": ", _builtinTipos, " = ", _dato],
    )


def _parametroArgs():
    return Nodo("_parametroArgs", ["*", Nodo.DefinirVariable(Nodo.NombreUnico(_variable))])


def _parametroKwargs():
    return Nodo("_parametroKwargs", ["**", Nodo.DefinirVariable(Nodo.NombreUnico(_variable))])


def _variablesClase():
    return Nodo(
        "_variablesClase",
        [
            _variable,
            Nodo.Eleccion(
                [
                    [", ", _variablesClase],
                    _stop,
                ],
            ),
        ],
    )


def _funcionesClase():
    return Nodo(
        "_funcionesClase",
        [
            _funcionClase,
            "\n",
            Nodo.Eleccion([_funcionesClase, _stop]),
        ],
    )


def _metodoEspecial():
    return Nodo(
        "_metodoEspecial",
        [
            Nodo.Eleccion(
                [
                    _metodoEspecialSelf,
                    _metodoEspecialSelfOther,
                    _metodoEspecialSelfKey,
                    _metodoEspecialSelfKeyValue,
                    _metodoEspecialCall,
                    _metodoEspecialExit,
                    _metodoEspecialEnter,
                ]
            )
        ],
    )


def _metodoEspecialSelf():
    return Nodo(
        "_metodoEspecialSelf",
        [
            "def ",
            Nodo.Eleccion(
                [
                    "__str__",
                    "__repr__",
                    "__len__",
                    "__iter__",
                    "__next__",
                    "__hash__",
                    "__bool__",
                ]
            ),
            "(self):",
            "\n",
            Nodo.Tab(Nodo.Eleccion([_pass, _codigoFuncion])),
            "\n",
        ],
    )


def _metodoEspecialSelfOther():
    return Nodo(
        "_metodoEspecialSelfOther",
        [
            "def ",
            Nodo.Eleccion(
                [
                    "__eq__",
                    "__ne__",
                    "__lt__",
                    "__gt__",
                    "__le__",
                    "__ge__",
                    "__add__",
                    "__sub__",
                    "__mul__",
                    "__truediv__",
                    "__mod__",
                    "__pow__",
                ]
            ),
            "(self, other):",
            "\n",
            Nodo.Tab(Nodo.Eleccion([_pass, _codigoFuncion])),
            "\n",
        ],
    )


def _metodoEspecialSelfKey():
    return Nodo(
        "_metodoEspecialSelfKey",
        [
            "def ",
            Nodo.Eleccion(
                [
                    "__getitem__",
                    "__delitem__",
                    "__contains__",
                ]
            ),
            "(self, key):",
            "\n",
            Nodo.Tab(Nodo.Eleccion([_pass, _codigoFuncion])),
            "\n",
        ],
    )


def _metodoEspecialSelfKeyValue():
    return Nodo(
        "_metodoEspecialSelfKeyValue",
        [
            "def __setitem__(self, key, value):",
            "\n",
            Nodo.Tab(Nodo.Eleccion([_pass, _codigoFuncion])),
            "\n",
        ],
    )


def _metodoEspecialCall():
    return Nodo(
        "_metodoEspecialCall",
        [
            "def __call__(self, *args, **kwargs):",
            "\n",
            Nodo.Tab(Nodo.Eleccion([_pass, _codigoFuncion])),
            "\n",
        ],
    )


def _metodoEspecialEnter():
    return Nodo(
        "_metodoEspecialEnter",
        [
            "def __enter__(self):",
            "\n",
            Nodo.Tab(Nodo.Eleccion([_pass, _codigoFuncion])),
            "\n",
        ],
    )


def _metodoEspecialExit():
    return Nodo(
        "_metodoEspecialExit",
        [
            "def __exit__(self, exc_type, exc_val, exc_tb):",
            "\n",
            Nodo.Tab(Nodo.Eleccion([_pass, _codigoFuncion])),
            "\n",
        ],
    )


def _funcionClase():
    return Nodo(
        "_funcionClase",
        [
            Nodo.Eleccion(
                [
                    _declaracionMetodo,
                    _metodoEspecial,
                ]
            )
        ],
    )


def _operacion():
    return Nodo(
        "_operacion",
        [Nodo.Eleccion([_operacionAritmetica, _operacionLogica, _operacionBitwise])],
    )


# CAMBIO (Ampliación Bloques 1 y 2 - aritmética):
# - Se añade `_operacionParentesis` para expresiones entre paréntesis sin `next(iter)`.
# - Se unifican los operandos aritméticos en `_eleccion_operando_aritmetico()`
#   manteniendo 0..3 intactos y añadiendo `_indexacion`, `_builtin`, `_string`,
#   `_conjunto`, `_leerAtributoClase`, `_invocarMetodo` y `_operacionParentesis`.
# - Se añaden `_divisionEntera` (`//`) y `_negacionUnaria` (`-(...)`).
def _operacionParentesis():
    return Nodo("_operacionParentesis", ["(", _operacion, ")"])


# CAMBIO (Contexto de variables en aritmética): usa `_usarVariable` como operando.
def _eleccion_operando_aritmetico() -> Nodo.Eleccion:
    return Nodo(
        "_eleccion_operando_aritmetico",
        [
            Nodo.Eleccion(
                [
                    _usarVariable,
                    _numero,
                    _llamadaFuncion,
                    _operacion,
                    _indexacion,
                    _builtin,
                    _string,
                    _conjunto,
                    _leerAtributoClase,
                    _invocarMetodo,
                    _operacionParentesis,
                ]
            )
        ],
    )


def _operacionAritmetica():
    return Nodo(
        "_operacionAritmetica",
        [
            Nodo.Eleccion(
                [
                    _suma,
                    _resta,
                    _multiplicacion,
                    _division,
                    _modulo,
                    _potencia,
                    _raiz,
                    _divisionEntera,
                    _negacionUnaria,
                ]
            )
        ],
    )


def _suma():
    return Nodo(
        "_suma",
        [
            _eleccion_operando_aritmetico(),
            " ",
            _simboloSuma,
            " ",
            _eleccion_operando_aritmetico(),
        ],
    )


def _resta():
    return Nodo(
        "_resta",
        [
            _eleccion_operando_aritmetico(),
            " ",
            _simboloResta,
            " ",
            _eleccion_operando_aritmetico(),
        ],
    )


def _multiplicacion():
    return Nodo(
        "_multiplicacion",
        [
            _eleccion_operando_aritmetico(),
            " ",
            _simboloMultiplicacion,
            " ",
            _eleccion_operando_aritmetico(),
        ],
    )


def _division():
    return Nodo(
        "_division",
        [
            _eleccion_operando_aritmetico(),
            " ",
            _simboloDivision,
            " ",
            _eleccion_operando_aritmetico(),
        ],
    )


def _modulo():
    return Nodo(
        "_modulo",
        [
            _eleccion_operando_aritmetico(),
            " ",
            _simboloModulo,
            " ",
            _eleccion_operando_aritmetico(),
        ],
    )


def _potencia():
    return Nodo(
        "_potencia",
        [
            _eleccion_operando_aritmetico(),
            " ",
            _simboloPotencia,
            " ",
            _eleccion_operando_aritmetico(),
        ],
    )


def _raiz():
    return Nodo(
        "_raiz",
        [
            _eleccion_operando_aritmetico(),
            " ** (1 / ",
            _eleccion_operando_aritmetico(),
            ")",
        ],
    )


def _divisionEntera():
    return Nodo(
        "_divisionEntera",
        [
            _eleccion_operando_aritmetico(),
            " ",
            _simboloDivisionEntera,
            " ",
            _eleccion_operando_aritmetico(),
        ],
    )


def _negacionUnaria():
    return Nodo("_negacionUnaria", ["-(", _eleccion_operando_aritmetico(), ")"])


def _comparacion():
    return Nodo("_comparacion", [_dato, " ", _simboloComparacion, " ", _dato])


def _simboloSuma():
    return Nodo("_simboloSuma", ["+"])


def _simboloResta():
    return Nodo("_simboloResta", ["-"])


def _simboloMultiplicacion():
    return Nodo("_simboloMultiplicacion", ["*"])


def _simboloDivision():
    return Nodo("_simboloDivision", ["/"])


def _simboloModulo():
    return Nodo("_simboloModulo", ["%"])


def _simboloPotencia():
    return Nodo("_simboloPotencia", ["**"])


# CAMBIO (Ampliación Bloque 2): símbolo de división entera `//`.
def _simboloDivisionEntera():
    return Nodo("_simboloDivisionEntera", ["//"])


def _true():
    return Nodo("_true", ["True"])


def _false():
    return Nodo("_false", ["False"])


def _operacionBitwise():
    return Nodo(
        "_operacionBitwise",
        [
            Nodo.Eleccion(
                [
                    _mascaraAnd,
                    _mascaraOr,
                    _mascaraNot,
                    _mascaraShiftIzquierda,
                    _mascaraShiftDerecha,
                ]
            )
        ],
    )


def _mascaraAnd():
    return Nodo("_mascaraAnd", [_dato, " & ", _dato])


def _mascaraOr():
    return Nodo("_mascaraOr", [_dato, " | ", _dato])


def _mascaraNot():
    return Nodo("_mascaraNot", ["~", _dato])


def _comentario():
    return Nodo("_comentario", [_comentarioBloque])


def _comentarioBloque():
    return Nodo("_comentarioBloque", ["'''", "\n", _contenidoComentario, "\n", "'''"])


def _contenidoComentario():
    return Nodo(
        "_contenidoComentario",
        [
            Nodo.Eleccion([_stringsPool, _textoLetras, _textoLetrasNumeros]),
            Nodo.Eleccion([_contenidoComentario, _stop]),
        ],
    )


def _textoLetrasSimbolos():
    return Nodo(
        "_textoLetrasSimbolos",
        [
            Nodo.Eleccion([_letra, _simbolo]),
            Nodo.Eleccion([_textoLetrasSimbolos, _stop]),
        ],
    )


def _textoLetrasNumeros():
    return Nodo(
        "_textoLetrasNumeros",
        [
            Nodo.Eleccion([_letra, _digito]),
            Nodo.Eleccion([_textoLetrasNumeros, _stop]),
        ],
    )


def _textoLetras():
    return Nodo("_textoLetras", [_letra, Nodo.Eleccion([_textoLetras, _stop])])


def _texto():
    return Nodo(
        "_texto",
        [
            Nodo.Eleccion(
                [
                    _textoLetras,
                    _textoLetrasNumeros,
                    _textoLetrasSimbolos,
                ]
            )
        ],
    )


# CAMBIO (Contexto de variables): se definen `_definirVariable` y `_usarVariable`
# manteniendo `_variable` para nombres libres (atributos, métodos, kwargs).
def _variable():
    return Nodo("_variable", [Nodo.IdentificadorSeguro([_letra, _textoLetrasNumeros])])


def _definirVariable():
    return Nodo("_definirVariable", [Nodo.DefinirVariable(_variable)])


def _usarVariable():
    return Nodo("_usarVariable", [Nodo.UsarVariable()])


def _funciones():
    return Nodo(
        "_funciones", [_funcion, "\n", Nodo.Eleccion([_funciones, _stop]), "\n"]
    )


def _codigo():
    return Nodo(
        "_codigo",
        [
            Nodo.Eleccion(
                [
                    _operacion,
                    _asignacion,
                    _ejecucion,
                    _control,
                    _funcion,
                    _clase,
                    _raise,
                    _comentario,
                    _libreria,
                    _capacidad,
                    _epigenetica,
                ]
            ),
            Nodo.Eleccion([["\n", _codigo], _stop]),
        ],
    )


def _codigoFuncion():
    return Nodo(
        "_codigoFuncion",
        [
            Nodo.Eleccion(
                [
                    _operacion,
                    _asignacion,
                    _control,
                    _ejecucion,
                    _comentario,
                    _return,
                    _yield,
                    _raise,
                    _clase,
                    _epigenetica,
                ]
            ),
            Nodo.Eleccion([["\n", _codigoFuncion], _stop]),
        ],
    )


def _codigoBucle():
    return Nodo(
        "_codigoBucle",
        [
            Nodo.Eleccion(
                [
                    _operacion,
                    _asignacion,
                    _control,
                    _ejecucion,
                    _comentario,
                    _break,
                    _continue,
                    _raise,
                    _epigenetica,
                ]
            ),
            Nodo.Eleccion([["\n", _codigoBucle], _stop]),
        ],
    )


def _codigoFuncionAsincrona():
    return Nodo(
        "_codigoFuncionAsincrona",
        [
            Nodo.Eleccion(
                [
                    _operacion,
                    _asignacion,
                    _controlAsincrono,
                    _ejecucion,
                    _comentario,
                    _return,
                    _await,
                    _raise,
                    _epigenetica,
                ]
            ),
            Nodo.Eleccion([["\n", _codigoFuncionAsincrona], _stop]),
        ],
    )


def _codigoGenerador():
    return Nodo(
        "_codigoGenerador",
        [
            Nodo.Eleccion(
                [
                    _operacion,
                    _asignacion,
                    _control,
                    _ejecucion,
                    _comentario,
                    _yield,
                    _return,
                    _raise,
                    _epigenetica,
                ]
            ),
            Nodo.Eleccion([["\n", _codigoGenerador], _stop]),
        ],
    )


def _conjunto():
    return Nodo(
        "_conjunto",
        [
            Nodo.Eleccion(
                [
                    _lista,
                    _tupla,
                    _diccionario,
                    _set,
                    _comprehension,
                ]
            )
        ],
    )


def _set():
    return Nodo("_set", ["{", _argumentosPosicionales, "}"])


def _diccionario():
    return Nodo("_diccionario", ["{", _argumentosKV, "}"])


def _argumentosKV():
    return Nodo(
        "_argumentosKV",
        [_argumentoKV, Nodo.Eleccion([[", ", _argumentosKV], _stop])],
    )


# CAMBIO (Ampliación Bloque 1 - _argumentoKV): permite `_operacion` como valor.
def _argumentoKV():
    return Nodo(
        "_argumentoKV",
        [_string, ": ", Nodo.Eleccion([_dato, _llamadaFuncion, _operacion])],
    )


def _tupla():
    return Nodo("_tupla", ["(", _argumentosPosicionales, ")"])


def _lista():
    return Nodo("_lista", ["[", _argumentosPosicionales, "]"])


def _bool():
    return Nodo("_bool", [Nodo.Eleccion([_true, _false])])


def _string():
    return Nodo(
        "_string",
        [
            Nodo.Eleccion(
                [
                    _stringNormal,
                    _stringF,
                    _byteString,
                    _rawString,
                ]
            )
        ],
    )


def _stringNormal():
    return Nodo(
        "_stringNormal",
        [
            '"',
            _palabraString,
            '"',
        ],
    )


def _stringF():
    return Nodo(
        "_stringF",
        [
            'f"',
            _textoLetras,
            Nodo.Eleccion(
                [
                    [
                        "{",
                        Nodo.Eleccion(
                            [
                                _usarVariable,
                                _numero,
                                _bool,
                                _none,
                                _leerAtributoClase,
                            ]
                        ),
                        "}",
                        _textoLetras,
                    ],
                    _stop,
                ]
            ),
            '"',
        ],
    )


def _byteString():
    return Nodo("_byteString", ['b"', _palabraString, '"'])


def _rawString():
    return Nodo("_rawString", ['r"', _palabraString, '"'])


# CAMBIO (Ampliación Bloque 1 - _palabraString): añade `"_"` y `" "` para evitar
# particiones con `chr(95)` / `chr(32)` en literales como `"temperatura_optima"`.
def _palabraString():
    return Nodo(
        "_palabraString",
        [
            Nodo.Eleccion([_letra, _digito, "_", " "]),
            Nodo.Eleccion([_palabraString, _stop]),
        ],
    )


def _palabraIdentificador():
    return Nodo(
        "_palabraIdentificador",
        [Nodo.IdentificadorSeguro([_letra, _textoLetrasNumeros])],
    )


def _palabra():
    return Nodo("_palabra", [_char, Nodo.Eleccion([_palabra, _stop])])


def _char():
    return Nodo("_char", [Nodo.Eleccion([_letra, _simbolo])])


def _letra():
    return Nodo("_letra", [Nodo.Eleccion([_vocal, _consonante])])


# CAMBIO (Árbol de nodos - nombres exactos): `_vocal` y `_consonante` usaban
# `"_letra"` como nombre del Nodo, rompiendo la recompilación parcial por nombre.
def _vocal():
    return Nodo("_vocal", [Nodo.Eleccion([_vocal_minuscula, _vocal_mayuscula])])


def _consonante():
    return Nodo(
        "_consonante", [Nodo.Eleccion([_consonante_minuscula, _consonante_mayuscula])]
    )


def _vocal_minuscula():
    return Nodo("_vocal_minuscula", [Nodo.Eleccion(["a", "e", "i", "o", "u"])])


def _consonante_minuscula():
    return Nodo(
        "_consonante_minuscula",
        [
            Nodo.Eleccion(
                [
                    "b",
                    "c",
                    "d",
                    "f",
                    "g",
                    "h",
                    "j",
                    "k",
                    "l",
                    "m",
                    "n",
                    "p",
                    "q",
                    "r",
                    "s",
                    "t",
                    "v",
                    "w",
                    "x",
                    "y",
                    "z",
                ]
            )
        ],
    )


def _vocal_mayuscula():
    return Nodo("_vocal_mayuscula", [Nodo.Eleccion(["A", "E", "I", "O", "U"])])


def _consonante_mayuscula():
    return Nodo(
        "_consonante_mayuscula",
        [
            Nodo.Eleccion(
                [
                    "B",
                    "C",
                    "D",
                    "F",
                    "G",
                    "H",
                    "J",
                    "K",
                    "L",
                    "M",
                    "N",
                    "P",
                    "Q",
                    "R",
                    "S",
                    "T",
                    "V",
                    "W",
                    "X",
                    "Y",
                    "Z",
                ]
            )
        ],
    )


def _simbolo():
    return Nodo(
        "_simbolo",
        [
            Nodo.Eleccion(
                [
                    _simboloAritmetico,
                    _simboloLogico,
                    _simboloComparacion,
                    _parentesis,
                    _corchetes,
                    _llaves,
                    _comillas,
                    _simboloTexto,
                ]
            )
        ],
    )


# CAMBIO (Ampliación Bloque 2 - _simboloAritmetico): añade `_simboloDivisionEntera`.
def _simboloAritmetico():
    return Nodo(
        "_simboloAritmetico",
        [
            Nodo.Eleccion(
                [
                    _simboloSuma,
                    _simboloResta,
                    _simboloMultiplicacion,
                    _simboloDivision,
                    _simboloModulo,
                    _simboloPotencia,
                    _simboloDivisionEntera,
                ]
            )
        ],
    )


def _simboloLogico():
    return Nodo("_simboloLogico", [Nodo.Eleccion([_and, _or, _not])])


def _and():
    return Nodo("_and", ["and"])


def _or():
    return Nodo("_or", ["or"])


def _not():
    return Nodo("_not", ["not"])


def _simboloComparacion():
    return Nodo(
        "_simboloComparacion",
        [
            Nodo.Eleccion(
                [
                    _equal,
                    _notEqual,
                    _greaterThan,
                    _lowerThan,
                    _greaterOrEqualThan,
                    _lowerOrEqualThan,
                ]
            )
        ],
    )


def _equal():
    return Nodo("_equal", ["=="])


def _notEqual():
    return Nodo("_notEqual", ["!="])


def _greaterThan():
    return Nodo("_greaterThan", [">"])


def _lowerThan():
    return Nodo("_lowerThan", ["<"])


def _greaterOrEqualThan():
    return Nodo("_greaterOrEqualThan", [">="])


def _lowerOrEqualThan():
    return Nodo("_lowerOrEqualThan", ["<="])


def _simboloTexto():
    return Nodo(
        "_simboloTexto",
        [
            Nodo.Eleccion(
                [
                    Nodo.Eleccion(
                        [
                            " ",
                            "!",
                            '"',
                            "@",
                            "·",
                            "#",
                            "$",
                            "~",
                            "%",
                            "&",
                            "¬",
                            "/",
                            "?",
                            "¿",
                            "¡",
                            "^",
                            "`",
                        ]
                    ),
                    Nodo.Eleccion(
                        [
                            "+",
                            "*",
                            "¨",
                            "ç",
                            ",",
                            ";",
                            ".",
                            ":",
                            "-",
                            "_",
                            "\n",
                            "\t",
                            "\\",
                            "<",
                            ">",
                            "º",
                            "ª",
                        ]
                    ),
                ]
            )
        ],
    )


def _parentesis():
    return Nodo("_parentesis", [Nodo.Eleccion(["(", ")"])])


def _corchetes():
    return Nodo("_corchetes", [Nodo.Eleccion(["[", "]"])])


def _llaves():
    return Nodo("_llaves", [Nodo.Eleccion(["{", "}"])])


def _comillas():
    return Nodo("_comillas", ['"'])


def _numero():
    return Nodo(
        "_numero",
        [
            Nodo.Eleccion([_positivo, _negativo]),
            Nodo.Eleccion([_integer, _double, _complex]),
        ],
    )


def _digitoNoCero():
    return Nodo(
        "_digitoNoCero",
        [Nodo.Eleccion(["1", "2", "3", "4", "5", "6", "7", "8", "9"])],
    )


def _restoInteger():
    return Nodo("_restoInteger", [_digito, Nodo.Eleccion([_restoInteger, _stop])])


def _integer():
    return Nodo(
        "_integer",
        [
            Nodo.Eleccion(
                [
                    "0",
                    [_digitoNoCero, Nodo.Eleccion([_restoInteger, _stop])],
                ]
            )
        ],
    )


def _double():
    return Nodo("_double", [_integer, ".", _restoInteger])


def _complex():
    return Nodo(
        "_complex",
        [
            "complex(",
            Nodo.Eleccion([_positivo, _negativo]),
            Nodo.Eleccion([_integer, _double]),
            ", ",
            Nodo.Eleccion([_positivo, _negativo]),
            Nodo.Eleccion([_integer, _double]),
            ")",
        ],
    )


def _positivo():
    return Nodo("_positivo", [""])


def _negativo():
    return Nodo("_negativo", ["-"])


def _digito():
    return Nodo(
        "_digito", [Nodo.Eleccion(["0", "1", "2", "3", "4", "5", "6", "7", "8", "9"])]
    )


# CAMBIO (Contexto de variables en _dato): lectura mediante `_usarVariable`.
def _dato():
    return Nodo(
        "_dato",
        [
            Nodo.Eleccion(
                [
                    _numero,
                    _string,
                    _bool,
                    _none,
                    _conjunto,
                    _elipsis,
                    _usarVariable,
                    _declaracionFuncionLambda,
                    _leerAtributoClase,
                    _llamadaFuncion,
                    _invocarMetodo,
                    _expresionTernaria,
                    _comprehension,
                    _builtin,
                    _indexacion,
                    _operacionParentesis,
                ]
            )
        ],
    )


# CAMBIO (Ampliación Bloque 1 - _operacionLogica): añade `_comparacionMembership`
# y `_comparacionIdentidad` para evitar envoltorios `(True and (a in b))`.
def _operacionLogica():
    return Nodo(
        "_operacionLogica",
        [
            Nodo.Eleccion(
                [
                    _operacionAnd,
                    _operacionOr,
                    _operacionNot,
                    _comparacion,
                    _true,
                    _false,
                    _comparacionMembership,
                    _comparacionIdentidad,
                ]
            )
        ],
    )


def _operacionAnd():
    return Nodo("_operacionAnd", ["(", _condicion, " ", _and, " ", _condicion, ")"])


def _operacionOr():
    return Nodo("_operacionOr", ["(", _condicion, " ", _or, " ", _condicion, ")"])


def _operacionNot():
    return Nodo("_operacionNot", ["(", _not, "(", _condicion, "))"])


def _mascaraShiftIzquierda():
    return Nodo("_mascaraShiftIzquierda", [_dato, "<<", _dato])


def _mascaraShiftDerecha():
    return Nodo("_mascaraShiftDerecha", [_dato, ">>", _dato])


# CAMBIO (Contexto de variables en bucles for): target con `_definirVariable`
# e iterables/límites con `_usarVariable`.
def _forLista():
    return Nodo(
        "_forLista",
        [
            "for ",
            _definirVariable,
            " in ",
            _usarVariable,
            ":",
            "\n",
            Nodo.Tab(_codigoBucle),
            "\n",
        ],
    )


def _forIndice():
    return Nodo(
        "_forIndice",
        [
            "for ",
            _definirVariable,
            ", ",
            _definirVariable,
            " in enumerate(",
            _usarVariable,
            ", start=",
            _integer,
            "):",
            "\n",
            Nodo.Tab(_codigoBucle),
            "\n",
        ],
    )


def _forNumerico():
    return Nodo(
        "_forNumerico",
        [
            "for ",
            _definirVariable,
            " in range(",
            Nodo.Eleccion(
                [
                    [Nodo.Eleccion([_integer, _usarVariable, _llamadaFuncion])],
                    [
                        Nodo.Eleccion([_integer, _usarVariable, _llamadaFuncion]),
                        ", ",
                        Nodo.Eleccion([_integer, _usarVariable, _llamadaFuncion]),
                    ],
                    [
                        Nodo.Eleccion([_integer, _usarVariable, _llamadaFuncion]),
                        ", ",
                        Nodo.Eleccion([_integer, _usarVariable, _llamadaFuncion]),
                        ", ",
                        Nodo.Eleccion([_integer, _usarVariable, _llamadaFuncion]),
                    ],
                ]
            ),
            "):",
            "\n",
            Nodo.Tab(_codigoBucle),
            "\n",
        ],
    )


def _forDict():
    return Nodo(
        "_forDict",
        [
            Nodo.Eleccion(
                [
                    _forDictKeys,
                    _forDictValues,
                    _forDictItems,
                ]
            )
        ],
    )


def _forDictKeys():
    return Nodo(
        "_forDictKeys",
        [
            "for ",
            _definirVariable,
            " in ",
            _usarVariable,
            ".keys():",
            "\n",
            Nodo.Tab(_codigoBucle),
            "\n",
        ],
    )


def _forDictValues():
    return Nodo(
        "_forDictValues",
        [
            "for ",
            _definirVariable,
            " in ",
            _usarVariable,
            ".values():",
            "\n",
            Nodo.Tab(_codigoBucle),
            "\n",
        ],
    )


def _forDictItems():
    return Nodo(
        "_forDictItems",
        [
            "for ",
            _definirVariable,
            ", ",
            _definirVariable,
            " in ",
            _usarVariable,
            ".items():",
            "\n",
            Nodo.Tab(_codigoBucle),
            "\n",
        ],
    )


def _comprehension():
    return Nodo(
        "_comprehension",
        [
            Nodo.Eleccion(
                [
                    _listComprehension,
                    _dictComprehension,
                    _setComprehension,
                    _generatorExpression,
                ]
            )
        ],
    )


# CAMBIO (Contexto de variables en comprehensions): cada comprehension abre su
# `ContextoVariables` y define la variable de iteración con `_definirVariable`.
def _listComprehension():
    return Nodo(
        "_listComprehension",
        [
            Nodo.ContextoVariables(
                [
                    "[",
                    _expresionSimple,
                    " for ",
                    _definirVariable,
                    " in ",
                    _dato,
                    Nodo.Eleccion([[" if ", _condicion], _stop]),
                    "]",
                ]
            )
        ],
    )


def _dictComprehension():
    return Nodo(
        "_dictComprehension",
        [
            Nodo.ContextoVariables(
                [
                    "{",
                    _expresionSimple,
                    ": ",
                    _expresionSimple,
                    " for ",
                    _definirVariable,
                    " in ",
                    _dato,
                    Nodo.Eleccion([[" if ", _condicion], _stop]),
                    "}",
                ]
            )
        ],
    )


def _setComprehension():
    return Nodo(
        "_setComprehension",
        [
            Nodo.ContextoVariables(
                [
                    "{",
                    _expresionSimple,
                    " for ",
                    _definirVariable,
                    " in ",
                    _dato,
                    Nodo.Eleccion([[" if ", _condicion], _stop]),
                    "}",
                ]
            )
        ],
    )


def _generatorExpression():
    return Nodo(
        "_generatorExpression",
        [
            Nodo.ContextoVariables(
                [
                    "(",
                    _expresionSimple,
                    " for ",
                    _definirVariable,
                    " in ",
                    _dato,
                    Nodo.Eleccion([[" if ", _condicion], _stop]),
                    ")",
                ]
            )
        ],
    )


def _break():
    return Nodo("_break", ["break ", "\n"])


def _while():
    return Nodo(
        "_while",
        [
            "while ",
            _condicion,
            ":",
            "\n",
            Nodo.Tab(_codigoBucle),
            "\n",
            Nodo.Eleccion([["\n", _else], _stop]),
            "\n",
        ],
    )


def _continue():
    return Nodo("_continue", ["continue", "\n"])


# CAMBIO (Contexto de variables en match): sujeto y clase con `_usarVariable`,
# captura con `_definirVariable`.
def _match():
    return Nodo(
        "_match",
        [
            "match ",
            Nodo.Eleccion([_usarVariable, _llamadaFuncion]),
            ":",
            "\n",
            Nodo.Tab(
                [
                    _cases,
                    Nodo.Eleccion([["case _:\n", Nodo.Tab(_codigo), "\n"], _stop]),
                ]
            ),
        ],
    )


def _cases():
    return Nodo(
        "_cases",
        [
            "case ",
            _patron,
            ":",
            "\n",
            Nodo.Tab(_codigo),
            "\n",
            Nodo.Eleccion([_cases, _stop]),
        ],
    )


def _patronSimple():
    return Nodo(
        "_patronSimple",
        [
            Nodo.Eleccion(
                [
                    _integer,
                    _double,
                    _stringNormal,
                    _none,
                    _bool,
                    _patronTupla,
                    _patronLista,
                    _patronClase,
                ]
            )
        ],
    )


def _patron():
    return Nodo(
        "_patron",
        [
            Nodo.Eleccion(
                [
                    _patronSimple,
                    _patronGuarda,
                ]
            )
        ],
    )


def _patronTupla():
    return Nodo("_patronTupla", ["(", _patronElementos, ")"])


def _patronLista():
    return Nodo("_patronLista", ["[", _patronElementos, "]"])


def _patronElementos():
    return Nodo(
        "_patronElementos",
        [
            _patronSimple,
            Nodo.Eleccion([[", ", _patronElementos], _stop]),
        ],
    )


def _patronClase():
    return Nodo(
        "_patronClase", [_usarVariable, "(", Nodo.Eleccion([_patronElementos, _stop]), ")"]
    )


def _patronGuarda():
    return Nodo(
        "_patronGuarda",
        [Nodo.Eleccion([_definirVariable, _patronSimple]), " if ", _condicion],
    )


# CAMBIO (Sección B - B.3 en _declaracionFuncion*):
# - Se añade `_clausuraNonlocal` como opción en `_declaracionFuncion`.
# - En `_declaracionFuncionNormal`, `Asincrona` y `Generadora`, los parámetros y
#   el `_declaracionGlobal` opcional al principio del cuerpo comparten el mismo
#   `Nodo.AmbitoNombres`, impidiendo colisiones parámetro/global y usos antes de global.
def _declaracionFuncion():
    return Nodo(
        "_declaracionFuncion",
        [
            Nodo.Eleccion(
                [
                    _declaracionFuncionNormal,
                    _declaracionFuncionAsincrona,
                    _declaracionFuncionGeneradora,
                    _clausuraNonlocal,
                ]
            ),
            "\n",
        ],
    )


# CAMBIO (Contexto de variables en funciones): registra el nombre de la función
# en el contexto padre con `_definirVariable` y abre `ContextoVariables` propio.
def _declaracionFuncionNormal():
    return Nodo(
        "_declaracionFuncionNormal",
        [
            "def ",
            _definirVariable,
            Nodo.ContextoVariables(
                Nodo.AmbitoNombres(
                    [
                        "(",
                        _parametrosCuerpo,
                        "):\n",
                        Nodo.Tab(
                            [
                                Nodo.Eleccion([_declaracionGlobal, _stop]),
                                Nodo.Eleccion([[_pass], [_codigoFuncion]]),
                            ]
                        ),
                        "\n",
                    ]
                )
            ),
        ],
    )


def _declaracionFuncionAsincrona():
    return Nodo(
        "_declaracionFuncionAsincrona",
        [
            "async def ",
            _definirVariable,
            Nodo.ContextoVariables(
                Nodo.AmbitoNombres(
                    [
                        "(",
                        _parametrosCuerpo,
                        "):\n",
                        Nodo.Tab(
                            [
                                Nodo.Eleccion([_declaracionGlobal, _stop]),
                                Nodo.Eleccion([[_pass], [_codigoFuncionAsincrona]]),
                            ]
                        ),
                        "\n",
                    ]
                )
            ),
        ],
    )


def _declaracionFuncionGeneradora():
    return Nodo(
        "_declaracionFuncionGeneradora",
        [
            "def ",
            _definirVariable,
            Nodo.ContextoVariables(
                Nodo.AmbitoNombres(
                    [
                        "(",
                        _parametrosCuerpo,
                        "):\n",
                        Nodo.Tab(
                            [
                                Nodo.Eleccion([_declaracionGlobal, _stop]),
                                _codigoGenerador,
                            ]
                        ),
                        "\n",
                    ]
                )
            ),
        ],
    )


# CAMBIO (Contexto de variables en lambda): abre su propio `ContextoVariables`
# y registra sus parámetros con `DefinirVariable`.
def _declaracionFuncionLambda():
    return Nodo(
        "_declaracionFuncionLambda",
        [
            Nodo.ContextoVariables(
                [
                    "(lambda ",
                    _argumentosLambda,
                    ": ",
                    _expresionSimple,
                    ")",
                ]
            )
        ],
    )


def _argumentosLambda():
    return Nodo(
        "_argumentosLambda",
        [
            Nodo.Eleccion(
                [
                    _stop,
                    _listaArgumentosLambda,
                ]
            )
        ],
    )


def _listaArgumentosLambda():
    return Nodo(
        "_listaArgumentosLambda",
        [
            Nodo.AmbitoNombres(
                Nodo.Eleccion(
                    [
                        _lambdaPosicionales,
                        _lambdaDesdeDefault,
                    ]
                )
            )
        ],
    )


def _lambdaPosicionales():
    return Nodo(
        "_lambdaPosicionales",
        [
            Nodo.DefinirVariable(Nodo.NombreUnico(_variable)),
            Nodo.Eleccion(
                [
                    [", ", _lambdaPosicionales],
                    [", ", _lambdaDesdeDefault],
                    _stop,
                ]
            ),
        ],
    )


def _lambdaDesdeDefault():
    return Nodo(
        "_lambdaDesdeDefault",
        [
            Nodo.Eleccion(
                [
                    _lambdaDefault,
                    _lambdaDesdeArgs,
                ]
            )
        ],
    )


def _lambdaDefault():
    return Nodo(
        "_lambdaDefault",
        [
            Nodo.DefinirVariable(Nodo.NombreUnico(_variable)),
            "=",
            _dato,
            Nodo.Eleccion(
                [
                    [", ", _lambdaDefault],
                    [", ", _lambdaDesdeArgs],
                    _stop,
                ]
            ),
        ],
    )


def _lambdaDesdeArgs():
    return Nodo(
        "_lambdaDesdeArgs",
        [
            Nodo.Eleccion(
                [
                    [
                        "*",
                        Nodo.DefinirVariable(Nodo.NombreUnico(_variable)),
                        Nodo.Eleccion(
                            [[", ", "**", Nodo.DefinirVariable(Nodo.NombreUnico(_variable))], _stop]
                        ),
                    ],
                    ["**", Nodo.DefinirVariable(Nodo.NombreUnico(_variable))],
                ]
            )
        ],
    )


def _expresionSimple():
    return Nodo(
        "_expresionSimple",
        [
            Nodo.Eleccion(
                [
                    _dato,
                    _operacion,
                ]
            )
        ],
    )


def _expresionTernaria():
    return Nodo(
        "_expresionTernaria",
        [
            "(",
            _dato,
            " if ",
            _condicion,
            " else ",
            _dato,
            ")",
        ],
    )


def _declaracionMetodo():
    return Nodo(
        "_declaracionMetodo",
        [
            Nodo.Eleccion(
                [
                    _declaracionMetodoNormal,
                    _declaracionMetodoAsincrono,
                    _declaracionMetodoEstatico,
                    _declaracionMetodoClase,
                ]
            ),
            Nodo.Eleccion([_declaracionMetodo, _stop]),
        ],
    )


# CAMBIO (Sección B - B.3 en métodos): se permite `_declaracionGlobal` opcional
# al inicio del cuerpo compartiendo `Nodo.AmbitoNombres` (con `self`/`cls` reservados)
# para impedir colisiones entre `self`/`cls`, parámetros y `global`.
# CAMBIO (Contexto de variables en métodos): abre `ContextoVariables` con
# `self` (o `cls`) inicializado; el nombre del método sigue libre (`_variable`).
def _declaracionMetodoNormal():
    return Nodo(
        "_declaracionMetodoNormal",
        [
            "def ",
            _variable,
            Nodo.ContextoVariables(
                Nodo.AmbitoNombres(
                    [
                        "(self",
                        Nodo.Eleccion([[", ", _parametrosCuerpo], _stop]),
                        "):\n",
                        Nodo.Tab(
                            [
                                Nodo.Eleccion([_declaracionGlobal, _stop]),
                                Nodo.Eleccion([_pass, _codigoFuncion]),
                            ]
                        ),
                        "\n",
                    ],
                    reservados=("self",),
                ),
                iniciales=("self",),
            ),
        ],
    )


def _declaracionMetodoAsincrono():
    return Nodo(
        "_declaracionMetodoAsincrono",
        [
            "async def ",
            _variable,
            Nodo.ContextoVariables(
                Nodo.AmbitoNombres(
                    [
                        "(self",
                        Nodo.Eleccion([[", ", _parametrosCuerpo], _stop]),
                        "):\n",
                        Nodo.Tab(
                            [
                                Nodo.Eleccion([_declaracionGlobal, _stop]),
                                Nodo.Eleccion([_pass, _codigoFuncionAsincrona]),
                            ]
                        ),
                        "\n",
                    ],
                    reservados=("self",),
                ),
                iniciales=("self",),
            ),
        ],
    )


def _declaracionMetodoEstatico():
    return Nodo(
        "_declaracionMetodoEstatico",
        [
            "@staticmethod\n",
            "def ",
            _variable,
            Nodo.ContextoVariables(
                Nodo.AmbitoNombres(
                    [
                        "(",
                        _parametrosCuerpo,
                        "):\n",
                        Nodo.Tab(
                            [
                                Nodo.Eleccion([_declaracionGlobal, _stop]),
                                Nodo.Eleccion([_pass, _codigoFuncion]),
                            ]
                        ),
                        "\n",
                    ]
                )
            ),
        ],
    )


def _declaracionMetodoClase():
    return Nodo(
        "_declaracionMetodoClase",
        [
            "@classmethod\n",
            "def ",
            _variable,
            Nodo.ContextoVariables(
                Nodo.AmbitoNombres(
                    [
                        "(cls",
                        Nodo.Eleccion([[", ", _parametrosCuerpo], _stop]),
                        "):\n",
                        Nodo.Tab(
                            [
                                Nodo.Eleccion([_declaracionGlobal, _stop]),
                                Nodo.Eleccion([_pass, _codigoFuncion]),
                            ]
                        ),
                        "\n",
                    ],
                    reservados=("cls",),
                ),
                iniciales=("cls",),
            ),
        ],
    )


def _clase():
    return Nodo(
        "_clase",
        [
            Nodo.Eleccion(
                [
                    _declaracionClase,
                    _instanciacionClase,
                    _usarClase,
                ]
            )
        ],
    )


def _usarClase():
    return Nodo(
        "_usarClase",
        [
            Nodo.Eleccion(
                [
                    _invocarMetodo,
                    _atributoClase,
                ]
            )
        ],
    )


def _atributoClase():
    return Nodo(
        "_atributoClase",
        [
            Nodo.Eleccion(
                [
                    _leerAtributoClase,
                    _escribirAtributoClase,
                ]
            )
        ],
    )


# CAMBIO (Contexto de variables en atributos de clase): el objeto usa
# `_usarVariable` y el nombre del atributo sigue libre (`_variable`).
def _leerAtributoClase():
    return Nodo(
        "_leerAtributoClase",
        [
            _usarVariable,
            ".",
            _variable,
        ],
    )


def _escribirAtributoClase():
    return Nodo(
        "_escribirAtributoClase",
        [
            _usarVariable,
            ".",
            _variable,
            " = ",
            _dato,
        ],
    )


def _herencia():
    return Nodo(
        "_herencia",
        [
            _variable,
            Nodo.Eleccion([[", ", _herencia], _stop]),
        ],
    )


# CAMBIO (Sección B - B.3 en _constructorClase): comparte `Nodo.AmbitoNombres`
# con `self` reservado para permitir `_declaracionGlobal` opcional sin colisiones.
def _constructorClase():
    return Nodo(
        "_constructorClase",
        [
            "def __init__",
            Nodo.ContextoVariables(
                Nodo.AmbitoNombres(
                    [
                        "(self",
                        Nodo.Eleccion([[", ", _parametrosCuerpo], _stop]),
                        "):\n",
                        Nodo.Tab(
                            [
                                Nodo.Eleccion([_declaracionGlobal, _stop]),
                                Nodo.Eleccion([_pass, _codigoFuncion]),
                            ]
                        ),
                        "\n",
                    ],
                    reservados=("self",),
                ),
                iniciales=("self",),
            ),
        ],
    )


def _pass():
    return Nodo("_pass", [Nodo.Eleccion(["pass", "..."])])


def _atributosClase():
    return Nodo(
        "_atributosClase",
        [Nodo.Eleccion([[_definirVariable, " = ", _dato, "\n", _atributosClase], _stop])],
    )


def _builtinOtrosUtilidad():
    return Nodo(
        "_builtinOtrosUtilidad",
        [
            Nodo.Eleccion(
                [
                    ["len(", _argumentos, ")"],
                    ["all(", _argumentos, ")"],
                    ["any(", _argumentos, ")"],
                    ["zip(", _argumentos, ")"],
                    ["slice(", _argumentos, ")"],
                    ["super(", _argumentos, ")"],
                    ["object(", _argumentos, ")"],
                    ["staticmethod(", _argumentos, ")"],
                    ["classmethod(", _argumentos, ")"],
                    ["property(", _argumentos, ")"],
                ]
            )
        ],
    )


def _builtinOtrosEjecucion():
    return Nodo(
        "_builtinOtrosEjecucion",
        [
            Nodo.Eleccion(
                [
                    ["eval(", _argumentos, ")"],
                    ["exec(", _argumentos, ")"],
                    ["compile(", _argumentos, ")"],
                    ["__import__(", _argumentos, ")"],
                ]
            )
        ],
    )


def _builtinOtros():
    return Nodo(
        "_builtinOtros",
        [Nodo.Eleccion([_builtinOtrosUtilidad, _builtinOtrosEjecucion])],
    )


def _builtinIOFichero():
    return Nodo(
        "_builtinIOFichero",
        [
            Nodo.Eleccion(
                [
                    ["open(", _argumentos, ")"],
                    ["read(", _argumentos, ")"],
                    ["write(", _argumentos, ")"],
                ]
            )
        ],
    )


def _builtinIOTexto():
    return Nodo(
        "_builtinIOTexto",
        [
            Nodo.Eleccion(
                [
                    ["print(", _argumentos, ")"],
                    ["input(", _argumentos, ")"],
                    ["format(", _argumentos, ")"],
                ]
            )
        ],
    )


def _builtinIO():
    return Nodo("_builtinIO", [Nodo.Eleccion([_builtinIOTexto, _builtinIOFichero])])


def _builtinInspeccionAtributos():
    return Nodo(
        "_builtinInspeccionAtributos",
        [
            Nodo.Eleccion(
                [
                    ["hasattr(", _argumentos, ")"],
                    ["getattr(", _argumentos, ")"],
                    ["setattr(", _argumentos, ")"],
                    ["delattr(", _argumentos, ")"],
                    ["dir(", _argumentos, ")"],
                    ["vars(", _argumentos, ")"],
                ]
            )
        ],
    )


def _builtinInspeccionTipos():
    return Nodo(
        "_builtinInspeccionTipos",
        [
            Nodo.Eleccion(
                [
                    ["type(", _argumentos, ")"],
                    ["isinstance(", _argumentos, ")"],
                    ["issubclass(", _argumentos, ")"],
                    ["callable(", _argumentos, ")"],
                ]
            )
        ],
    )


def _builtinInspeccion():
    return Nodo(
        "_builtinInspeccion",
        [Nodo.Eleccion([_builtinInspeccionTipos, _builtinInspeccionAtributos])],
    )


def _builtinIteracionFuncional():
    return Nodo(
        "_builtinIteracionFuncional",
        [
            Nodo.Eleccion(
                [
                    ["map(", _argumentos, ")"],
                    ["filter(", _argumentos, ")"],
                    ["reduce(", _argumentos, ")"],
                ]
            )
        ],
    )


def _builtinIteracionBasica():
    return Nodo(
        "_builtinIteracionBasica",
        [
            Nodo.Eleccion(
                [
                    ["range(", _argumentos, ")"],
                    ["enumerate(", _argumentos, ")"],
                    ["zip(", _argumentos, ")"],
                    ["reversed(", _argumentos, ")"],
                    ["sorted(", _argumentos, ")"],
                    ["iter(", _argumentos, ")"],
                    ["next(", _argumentos, ")"],
                ]
            )
        ],
    )


def _builtinIteracion():
    return Nodo(
        "_builtinIteracion",
        [Nodo.Eleccion([_builtinIteracionBasica, _builtinIteracionFuncional])],
    )


def _builtinMatematicasAvanzadas():
    return Nodo(
        "_builtinMatematicasAvanzadas",
        [Nodo.Eleccion([["hash(", _argumentos, ")"], ["id(", _argumentos, ")"]])],
    )


def _builtinMatematicasBasicas():
    return Nodo(
        "_builtinMatematicasBasicas",
        [
            Nodo.Eleccion(
                [
                    ["abs(", _argumentos, ")"],
                    ["round(", _argumentos, ")"],
                    ["min(", _argumentos, ")"],
                    ["max(", _argumentos, ")"],
                    ["sum(", _argumentos, ")"],
                    ["pow(", _argumentos, ")"],
                    ["divmod(", _argumentos, ")"],
                ]
            )
        ],
    )


def _builtinMatematicas():
    return Nodo(
        "_builtinMatematicas",
        [Nodo.Eleccion([_builtinMatematicasBasicas, _builtinMatematicasAvanzadas])],
    )


def _builtinConversionTexto():
    return Nodo(
        "_builtinConversionTexto",
        [
            Nodo.Eleccion(
                [
                    ["str(", _argumentos, ")"],
                    ["repr(", _argumentos, ")"],
                    ["ascii(", _argumentos, ")"],
                    ["chr(", _argumentos, ")"],
                    ["ord(", _argumentos, ")"],
                    ["hex(", _argumentos, ")"],
                    ["oct(", _argumentos, ")"],
                    ["bin(", _argumentos, ")"],
                ]
            )
        ],
    )


def _builtinConversionSecuencia():
    return Nodo(
        "_builtinConversionSecuencia",
        [
            Nodo.Eleccion(
                [
                    ["list(", _argumentos, ")"],
                    ["tuple(", _argumentos, ")"],
                    ["set(", _argumentos, ")"],
                    ["frozenset(", _argumentos, ")"],
                    ["dict(", _argumentos, ")"],
                    ["bytes(", _argumentos, ")"],
                    ["bytearray(", _argumentos, ")"],
                ]
            )
        ],
    )


def _builtinConversionNumerico():
    return Nodo(
        "_builtinConversionNumerico",
        [
            Nodo.Eleccion(
                [
                    ["int(", _argumentos, ")"],
                    ["float(", _argumentos, ")"],
                    ["complex(", _argumentos, ")"],
                    ["bool(", _argumentos, ")"],
                ]
            )
        ],
    )


def _builtinConversion():
    return Nodo(
        "_builtinConversion",
        [
            Nodo.Eleccion(
                [
                    _builtinConversionNumerico,
                    _builtinConversionSecuencia,
                    _builtinConversionTexto,
                ]
            )
        ],
    )


def _builtinTipos():
    return Nodo(
        "_builtinTipos",
        [
            Nodo.Eleccion(
                [
                    "int",
                    "float",
                    "str",
                    "bool",
                    "list",
                    "dict",
                    "tuple",
                    "set",
                    "complex",
                    "bytes",
                    "bytearray",
                    "frozenset",
                ]
            )
        ],
    )


def _builtin():
    return Nodo(
        "_builtin",
        [
            Nodo.Eleccion(
                [
                    _builtinTipos,
                    _builtinConversion,
                    _builtinMatematicas,
                    _builtinIteracion,
                    _builtinInspeccion,
                    _builtinIO,
                    _builtinOtros,
                ]
            )
        ],
    )


# CAMBIO (Contexto de variables en clases, llamadas e invocaciones):
# registra el nombre de la clase con `_definirVariable`, abre `ContextoVariables`
# en su cuerpo, y usa `_usarVariable` para invocar funciones, clases, métodos y `raise`.
def _declaracionClase():
    return Nodo(
        "_declaracionClase",
        [
            "class ",
            _definirVariable,
            Nodo.Eleccion([["(", _herencia, ")"], _stop]),
            ":\n",
            Nodo.ContextoVariables(
                [
                    Nodo.Tab(_atributosClase),
                    "\n",
                    Nodo.Tab(_constructorClase),
                    "\n",
                    Nodo.Tab(_funcionesClase),
                    "\n",
                ]
            ),
        ],
    )


def _instanciacionClase():
    return Nodo(
        "_instanciacionClase",
        [
            _definirVariable,
            " = ",
            _usarVariable,
            "(",
            Nodo.Eleccion([[_argumentos], _stop]),
            ")",
        ],
    )


def _encadenarMetodo():
    return Nodo(
        "_encadenarMetodo",
        [
            _variable,
            "(",
            Nodo.Eleccion([_argumentos, _stop]),
            ")",
            Nodo.Eleccion([[".", _encadenarMetodo], _stop]),
        ],
    )


def _raise():
    return Nodo(
        "_raise",
        [
            "raise",
            Nodo.Eleccion([[" ", Nodo.Eleccion([_llamadaFuncion, _usarVariable])], _stop]),
            "\n",
        ],
    )


def _ejecucion():
    return Nodo(
        "_ejecucion",
        [
            Nodo.Eleccion(
                [
                    _llamadaFuncion,
                    _invocarMetodo,
                    _builtin,
                ]
            )
        ],
    )


def _funcion():
    return Nodo(
        "_funcion",
        [
            Nodo.Eleccion(
                [
                    _declaracionFuncion,
                    _llamadaFuncion,
                ]
            )
        ],
    )


def _llamadaFuncion():
    return Nodo(
        "_llamadaFuncion",
        [
            _usarVariable,
            "(",
            Nodo.Eleccion(
                [
                    [_argumentos],
                    _stop,
                ]
            ),
            ")",
        ],
    )


def _invocarMetodo():
    return Nodo(
        "_invocarMetodo",
        [
            Nodo.Eleccion(
                [
                    _usarVariable,
                    _llamadaFuncion,
                ]
            ),
            ".",
            _encadenarMetodo,
        ],
    )


# =============================================================================
# CAMBIO (Sección B - Expresividad completa de Python):
# Se añaden entre `_invocarMetodo` y `_none` los 5 grupos de reglas que faltaban:
# 1) Indexación, slicing y asignación por índice (`_slicing`, `_indexacion`,
#    `_asignacionIndice`).
# 2) Captura de resultado de `await` (`_asignacionAwait`).
# 3) Declaraciones `global` (`_listaNombresGlobales`, `_declaracionGlobal`) y
#    clausuras con `nonlocal` (`_hacerClausuraNonlocal`, `_clausuraNonlocal`)
#    garantizando bindings y sin colisiones con parámetros.
# 4) Desempaquetado en asignación (`_asignacionDesempaquetado`) y en llamadas
#    (`_argumentosPosicionalesLlamada`, `_argumentosKeywordLlamada`).
# 5) Captura del objeto excepción en `try/except` (`_clausulaExcept`).
# =============================================================================


# B.1 — Indexación, slicing y escritura por índice
def _slicing():
    return Nodo(
        "_slicing",
        [
            Nodo.Eleccion([_dato, _stop]),
            ":",
            Nodo.Eleccion([_dato, _stop]),
            Nodo.Eleccion([[":", Nodo.Eleccion([_dato, _stop])], _stop]),
        ],
    )


# CAMBIO (Contexto de variables en indexación, await, global, nonlocal,
# desempaquetado, except y asignación aumentada).
def _indexacion():
    return Nodo(
        "_indexacion",
        [
            Nodo.Eleccion([_usarVariable, _llamadaFuncion]),
            "[",
            Nodo.Eleccion([_dato, _slicing]),
            "]",
        ],
    )


def _asignacionIndice():
    return Nodo(
        "_asignacionIndice",
        [
            Nodo.Eleccion([_usarVariable, _llamadaFuncion]),
            "[",
            Nodo.Eleccion([_dato, _slicing]),
            "] = ",
            Nodo.Eleccion([_dato, _operacion]),
            "\n",
        ],
    )


# B.2 — Capturar resultado de `await` (solo se llama dentro de `async def`)
def _asignacionAwait():
    return Nodo(
        "_asignacionAwait",
        [
            _definirVariable,
            " = await ",
            Nodo.Eleccion(
                [
                    _llamadaFuncion,
                    _invocarMetodo,
                    _usarVariable,
                ]
            ),
            "\n",
        ],
    )


# B.3 — `global` (al inicio del cuerpo de función, sin chocar con parámetros)
# y `nonlocal` (clausura autocontenida con binding garantizado)
def _listaNombresGlobales():
    return Nodo(
        "_listaNombresGlobales",
        [
            Nodo.DefinirVariable(Nodo.NombreUnico(_variable)),
            Nodo.Eleccion([[", ", _listaNombresGlobales], _stop]),
        ],
    )


def _declaracionGlobal():
    return Nodo(
        "_declaracionGlobal",
        [
            "global ",
            _listaNombresGlobales,
            "\n",
        ],
    )


# CAMBIO (Árbol de nodos - sin nodos dinámicos inexistentes): `_hacerClausuraNonlocal`
# devuelve la lista de items directamente en lugar de un `Nodo("_clausuraNonlocal_c0")`
# inexistente como función global, de modo que sus hijos cuelgan de `_clausuraNonlocal`.
def _hacerClausuraNonlocal(nombre_celda: str) -> list:
    return [
        "def ",
        _definirVariable,
        "():\n",
        Nodo.ContextoVariables(
            Nodo.Tab(
                [
                    f"{nombre_celda} = ",
                    _dato,
                    "\n",
                    "def ",
                    _definirVariable,
                    "(",
                    Nodo.Eleccion(
                        [
                            Nodo.AmbitoNombres(
                                _parametrosCuerpo,
                                reservados=(nombre_celda,),
                            ),
                            _stop,
                        ]
                    ),
                    "):\n",
                    Nodo.ContextoVariables(
                        Nodo.Tab(
                            [
                                f"nonlocal {nombre_celda}\n",
                                Nodo.Eleccion([[_pass], [_codigoFuncion]]),
                            ]
                        )
                    ),
                    "\n",
                    "return ",
                    _usarVariable,
                    "\n",
                ]
            ),
            iniciales=(nombre_celda,),
        ),
        "\n",
    ]


def _clausuraNonlocal():
    return Nodo(
        "_clausuraNonlocal",
        [
            Nodo.Eleccion(
                [
                    _hacerClausuraNonlocal("c0"),
                    _hacerClausuraNonlocal("c1"),
                    _hacerClausuraNonlocal("c2"),
                    _hacerClausuraNonlocal("c3"),
                ]
            )
        ],
    )


# B.4 — Desempaquetado en asignación (`a, b = ...`, `a, *b, c = ...`)
# y desempaquetado en llamadas (`f(*args, **kwargs)`)
def _listaVariablesSinEstrella():
    return Nodo(
        "_listaVariablesSinEstrella",
        [
            _definirVariable,
            Nodo.Eleccion([[", ", _listaVariablesSinEstrella], _stop]),
        ],
    )


def _objetivoDesempaquetado():
    return Nodo(
        "_objetivoDesempaquetado",
        [
            Nodo.Eleccion(
                [
                    [_definirVariable, ", ", _listaVariablesSinEstrella],
                    ["*", _definirVariable, ", ", _listaVariablesSinEstrella],
                    [
                        _listaVariablesSinEstrella,
                        ", *",
                        _definirVariable,
                        Nodo.Eleccion([[", ", _listaVariablesSinEstrella], _stop]),
                    ],
                ]
            )
        ],
    )


def _asignacionDesempaquetado():
    return Nodo(
        "_asignacionDesempaquetado",
        [
            _objetivoDesempaquetado,
            " = ",
            Nodo.Eleccion([_dato, _operacion]),
            "\n",
        ],
    )


def _argumentosPosicionalesLlamada():
    return Nodo(
        "_argumentosPosicionalesLlamada",
        [
            Nodo.Eleccion([_dato, ["*", _dato]]),
            Nodo.Eleccion([[", ", _argumentosPosicionalesLlamada], _stop]),
        ],
    )


def _argumentosKeywordLlamada():
    return Nodo(
        "_argumentosKeywordLlamada",
        [
            Nodo.Eleccion(
                [
                    [Nodo.NombreUnico(_variable), "=", _dato],
                    ["**", _dato],
                ]
            ),
            Nodo.Eleccion([[", ", _argumentosKeywordLlamada], _stop]),
        ],
    )


# B.5 — Captura del objeto excepción (`except Exc as e:`)
def _clausulaExcept():
    return Nodo(
        "_clausulaExcept",
        [
            "except",
            Nodo.Eleccion(
                [
                    [
                        " ",
                        _palabraIdentificador,
                        Nodo.Eleccion([[" as ", _definirVariable], _stop]),
                    ],
                    _stop,
                ]
            ),
            ":\n",
        ],
    )


def _none():
    return Nodo("_none", ["None"])


def _elipsis():
    return Nodo("_elipsis", ["..."])


def _stop():
    return Nodo("_stop", [""])


# CAMBIO (Ampliación Bloque 2 - asignación aumentada): regla `_asignacionAumentada`
# y `_simboloAsignacionAumentada` para `+=`, `-=`, `*=`, `/=`, `//=`, `%=`.
def _simboloAsignacionAumentada():
    return Nodo(
        "_simboloAsignacionAumentada",
        [Nodo.Eleccion([" += ", " -= ", " *= ", " /= ", " //= ", " %= "])],
    )


def _asignacionAumentada():
    return Nodo(
        "_asignacionAumentada",
        [
            Nodo.Eleccion([_usarVariable, _indexacion]),
            _simboloAsignacionAumentada,
            Nodo.Eleccion([_dato, _operacion]),
            "\n",
        ],
    )
