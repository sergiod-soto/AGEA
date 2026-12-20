from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.elementos import Nodo


def _accesoRecurso():
    return Nodo(
        "_accesoRecurso",
        [
            Nodo.Eleccion(
                [
                    _accesoFichero,
                    _accesoInternet,
                ]
            )
        ],
    )


def _accesoFichero():
    return Nodo(
        "_accesoFichero",
        [
            Nodo.Eleccion(
                [
                    _leerFichero,
                    _escribirFichero,
                    _anadirFichero,
                    _leerEscribirFichero,
                ]
            )
        ],
    )


# CAMBIO (Punto 17 - rutas/URLs seguras y ámbito correcto):
# - Se añaden `_rutaLocal` y `_rutaWeb` para permitir tanto un literal entre
#   comillas dobles (`"..."`) como una `_variable` dinámica, evitando SyntaxError
#   por rutas/URLs sin comillas sin perder flexibilidad.
# - Se cambia `Nodo.Tab(_codigoFuncion)` por `Nodo.Tab(_codigo)` en los `with open`
#   porque `_capacidad` puede ejecutarse fuera de funciones (evita return/yield
#   fuera de función).
# - Se usan imports absolutos del paquete `Core...base_gramatica`.
def _rutaLocal():
    from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.base_gramatica import (
        _variable,
    )

    return Nodo(
        "_rutaLocal",
        [
            Nodo.Eleccion(
                [
                    ['"', _textoDirectorioLocal, '"'],
                    _variable,
                ]
            )
        ],
    )


def _rutaWeb():
    from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.base_gramatica import (
        _variable,
    )

    return Nodo(
        "_rutaWeb",
        [
            Nodo.Eleccion(
                [
                    ['"', _textoDirectorioWeb, '"'],
                    _variable,
                ]
            )
        ],
    )


def _leerFichero():
    from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.base_gramatica import (
        _codigo,
        _variable,
    )

    return Nodo(
        "_leerFichero",
        [
            "with open(",
            _rutaLocal,
            ", 'r') as ",
            _variable,
            ":\n",
            Nodo.Tab(_codigo),
            "\n",
        ],
    )


def _escribirFichero():
    from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.base_gramatica import (
        _codigo,
        _variable,
    )

    return Nodo(
        "_escribirFichero",
        [
            "with open(",
            _rutaLocal,
            ", 'w') as ",
            _variable,
            ":\n",
            Nodo.Tab(_codigo),
            "\n",
        ],
    )


def _anadirFichero():
    from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.base_gramatica import (
        _codigo,
        _variable,
    )

    return Nodo(
        "_anadirFichero",
        [
            "with open(",
            _rutaLocal,
            ", 'a') as ",
            _variable,
            ":\n",
            Nodo.Tab(_codigo),
            "\n",
        ],
    )


def _leerEscribirFichero():
    from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.base_gramatica import (
        _codigo,
        _variable,
    )

    return Nodo(
        "_leerEscribirFichero",
        [
            "with open(",
            _rutaLocal,
            ", 'r+') as ",
            _variable,
            ":\n",
            Nodo.Tab(_codigo),
            "\n",
        ],
    )


def _accesoInternet():
    return Nodo("_accesoInternet", [Nodo.Eleccion([_httpGet, _httpPost])])


def _httpGet():
    return Nodo("_httpGet", ["requests.get(", _rutaWeb, ")"])


def _httpPost():
    from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.base_gramatica import _dato

    return Nodo(
        "_httpPost", ["requests.post(", _rutaWeb, ", data=", _dato, ")"]
    )


def _textoDirectorios():
    return Nodo(
        "_textoDirectorios",
        [Nodo.Eleccion([_textoDirectorioLocal, _textoDirectorioWeb])],
    )


def _textoDirectorioLocal():
    return Nodo(
        "_textoDirectorioLocal",
        [
            Nodo.Eleccion(
                [
                    _textoDirectorioWindows,
                    _textoDirectorioLinux,
                    _textoDirectorioMac,
                ]
            )
        ],
    )


# CAMBIO (Punto 17 - categoría segura de texto para rutas): se sustituyen las
# listas con símbolos peligrosos (`"`, `'`, `\`, etc.) por `_simboloRutaSeguro`
# y se usan imports absolutos de `base_gramatica`, garantizando que las rutas
# dentro de comillas dobles nunca rompan el literal de Python.
def _simboloRutaSeguro():
    return Nodo(
        "_simboloRutaSeguro",
        [
            Nodo.Eleccion(
                [
                    "-",
                    "_",
                    ".",
                    " ",
                ]
            )
        ],
    )


def _textoDirectorioWindows():
    from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.base_gramatica import (
        _digito,
        _letra,
        _stop,
    )

    return Nodo(
        "_textoDirectorioWindows",
        [
            Nodo.Eleccion([_letra, _digito, _simboloRutaSeguro]),
            Nodo.Eleccion([["\\\\", _textoDirectorioWindows], _stop]),
        ],
    )


def _textoDirectorioLinux():
    from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.base_gramatica import (
        _digito,
        _letra,
        _stop,
    )

    return Nodo(
        "_textoDirectorioLinux",
        [
            Nodo.Eleccion([_letra, _digito, _simboloRutaSeguro]),
            Nodo.Eleccion([["/", _textoDirectorioLinux], _stop]),
        ],
    )


def _textoDirectorioMac():
    from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.base_gramatica import (
        _digito,
        _letra,
        _stop,
    )

    return Nodo(
        "_textoDirectorioMac",
        [
            Nodo.Eleccion([_letra, _digito, _simboloRutaSeguro]),
            Nodo.Eleccion([["/", _textoDirectorioMac], _stop]),
        ],
    )


def _textoDirectorioWeb():
    return Nodo("_textoDirectorioWeb", [Nodo.Eleccion([_urlWeb, _urlLocal])])


# CAMBIO (Punto 17 - URLs seguras e imports absolutos): se elimina "'" de
# `_simboloDirectorioExterno` y se actualizan los imports de `base_gramatica`
# a rutas absolutas del paquete.
def _urlWeb():
    from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.base_gramatica import _stop

    return Nodo(
        "_urlWeb",
        [
            Nodo.Eleccion(["http://", "https://"]),
            _textoDirectorioExterno,
            Nodo.Eleccion([[".", _textoDirectorioExterno], _stop]),
            Nodo.Eleccion([[".", _textoDirectorioExterno], _stop]),
            Nodo.Eleccion([["/", _directorioExternoRuta], _stop]),
            Nodo.Eleccion([["?", _directorioExternoParametros], _stop]),
        ],
    )


def _textoDirectorioExterno():
    from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.base_gramatica import (
        _digito,
        _letra,
        _stop,
    )

    return Nodo(
        "_textoDirectorioExterno",
        [
            Nodo.Eleccion([_letra, _digito, _simboloDirectorioExterno]),
            Nodo.Eleccion([_textoDirectorioExterno, _stop]),
        ],
    )


def _simboloDirectorioExterno():
    return Nodo(
        "_simboloDirectorioExterno",
        [
            Nodo.Eleccion(
                [
                    "-",
                    "_",
                    ".",
                    "~",
                    "%",
                    "+",
                    "=",
                    "&",
                    "@",
                    "!",
                    "$",
                ],
            )
        ],
    )


def _directorioExternoRuta():
    from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.base_gramatica import _stop

    return Nodo(
        "_directorioExternoRuta",
        [
            _textoDirectorioExterno,
            Nodo.Eleccion([["/", _directorioExternoRuta], _stop]),
        ],
    )


def _directorioExternoParametros():
    from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.base_gramatica import _stop

    return Nodo(
        "_directorioExternoParametros",
        [
            _textoDirectorioExterno,
            "=",
            _textoDirectorioExterno,
            Nodo.Eleccion([["&", _directorioExternoParametros], _stop]),
        ],
    )


def _urlLocal():
    from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.base_gramatica import _stop

    return Nodo(
        "_urlLocal",
        [
            Nodo.Eleccion(["http://", "https://"]),
            Nodo.Eleccion(["localhost", "127.0.0.1", "0.0.0.0", _ipLocal]),
            Nodo.Eleccion([[":", _puerto], _stop]),
            Nodo.Eleccion([["/", _directorioExternoRuta], _stop]),
        ],
    )


def _ipLocal():
    from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.base_gramatica import (
        _digito,
        _stop,
    )

    return Nodo(
        "_ipLocal",
        [
            _digito,
            Nodo.Eleccion([_digito, _stop]),
            Nodo.Eleccion([_digito, _stop]),
            ".",
            _digito,
            Nodo.Eleccion([_digito, _stop]),
            Nodo.Eleccion([_digito, _stop]),
            ".",
            _digito,
            Nodo.Eleccion([_digito, _stop]),
            Nodo.Eleccion([_digito, _stop]),
            ".",
            _digito,
            Nodo.Eleccion([_digito, _stop]),
            Nodo.Eleccion([_digito, _stop]),
        ],
    )


def _puerto():
    from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.base_gramatica import (
        _digito,
        _stop,
    )

    return Nodo(
        "_puerto",
        [
            _digito,
            Nodo.Eleccion([_digito, _stop]),
            Nodo.Eleccion([_digito, _stop]),
            Nodo.Eleccion([_digito, _stop]),
            Nodo.Eleccion([_digito, _stop]),
        ],
    )
