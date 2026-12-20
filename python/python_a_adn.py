# python_a_adn.py

"""
Compilador inverso (Python -> ADN) para AGEA.

Lee un script Python, analiza su AST y lo traduce a la secuencia de enteros de
5 bits compatible con `base_gramatica.py` + `PackedDNA`, verificando mediante
recompilación real (`_programa().compilar(genoma)`) que:
  1) El ADN se consume íntegro (0 sobrantes, 0 agotados).
  2) El Python recompilado desde el ADN es sintácticamente válido (`compile`).

Uso desde CLI (en la carpeta `python/`):
    python python_a_adn.py ruta/al/script.py
    python python_a_adn.py ruta/al/script.py -o bot.adn.bin --json bot.adn.json --mostrar-codigo
"""

from __future__ import annotations

import argparse
import ast
import json
import keyword
import re
import sys
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

# Asegurar que `python/` esté en sys.path al ejecutar desde cualquier directorio
_RAIZ_PYTHON = Path(__file__).resolve().parent
if str(_RAIZ_PYTHON) not in sys.path:
    sys.path.insert(0, str(_RAIZ_PYTHON))

from Core.Entities.Elementos.Simples.Bot.ADN.empaquetador import PackedDNA
<<<<<<< HEAD
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.epigenetica import (
=======
from Core.Entities.Elementos.Simples.Bot.ADN.epigenetica import (
>>>>>>> f2cfb429a01d856b5b2b72050950e56fdf5ea3cf
    NUM_CANALES,
    STATS_REGULABLES,
)
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE import base_gramatica as bg
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE import (
    epigenetica_gramatica as eg,
)
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.elementos import Genoma, Nodo


# =============================================================================
# CONSTANTES DE MAPEO DE CARACTERES Y BUILTINS
# =============================================================================

_VOCALES_MIN = ["a", "e", "i", "o", "u"]
_CONSONANTES_MIN = [
    "b", "c", "d", "f", "g", "h", "j", "k", "l", "m",
    "n", "p", "q", "r", "s", "t", "v", "w", "x", "y", "z",
]
_VOCALES_MAY = [c.upper() for c in _VOCALES_MIN]
_CONSONANTES_MAY = [c.upper() for c in _CONSONANTES_MIN]
_DIGITOS = [str(i) for i in range(10)]
_DIGITOS_NO_CERO = [str(i) for i in range(1, 10)]

_RE_IDENT_VALIDO = re.compile(r"^[A-Za-z][A-Za-z0-9]+$")
# CAMBIO (Ampliación Bloque 1): `_palabraString` ahora admite `_` y espacio.
_RE_PALABRA_STRING = re.compile(r"^[A-Za-z0-9_ ]+$")

# Mapa de builtins soportados por `_builtin` en base_gramatica.py:
# nombre -> (sub_categoria_1, sub_categoria_2_o_None, prefijo_emision)
_BUILTINS_CON_ARGS: dict[str, tuple[Callable, Callable, str]] = {
    # Conversión
    "int": (bg._builtinConversion, bg._builtinConversionNumerico, "int("),
    "float": (bg._builtinConversion, bg._builtinConversionNumerico, "float("),
    "complex": (bg._builtinConversion, bg._builtinConversionNumerico, "complex("),
    "bool": (bg._builtinConversion, bg._builtinConversionNumerico, "bool("),
    "list": (bg._builtinConversion, bg._builtinConversionSecuencia, "list("),
    "tuple": (bg._builtinConversion, bg._builtinConversionSecuencia, "tuple("),
    "set": (bg._builtinConversion, bg._builtinConversionSecuencia, "set("),
    "frozenset": (bg._builtinConversion, bg._builtinConversionSecuencia, "frozenset("),
    "dict": (bg._builtinConversion, bg._builtinConversionSecuencia, "dict("),
    "bytes": (bg._builtinConversion, bg._builtinConversionSecuencia, "bytes("),
    "bytearray": (bg._builtinConversion, bg._builtinConversionSecuencia, "bytearray("),
    "str": (bg._builtinConversion, bg._builtinConversionTexto, "str("),
    "repr": (bg._builtinConversion, bg._builtinConversionTexto, "repr("),
    "ascii": (bg._builtinConversion, bg._builtinConversionTexto, "ascii("),
    "chr": (bg._builtinConversion, bg._builtinConversionTexto, "chr("),
    "ord": (bg._builtinConversion, bg._builtinConversionTexto, "ord("),
    "hex": (bg._builtinConversion, bg._builtinConversionTexto, "hex("),
    "oct": (bg._builtinConversion, bg._builtinConversionTexto, "oct("),
    "bin": (bg._builtinConversion, bg._builtinConversionTexto, "bin("),
    # Matemáticas
    "abs": (bg._builtinMatematicas, bg._builtinMatematicasBasicas, "abs("),
    "round": (bg._builtinMatematicas, bg._builtinMatematicasBasicas, "round("),
    "min": (bg._builtinMatematicas, bg._builtinMatematicasBasicas, "min("),
    "max": (bg._builtinMatematicas, bg._builtinMatematicasBasicas, "max("),
    "sum": (bg._builtinMatematicas, bg._builtinMatematicasBasicas, "sum("),
    "pow": (bg._builtinMatematicas, bg._builtinMatematicasBasicas, "pow("),
    "divmod": (bg._builtinMatematicas, bg._builtinMatematicasBasicas, "divmod("),
    "hash": (bg._builtinMatematicas, bg._builtinMatematicasAvanzadas, "hash("),
    "id": (bg._builtinMatematicas, bg._builtinMatematicasAvanzadas, "id("),
    # Iteración
    "range": (bg._builtinIteracion, bg._builtinIteracionBasica, "range("),
    "enumerate": (bg._builtinIteracion, bg._builtinIteracionBasica, "enumerate("),
    "zip": (bg._builtinIteracion, bg._builtinIteracionBasica, "zip("),
    "reversed": (bg._builtinIteracion, bg._builtinIteracionBasica, "reversed("),
    "sorted": (bg._builtinIteracion, bg._builtinIteracionBasica, "sorted("),
    "iter": (bg._builtinIteracion, bg._builtinIteracionBasica, "iter("),
    "next": (bg._builtinIteracion, bg._builtinIteracionBasica, "next("),
    "map": (bg._builtinIteracion, bg._builtinIteracionFuncional, "map("),
    "filter": (bg._builtinIteracion, bg._builtinIteracionFuncional, "filter("),
    "reduce": (bg._builtinIteracion, bg._builtinIteracionFuncional, "reduce("),
    # Inspección
    "type": (bg._builtinInspeccion, bg._builtinInspeccionTipos, "type("),
    "isinstance": (bg._builtinInspeccion, bg._builtinInspeccionTipos, "isinstance("),
    "issubclass": (bg._builtinInspeccion, bg._builtinInspeccionTipos, "issubclass("),
    "callable": (bg._builtinInspeccion, bg._builtinInspeccionTipos, "callable("),
    "hasattr": (bg._builtinInspeccion, bg._builtinInspeccionAtributos, "hasattr("),
    "getattr": (bg._builtinInspeccion, bg._builtinInspeccionAtributos, "getattr("),
    "setattr": (bg._builtinInspeccion, bg._builtinInspeccionAtributos, "setattr("),
    "delattr": (bg._builtinInspeccion, bg._builtinInspeccionAtributos, "delattr("),
    "dir": (bg._builtinInspeccion, bg._builtinInspeccionAtributos, "dir("),
    "vars": (bg._builtinInspeccion, bg._builtinInspeccionAtributos, "vars("),
    # IO
    "print": (bg._builtinIO, bg._builtinIOTexto, "print("),
    "input": (bg._builtinIO, bg._builtinIOTexto, "input("),
    "format": (bg._builtinIO, bg._builtinIOTexto, "format("),
    "open": (bg._builtinIO, bg._builtinIOFichero, "open("),
    # Otros
    "len": (bg._builtinOtros, bg._builtinOtrosUtilidad, "len("),
    "all": (bg._builtinOtros, bg._builtinOtrosUtilidad, "all("),
    "any": (bg._builtinOtros, bg._builtinOtrosUtilidad, "any("),
    "slice": (bg._builtinOtros, bg._builtinOtrosUtilidad, "slice("),
    "super": (bg._builtinOtros, bg._builtinOtrosUtilidad, "super("),
    "object": (bg._builtinOtros, bg._builtinOtrosUtilidad, "object("),
    "staticmethod": (bg._builtinOtros, bg._builtinOtrosUtilidad, "staticmethod("),
    "classmethod": (bg._builtinOtros, bg._builtinOtrosUtilidad, "classmethod("),
    "property": (bg._builtinOtros, bg._builtinOtrosUtilidad, "property("),
    "eval": (bg._builtinOtros, bg._builtinOtrosEjecucion, "eval("),
    "exec": (bg._builtinOtros, bg._builtinOtrosEjecucion, "exec("),
    "compile": (bg._builtinOtros, bg._builtinOtrosEjecucion, "compile("),
    "__import__": (bg._builtinOtros, bg._builtinOtrosEjecucion, "__import__("),
}

_BUILTIN_TIPOS = {
    "int", "float", "str", "bool", "list", "dict",
    "tuple", "set", "complex", "bytes", "bytearray", "frozenset",
}

_METODOS_ESPECIALES_SELF = {
    "__str__", "__repr__", "__len__", "__iter__", "__next__", "__hash__", "__bool__",
}
_METODOS_ESPECIALES_SELF_OTHER = {
    "__eq__", "__ne__", "__lt__", "__gt__", "__le__", "__ge__",
    "__add__", "__sub__", "__mul__", "__truediv__", "__mod__", "__pow__",
}
_METODOS_ESPECIALES_SELF_KEY = {"__getitem__", "__delitem__", "__contains__"}


class ConversionError(Exception):
    """Error al traducir una construcción de Python a ADN."""


@dataclass
class ResultadoConversion:
    adn: list[int]
    codigo_recompilado: str
    imports: str
    avisos: list[str] = field(default_factory=list)
    renombrados: dict[str, str] = field(default_factory=dict)
    packed_dna: Optional[PackedDNA] = None


# =============================================================================
# UTILIDAD DE INTROSPECCIÓN DINÁMICA DE `Nodo.Eleccion`
# =============================================================================


class _IndiceGramatica:
    """Consulta dinámicamente los índices reales de cada `Nodo.Eleccion`."""

    def __init__(self):
        self._cache: dict[Callable, list[Nodo.Eleccion]] = {}

    def elecciones(self, nodo_fn: Callable) -> list[Nodo.Eleccion]:
        if nodo_fn not in self._cache:
            nodo = nodo_fn()
            encontradas: list[Nodo.Eleccion] = []

            def _rec(item):
                if isinstance(item, Nodo.Eleccion):
                    encontradas.append(item)
                # CAMBIO (ContextoVariables / ContextoFlujo / RegistrarFirma): incluir
                # todas las primitivas contenedoras para localizar `Eleccion` dentro de ellas.
                elif isinstance(
                    item,
                    (
                        Nodo,
                        Nodo.Tab,
                        Nodo.AmbitoNombres,
                        Nodo.IdentificadorSeguro,
                        Nodo.ContextoVariables,
                        Nodo.RegistrarFirma,
                        Nodo.ContextoFlujo,
                        Nodo.RequiereFlujo,
                    ),
                ):
                    for sub in item.items:
                        _rec(sub)
                elif isinstance(item, (Nodo.NombreUnico, Nodo.DefinirVariable)):
                    _rec(item.item)
                elif isinstance(item, list):
                    for sub in item:
                        _rec(sub)

            _rec(nodo)
            self._cache[nodo_fn] = encontradas
        return self._cache[nodo_fn]

    def indice(self, nodo_fn: Callable, objetivo: Any, num_eleccion: int = 0) -> int:
        eleccion = self.elecciones(nodo_fn)[num_eleccion]
        for idx, op in enumerate(eleccion.opciones):
            if op == objetivo:
                return idx
        raise ConversionError(
            f"Opción {objetivo!r} no encontrada en {nodo_fn.__name__} "
            f"(elección #{num_eleccion}: {eleccion.opciones!r})"
        )

    def indice_por_prefijo(
        self, nodo_fn: Callable, prefijo: str, num_eleccion: int = 0
    ) -> int:
        eleccion = self.elecciones(nodo_fn)[num_eleccion]
        for idx, op in enumerate(eleccion.opciones):
            if isinstance(op, str) and op == prefijo:
                return idx
            if isinstance(op, list) and op and op[0] == prefijo:
                return idx
        raise ConversionError(
            f"Prefijo {prefijo!r} no encontrado en {nodo_fn.__name__}"
        )


# =============================================================================
# CODIFICADOR AST PYTHON -> SECUENCIA DE ENTEROS DE 5 BITS (ADN)
# =============================================================================


class CodificadorADN:
    """Traduce un `ast.Module` a la lista de elecciones de `base_gramatica.py`."""

    def __init__(self):
        self._idx = _IndiceGramatica()
        self.adn: list[int] = []
        self.avisos: list[str] = []
        self.renombrados: dict[str, str] = {}
        self._nombres_ocupados: set[str] = set()
        self._contador_tmp: int = 0
        # CAMBIO (ContextoVariables): simula la pila de `PaginaContexto` durante la emisión.
        self._ctx_actual: Optional[Nodo.PaginaContexto] = None

    def _emit(self, valor: int) -> None:
        if not (0 <= valor < 32):
            raise ConversionError(f"Valor ADN fuera de rango de 5 bits: {valor}")
        self.adn.append(valor)

    def _elegir(self, nodo_fn: Callable, objetivo: Any, num_eleccion: int = 0) -> None:
        self._emit(self._idx.indice(nodo_fn, objetivo, num_eleccion))

    def _elegir_prefijo(
        self, nodo_fn: Callable, prefijo: str, num_eleccion: int = 0
    ) -> None:
        self._emit(self._idx.indice_por_prefijo(nodo_fn, prefijo, num_eleccion))

    def _nuevo_tmp(self, base: str = "tmp") -> str:
        self._contador_tmp += 1
        return f"{base}{self._contador_tmp}"

    # -------------------------------------------------------------------------
    # IDENTIFICADORES Y CARACTERES
    # -------------------------------------------------------------------------

    def _normalizar_identificador(self, nombre: str) -> str:
        """
        Garantiza que el nombre sea expresable por `_variable` (`[A-Za-z][A-Za-z0-9]+`)
        sin chocar con keywords de Python. Renombra de forma determinista y consistente
        variables de 1 carácter o con guiones bajos.
        """
        if nombre in ("self", "cls"):
            return nombre
        if nombre in self.renombrados:
            return self.renombrados[nombre]

        if _RE_IDENT_VALIDO.match(nombre) and not keyword.iskeyword(nombre):
            self._nombres_ocupados.add(nombre)
            return nombre

        # Construir nombre limpio alfanumérico >= 2 caracteres empezando por letra
        limpio = re.sub(r"[^A-Za-z0-9]", "", nombre)
        if not limpio or not limpio[0].isalpha():
            limpio = "v" + limpio
        if len(limpio) < 2:
            limpio = limpio + "0"
        if keyword.iskeyword(limpio):
            limpio = limpio + "0"

        candidato = limpio
        suf = 1
        while candidato in self._nombres_ocupados or keyword.iskeyword(candidato):
            candidato = f"{limpio}{suf}"
            suf += 1

        self.renombrados[nombre] = candidato
        self._nombres_ocupados.add(candidato)
        return candidato

    def _emit_letra(self, ch: str) -> None:
        if ch in _VOCALES_MIN:
            self._emit(0)  # _vocal
            self._emit(0)  # _vocal_minuscula
            self._emit(_VOCALES_MIN.index(ch))
        elif ch in _VOCALES_MAY:
            self._emit(0)  # _vocal
            self._emit(1)  # _vocal_mayuscula
            self._emit(_VOCALES_MAY.index(ch))
        elif ch in _CONSONANTES_MIN:
            self._emit(1)  # _consonante
            self._emit(0)  # _consonante_minuscula
            self._emit(_CONSONANTES_MIN.index(ch))
        elif ch in _CONSONANTES_MAY:
            self._emit(1)  # _consonante
            self._emit(1)  # _consonante_mayuscula
            self._emit(_CONSONANTES_MAY.index(ch))
        else:
            raise ConversionError(f"Carácter no válido como letra ASCII: {ch!r}")

    def _emit_digito(self, ch: str) -> None:
        self._emit(_DIGITOS.index(ch))

    def _emit_texto_letras_numeros(self, texto: str) -> None:
        for i, ch in enumerate(texto):
            if ch.isalpha():
                self._emit(0)  # _letra
                self._emit_letra(ch)
            elif ch.isdigit():
                self._emit(1)  # _digito
                self._emit_digito(ch)
            else:
                raise ConversionError(f"Carácter no alfanumérico: {ch!r}")
            self._emit(0 if i < len(texto) - 1 else 1)  # continuar / _stop

    def _emit_texto_letras(self, texto: str) -> None:
        for i, ch in enumerate(texto):
            self._emit_letra(ch)
            self._emit(0 if i < len(texto) - 1 else 1)

    # CAMBIO (Ampliación Bloque 1): soporta `_` (índice 2) y `" "` (índice 3) en `_palabraString`.
    def _emit_palabra_string(self, texto: str) -> None:
        for i, ch in enumerate(texto):
            if ch.isalpha():
                self._emit(0)
                self._emit_letra(ch)
            elif ch.isdigit():
                self._emit(1)
                self._emit_digito(ch)
            elif ch == "_":
                self._emit(2)
            elif ch == " ":
                self._emit(3)
            else:
                raise ConversionError(f"Carácter no válido en _palabraString: {ch!r}")
            self._emit(0 if i < len(texto) - 1 else 1)

    def _emit_variable(self, nombre: str, normalizar: bool = True) -> None:
        nom = self._normalizar_identificador(nombre) if normalizar else nombre
        if not _RE_IDENT_VALIDO.match(nom):
            nom = self._normalizar_identificador(nom)
        self._emit_letra(nom[0])
        self._emit_texto_letras_numeros(nom[1:])

    def _emit_palabra_identificador(self, nombre: str) -> None:
        self._emit_variable(nombre)

    # CAMBIO (ContextoVariables / PaginaContexto): helpers para abrir contextos,
    # registrar variables definidas y emitir `(pagina, slot)` en `UsarVariable`.
    @contextmanager
    def _en_contexto(self, iniciales: tuple[str, ...] = ()):
        anterior = self._ctx_actual
        self._ctx_actual = Nodo.PaginaContexto(padre=anterior, iniciales=iniciales)
        try:
            yield self._ctx_actual
        finally:
            self._ctx_actual = anterior

    def _nombre_definido_real(self, nombre: str, normalizar: bool = True) -> str:
        nom = self._normalizar_identificador(nombre) if normalizar else nombre
        if not _RE_IDENT_VALIDO.match(nom):
            nom = self._normalizar_identificador(nom)
        if nom in Nodo._NOMBRES_PROTEGIDOS_DEF:
            nom = f"{nom}_"
        return nom

    # CAMBIO (Categorización de símbolos): acepta `categoria` ("dato"|"funcion"|"clase").
    def _definir_variable(
        self, nombre: str, normalizar: bool = True, categoria: str = "dato"
    ) -> str:
        nom = self._nombre_definido_real(nombre, normalizar=normalizar)
        self._emit_variable(nom, normalizar=False)
        if self._ctx_actual is not None:
            self._ctx_actual.registrar(nom, categoria=categoria)
        return nom

    def _buscar_par_variable(self, nombre: str) -> Optional[tuple[int, int]]:
        nom = self._nombre_definido_real(nombre, normalizar=True)
        # También buscar el nombre sin sufijo `_` por si fue registrado con `iniciales`
        candidatos_nom = (nom, nombre)
        actual = self._ctx_actual
        ancestros: list[Nodo.PaginaContexto] = []
        while actual is not None:
            for cand in candidatos_nom:
                if cand in actual._ubicaciones:
                    p_idx, s_idx = actual._ubicaciones[cand]
                    # Verificar que ningún contexto más cercano sombree esa ranura `(p_idx, s_idx)`
                    sombreado = any(
                        s_idx < len(desc.paginas[p_idx]) for desc in ancestros
                    )
                    if not sombreado:
                        return (p_idx, s_idx)
            ancestros.append(actual)
            actual = actual.padre
        return None

    def _usar_variable(self, nombre: str) -> None:
        par = self._buscar_par_variable(nombre)
        if par is None:
            raise ConversionError(
                f"Variable {nombre!r} no disponible (o sombreada) en el PaginaContexto actual"
            )
        self._emit(par[0])
        self._emit(par[1])

    # -------------------------------------------------------------------------
    # NÚMEROS Y STRINGS
    # -------------------------------------------------------------------------

    def _emit_resto_integer(self, digitos: str) -> None:
        for i, ch in enumerate(digitos):
            self._emit_digito(ch)
            self._emit(0 if i < len(digitos) - 1 else 1)

    def _emit_integer_no_negativo(self, valor: int) -> None:
        if valor == 0:
            self._emit(0)  # "0"
            return
        s = str(valor)
        self._emit(1)  # [_digitoNoCero, (_restoInteger | _stop)]
        self._emit(_DIGITOS_NO_CERO.index(s[0]))
        if len(s) > 1:
            self._emit(0)  # _restoInteger
            self._emit_resto_integer(s[1:])
        else:
            self._emit(1)  # _stop

    def _emit_double_no_negativo(self, valor: float) -> None:
        s = f"{valor:.12f}".rstrip("0")
        if s.endswith("."):
            s += "0"
        parte_ent, parte_dec = s.split(".")
        self._emit_integer_no_negativo(int(parte_ent))
        self._emit_resto_integer(parte_dec)

    def _emit_numero(self, valor: int | float | complex) -> None:
        if isinstance(valor, complex):
            self._emit(0)  # _positivo (envoltura de _numero)
            self._emit(2)  # _complex
            for comp in (valor.real, valor.imag):
                neg = comp < 0
                self._emit(1 if neg else 0)
                mag = abs(comp)
                if float(mag).is_integer():
                    self._emit(0)  # _integer
                    self._emit_integer_no_negativo(int(mag))
                else:
                    self._emit(1)  # _double
                    self._emit_double_no_negativo(float(mag))
            return

        neg = valor < 0
        self._emit(1 if neg else 0)  # _positivo / _negativo
        mag = abs(valor)
        if isinstance(valor, int):
            self._emit(0)  # _integer
            self._emit_integer_no_negativo(int(mag))
        else:
            self._emit(1)  # _double
            self._emit_double_no_negativo(float(mag))

    def _emit_string_literal(self, texto: str) -> None:
        """Emite `_string` para texto `[A-Za-z0-9]+`."""
        self._elegir(bg._string, bg._stringNormal)
        self._emit_palabra_string(texto)

    def _construir_expr_string_general(self, texto: str) -> ast.expr:
        """
        Convierte cualquier string (vacío o con espacios/puntuación/Unicode) en
        una expresión Python equivalente usando solo literales `[A-Za-z0-9]+`,
        `chr(ord)` y slicing `"a"[1:]`.
        """
        if texto == "":
            return ast.Subscript(
                value=ast.Constant("a"),
                slice=ast.Slice(lower=ast.Constant(1), upper=None, step=None),
                ctx=ast.Load(),
            )

        partes: list[ast.expr] = []
        buf: list[str] = []
        for ch in texto:
            if ch.isascii() and (ch.isalnum() or ch in ("_", " ")):
                buf.append(ch)
            else:
                if buf:
                    partes.append(ast.Constant("".join(buf)))
                    buf.clear()
                partes.append(
                    ast.Call(
                        func=ast.Name(id="chr", ctx=ast.Load()),
                        args=[ast.Constant(ord(ch))],
                        keywords=[],
                    )
                )
        if buf:
            partes.append(ast.Constant("".join(buf)))

        expr = partes[0]
        for p in partes[1:]:
            expr = ast.BinOp(left=expr, op=ast.Add(), right=p)
        return expr

    # -------------------------------------------------------------------------
    # PROGRAMA COMPLETO (`_programa` = `_funciones` + `_codigo`)
    # -------------------------------------------------------------------------

    # CAMBIO (`_programa` unificado en `_codigo`): `base_gramatica._programa` ya no
    # tiene bloque `_funciones` separado; emite todo el módulo en `_codigo` en orden.
    def codificar_modulo(self, modulo: ast.Module) -> list[int]:
        sentencias: list[ast.stmt] = []

        # CAMBIO (codificar_modulo): se omite `epi = Epigenoma()` top-level porque
        # `_codigoInyectado` ya inyecta `epi` (basal o heredado de la madre).
        for stmt in modulo.body:
            if isinstance(stmt, (ast.Import, ast.ImportFrom)):
                nombres = ", ".join(a.name for a in stmt.names)
                self.avisos.append(
                    f"Import omitido en ADN (gestionado por inyeccion/librerias): {nombres}"
                )
                continue
            if (
                isinstance(stmt, ast.Assign)
                and len(stmt.targets) == 1
                and isinstance(stmt.targets[0], ast.Name)
                and stmt.targets[0].id == "epi"
                and isinstance(stmt.value, ast.Call)
                and isinstance(stmt.value.func, ast.Name)
                and stmt.value.func.id == "Epigenoma"
            ):
                continue
            sentencias.append(stmt)

        # `_codigo` exige al menos 1 sentencia
        if not sentencias:
            self.avisos.append(
                "El script no tiene código top-level: se añade comentario bloque en _codigo."
            )
            sentencias.append(ast.Expr(value=ast.Constant("fin")))

        # CAMBIO (ContextoVariables): abre el contexto raíz `_programa` con `iniciales=("epi",)`.
        with self._en_contexto(iniciales=("epi",)):
            self._emit_bloque_sentencias(sentencias, contexto="codigo")
        return list(self.adn)

    def _emit_funciones(self, funcs: list[ast.stmt]) -> None:
        for i, fn in enumerate(funcs):
            self._emit_funcion(fn)
            self._emit(0 if i < len(funcs) - 1 else 1)  # continuar / _stop

    def _emit_funcion(self, node: ast.stmt) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            self._elegir(bg._funcion, bg._declaracionFuncion)
            self._emit_declaracion_funcion(node)
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            self._elegir(bg._funcion, bg._llamadaFuncion)
            self._emit_llamada_funcion(node.value)
        else:
            raise ConversionError(f"Nodo no válido en _funcion: {type(node).__name__}")

    # -------------------------------------------------------------------------
    # DECLARACIONES DE FUNCIONES, MÉTODOS Y CLASES
    # -------------------------------------------------------------------------

    def _contiene_yield(self, body: list[ast.stmt]) -> bool:
        for stmt in body:
            for sub in ast.walk(stmt):
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    if sub is not stmt:
                        continue
                if isinstance(sub, (ast.Yield, ast.YieldFrom)):
                    return True
        return False

    def _extraer_globales_iniciales(
        self, body: list[ast.stmt]
    ) -> tuple[list[str], list[ast.stmt]]:
        globales: list[str] = []
        resto: list[ast.stmt] = []
        al_inicio = True
        for st in body:
            if al_inicio and isinstance(st, ast.Global):
                globales.extend(st.names)
            else:
                al_inicio = False
                if isinstance(st, ast.Global):
                    self.avisos.append(
                        f"`global {', '.join(st.names)}` movido al principio del cuerpo de la función."
                    )
                    globales.extend(st.names)
                else:
                    resto.append(st)
        return globales, resto

    def _emit_declaracion_global_opcional(self, globales: list[str]) -> None:
        if not globales:
            self._emit(1)  # _stop
            return
        self._emit(0)  # _declaracionGlobal
        # CAMBIO (Categorización en `global`): hereda la categoría del padre si el símbolo ya existe.
        for i, nombre in enumerate(globales):
            cat = "dato"
            if self._ctx_actual is not None and self._ctx_actual.padre is not None:
                cat = self._ctx_actual.padre.categoria_de(self._nombre_definido_real(nombre))
            self._definir_variable(nombre, categoria=cat)
            self._emit(0 if i < len(globales) - 1 else 1)

    def _tiene_return_anidado(self, stmts: list[ast.stmt]) -> bool:
        """Detecta si hay algún `return` dentro de `if`/`for`/`while`/`try`/`with`/`match`."""
        for st in stmts:
            if isinstance(st, (ast.If, ast.For, ast.While, ast.Try, ast.With, ast.Match, ast.AsyncFor, ast.AsyncWith)):
                if self._contiene_return_sin_descender_defs(st):
                    return True
        return False

    def _contiene_return_sin_descender_defs(self, node: ast.AST) -> bool:
        if isinstance(node, ast.Return):
            return True
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                continue
            if self._contiene_return_sin_descender_defs(child):
                return True
        return False

    def _reescribir_returns_a_salida_unica(
        self, body: list[ast.stmt]
    ) -> list[ast.stmt]:
        """
        Transforma una función con `return` dentro de `if`/`for`/`while`/`try`/`with`
        a forma de salida única (un solo `return` al final de `_codigoFuncion`),
        garantizando 100% equivalencia en runtime sin romper `_codigo` de la gramática.
        """
        if not self._tiene_return_anidado(body):
            return body

        flag = self._nuevo_tmp("retf")
        val = self._nuevo_tmp("retv")

        def _tx_bloque(stmts: list[ast.stmt]) -> list[ast.stmt]:
            out: list[ast.stmt] = []
            for st in stmts:
                if isinstance(st, ast.Return):
                    out.append(
                        ast.If(
                            test=ast.UnaryOp(
                                op=ast.Not(),
                                operand=ast.Name(id=flag, ctx=ast.Load()),
                            ),
                            body=[
                                ast.Assign(
                                    targets=[ast.Name(id=val, ctx=ast.Store())],
                                    value=st.value
                                    if st.value is not None
                                    else ast.Constant(None),
                                ),
                                ast.Assign(
                                    targets=[ast.Name(id=flag, ctx=ast.Store())],
                                    value=ast.Constant(True),
                                ),
                            ],
                            orelse=[],
                        )
                    )
                elif isinstance(st, ast.If):
                    nuevo_if = ast.If(
                        test=st.test,
                        body=_tx_bloque(st.body),
                        orelse=_tx_bloque(st.orelse),
                    )
                    out.append(
                        ast.If(
                            test=ast.UnaryOp(op=ast.Not(), operand=ast.Name(id=flag, ctx=ast.Load())),
                            body=[nuevo_if],
                            orelse=[],
                        )
                    )
                elif isinstance(st, ast.For):
                    nuevo_for = ast.For(
                        target=st.target,
                        iter=st.iter,
                        body=[
                            ast.If(
                                test=ast.UnaryOp(op=ast.Not(), operand=ast.Name(id=flag, ctx=ast.Load())),
                                body=_tx_bloque(st.body),
                                orelse=[],
                            )
                        ],
                        orelse=_tx_bloque(st.orelse),
                    )
                    out.append(
                        ast.If(
                            test=ast.UnaryOp(op=ast.Not(), operand=ast.Name(id=flag, ctx=ast.Load())),
                            body=[nuevo_for],
                            orelse=[],
                        )
                    )
                elif isinstance(st, ast.While):
                    nuevo_while = ast.While(
                        test=ast.BoolOp(
                            op=ast.And(),
                            values=[
                                ast.UnaryOp(op=ast.Not(), operand=ast.Name(id=flag, ctx=ast.Load())),
                                st.test,
                            ],
                        ),
                        body=_tx_bloque(st.body),
                        orelse=_tx_bloque(st.orelse),
                    )
                    out.append(nuevo_while)
                elif isinstance(st, ast.Try):
                    nuevo_try = ast.Try(
                        body=_tx_bloque(st.body),
                        handlers=[
                            ast.ExceptHandler(type=h.type, name=h.name, body=_tx_bloque(h.body))
                            for h in st.handlers
                        ],
                        orelse=_tx_bloque(st.orelse),
                        finalbody=_tx_bloque(st.finalbody),
                    )
                    out.append(
                        ast.If(
                            test=ast.UnaryOp(op=ast.Not(), operand=ast.Name(id=flag, ctx=ast.Load())),
                            body=[nuevo_try],
                            orelse=[],
                        )
                    )
                elif isinstance(st, ast.With):
                    nuevo_with = ast.With(items=st.items, body=_tx_bloque(st.body))
                    out.append(
                        ast.If(
                            test=ast.UnaryOp(op=ast.Not(), operand=ast.Name(id=flag, ctx=ast.Load())),
                            body=[nuevo_with],
                            orelse=[],
                        )
                    )
                else:
                    out.append(
                        ast.If(
                            test=ast.UnaryOp(op=ast.Not(), operand=ast.Name(id=flag, ctx=ast.Load())),
                            body=[st],
                            orelse=[],
                        )
                    )
            return out

        nuevo_cuerpo: list[ast.stmt] = [
            ast.Assign(targets=[ast.Name(id=flag, ctx=ast.Store())], value=ast.Constant(False)),
            ast.Assign(targets=[ast.Name(id=val, ctx=ast.Store())], value=ast.Constant(None)),
            *_tx_bloque(body),
            ast.Return(value=ast.Name(id=val, ctx=ast.Load())),
        ]
        return nuevo_cuerpo

    # CAMBIO (ContextoVariables en funciones): registra `fn.name` en el padre
    # y abre el `PaginaContexto` de la función. Si una función lee globales aún
    # no definidos en `_funciones` (p. ej. definidos luego en `_codigo` de `seed.py`),
    # los declara en `global` para que existan en el `PaginaContexto` de la función.
    def _nombres_libres_sin_definir(
        self, stmts: list[ast.stmt], globales_ya: list[str], args: ast.arguments
    ) -> list[str]:
        locales = {self._nombre_definido_real(g) for g in globales_ya}
        for a in list(args.posonlyargs) + list(args.args) + list(args.kwonlyargs):
            locales.add(self._nombre_definido_real(a.arg))
        if args.vararg:
            locales.add(self._nombre_definido_real(args.vararg.arg))
        if args.kwarg:
            locales.add(self._nombre_definido_real(args.kwarg.arg))

        # Recolectar asignaciones/targets locales antes de buscar lecturas libres
        for st in stmts:
            for sub in ast.walk(st):
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
                    locales.add(self._nombre_definido_real(sub.id))
                elif isinstance(sub, ast.ExceptHandler) and sub.name:
                    locales.add(self._nombre_definido_real(sub.name))

        # CAMBIO (Contextos de variables): en funciones top-level, cualquier nombre libre
        # externo (no local ni builtin) se declara en `global` si no existe o puede quedar
        # sombreado por parámetros/variables locales en el `PaginaContexto` hijo.
        es_toplevel = self._ctx_actual is not None and self._ctx_actual.padre is None
        faltantes: list[str] = []
        vistos: set[str] = set()
        for st in stmts:
            for sub in ast.walk(st):
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Load):
                    if sub.id in _BUILTIN_TIPOS or sub.id in _BUILTINS_CON_ARGS or sub.id in ("epi", "True", "False", "None"):
                        continue
                    nom = self._nombre_definido_real(sub.id)
                    if nom in locales or nom in vistos:
                        continue
                    if es_toplevel or self._buscar_par_variable(sub.id) is None:
                        vistos.add(nom)
                        faltantes.append(sub.id)
        return faltantes

    def _emit_declaracion_funcion(self, fn: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        globales, resto = self._extraer_globales_iniciales(fn.body)
        es_async = isinstance(fn, ast.AsyncFunctionDef)
        es_gen = (not es_async) and self._contiene_yield(resto)
        if not es_gen:
            resto = self._reescribir_returns_a_salida_unica(resto)

        if es_async:
            self._elegir(bg._declaracionFuncion, bg._declaracionFuncionAsincrona)
        elif es_gen:
            self._elegir(bg._declaracionFuncion, bg._declaracionFuncionGeneradora)
        else:
            self._elegir(bg._declaracionFuncion, bg._declaracionFuncionNormal)

        # CAMBIO (Categorización de símbolos): registra la función con `categoria="funcion"`.
        self._definir_variable(fn.name, categoria="funcion")
        faltantes = self._nombres_libres_sin_definir(resto, globales, fn.args)
        for f_nom in faltantes:
            if f_nom not in globales:
                globales.append(f_nom)

        with self._en_contexto():
            self._emit_parametros_cuerpo(fn.args)
            self._emit_declaracion_global_opcional(globales)

            if es_gen:
                self._emit_bloque_sentencias(resto or [ast.Pass()], contexto="generador")
            elif es_async:
                if len(resto) == 1 and isinstance(resto[0], ast.Pass):
                    self._emit(0)  # [_pass]
                    self._emit(0)  # "pass"
                else:
                    self._emit(1)  # [_codigoFuncionAsincrona]
                    self._emit_bloque_sentencias(resto or [ast.Pass()], contexto="async")
            else:
                if len(resto) == 1 and isinstance(resto[0], ast.Pass):
                    self._emit(0)  # [_pass]
                    self._emit(0)  # "pass"
                else:
                    self._emit(1)  # [_codigoFuncion]
                    self._emit_bloque_sentencias(resto or [ast.Pass()], contexto="funcion")

    def _emit_parametros_cuerpo(
        self, args: ast.arguments, omitir_primero: bool = False
    ) -> None:
        """
        Emite `_parametrosCuerpo` (siempre >= 1 parámetro).
        Si la función Python tiene 0 parámetros, sintetiza `*args0` (que acepta 0 args).
        """
        pos_todos = list(args.posonlyargs) + list(args.args)
        if omitir_primero and pos_todos:
            pos_todos = pos_todos[1:]

        n_defaults = len(args.defaults)
        n_sin_default = len(pos_todos) - n_defaults
        sin_default = pos_todos[:n_sin_default]
        con_default = list(zip(pos_todos[n_sin_default:], args.defaults))

        # Kwonly con default se añaden como default normales (con aviso)
        for kw, kw_def in zip(args.kwonlyargs, args.kw_defaults):
            if kw_def is not None:
                con_default.append((kw, kw_def))
            else:
                sin_default.append(kw)

        vararg = args.vararg
        kwarg = args.kwarg

        if not sin_default and not con_default and vararg is None and kwarg is None:
            vararg = ast.arg(arg=self._nuevo_tmp("args"))

        if sin_default:
            self._emit(0)  # _parametrosPosicionales
            self._emit_parametros_posicionales(sin_default, con_default, vararg, kwarg)
        else:
            self._emit(1)  # _parametrosDesdeDefault
            self._emit_parametros_desde_default(con_default, vararg, kwarg)

    def _emit_parametro_sin_default(self, arg: ast.arg) -> None:
        tipo = self._extraer_builtin_tipo(arg.annotation)
        if tipo is not None:
            self._emit(1)  # _parametroAnotado
            self._definir_variable(arg.arg)
            self._elegir_prefijo(bg._builtinTipos, tipo)
        else:
            self._emit(0)  # _parametroNormal
            self._definir_variable(arg.arg)

    def _emit_parametro_con_default(self, arg: ast.arg, default: ast.expr) -> None:
        tipo = self._extraer_builtin_tipo(arg.annotation)
        if tipo is not None:
            self._emit(1)  # _parametroAnotadoDefault
            self._definir_variable(arg.arg)
            self._elegir_prefijo(bg._builtinTipos, tipo)
            self._emit_dato(default)
        else:
            self._emit(0)  # _parametroDefault
            self._definir_variable(arg.arg)
            self._emit_dato(default)

    def _extraer_builtin_tipo(self, ann: Optional[ast.expr]) -> Optional[str]:
        if isinstance(ann, ast.Name) and ann.id in _BUILTIN_TIPOS:
            return ann.id
        return None

    def _emit_parametros_posicionales(
        self,
        sin_default: list[ast.arg],
        con_default: list[tuple[ast.arg, ast.expr]],
        vararg: Optional[ast.arg],
        kwarg: Optional[ast.arg],
    ) -> None:
        for i, arg in enumerate(sin_default):
            self._emit_parametro_sin_default(arg)
            if i < len(sin_default) - 1:
                self._emit(0)  # continuar _parametrosPosicionales
            elif con_default or vararg or kwarg:
                self._emit(1)  # pasar a _parametrosDesdeDefault
                self._emit_parametros_desde_default(con_default, vararg, kwarg)
            else:
                self._emit(2)  # _stop

    def _emit_parametros_desde_default(
        self,
        con_default: list[tuple[ast.arg, ast.expr]],
        vararg: Optional[ast.arg],
        kwarg: Optional[ast.arg],
    ) -> None:
        if con_default:
            self._emit(0)  # _parametrosDefault
            for i, (arg, default) in enumerate(con_default):
                self._emit_parametro_con_default(arg, default)
                if i < len(con_default) - 1:
                    self._emit(0)  # continuar _parametrosDefault
                elif vararg or kwarg:
                    self._emit(1)  # _parametrosDesdeArgs
                    self._emit_parametros_desde_args(vararg, kwarg)
                else:
                    self._emit(2)  # _stop
        else:
            self._emit(1)  # _parametrosDesdeArgs
            self._emit_parametros_desde_args(vararg, kwarg)

    def _emit_parametros_desde_args(
        self, vararg: Optional[ast.arg], kwarg: Optional[ast.arg]
    ) -> None:
        if vararg is not None:
            self._emit(0)  # [_parametroArgs, ([", ", _parametroKwargs] | _stop)]
            self._definir_variable(vararg.arg)
            if kwarg is not None:
                self._emit(0)
                self._definir_variable(kwarg.arg)
            else:
                self._emit(1)
        elif kwarg is not None:
            self._emit(1)  # _parametroKwargs
            self._definir_variable(kwarg.arg)
        else:
            raise ConversionError("_parametrosDesdeArgs requiere *args o **kwargs")

    # --- Clases ---

    def _emit_declaracion_clase(self, cls: ast.ClassDef) -> None:
        # CAMBIO (Categorización de símbolos): registra la clase con `categoria="clase"`.
        self._definir_variable(cls.name, categoria="clase")
        bases = [b.id for b in cls.bases if isinstance(b, ast.Name)]
        if bases:
            self._emit(0)  # ["(", _herencia, ")"]
            for i, base in enumerate(bases):
                self._emit_variable(base)
                self._emit(0 if i < len(bases) - 1 else 1)
        else:
            self._emit(1)  # _stop

        atributos: list[tuple[str, ast.expr]] = []
        init_fn: Optional[ast.FunctionDef] = None
        metodos: list[ast.FunctionDef | ast.AsyncFunctionDef] = []

        for st in cls.body:
            if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name):
                atributos.append((st.targets[0].id, st.value))
            elif isinstance(st, ast.FunctionDef) and st.name == "__init__":
                init_fn = st
            elif isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
                metodos.append(st)

        with self._en_contexto():
            # _atributosClase
            for nombre, val in atributos:
                self._emit(0)  # continuar
                self._definir_variable(nombre)
                self._emit_dato(val)
            self._emit(1)  # _stop

            # _constructorClase
            with self._en_contexto(iniciales=("self",)):
                if init_fn is not None:
                    globales, resto = self._extraer_globales_iniciales(init_fn.body)
                    resto = self._reescribir_returns_a_salida_unica(resto)
                    pos_extra = list(init_fn.args.args)[1:]
                    tiene_params = bool(
                        pos_extra or init_fn.args.vararg or init_fn.args.kwarg or init_fn.args.kwonlyargs
                    )
                    if tiene_params:
                        self._emit(0)  # [", ", _parametrosCuerpo]
                        self._emit_parametros_cuerpo(init_fn.args, omitir_primero=True)
                    else:
                        self._emit(1)  # _stop
                    self._emit_declaracion_global_opcional(globales)
                    if len(resto) == 1 and isinstance(resto[0], ast.Pass):
                        self._emit(0)  # _pass
                        self._emit(0)
                    else:
                        self._emit(1)  # _codigoFuncion
                        self._emit_bloque_sentencias(resto or [ast.Pass()], contexto="funcion")
                else:
                    self._emit(1)  # sin parámetros extra
                    self._emit(1)  # sin global
                    self._emit(0)  # _pass
                    self._emit(0)  # "pass"

            # _funcionesClase (exige al menos 1 método)
            if not metodos:
                metodos.append(
                    ast.FunctionDef(
                        name="__repr__",
                        args=ast.arguments(
                            posonlyargs=[],
                            args=[ast.arg(arg="self")],
                            vararg=None,
                            kwonlyargs=[],
                            kw_defaults=[],
                            kwarg=None,
                            defaults=[],
                        ),
                        body=[ast.Pass()],
                        decorator_list=[],
                    )
                )
            for i, m in enumerate(metodos):
                self._emit_funcion_clase(m)
                self._emit(0 if i < len(metodos) - 1 else 1)

    def _emit_funcion_clase(self, m: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        if isinstance(m, ast.FunctionDef) and (
            m.name in _METODOS_ESPECIALES_SELF
            or m.name in _METODOS_ESPECIALES_SELF_OTHER
            or m.name in _METODOS_ESPECIALES_SELF_KEY
            or m.name in ("__setitem__", "__call__", "__enter__", "__exit__")
        ):
            self._emit(1)  # _metodoEspecial
            self._emit_metodo_especial(m)
            return

        self._emit(0)  # _declaracionMetodo
        decs = {d.id for d in m.decorator_list if isinstance(d, ast.Name)}
        globales, resto = self._extraer_globales_iniciales(m.body)
        resto = self._reescribir_returns_a_salida_unica(resto)

        if isinstance(m, ast.AsyncFunctionDef):
            self._emit(1)  # _declaracionMetodoAsincrono
            self._emit_variable(m.name)
            with self._en_contexto(iniciales=("self",)):
                pos_extra = list(m.args.args)[1:]
                if pos_extra or m.args.vararg or m.args.kwarg:
                    self._emit(0)
                    self._emit_parametros_cuerpo(m.args, omitir_primero=True)
                else:
                    self._emit(1)
                self._emit_declaracion_global_opcional(globales)
                if len(resto) == 1 and isinstance(resto[0], ast.Pass):
                    self._emit(0)
                    self._emit(0)
                else:
                    self._emit(1)
                    self._emit_bloque_sentencias(resto or [ast.Pass()], contexto="async")
        elif "staticmethod" in decs:
            self._emit(2)  # _declaracionMetodoEstatico
            self._emit_variable(m.name)
            with self._en_contexto():
                self._emit_parametros_cuerpo(m.args)
                self._emit_declaracion_global_opcional(globales)
                if len(resto) == 1 and isinstance(resto[0], ast.Pass):
                    self._emit(0)
                    self._emit(0)
                else:
                    self._emit(1)
                    self._emit_bloque_sentencias(resto or [ast.Pass()], contexto="funcion")
        elif "classmethod" in decs:
            self._emit(3)  # _declaracionMetodoClase
            self._emit_variable(m.name)
            with self._en_contexto(iniciales=("cls",)):
                pos_extra = list(m.args.args)[1:]
                if pos_extra or m.args.vararg or m.args.kwarg:
                    self._emit(0)
                    self._emit_parametros_cuerpo(m.args, omitir_primero=True)
                else:
                    self._emit(1)
                self._emit_declaracion_global_opcional(globales)
                if len(resto) == 1 and isinstance(resto[0], ast.Pass):
                    self._emit(0)
                    self._emit(0)
                else:
                    self._emit(1)
                    self._emit_bloque_sentencias(resto or [ast.Pass()], contexto="funcion")
        else:
            self._emit(0)  # _declaracionMetodoNormal
            self._emit_variable(m.name)
            with self._en_contexto(iniciales=("self",)):
                pos_extra = list(m.args.args)[1:]
                if pos_extra or m.args.vararg or m.args.kwarg:
                    self._emit(0)
                    self._emit_parametros_cuerpo(m.args, omitir_primero=True)
                else:
                    self._emit(1)
                self._emit_declaracion_global_opcional(globales)
                if len(resto) == 1 and isinstance(resto[0], ast.Pass):
                    self._emit(0)
                    self._emit(0)
                else:
                    self._emit(1)
                    self._emit_bloque_sentencias(resto or [ast.Pass()], contexto="funcion")

        self._emit(1)  # _stop en la recursión interna de _declaracionMetodo

    def _emit_metodo_especial(self, m: ast.FunctionDef) -> None:
        if m.name in _METODOS_ESPECIALES_SELF:
            self._elegir(bg._metodoEspecial, bg._metodoEspecialSelf)
            self._elegir_prefijo(bg._metodoEspecialSelf, m.name)
        elif m.name in _METODOS_ESPECIALES_SELF_OTHER:
            self._elegir(bg._metodoEspecial, bg._metodoEspecialSelfOther)
            self._elegir_prefijo(bg._metodoEspecialSelfOther, m.name)
        elif m.name in _METODOS_ESPECIALES_SELF_KEY:
            self._elegir(bg._metodoEspecial, bg._metodoEspecialSelfKey)
            self._elegir_prefijo(bg._metodoEspecialSelfKey, m.name)
        elif m.name == "__setitem__":
            self._elegir(bg._metodoEspecial, bg._metodoEspecialSelfKeyValue)
        elif m.name == "__call__":
            self._elegir(bg._metodoEspecial, bg._metodoEspecialCall)
        elif m.name == "__exit__":
            self._elegir(bg._metodoEspecial, bg._metodoEspecialExit)
        elif m.name == "__enter__":
            self._elegir(bg._metodoEspecial, bg._metodoEspecialEnter)

        cuerpo = self._reescribir_returns_a_salida_unica(m.body)
        if len(cuerpo) == 1 and isinstance(cuerpo[0], ast.Pass):
            self._emit(0)  # _pass
            self._emit(0)
        else:
            self._emit(1)  # _codigoFuncion
            self._emit_bloque_sentencias(cuerpo, contexto="funcion")

    # -------------------------------------------------------------------------
    # BLOQUES DE SENTENCIAS (`_codigo`, `_codigoFuncion`, `_codigoBucle`, ...)
    # -------------------------------------------------------------------------

    def _expandir_sentencias(self, stmts: list[ast.stmt]) -> list[ast.stmt]:
        """Normaliza sentencias compuestas (Assign encadenado, AugAssign, For sobre expr)."""
        salida: list[ast.stmt] = []
        for st in stmts:
            if isinstance(st, ast.Assign) and len(st.targets) > 1:
                tmp = self._nuevo_tmp("asg")
                salida.append(
                    ast.Assign(targets=[ast.Name(id=tmp, ctx=ast.Store())], value=st.value)
                )
                for tgt in st.targets:
                    salida.append(
                        ast.Assign(targets=[tgt], value=ast.Name(id=tmp, ctx=ast.Load()))
                    )
            elif isinstance(st, ast.AnnAssign):
                if st.value is not None:
                    salida.append(ast.Assign(targets=[st.target], value=st.value))
            # CAMBIO (Ampliación Bloque 2): `AugAssign` soportado nativamente con
            # `+=`, `-=`, `*=`, `/=`, `//=`, `%=` sobre variable o indexación.
            elif isinstance(st, ast.AugAssign):
                if isinstance(
                    st.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod)
                ) and (
                    isinstance(st.target, ast.Name)
                    or (
                        isinstance(st.target, ast.Subscript)
                        and isinstance(st.target.value, (ast.Name, ast.Call))
                    )
                ):
                    salida.append(st)
                else:
                    tgt_load = self._clonar_como_load(st.target)
                    salida.append(
                        ast.Assign(
                            targets=[st.target],
                            value=ast.BinOp(left=tgt_load, op=st.op, right=st.value),
                        )
                    )
            elif isinstance(st, ast.For) and not self._es_for_directo(st):
                tmp = self._nuevo_tmp("it")
                salida.append(
                    ast.Assign(targets=[ast.Name(id=tmp, ctx=ast.Store())], value=st.iter)
                )
                salida.append(
                    ast.For(
                        target=st.target,
                        iter=ast.Name(id=tmp, ctx=ast.Load()),
                        body=st.body,
                        orelse=st.orelse,
                    )
                )
            else:
                salida.append(st)
        return salida or [ast.Expr(value=ast.Constant("noop"))]

    def _clonar_como_load(self, target: ast.expr) -> ast.expr:
        if isinstance(target, ast.Name):
            return ast.Name(id=target.id, ctx=ast.Load())
        if isinstance(target, ast.Subscript):
            return ast.Subscript(value=target.value, slice=target.slice, ctx=ast.Load())
        if isinstance(target, ast.Attribute):
            return ast.Attribute(value=target.value, attr=target.attr, ctx=ast.Load())
        raise ConversionError(f"Objetivo AugAssign no soportado: {type(target).__name__}")

    def _es_for_directo(self, st: ast.For) -> bool:
        if isinstance(st.iter, ast.Name) and isinstance(st.target, ast.Name):
            return True
        if (
            isinstance(st.iter, ast.Call)
            and isinstance(st.iter.func, ast.Name)
            and st.iter.func.id == "range"
            and isinstance(st.target, ast.Name)
            and 1 <= len(st.iter.args) <= 3
            and not st.iter.keywords
        ):
            return True
        if (
            isinstance(st.iter, ast.Call)
            and isinstance(st.iter.func, ast.Name)
            and st.iter.func.id == "enumerate"
            and isinstance(st.target, ast.Tuple)
            and len(st.target.elts) == 2
            and all(isinstance(e, ast.Name) for e in st.target.elts)
            and len(st.iter.args) == 1
            and isinstance(st.iter.args[0], ast.Name)
        ):
            return True
        if (
            isinstance(st.iter, ast.Call)
            and isinstance(st.iter.func, ast.Attribute)
            and isinstance(st.iter.func.value, ast.Name)
            and st.iter.func.attr in ("keys", "values", "items")
            and not st.iter.args
        ):
            return True
        return False

    def _nodo_bloque_para_contexto(self, contexto: str) -> Callable:
        return {
            "codigo": bg._codigo,
            "funcion": bg._codigoFuncion,
            "bucle": bg._codigoBucle,
            "bucle_async": bg._codigoBucleAsincrono,
            "async": bg._codigoFuncionAsincrona,
            "generador": bg._codigoGenerador,
        }[contexto]

    def _emit_bloque_sentencias(self, stmts: list[ast.stmt], contexto: str) -> None:
        lista = self._expandir_sentencias(stmts)
        nodo_bloque = self._nodo_bloque_para_contexto(contexto)
        for i, st in enumerate(lista):
            self._emit_sentencia(st, nodo_bloque, contexto)
            self._emit(0 if i < len(lista) - 1 else 1)  # continuar / _stop

    def _es_bloque_epigenetico(self, st: ast.stmt) -> Optional[int]:
        if (
            isinstance(st, ast.If)
            and not st.orelse
            and isinstance(st.test, ast.Call)
            and isinstance(st.test.func, ast.Attribute)
            and isinstance(st.test.func.value, ast.Name)
            and st.test.func.value.id == "epi"
            and st.test.func.attr == "activo"
            and len(st.test.args) == 1
            and isinstance(st.test.args[0], ast.Constant)
            and isinstance(st.test.args[0].value, int)
            and 0 <= st.test.args[0].value < NUM_CANALES
        ):
            return st.test.args[0].value
        return None

    def _es_accion_epigenetica(self, st: ast.stmt) -> Optional[tuple[str, Any]]:
        if not (isinstance(st, ast.Expr) and isinstance(st.value, ast.Call)):
            return None
        call = st.value
        if not (
            isinstance(call.func, ast.Attribute)
            and isinstance(call.func.value, ast.Name)
            and call.func.value.id == "epi"
        ):
            return None
        attr = call.func.attr
        if attr in ("activar", "silenciar") and len(call.args) == 1:
            arg = call.args[0]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, int) and 0 <= arg.value < NUM_CANALES:
                return (attr, arg.value)
        if attr in ("activar_stat", "silenciar_stat") and len(call.args) == 1:
            arg = call.args[0]
            if isinstance(arg, ast.Constant) and arg.value in STATS_REGULABLES:
                return (attr, arg.value)
        if attr == "reprogramar" and not call.args:
            return ("reprogramar", None)
        return None

    def _emit_sentencia(
        self, st: ast.stmt, nodo_bloque: Callable, contexto: str
    ) -> None:
        # 1. Bloque epigenético (`if epi.activo(canal): ...`)
        canal_epi = self._es_bloque_epigenetico(st)
        if canal_epi is not None:
            self._elegir(nodo_bloque, eg._epigenetica)
            self._elegir(eg._epigenetica, eg._bloqueEpigenetico)
            self._emit(canal_epi)
            self._emit_bloque_sentencias(st.body, contexto="codigo")
            return

        # 2. Acción epigenética (`epi.activar(...)`, etc.)
        acc_epi = self._es_accion_epigenetica(st)
        if acc_epi is not None:
            self._elegir(nodo_bloque, eg._epigenetica)
            self._elegir(eg._epigenetica, eg._accionEpigenetica)
            tipo, val = acc_epi
            mapa = {
                "activar": 0,
                "silenciar": 1,
                "activar_stat": 2,
                "silenciar_stat": 3,
                "reprogramar": 4,
            }
            self._emit(mapa[tipo])
            if tipo in ("activar", "silenciar"):
                self._emit(val)
            elif tipo in ("activar_stat", "silenciar_stat"):
                self._emit(STATS_REGULABLES.index(val))
            return

        # 3. Pass -> en _codigo* se codifica como comentario bloque inocuo
        if isinstance(st, ast.Pass):
            self._elegir(nodo_bloque, bg._comentario)
            self._emit_texto_comentario("pass")
            return

        # 4. Asignación (simple, índice, desempaquetado, atributo o `x = await ...`)
        if isinstance(st, ast.Assign):
            tgt = st.targets[0]
            if isinstance(st.value, ast.Await):
                if contexto not in ("async", "bucle_async"):
                    raise ConversionError("`await` solo permitido dentro de `async def`")
                self._elegir(nodo_bloque, bg._await)
                self._emit(1)  # _asignacionAwait
                self._emit_variable(tgt.id if isinstance(tgt, ast.Name) else self._nuevo_tmp("aw"))
                self._emit_objetivo_await(st.value.value)
                return

            if isinstance(tgt, ast.Attribute) and isinstance(tgt.value, ast.Name):
                # `obj.attr = dato` -> vía `_clase` -> `_usarClase` -> `_atributoClase` -> `_escribirAtributoClase`
                if nodo_bloque in (bg._codigo, bg._codigoFuncion):
                    self._elegir(nodo_bloque, bg._clase)
                    self._elegir(bg._clase, bg._usarClase)
                    self._elegir(bg._usarClase, bg._atributoClase)
                    self._emit(1)  # _escribirAtributoClase
                    self._usar_variable(tgt.value.id)
                    self._emit_variable(tgt.attr)
                    self._emit_dato(st.value)
                    return
                # En contextos sin `_clase` (bucles/async), usar builtin `setattr(obj, "attr", val)`
                self._elegir(nodo_bloque, bg._ejecucion)
                self._elegir(bg._ejecucion, bg._builtin)
                self._emit_builtin_call(
                    ast.Call(
                        func=ast.Name(id="setattr", ctx=ast.Load()),
                        args=[tgt.value, ast.Constant(tgt.attr), st.value],
                        keywords=[],
                    )
                )
                return

            self._elegir(nodo_bloque, bg._asignacion)
            if isinstance(tgt, ast.Name):
                self._emit(0)  # asignación simple
                self._definir_variable(tgt.id)
                self._emit_dato_u_operacion(st.value)
            elif isinstance(tgt, ast.Subscript):
                self._emit(1)  # _asignacionIndice
                self._emit_base_indice(tgt.value)
                self._emit_indice_o_slice(tgt.slice)
                self._emit_dato_u_operacion(st.value)
            elif isinstance(tgt, (ast.Tuple, ast.List)):
                self._emit(2)  # _asignacionDesempaquetado
                self._emit_objetivo_desempaquetado(tgt.elts)
                self._emit_dato_u_operacion(st.value)
            else:
                raise ConversionError(f"Objetivo de asignación no soportado: {type(tgt).__name__}")
            return

        # CAMBIO (Ampliación Bloque 2 - AugAssign nativo): emite `_asignacionAumentada`.
        if isinstance(st, ast.AugAssign):
            self._elegir(nodo_bloque, bg._asignacion)
            self._elegir(bg._asignacion, bg._asignacionAumentada)
            # CAMBIO (Contextos de variables): en `_asignacionAumentada`, el target
            # simple es `_usarVariable` (variable ya existente en el ámbito).
            if isinstance(st.target, ast.Name):
                self._emit(0)  # _usarVariable
                self._usar_variable(st.target.id)
            else:
                self._emit(1)  # _indexacion
                self._emit_base_indice(st.target.value)
                self._emit_indice_o_slice(st.target.slice)
            op_idx = {
                ast.Add: 0,
                ast.Sub: 1,
                ast.Mult: 2,
                ast.Div: 3,
                ast.FloorDiv: 4,
                ast.Mod: 5,
            }[type(st.op)]
            self._emit(op_idx)
            self._emit_dato_u_operacion(st.value)
            return

        # 5. Return (CAMBIO Bloque 1: permite `_operacion` directo sin `next(iter)`).
        if isinstance(st, ast.Return):
            self._elegir(nodo_bloque, bg._return)
            if st.value is None:
                self._emit(1)  # _stop
            elif self._es_operacion(st.value) and not (
                isinstance(st.value, ast.UnaryOp)
                and isinstance(st.value.op, ast.USub)
                and isinstance(st.value.operand, ast.Constant)
                and isinstance(st.value.operand.value, (int, float))
                and not isinstance(st.value.operand.value, bool)
            ):
                self._emit(0)
                self._emit(2)  # _operacion
                self._emit_operacion(st.value)
            else:
                self._emit(0)
                self._emit(0)  # _dato
                self._emit_dato(st.value)
            return

        # 6. Yield (en Python AST un `yield` suelto viene envuelto en `ast.Expr(value=ast.Yield)`)
        if isinstance(st, ast.Yield) or (
            isinstance(st, ast.Expr) and isinstance(st.value, ast.Yield)
        ):
            y_node = st if isinstance(st, ast.Yield) else st.value
            if nodo_bloque in (bg._codigoFuncion, bg._codigoGenerador):
                self._elegir(nodo_bloque, bg._yield)
                self._emit(0)  # _dato
                self._emit_dato(
                    y_node.value if y_node.value is not None else ast.Constant(None)
                )
            else:
                self.avisos.append(
                    f"`yield` dentro de {nodo_bloque.__name__} omitido (solo permitido en _codigoFuncion/_codigoGenerador)."
                )
                self._elegir(nodo_bloque, bg._comentario)
                self._emit_texto_comentario("yieldomitido")
            return

        # 7. Break / Continue / Raise
        if isinstance(st, ast.Break):
            self._elegir(nodo_bloque, bg._break)
            return
        if isinstance(st, ast.Continue):
            self._elegir(nodo_bloque, bg._continue)
            return
        if isinstance(st, ast.Raise):
            self._elegir(nodo_bloque, bg._raise)
            if st.exc is None:
                self._emit(1)
            elif isinstance(st.exc, ast.Call):
                self._emit(0)
                self._emit(0)  # _llamadaFuncion
                self._emit_llamada_funcion(st.exc)
            elif isinstance(st.exc, ast.Name):
                self._emit(0)
                self._emit(1)  # _usarVariable
                self._usar_variable(st.exc.id)
            else:
                raise ConversionError(f"raise no soportado: {ast.dump(st.exc)}")
            return

        # 8. Control de flujo (`if`, `for`, `while`, `try`, `with`, `match`, `async for`, `async with`)
        if isinstance(st, (ast.AsyncFor, ast.AsyncWith)):
            self._elegir(nodo_bloque, bg._controlAsincrono)
            if isinstance(st, ast.AsyncFor):
                self._elegir(bg._controlAsincrono, bg._bucleAsincrono)
                self._elegir(bg._bucleAsincrono, bg._forAsincrono)
                self._definir_variable(st.target.id if isinstance(st.target, ast.Name) else self._nuevo_tmp("af"))
                if isinstance(st.iter, ast.Name):
                    self._emit(0)
                    self._usar_variable(st.iter.id)
                elif isinstance(st.iter, ast.Call):
                    self._emit(1)
                    self._emit_llamada_funcion(st.iter)
                else:
                    raise ConversionError("async for requiere variable o llamada")
                self._emit_bloque_sentencias(st.body, contexto="bucle_async")
            else:
                self._elegir(bg._controlAsincrono, bg._withAsincrono)
                item = st.items[0]
                if not isinstance(item.context_expr, ast.Call):
                    raise ConversionError("async with requiere llamada a función")
                self._emit_llamada_funcion(item.context_expr)
                var = item.optional_vars.id if isinstance(item.optional_vars, ast.Name) else self._nuevo_tmp("aw")
                self._definir_variable(var)
                self._emit_bloque_sentencias(st.body, contexto="async")
            return

        if isinstance(st, (ast.If, ast.For, ast.While, ast.Try, ast.With, ast.Match)):
            if contexto in ("async", "bucle_async"):
                self._elegir(nodo_bloque, bg._controlAsincrono)
                self._elegir(bg._controlAsincrono, bg._control)
            else:
                self._elegir(nodo_bloque, bg._control)
            self._emit_control(st)
            return

        # 9. Clases y funciones anidadas
        if isinstance(st, ast.ClassDef):
            self._elegir(nodo_bloque, bg._clase)
            self._elegir(bg._clase, bg._declaracionClase)
            self._emit_declaracion_clase(st)
            return

        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
            self._elegir(nodo_bloque, bg._funcion)
            self._emit_funcion(st)
            return

        # 10. Expresiones sueltas (llamadas, await suelto, docstrings, operaciones)
        if isinstance(st, ast.Expr):
            val = st.value
            if isinstance(val, ast.Await):
                self._elegir(nodo_bloque, bg._await)
                self._emit(0)  # await suelto
                self._emit_objetivo_await_simple(val.value)
                return
            if isinstance(val, ast.Constant) and isinstance(val.value, str):
                self._elegir(nodo_bloque, bg._comentario)
                self._emit_texto_comentario(val.value)
                return
            if isinstance(val, ast.Call):
                self._elegir(nodo_bloque, bg._ejecucion)
                self._emit_ejecucion_call(val)
                return
            if self._es_operacion(val):
                self._elegir(nodo_bloque, bg._operacion)
                self._emit_operacion(val)
                return
            # Fallback: envolver en comentario inocuo si es literal sin efecto
            self._elegir(nodo_bloque, bg._comentario)
            self._emit_texto_comentario("expr")
            return

        raise ConversionError(
            f"Sentencia no soportada en {contexto}: {type(st).__name__} ({ast.dump(st)})"
        )

    def _emit_texto_comentario(self, texto: str) -> None:
        limpio = re.sub(r"[^A-Za-z0-9]", "", texto) or "ok"
        self._emit(2)  # _textoLetrasNumeros
        self._emit_texto_letras_numeros(limpio)
        self._emit(1)  # _stop

    def _emit_objetivo_await(self, expr: ast.expr) -> None:
        if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute):
            self._emit(1)  # _invocarMetodo
            self._emit_invocar_metodo(expr)
        elif isinstance(expr, ast.Call):
            self._emit(0)  # _llamadaFuncion
            self._emit_llamada_funcion(expr)
        elif isinstance(expr, ast.Name):
            self._emit(2)  # _usarVariable
            self._usar_variable(expr.id)
        else:
            raise ConversionError(f"Objetivo de await no soportado: {ast.dump(expr)}")

    def _emit_objetivo_await_simple(self, expr: ast.expr) -> None:
        if isinstance(expr, ast.Call):
            self._emit(0)
            self._emit_llamada_funcion(expr)
        elif isinstance(expr, ast.Name):
            self._emit(1)
            self._usar_variable(expr.id)
        else:
            raise ConversionError(f"Objetivo de await suelto no soportado: {ast.dump(expr)}")

    # -------------------------------------------------------------------------
    # CONTROL DE FLUJO
    # -------------------------------------------------------------------------

    def _emit_control(self, st: ast.stmt) -> None:
        if isinstance(st, (ast.For, ast.While)):
            self._elegir(bg._control, bg._bucle)
            if isinstance(st, ast.For):
                self._elegir(bg._bucle, bg._for)
                self._emit_for(st)
            else:
                self._elegir(bg._bucle, bg._while)
                self._emit_while(st)
        elif isinstance(st, (ast.If, ast.Match)):
            self._elegir(bg._control, bg._condicional)
            if isinstance(st, ast.If):
                self._elegir(bg._condicional, bg._if)
                self._emit_if(st)
            else:
                self._elegir(bg._condicional, bg._match)
                self._emit_match(st)
        elif isinstance(st, (ast.Try, ast.With)):
            self._elegir(bg._control, bg._controlEstructural)
            if isinstance(st, ast.Try):
                self._elegir(bg._controlEstructural, bg._try)
                self._emit_try(st)
            else:
                self._elegir(bg._controlEstructural, bg._with)
                self._emit_with(st)

    def _emit_if(self, st: ast.If) -> None:
        self._emit_condicion(st.test)
        self._emit_bloque_sentencias(st.body, contexto="codigo")
        if not st.orelse:
            self._emit(1)  # _stop
        elif len(st.orelse) == 1 and isinstance(st.orelse[0], ast.If):
            self._emit(0)
            self._emit(1)  # _elif
            self._emit_elif(st.orelse[0])
        else:
            self._emit(0)
            self._emit(0)  # _else
            self._emit_bloque_sentencias(st.orelse, contexto="codigo")

    def _emit_elif(self, st: ast.If) -> None:
        self._emit_condicion(st.test)
        self._emit_bloque_sentencias(st.body, contexto="codigo")
        if not st.orelse:
            self._emit(1)  # _stop
        elif len(st.orelse) == 1 and isinstance(st.orelse[0], ast.If):
            self._emit(0)
            self._emit(1)  # _elif
            self._emit_elif(st.orelse[0])
        else:
            self._emit(0)
            self._emit(0)  # _else
            self._emit_bloque_sentencias(st.orelse, contexto="codigo")

    def _emit_for(self, st: ast.For) -> None:
        # 1. for i in range(...)
        if (
            isinstance(st.iter, ast.Call)
            and isinstance(st.iter.func, ast.Name)
            and st.iter.func.id == "range"
            and isinstance(st.target, ast.Name)
        ):
            self._elegir(bg._for, bg._forNumerico)
            self._definir_variable(st.target.id)
            nargs = len(st.iter.args)
            self._emit(nargs - 1)  # 0=1 arg, 1=2 args, 2=3 args
            for arg in st.iter.args:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, int) and arg.value >= 0:
                    self._emit(0)  # _integer
                    self._emit_integer_no_negativo(arg.value)
                elif isinstance(arg, ast.Name):
                    self._emit(1)  # _usarVariable
                    self._usar_variable(arg.id)
                elif isinstance(arg, ast.Call):
                    self._emit(2)  # _llamadaFuncion
                    self._emit_llamada_funcion(arg)
                else:
                    raise ConversionError(f"Argumento de range() no soportado: {ast.dump(arg)}")
            self._emit_bloque_sentencias(st.body, contexto="bucle")
            return

        # 2. for i, x in enumerate(xs, start=N)
        if (
            isinstance(st.iter, ast.Call)
            and isinstance(st.iter.func, ast.Name)
            and st.iter.func.id == "enumerate"
            and isinstance(st.target, ast.Tuple)
        ):
            self._elegir(bg._for, bg._forIndice)
            self._definir_variable(st.target.elts[0].id)
            self._definir_variable(st.target.elts[1].id)
            self._usar_variable(st.iter.args[0].id)
            start = 0
            for kw in st.iter.keywords:
                if kw.arg == "start" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, int):
                    start = max(0, kw.value.value)
            self._emit_integer_no_negativo(start)
            self._emit_bloque_sentencias(st.body, contexto="bucle")
            return

        # 3. for ... in d.keys()/values()/items()
        if (
            isinstance(st.iter, ast.Call)
            and isinstance(st.iter.func, ast.Attribute)
            and isinstance(st.iter.func.value, ast.Name)
            and st.iter.func.attr in ("keys", "values", "items")
        ):
            self._elegir(bg._for, bg._forDict)
            attr = st.iter.func.attr
            if attr == "keys":
                self._elegir(bg._forDict, bg._forDictKeys)
                self._definir_variable(st.target.id)
                self._usar_variable(st.iter.func.value.id)
            elif attr == "values":
                self._elegir(bg._forDict, bg._forDictValues)
                self._definir_variable(st.target.id)
                self._usar_variable(st.iter.func.value.id)
            else:
                self._elegir(bg._forDict, bg._forDictItems)
                self._definir_variable(st.target.elts[0].id)
                self._definir_variable(st.target.elts[1].id)
                self._usar_variable(st.iter.func.value.id)
            self._emit_bloque_sentencias(st.body, contexto="bucle")
            return

        # 4. for x in xs
        self._elegir(bg._for, bg._forLista)
        self._definir_variable(st.target.id)
        self._usar_variable(st.iter.id)
        self._emit_bloque_sentencias(st.body, contexto="bucle")

    def _emit_while(self, st: ast.While) -> None:
        self._emit_condicion(st.test)
        self._emit_bloque_sentencias(st.body, contexto="bucle")
        if st.orelse:
            self._emit(0)
            self._emit_bloque_sentencias(st.orelse, contexto="codigo")
        else:
            self._emit(1)

    def _emit_try(self, st: ast.Try) -> None:
        self._emit_bloque_sentencias(st.body, contexto="codigo")
        handler = st.handlers[0] if st.handlers else ast.ExceptHandler(type=None, name=None, body=[ast.Pass()])
        if handler.type is not None and isinstance(handler.type, ast.Name):
            self._emit(0)  # con tipo
            self._emit_palabra_identificador(handler.type.id)
            if handler.name:
                self._emit(0)  # as var
                self._definir_variable(handler.name)
            else:
                self._emit(1)
        else:
            self._emit(1)  # bare except
        self._emit_bloque_sentencias(handler.body, contexto="codigo")

        if st.orelse and st.finalbody:
            self._emit(0)
            self._emit(2)  # [_else, _finally]
            self._emit_bloque_sentencias(st.orelse, contexto="codigo")
            self._emit_bloque_sentencias(st.finalbody, contexto="codigo")
        elif st.orelse:
            self._emit(0)
            self._emit(0)  # _else
            self._emit_bloque_sentencias(st.orelse, contexto="codigo")
        elif st.finalbody:
            self._emit(0)
            self._emit(1)  # _finally
            self._emit_bloque_sentencias(st.finalbody, contexto="codigo")
        else:
            self._emit(1)  # _stop

    def _emit_with(self, st: ast.With) -> None:
        item = st.items[0]
        ctx = item.context_expr
        if isinstance(ctx, ast.Call) and isinstance(ctx.func, ast.Attribute):
            self._emit(2)  # _invocarMetodo
            self._emit_invocar_metodo(ctx)
        elif isinstance(ctx, ast.Call):
            self._emit(0)  # _llamadaFuncion
            self._emit_llamada_funcion(ctx)
        elif isinstance(ctx, ast.Name):
            self._emit(1)  # _usarVariable
            self._usar_variable(ctx.id)
        else:
            raise ConversionError(f"with context no soportado: {ast.dump(ctx)}")

        if isinstance(item.optional_vars, ast.Name):
            self._emit(0)
            self._definir_variable(item.optional_vars.id)
        else:
            self._emit(1)
        self._emit_bloque_sentencias(st.body, contexto="codigo")

    def _emit_match(self, st: ast.Match) -> None:
        if isinstance(st.subject, ast.Name):
            self._emit(0)
            self._usar_variable(st.subject.id)
        elif isinstance(st.subject, ast.Call):
            self._emit(1)
            self._emit_llamada_funcion(st.subject)
        else:
            raise ConversionError("match subject debe ser variable o llamada")

        casos_normales = []
        caso_wildcard = None
        for c in st.cases:
            if isinstance(c.pattern, ast.MatchAs) and c.pattern.name is None and c.guard is None:
                caso_wildcard = c
            else:
                casos_normales.append(c)

        if not casos_normales:
            casos_normales.append(
                ast.match_case(pattern=ast.MatchValue(value=ast.Constant(None)), body=[ast.Pass()])
            )

        for i, c in enumerate(casos_normales):
            self._emit_patron(c.pattern, c.guard)
            self._emit_bloque_sentencias(c.body, contexto="codigo")
            self._emit(0 if i < len(casos_normales) - 1 else 1)

        if caso_wildcard is not None:
            self._emit(0)
            self._emit_bloque_sentencias(caso_wildcard.body, contexto="codigo")
        else:
            self._emit(1)

    def _emit_patron(self, pat: ast.pattern, guard: Optional[ast.expr]) -> None:
        if guard is not None:
            self._emit(1)  # _patronGuarda
            if isinstance(pat, ast.MatchAs) and pat.name:
                self._emit(0)  # _definirVariable
                self._definir_variable(pat.name)
            else:
                self._emit(1)  # _patronSimple
                self._emit_patron_simple(pat)
            self._emit_condicion(guard)
        else:
            self._emit(0)  # _patronSimple
            self._emit_patron_simple(pat)

    def _emit_patron_simple(self, pat: ast.pattern) -> None:
        if isinstance(pat, ast.MatchValue) and isinstance(pat.value, ast.Constant):
            v = pat.value.value
            if isinstance(v, bool):
                self._elegir(bg._patronSimple, bg._bool)
                self._emit(0 if v else 1)
            elif v is None:
                self._elegir(bg._patronSimple, bg._none)
            elif isinstance(v, int):
                self._elegir(bg._patronSimple, bg._integer)
                self._emit_integer_no_negativo(abs(v))
            elif isinstance(v, float):
                self._elegir(bg._patronSimple, bg._double)
                self._emit_double_no_negativo(abs(v))
            elif isinstance(v, str):
                self._elegir(bg._patronSimple, bg._stringNormal)
                self._emit_palabra_string(re.sub(r"[^A-Za-z0-9]", "", v) or "s")
            else:
                raise ConversionError(f"Patrón MatchValue no soportado: {v!r}")
        elif isinstance(pat, ast.MatchSingleton):
            if pat.value is None:
                self._elegir(bg._patronSimple, bg._none)
            else:
                self._elegir(bg._patronSimple, bg._bool)
                self._emit(0 if pat.value else 1)
        elif isinstance(pat, ast.MatchSequence):
            self._elegir(bg._patronSimple, bg._patronLista)
            for i, sub in enumerate(pat.patterns):
                self._emit_patron_simple(sub)
                self._emit(0 if i < len(pat.patterns) - 1 else 1)
        elif isinstance(pat, ast.MatchClass) and isinstance(pat.cls, ast.Name):
            self._elegir(bg._patronSimple, bg._patronClase)
            self._usar_variable(pat.cls.id)
            if pat.patterns:
                self._emit(0)
                for i, sub in enumerate(pat.patterns):
                    self._emit_patron_simple(sub)
                    self._emit(0 if i < len(pat.patterns) - 1 else 1)
            else:
                self._emit(1)
        else:
            raise ConversionError(f"Patrón match no soportado: {ast.dump(pat)}")

    # -------------------------------------------------------------------------
    # EXPRESIONES (`_dato`, `_operacion`, `_condicion`, `_argumentos`)
    # -------------------------------------------------------------------------

    def _es_operacion(self, expr: ast.expr) -> bool:
        return isinstance(expr, (ast.BinOp, ast.BoolOp, ast.Compare)) or (
            isinstance(expr, ast.UnaryOp) and isinstance(expr.op, (ast.Not, ast.Invert, ast.USub))
        )

    def _emit_dato_u_operacion(self, expr: ast.expr) -> None:
        # Strings complejos se reescriben a expresión con `+` y `chr(...)`
        if isinstance(expr, ast.Constant) and isinstance(expr.value, str) and not _RE_PALABRA_STRING.match(expr.value):
            expr = self._construir_expr_string_general(expr.value)
        if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.UAdd):
            expr = expr.operand

        if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.USub) and isinstance(expr.operand, ast.Constant) and isinstance(expr.operand.value, (int, float)):
            self._emit(0)  # _dato
            self._emit_dato(expr)
            return

        if self._es_operacion(expr):
            self._emit(1)  # _operacion
            self._emit_operacion(expr)
        else:
            self._emit(0)  # _dato
            self._emit_dato(expr)

    def _emit_dato(self, expr: ast.expr) -> None:
        if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.UAdd):
            expr = expr.operand

        # Literales negativos numéricos (-5, -3.14)
        if (
            isinstance(expr, ast.UnaryOp)
            and isinstance(expr.op, ast.USub)
            and isinstance(expr.operand, ast.Constant)
            and isinstance(expr.operand.value, (int, float))
            and not isinstance(expr.operand.value, bool)
        ):
            self._elegir(bg._dato, bg._numero)
            self._emit_numero(-expr.operand.value)
            return

        # Si entra una operación donde se exige `_dato`, se envuelve en `(op)` vía `_tupla`
        if self._es_operacion(expr):
            # En `_dato` no está `_operacion` directamente, pero `_expresionTernaria` o
            # `((lambda : <op>)())` o `(a + b)` — ¡en `_dato`, `((lambda : op))()` requiere
            # llamarlo, mientras que `(lambda : op)` es un objeto función!
            # En cambio, `_dato` SÍ tiene `_comprehension` y `_builtin` -> `bool(...)` no,
            # pero `_expresionSimple` sí acepta `_operacion`, y `list` no.
            # Para operaciones lógicas/aritméticas donde se exige `_dato`:
            # usamos `(lambda: <op>)` NO, sino `_dato` -> `_expresionTernaria` (`_dato if _condicion else _dato`)
            # para booleanos, o `_builtin` `pow`/`divmod`/`sum` o `eval`... ¡ESPERA!
            # Comprobar `_listComprehension`: `[<expresionSimple> for x in "a"][0]` es `_indexacion`?
            # Mejor: `[<op> for a0 in "a"]` es `_comprehension` -> y en `_dato` tenemos `_indexacion`!
            # Pero `_indexacion` solo indexa `_variable | _llamadaFuncion`.
            # En cambio `next(iter([<op> for a0 in "a"]))` usa `_builtin` `next(...)` + `iter(...)` + `_listComprehension`!
            # ¡100% exacto en valor y tipo para CUALQUIER expresión `_operacion` dentro de `_dato`!
            self._emit_operacion_como_dato(expr)
            return

        if isinstance(expr, ast.Constant):
            v = expr.value
            if isinstance(v, bool):
                self._elegir(bg._dato, bg._bool)
                self._emit(0 if v else 1)
            elif v is None:
                self._elegir(bg._dato, bg._none)
            elif v is Ellipsis:
                self._elegir(bg._dato, bg._elipsis)
            elif isinstance(v, (int, float, complex)):
                self._elegir(bg._dato, bg._numero)
                self._emit_numero(v)
            elif isinstance(v, str):
                if _RE_PALABRA_STRING.match(v):
                    self._elegir(bg._dato, bg._string)
                    self._emit_string_literal(v)
                else:
                    self._emit_dato(self._construir_expr_string_general(v))
            elif isinstance(v, bytes):
                s_ascii = v.decode("latin1")
                if _RE_PALABRA_STRING.match(s_ascii):
                    self._elegir(bg._dato, bg._string)
                    self._elegir(bg._string, bg._byteString)
                    self._emit_palabra_string(s_ascii)
                else:
                    self._emit_dato(
                        ast.Call(
                            func=ast.Name(id="bytes", ctx=ast.Load()),
                            args=[ast.List(elts=[ast.Constant(b) for b in v], ctx=ast.Load())],
                            keywords=[],
                        )
                    )
            else:
                raise ConversionError(f"Constante no soportada: {v!r}")
            return

        if isinstance(expr, ast.Name):
            if expr.id in _BUILTIN_TIPOS:
                self._elegir(bg._dato, bg._builtin)
                self._elegir(bg._builtin, bg._builtinTipos)
                self._elegir_prefijo(bg._builtinTipos, expr.id)
                return
            # CAMBIO (Contextos de variables): `_dato` referencia variables con `_usarVariable`.
            self._elegir(bg._dato, bg._usarVariable)
            self._usar_variable(expr.id)
            return

        if isinstance(expr, ast.JoinedStr):
            self._emit_fstring_como_dato(expr)
            return

        if isinstance(expr, ast.List):
            if not expr.elts:
                # CAMBIO (Contextos de variables): `[]` usa `_listComprehension` que abre ContextoVariables.
                self._elegir(bg._dato, bg._comprehension)
                self._elegir(bg._comprehension, bg._listComprehension)
                with self._en_contexto():
                    self._emit_dato_u_operacion(ast.Constant(0))
                    self._definir_variable(self._nuevo_tmp("v"))
                    self._emit_dato(ast.Constant("a"))
                    self._emit(0)  # if
                    self._emit_condicion(ast.Constant(False))
                return
            self._elegir(bg._dato, bg._conjunto)
            self._elegir(bg._conjunto, bg._lista)
            self._emit_argumentos_posicionales(expr.elts)
            return

        if isinstance(expr, ast.Tuple):
            if not expr.elts:
                # () -> tuple([0 for a0 in "a" if False])
                self._emit_dato(
                    ast.Call(
                        func=ast.Name(id="tuple", ctx=ast.Load()),
                        args=[ast.List(elts=[], ctx=ast.Load())],
                        keywords=[],
                    )
                )
                return
            self._elegir(bg._dato, bg._conjunto)
            self._elegir(bg._conjunto, bg._tupla)
            self._emit_argumentos_posicionales(expr.elts)
            return

        if isinstance(expr, ast.Set):
            if not expr.elts:
                # CAMBIO (Contextos de variables): `set()` usa `_setComprehension` con ContextoVariables.
                self._elegir(bg._dato, bg._comprehension)
                self._elegir(bg._comprehension, bg._setComprehension)
                with self._en_contexto():
                    self._emit_dato_u_operacion(ast.Constant(0))
                    self._definir_variable(self._nuevo_tmp("v"))
                    self._emit_dato(ast.Constant("a"))
                    self._emit(0)
                    self._emit_condicion(ast.Constant(False))
                return
            self._elegir(bg._dato, bg._conjunto)
            self._elegir(bg._conjunto, bg._set)
            self._emit_argumentos_posicionales(expr.elts)
            return

        if isinstance(expr, ast.Dict):
            if not expr.keys:
                # CAMBIO (Contextos de variables): `{}` usa `_dictComprehension` con ContextoVariables.
                self._elegir(bg._dato, bg._comprehension)
                self._elegir(bg._comprehension, bg._dictComprehension)
                with self._en_contexto():
                    self._emit_dato_u_operacion(ast.Constant(0))
                    self._emit_dato_u_operacion(ast.Constant(0))
                    self._definir_variable(self._nuevo_tmp("v"))
                    self._emit_dato(ast.Constant("a"))
                    self._emit(0)
                    self._emit_condicion(ast.Constant(False))
                return
            # CAMBIO (Ampliación Bloque 1): permite `_operacion` directa en valores de dict.
            if all(
                isinstance(k, ast.Constant)
                and isinstance(k.value, str)
                and _RE_PALABRA_STRING.match(k.value)
                for k in expr.keys
            ):
                self._elegir(bg._dato, bg._conjunto)
                self._elegir(bg._conjunto, bg._diccionario)
                for i, (k, v) in enumerate(zip(expr.keys, expr.values)):
                    self._emit_string_literal(k.value)
                    if self._es_operacion(v) and not (
                        isinstance(v, ast.UnaryOp)
                        and isinstance(v.op, ast.USub)
                        and isinstance(v.operand, ast.Constant)
                        and isinstance(v.operand.value, (int, float))
                    ):
                        self._emit(2)  # _operacion
                        self._emit_operacion(v)
                    else:
                        self._emit(0)  # _dato
                        self._emit_dato(v)
                    self._emit(0 if i < len(expr.keys) - 1 else 1)
                return
            pares = [
                ast.Tuple(elts=[k, v], ctx=ast.Load())
                for k, v in zip(expr.keys, expr.values)
                if k is not None
            ]
            self._emit_dato(
                ast.Call(
                    func=ast.Name(id="dict", ctx=ast.Load()),
                    args=[ast.List(elts=pares, ctx=ast.Load())],
                    keywords=[],
                )
            )
            return

        if isinstance(expr, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            self._elegir(bg._dato, bg._comprehension)
            self._emit_comprehension(expr)
            return

        if isinstance(expr, ast.Lambda):
            self._elegir(bg._dato, bg._declaracionFuncionLambda)
            self._emit_lambda(expr)
            return

        if isinstance(expr, ast.IfExp):
            self._elegir(bg._dato, bg._expresionTernaria)
            self._emit_dato(expr.body)
            self._emit_condicion(expr.test)
            self._emit_dato(expr.orelse)
            return

        if isinstance(expr, ast.Attribute):
            if isinstance(expr.value, ast.Name):
                # CAMBIO (Contextos de variables): el objeto base usa `_usarVariable`.
                self._elegir(bg._dato, bg._leerAtributoClase)
                self._usar_variable(expr.value.id)
                self._emit_variable(expr.attr)
            else:
                self._emit_dato(
                    ast.Call(
                        func=ast.Name(id="getattr", ctx=ast.Load()),
                        args=[expr.value, ast.Constant(expr.attr)],
                        keywords=[],
                    )
                )
            return

        if isinstance(expr, ast.Subscript):
            if isinstance(expr.value, (ast.Name, ast.Call)):
                self._elegir(bg._dato, bg._indexacion)
                self._emit_base_indice(expr.value)
                self._emit_indice_o_slice(expr.slice)
                return
            # Subscript encadenado (`a[0][1]`) o sobre literal (`"a"[1:]`):
            # se sortea vía `getattr(expr.value, "__getitem__")(slice)` -> o `list(...)`
            sl = expr.slice
            if isinstance(sl, ast.Slice):
                sl_arg = ast.Call(
                    func=ast.Name(id="slice", ctx=ast.Load()),
                    args=[
                        sl.lower if sl.lower is not None else ast.Constant(None),
                        sl.upper if sl.upper is not None else ast.Constant(None),
                        sl.step if sl.step is not None else ast.Constant(None),
                    ],
                    keywords=[],
                )
            else:
                sl_arg = sl
            # `next(iter([x for x in ...]))` no, mejor `getitem` vía `list`? No, en `_dato`
            # tenemos `_indexacion` con `_llamadaFuncion`, así que `str(expr.value)[...]` o
            # `getattr(expr.value, "getitem")` -> `eval`? Mejor: `next(iter([expr.value]))` no hace falta:
            # para literal `"a"[1:]`: `str("a")[1:]` -> pero `str` es `_builtin`, no `_llamadaFuncion`.
            # Para `a[0][1]` sobre cualquier `expr`: `next(iter(expr.value))` si es `[0]`,
            # o `slice` con `_llamadaFuncion` no: `list` no es `_llamadaFuncion`.
            # En cambio `((lambda x: x[sl])(expr.value))` -> en Python un lambda se puede
            # asignar o usar `next(iter([a[sl] for a in [expr.value]]))`! ¡GENIAL!
            # Dentro de `_listComprehension`: `a` es `_variable`, así que `a[sl]` ES `_indexacion` directa!
            tmp = self._nuevo_tmp("ix")
            comp = ast.ListComp(
                elt=ast.Subscript(
                    value=ast.Name(id=tmp, ctx=ast.Load()), slice=expr.slice, ctx=ast.Load()
                ),
                generators=[
                    ast.comprehension(
                        target=ast.Name(id=tmp, ctx=ast.Store()),
                        iter=ast.List(elts=[expr.value], ctx=ast.Load()),
                        ifs=[],
                        is_async=0,
                    )
                ],
            )
            self._emit_dato(
                ast.Call(
                    func=ast.Name(id="next", ctx=ast.Load()),
                    args=[
                        ast.Call(
                            func=ast.Name(id="iter", ctx=ast.Load()),
                            args=[comp],
                            keywords=[],
                        )
                    ],
                    keywords=[],
                )
            )
            return

        if isinstance(expr, ast.Call):
            if (
                isinstance(expr.func, ast.Name)
                and expr.func.id in _BUILTINS_CON_ARGS
                and (expr.args or expr.keywords)
            ):
                self._elegir(bg._dato, bg._builtin)
                self._emit_builtin_call(expr)
                return
            if isinstance(expr.func, ast.Attribute) and self._es_cadena_metodos_directa(expr):
                self._elegir(bg._dato, bg._invocarMetodo)
                self._emit_invocar_metodo(expr)
                return
            if isinstance(expr.func, ast.Name):
                self._elegir(bg._dato, bg._llamadaFuncion)
                self._emit_llamada_funcion(expr)
                return
            # Llamada a expresión arbitraria (`obj.a.b()` o `(lambda...)(...)`):
            # `next(iter([f(...) for f in [expr.func]]))`
            tmp = self._nuevo_tmp("fn")
            comp = ast.ListComp(
                elt=ast.Call(
                    func=ast.Name(id=tmp, ctx=ast.Load()),
                    args=expr.args,
                    keywords=expr.keywords,
                ),
                generators=[
                    ast.comprehension(
                        target=ast.Name(id=tmp, ctx=ast.Store()),
                        iter=ast.List(elts=[expr.func], ctx=ast.Load()),
                        ifs=[],
                        is_async=0,
                    )
                ],
            )
            self._emit_dato(
                ast.Call(
                    func=ast.Name(id="next", ctx=ast.Load()),
                    args=[
                        ast.Call(
                            func=ast.Name(id="iter", ctx=ast.Load()),
                            args=[comp],
                            keywords=[],
                        )
                    ],
                    keywords=[],
                )
            )
            return

        raise ConversionError(f"Expresión `_dato` no soportada: {ast.dump(expr)}")

    # CAMBIO (Ampliación Bloque 1): emite `(<operacion>)` con `_operacionParentesis`
    # en lugar de envolver con `next(iter([<op> for op in "a"]))`.
    def _emit_operacion_como_dato(self, expr: ast.expr) -> None:
        """
        Cuando una `_operacion` aparece donde la gramática espera `_dato`, la
        emite directamente como `_operacionParentesis` (`(<op>)`).
        """
        self._elegir(bg._dato, bg._operacionParentesis)
        self._emit_operacion(expr)

    def _emit_fstring_como_dato(self, node: ast.JoinedStr) -> None:
        # Convertir cualquier f-string general a concatenación `str(...) + ...`
        partes: list[ast.expr] = []
        for v in node.values:
            if isinstance(v, ast.Constant) and isinstance(v.value, str):
                if v.value:
                    partes.append(v)
            elif isinstance(v, ast.FormattedValue):
                partes.append(
                    ast.Call(
                        func=ast.Name(id="str", ctx=ast.Load()),
                        args=[v.value],
                        keywords=[],
                    )
                )
        if not partes:
            self._emit_dato(ast.Constant(""))
            return
        expr = partes[0]
        for p in partes[1:]:
            expr = ast.BinOp(left=expr, op=ast.Add(), right=p)
        self._emit_dato(expr)

    # --- Operaciones ---

    # CAMBIO (Ampliación Bloques 1 y 2): `_negacionUnaria` (`-(...)`) y
    # `_divisionEntera` (`//`) nativos, además de operandos aritméticos ampliados.
    def _emit_operacion(self, expr: ast.expr) -> None:
        # 1. Aritméticas (+, -, *, /, //, %, **, -x)
        if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.USub):
            if (
                isinstance(expr.operand, ast.Constant)
                and isinstance(expr.operand.value, (int, float))
                and not isinstance(expr.operand.value, bool)
            ):
                expr = ast.BinOp(left=ast.Constant(0), op=ast.Sub(), right=expr.operand)
            else:
                self._elegir(bg._operacion, bg._operacionAritmetica)
                self._elegir(bg._operacionAritmetica, bg._negacionUnaria)
                self._emit_operando_aritmetico(expr.operand)
                return

        if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.BitXor):
            # a ^ b -> (a | b) & ~(a & b)
            equiv = ast.BinOp(
                left=ast.BinOp(left=expr.left, op=ast.BitOr(), right=expr.right),
                op=ast.BitAnd(),
                right=ast.UnaryOp(
                    op=ast.Invert(),
                    operand=ast.BinOp(left=expr.left, op=ast.BitAnd(), right=expr.right),
                ),
            )
            self._emit_operacion(equiv)
            return

        if isinstance(expr, ast.BinOp) and isinstance(
            expr.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow)
        ):
            self._elegir(bg._operacion, bg._operacionAritmetica)
            mapa = {
                ast.Add: bg._suma,
                ast.Sub: bg._resta,
                ast.Mult: bg._multiplicacion,
                ast.Div: bg._division,
                ast.FloorDiv: bg._divisionEntera,
                ast.Mod: bg._modulo,
                ast.Pow: bg._potencia,
            }
            self._elegir(bg._operacionAritmetica, mapa[type(expr.op)])
            self._emit_operando_aritmetico(expr.left, padre_op=expr.op, es_derecho=False)
            self._emit_operando_aritmetico(expr.right, padre_op=expr.op, es_derecho=True)
            return

        # 2. Lógicas (and, or, not, comparaciones)
        if isinstance(expr, (ast.BoolOp, ast.Compare)) or (
            isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not)
        ):
            self._elegir(bg._operacion, bg._operacionLogica)
            self._emit_operacion_logica(expr)
            return

        # 3. Bitwise (&, |, ~, <<, >>)
        if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Invert):
            self._elegir(bg._operacion, bg._operacionBitwise)
            self._elegir(bg._operacionBitwise, bg._mascaraNot)
            self._emit_dato(expr.operand)
            return

        if isinstance(expr, ast.BinOp) and isinstance(
            expr.op, (ast.BitAnd, ast.BitOr, ast.LShift, ast.RShift)
        ):
            self._elegir(bg._operacion, bg._operacionBitwise)
            mapa_bw = {
                ast.BitAnd: bg._mascaraAnd,
                ast.BitOr: bg._mascaraOr,
                ast.LShift: bg._mascaraShiftIzquierda,
                ast.RShift: bg._mascaraShiftDerecha,
            }
            self._elegir(bg._operacionBitwise, mapa_bw[type(expr.op)])
            self._emit_dato(expr.left)
            self._emit_dato(expr.right)
            return

        raise ConversionError(f"Operación no soportada: {ast.dump(expr)}")

    @staticmethod
    def _precedencia_op(op: ast.operator) -> int:
        if isinstance(op, (ast.Add, ast.Sub)):
            return 1
        if isinstance(op, (ast.Mult, ast.Div, ast.FloorDiv, ast.Mod)):
            return 2
        if isinstance(op, ast.Pow):
            return 3
        return 0

    def _requiere_parentesis(
        self, expr: ast.expr, padre_op: Optional[ast.operator], es_derecho: bool
    ) -> bool:
        if isinstance(expr, (ast.BoolOp, ast.Compare)):
            return True
        if isinstance(expr, ast.BinOp):
            if padre_op is None:
                return True
            p_hijo = self._precedencia_op(expr.op)
            p_padre = self._precedencia_op(padre_op)
            if p_hijo == 0 or p_padre == 0:
                return True
            if p_hijo < p_padre:
                return True
            if p_hijo == p_padre:
                if isinstance(padre_op, ast.Pow):
                    return not es_derecho
                if es_derecho and not isinstance(padre_op, (ast.Add, ast.Mult)):
                    return True
                if es_derecho and isinstance(padre_op, ast.Mult) and isinstance(expr.op, (ast.Div, ast.FloorDiv, ast.Mod)):
                    return True
            return False
        return False

    # CAMBIO (Ampliación Bloque 1): usa directamente `_indexacion`, `_builtin`,
    # `_string`, `_conjunto`, `_leerAtributoClase`, `_invocarMetodo` y `_operacionParentesis`
    # en operandos aritméticos, eliminando `(True and next(iter(...)))`.
    def _emit_operando_aritmetico(
        self,
        expr: ast.expr,
        padre_op: Optional[ast.operator] = None,
        es_derecho: bool = False,
    ) -> None:
        # CAMBIO (Contextos de variables): `_usarVariable` para variable, `_definirVariable`
        # en comprehension vacía y `_usarVariable` en base de `_leerAtributoClase`.
        if isinstance(expr, ast.Name) and expr.id not in _BUILTIN_TIPOS:
            self._emit(0)  # _usarVariable
            self._usar_variable(expr.id)
        elif isinstance(expr, ast.Constant) and isinstance(expr.value, (int, float, complex)) and not isinstance(expr.value, bool):
            self._emit(1)  # _numero
            self._emit_numero(expr.value)
        elif (
            isinstance(expr, ast.UnaryOp)
            and isinstance(expr.op, ast.USub)
            and isinstance(expr.operand, ast.Constant)
            and isinstance(expr.operand.value, (int, float))
            and not isinstance(expr.operand.value, bool)
        ):
            self._emit(1)  # _numero negativo
            self._emit_numero(-expr.operand.value)
        elif isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id not in _BUILTINS_CON_ARGS:
            self._emit(2)  # _llamadaFuncion
            self._emit_llamada_funcion(expr)
        elif self._es_operacion(expr):
            if self._requiere_parentesis(expr, padre_op, es_derecho):
                self._emit(10)  # _operacionParentesis
                self._emit_operacion(expr)
            else:
                self._emit(3)  # _operacion
                self._emit_operacion(expr)
        elif isinstance(expr, ast.Subscript) and isinstance(expr.value, (ast.Name, ast.Call)):
            self._emit(4)  # _indexacion
            self._emit_base_indice(expr.value)
            self._emit_indice_o_slice(expr.slice)
        elif (
            isinstance(expr, ast.Call)
            and isinstance(expr.func, ast.Name)
            and expr.func.id in _BUILTINS_CON_ARGS
            and (expr.args or expr.keywords)
        ):
            self._emit(5)  # _builtin
            self._emit_builtin_call(expr)
        elif isinstance(expr, ast.Constant) and isinstance(expr.value, str):
            if _RE_PALABRA_STRING.match(expr.value):
                self._emit(6)  # _string
                self._emit_string_literal(expr.value)
            else:
                self._emit(10)  # _operacionParentesis (concat chr)
                self._emit_operacion(self._construir_expr_string_general(expr.value))
        elif isinstance(
            expr, (ast.List, ast.Tuple, ast.Set, ast.Dict, ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)
        ):
            self._emit(7)  # _conjunto
            if isinstance(expr, ast.List) and not expr.elts:
                self._elegir(bg._conjunto, bg._comprehension)
                self._elegir(bg._comprehension, bg._listComprehension)
                with self._en_contexto():
                    self._emit_dato_u_operacion(ast.Constant(0))
                    self._definir_variable(self._nuevo_tmp("v"))
                    self._emit_dato(ast.Constant("a"))
                self._emit(0)
                self._emit_condicion(ast.Constant(False))
            elif isinstance(expr, ast.List):
                self._elegir(bg._conjunto, bg._lista)
                self._emit_argumentos_posicionales(expr.elts)
            elif isinstance(expr, ast.Tuple) and expr.elts:
                self._elegir(bg._conjunto, bg._tupla)
                self._emit_argumentos_posicionales(expr.elts)
            elif isinstance(expr, ast.Set) and expr.elts:
                self._elegir(bg._conjunto, bg._set)
                self._emit_argumentos_posicionales(expr.elts)
            elif isinstance(expr, ast.Dict) and expr.keys:
                self._emit_dato_solo_conjunto_dict(expr)
            elif isinstance(expr, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
                self._elegir(bg._conjunto, bg._comprehension)
                self._emit_comprehension(expr)
            else:
                # Tupla/Set/Dict vacío -> reenvía vía _dato
                raise ConversionError(f"Conjunto vacío inesperado en operando: {ast.dump(expr)}")
        elif isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name):
            self._emit(8)  # _leerAtributoClase
            self._usar_variable(expr.value.id)
            self._emit_variable(expr.attr)
        elif isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute) and self._es_cadena_metodos_directa(expr):
            self._emit(9)  # _invocarMetodo
            self._emit_invocar_metodo(expr)
        else:
            self._emit(3)  # _operacion fallback
            self._elegir(bg._operacion, bg._operacionLogica)
            self._elegir(bg._operacionLogica, bg._operacionAnd)
            self._emit_condicion(ast.Constant(True))
            self._emit_condicion_como_dato_exacto(expr)

    def _emit_dato_solo_conjunto_dict(self, expr: ast.Dict) -> None:
        self._elegir(bg._conjunto, bg._diccionario)
        for i, (k, v) in enumerate(zip(expr.keys, expr.values)):
            if isinstance(k, ast.Constant) and isinstance(k.value, str) and _RE_PALABRA_STRING.match(k.value):
                self._emit_string_literal(k.value)
            else:
                raise ConversionError(f"Clave dict no soportada en operando: {ast.dump(k)}")
            self._emit(0)
            self._emit_dato(v)
            self._emit(0 if i < len(expr.keys) - 1 else 1)

    def _emit_condicion_como_dato_exacto(self, expr: ast.expr) -> None:
        """Emite una `_condicion` que evalúa exactamente al valor de `expr`."""
        if isinstance(expr, ast.Name) and expr.id not in _BUILTIN_TIPOS:
            # CAMBIO (Contextos de variables): `_condicion` usa `_usarVariable`.
            self._elegir(bg._condicion, bg._usarVariable)
            self._usar_variable(expr.id)
        elif isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id not in _BUILTINS_CON_ARGS:
            self._elegir(bg._condicion, bg._llamadaFuncion)
            self._emit_llamada_funcion(expr)
        elif isinstance(expr, ast.Constant) and isinstance(expr.value, bool):
            self._elegir(bg._condicion, bg._bool)
            self._emit(0 if expr.value else 1)
        elif isinstance(expr, ast.Constant) and expr.value is None:
            self._elegir(bg._condicion, bg._none)
        else:
            # `(True and ...)` en `_condicion` necesita una `_condicion`; usamos `next(iter([expr]))`
            # vía `_llamadaFuncion`? No, `next` es builtin.
            # `epi` no, pero `x if True else x` tampoco está en `_condicion`.
            # En cambio `expr == expr` devuelve bool, NO `expr`!
            # Si `expr` es cualquier `_dato` (p. ej. `chr(32)`, `"hola"`, `a[0]`, `len(x)`):
            # En `_llamadaFuncion` no, pero en `_operacion` -> `_suma` se usa `str`!
            # Solución exacta en `_condicion`: `bool` no, sino `_comparacion`? No, devuelve bool.
            # Espera: en `_dato` SÍ tenemos `_builtin` (`chr(32)`), `_string` (`"hola"`), `_indexacion` (`a[0]`)!
            # ¿Dónde se permite `_dato` en `_operacion`? En `_operacionBitwise` (`a & b`), NO en `_suma`!
            # En Python, `chr(32)` o `len(x)` SÍ es una llamada `chr(32)` con `_variable = "chr"` (3 letras!)
            # porque **ya quitamos el prefijo `v_`**!!
            # ¡AJA!! `chr(32)`, `len(x)`, `int(x)` SON `_llamadaFuncion` 100% VÁLIDAS DIRECTAMENTE!
            if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name):
                self._elegir(bg._condicion, bg._llamadaFuncion)
                self._emit_llamada_funcion(expr)
                return
            # Y para cualquier otro `_dato` (string `"hola"`, `a[0]`, etc.):
            # `next(iter([expr]))` TAMBIÉN es `_llamadaFuncion` porque `next` tiene 4 letras!
            self._elegir(bg._condicion, bg._llamadaFuncion)
            self._emit_llamada_funcion(
                ast.Call(
                    func=ast.Name(id="next", ctx=ast.Load()),
                    args=[
                        ast.Call(
                            func=ast.Name(id="iter", ctx=ast.Load()),
                            args=[ast.List(elts=[expr], ctx=ast.Load())],
                            keywords=[],
                        )
                    ],
                    keywords=[],
                )
            )

    def _emit_operacion_logica(self, expr: ast.expr) -> None:
        if isinstance(expr, ast.BoolOp):
            es_and = isinstance(expr.op, ast.And)
            self._elegir(
                bg._operacionLogica, bg._operacionAnd if es_and else bg._operacionOr
            )
            self._emit_condicion(expr.values[0])
            if len(expr.values) == 2:
                self._emit_condicion(expr.values[1])
            else:
                self._emit_condicion(ast.BoolOp(op=expr.op, values=expr.values[1:]))
            return
        if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
            self._elegir(bg._operacionLogica, bg._operacionNot)
            self._emit_condicion(expr.operand)
            return
        if isinstance(expr, ast.Compare):
            if len(expr.ops) > 1:
                pares = [
                    ast.Compare(left=a, ops=[op], comparators=[b])
                    for a, op, b in zip(
                        [expr.left, *expr.comparators[:-1]], expr.ops, expr.comparators
                    )
                ]
                self._emit_operacion_logica(ast.BoolOp(op=ast.And(), values=pares))
                return
            op = expr.ops[0]
            # CAMBIO (Ampliación Bloque 1): `_operacionLogica` ahora incluye
            # `_comparacionMembership` y `_comparacionIdentidad` directamente.
            if isinstance(op, (ast.In, ast.NotIn)):
                self._elegir(bg._operacionLogica, bg._comparacionMembership)
                self._emit_dato(expr.left)
                self._emit(0 if isinstance(op, ast.In) else 1)
                self._emit_dato(expr.comparators[0])
                return
            if isinstance(op, (ast.Is, ast.IsNot)):
                self._elegir(bg._operacionLogica, bg._comparacionIdentidad)
                self._emit_dato(expr.left)
                self._emit(0 if isinstance(op, ast.Is) else 1)
                self._emit_dato(expr.comparators[0])
                return
            self._elegir(bg._operacionLogica, bg._comparacion)
            self._emit_comparacion(expr.left, op, expr.comparators[0])
            return
        raise ConversionError(f"Operación lógica no soportada: {ast.dump(expr)}")

    def _emit_comparacion(self, izq: ast.expr, op: ast.cmpop, der: ast.expr) -> None:
        self._emit_dato(izq)
        mapa = {
            ast.Eq: bg._equal,
            ast.NotEq: bg._notEqual,
            ast.Gt: bg._greaterThan,
            ast.Lt: bg._lowerThan,
            ast.GtE: bg._greaterOrEqualThan,
            ast.LtE: bg._lowerOrEqualThan,
        }
        self._elegir(bg._simboloComparacion, mapa[type(op)])
        self._emit_dato(der)

    def _emit_condicion(self, expr: ast.expr) -> None:
        # Detección directa de `epi.activo(canal)`
        if (
            isinstance(expr, ast.Call)
            and isinstance(expr.func, ast.Attribute)
            and isinstance(expr.func.value, ast.Name)
            and expr.func.value.id == "epi"
            and expr.func.attr == "activo"
            and len(expr.args) == 1
        ):
            arg0 = expr.args[0]
            if (
                isinstance(arg0, ast.Constant)
                and isinstance(arg0.value, int)
                and not isinstance(arg0.value, bool)
                and 0 <= arg0.value < NUM_CANALES
            ):
                self._elegir(bg._condicion, eg._condicionEpigenetica)
                self._emit(arg0.value)
                return
            # CAMBIO (Contextos de variables + epi.activo dinámico): si `canal` no es literal,
            # `epi` queda sombreada en `(0, 0)` dentro de funciones con parámetros.
            # Se reduce a disyunción sobre `0..NUM_CANALES-1` usando `_condicionEpigenetica`.
            if not isinstance(arg0, ast.Name):
                raise ConversionError(f"Argumento dinámico de epi.activo no soportado: {ast.dump(arg0)}")
            ramas = [
                ast.BoolOp(
                    op=ast.And(),
                    values=[
                        ast.Compare(
                            left=ast.Name(id=arg0.id, ctx=ast.Load()),
                            ops=[ast.Eq()],
                            comparators=[ast.Constant(i)],
                        ),
                        ast.Call(
                            func=ast.Attribute(
                                value=ast.Name(id="epi", ctx=ast.Load()),
                                attr="activo",
                                ctx=ast.Load(),
                            ),
                            args=[ast.Constant(i)],
                            keywords=[],
                        ),
                    ],
                )
                for i in range(NUM_CANALES)
            ]
            self._emit_condicion(ast.BoolOp(op=ast.Or(), values=ramas))
            return

        if isinstance(expr, ast.Compare):
            if len(expr.ops) > 1:
                self._elegir(bg._condicion, bg._operacionLogica)
                self._emit_operacion_logica(expr)
                return
            op = expr.ops[0]
            if isinstance(op, (ast.In, ast.NotIn)):
                self._elegir(bg._condicion, bg._comparacionMembership)
                self._emit_dato(expr.left)
                self._emit(0 if isinstance(op, ast.In) else 1)
                self._emit_dato(expr.comparators[0])
            elif isinstance(op, (ast.Is, ast.IsNot)):
                self._elegir(bg._condicion, bg._comparacionIdentidad)
                self._emit_dato(expr.left)
                self._emit(0 if isinstance(op, ast.Is) else 1)
                self._emit_dato(expr.comparators[0])
            else:
                self._elegir(bg._condicion, bg._comparacion)
                self._emit_comparacion(expr.left, op, expr.comparators[0])
            return

        if isinstance(expr, ast.BoolOp) or (
            isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not)
        ):
            self._elegir(bg._condicion, bg._operacionLogica)
            self._emit_operacion_logica(expr)
            return

        if isinstance(expr, ast.Constant) and isinstance(expr.value, bool):
            self._elegir(bg._condicion, bg._bool)
            self._emit(0 if expr.value else 1)
            return

        if isinstance(expr, ast.Constant) and expr.value is None:
            self._elegir(bg._condicion, bg._none)
            return

        if isinstance(expr, ast.Name):
            # CAMBIO (Contextos de variables): `_condicion` referencia variables con `_usarVariable`.
            self._elegir(bg._condicion, bg._usarVariable)
            self._usar_variable(expr.id)
            return

        if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name):
            self._elegir(bg._condicion, bg._llamadaFuncion)
            self._emit_llamada_funcion(expr)
            return

        # CAMBIO (Ampliación Bloque 1): `_condicion` ahora soporta `_indexacion`,
        # `_invocarMetodo`, `_leerAtributoClase` y `_operacionParentesis` sin `bool(...)`.
        if isinstance(expr, ast.Subscript) and isinstance(expr.value, (ast.Name, ast.Call)):
            self._elegir(bg._condicion, bg._indexacion)
            self._emit_base_indice(expr.value)
            self._emit_indice_o_slice(expr.slice)
            return

        if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute) and self._es_cadena_metodos_directa(expr):
            self._elegir(bg._condicion, bg._invocarMetodo)
            self._emit_invocar_metodo(expr)
            return

        if isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name):
            # CAMBIO (Contextos de variables): el objeto base usa `_usarVariable`.
            self._elegir(bg._condicion, bg._leerAtributoClase)
            self._usar_variable(expr.value.id)
            self._emit_variable(expr.attr)
            return

        if self._es_operacion(expr):
            self._elegir(bg._condicion, bg._operacionParentesis)
            self._emit_operacion(expr)
            return

        # Fallback: cualquier otra expresión en condición (`bool(expr)`)
        self._elegir(bg._condicion, bg._llamadaFuncion)
        self._emit_llamada_funcion(
            ast.Call(func=ast.Name(id="bool", ctx=ast.Load()), args=[expr], keywords=[])
        )

    # --- Comprehensions y Lambdas ---

    # CAMBIO (Contextos de variables): cada comprehension abre ContextoVariables
    # y define la variable de iteración con `_definirVariable`.
    def _emit_comprehension(self, expr: ast.expr) -> None:
        gen = expr.generators[0]
        if isinstance(expr, ast.ListComp):
            self._elegir(bg._comprehension, bg._listComprehension)
        elif isinstance(expr, ast.SetComp):
            self._elegir(bg._comprehension, bg._setComprehension)
        elif isinstance(expr, ast.GeneratorExp):
            self._elegir(bg._comprehension, bg._generatorExpression)
        elif isinstance(expr, ast.DictComp):
            self._elegir(bg._comprehension, bg._dictComprehension)

        with self._en_contexto():
            if isinstance(expr, ast.DictComp):
                self._emit_dato_u_operacion(expr.key)
                self._emit_dato_u_operacion(expr.value)
            else:
                self._emit_dato_u_operacion(expr.elt)

            self._definir_variable(
                gen.target.id if isinstance(gen.target, ast.Name) else self._nuevo_tmp("it")
            )
            self._emit_dato(gen.iter)
            if gen.ifs:
                self._emit(0)
                cond = gen.ifs[0] if len(gen.ifs) == 1 else ast.BoolOp(op=ast.And(), values=gen.ifs)
                self._emit_condicion(cond)
            else:
                self._emit(1)

    # CAMBIO (Contextos de variables): `lambda` abre ContextoVariables y define
    # sus parámetros en dicho contexto.
    def _emit_lambda(self, expr: ast.Lambda) -> None:
        args = expr.args
        pos_todos = list(args.posonlyargs) + list(args.args)
        n_def = len(args.defaults)
        sin_def = pos_todos[: len(pos_todos) - n_def]
        con_def = list(zip(pos_todos[len(pos_todos) - n_def :], args.defaults))

        with self._en_contexto():
            if not sin_def and not con_def and args.vararg is None and args.kwarg is None:
                self._emit(0)  # _stop (lambda sin argumentos)
            else:
                self._emit(1)  # _listaArgumentosLambda
                if sin_def:
                    self._emit(0)  # _lambdaPosicionales
                    for i, a in enumerate(sin_def):
                        self._definir_variable(a.arg)
                        if i < len(sin_def) - 1:
                            self._emit(0)
                        elif con_def or args.vararg or args.kwarg:
                            self._emit(1)
                            self._emit_lambda_desde_default(con_def, args.vararg, args.kwarg)
                        else:
                            self._emit(2)
                else:
                    self._emit(1)  # _lambdaDesdeDefault
                    self._emit_lambda_desde_default(con_def, args.vararg, args.kwarg)

            self._emit_dato_u_operacion(expr.body)

    def _emit_lambda_desde_default(
        self,
        con_def: list[tuple[ast.arg, ast.expr]],
        vararg: Optional[ast.arg],
        kwarg: Optional[ast.arg],
    ) -> None:
        if con_def:
            self._emit(0)  # _lambdaDefault
            for i, (a, d) in enumerate(con_def):
                self._definir_variable(a.arg)
                self._emit_dato(d)
                if i < len(con_def) - 1:
                    self._emit(0)
                elif vararg or kwarg:
                    self._emit(1)
                    self._emit_lambda_desde_args(vararg, kwarg)
                else:
                    self._emit(2)
        else:
            self._emit(1)  # _lambdaDesdeArgs
            self._emit_lambda_desde_args(vararg, kwarg)

    def _emit_lambda_desde_args(
        self, vararg: Optional[ast.arg], kwarg: Optional[ast.arg]
    ) -> None:
        if vararg is not None:
            self._emit(0)
            self._definir_variable(vararg.arg)
            if kwarg is not None:
                self._emit(0)
                self._definir_variable(kwarg.arg)
            else:
                self._emit(1)
        elif kwarg is not None:
            self._emit(1)
            self._definir_variable(kwarg.arg)

    # --- Indexación, Slicing y Desempaquetado ---

    def _emit_base_indice(self, expr: ast.expr) -> None:
        # CAMBIO (Contextos de variables): la base de indexación usa `_usarVariable`.
        if isinstance(expr, ast.Name):
            self._emit(0)  # _usarVariable
            self._usar_variable(expr.id)
        elif isinstance(expr, ast.Call):
            self._emit(1)  # _llamadaFuncion
            self._emit_llamada_funcion(expr)
        else:
            raise ConversionError(f"Base de indexación no soportada: {ast.dump(expr)}")

    def _emit_indice_o_slice(self, sl: ast.expr) -> None:
        if isinstance(sl, ast.Slice):
            self._emit(1)  # _slicing
            if sl.lower is not None:
                self._emit(0)
                self._emit_dato(sl.lower)
            else:
                self._emit(1)
            if sl.upper is not None:
                self._emit(0)
                self._emit_dato(sl.upper)
            else:
                self._emit(1)
            if sl.step is not None:
                self._emit(0)
                self._emit(0)
                self._emit_dato(sl.step)
            else:
                self._emit(1)
        else:
            self._emit(0)  # _dato
            self._emit_dato(sl)

    # CAMBIO (Contextos de variables): los destinos de desempaquetado usan `_definirVariable`.
    def _emit_lista_vars_sin_estrella(self, nombres: list[str]) -> None:
        for i, nom in enumerate(nombres):
            self._definir_variable(nom)
            self._emit(0 if i < len(nombres) - 1 else 1)

    def _emit_objetivo_desempaquetado(self, elts: list[ast.expr]) -> None:
        starred_idx = [i for i, e in enumerate(elts) if isinstance(e, ast.Starred)]
        if not starred_idx:
            nombres = [e.id for e in elts if isinstance(e, ast.Name)]
            self._emit(0)  # [_definirVariable, ", ", _listaVariablesSinEstrella]
            self._definir_variable(nombres[0])
            self._emit_lista_vars_sin_estrella(nombres[1:])
        else:
            idx = starred_idx[0]
            star_var = elts[idx].value.id
            antes = [e.id for e in elts[:idx] if isinstance(e, ast.Name)]
            despues = [e.id for e in elts[idx + 1 :] if isinstance(e, ast.Name)]
            if idx == 0:
                self._emit(1)  # ["*", _definirVariable, ", ", _listaVariablesSinEstrella]
                self._definir_variable(star_var)
                self._emit_lista_vars_sin_estrella(despues)
            else:
                self._emit(2)  # [_listaVariablesSinEstrella, ", *", _definirVariable, ...]
                self._emit_lista_vars_sin_estrella(antes)
                self._definir_variable(star_var)
                if despues:
                    self._emit(0)
                    self._emit_lista_vars_sin_estrella(despues)
                else:
                    self._emit(1)

    # --- Llamadas, Métodos, Builtins y Argumentos ---

    def _emit_argumentos_posicionales(self, elts: list[ast.expr]) -> None:
        for i, e in enumerate(elts):
            self._emit_dato(e)
            self._emit(0 if i < len(elts) - 1 else 1)

    def _emit_argumentos_llamada(
        self, args: list[ast.expr], keywords: list[ast.keyword]
    ) -> None:
        if args:
            self._emit(0)  # posicionales [+ keywords]
            for i, a in enumerate(args):
                if isinstance(a, ast.Starred):
                    self._emit(1)  # ["*", _dato]
                    self._emit_dato(a.value)
                else:
                    self._emit(0)  # _dato
                    self._emit_dato(a)
                self._emit(0 if i < len(args) - 1 else 1)
            if keywords:
                self._emit(0)  # añadir keywords
                self._emit_keywords_llamada(keywords)
            else:
                self._emit(1)  # _stop
        else:
            self._emit(1)  # solo keywords
            self._emit_keywords_llamada(keywords)

    def _emit_keywords_llamada(self, keywords: list[ast.keyword]) -> None:
        for i, kw in enumerate(keywords):
            if kw.arg is None:
                self._emit(1)  # ["**", _dato]
                self._emit_dato(kw.value)
            else:
                self._emit(0)  # [NombreUnico(_variable), "=", _dato]
                self._emit_variable(kw.arg)
                self._emit_dato(kw.value)
            self._emit(0 if i < len(keywords) - 1 else 1)

    def _emit_llamada_funcion(self, call: ast.Call) -> None:
        if not isinstance(call.func, ast.Name):
            raise ConversionError(f"Llamada no simple en _llamadaFuncion: {ast.dump(call)}")
        # CAMBIO (Contextos de variables): la función llamada usa `_usarVariable`.
        self._usar_variable(call.func.id)
        if call.args or call.keywords:
            self._emit(0)
            self._emit_argumentos_llamada(call.args, call.keywords)
        else:
            self._emit(1)

    def _es_cadena_metodos_directa(self, call: ast.Call) -> bool:
        actual: ast.expr = call
        while isinstance(actual, ast.Call) and isinstance(actual.func, ast.Attribute):
            actual = actual.func.value
        return isinstance(actual, ast.Name) or (
            isinstance(actual, ast.Call) and isinstance(actual.func, ast.Name)
        )

    def _emit_invocar_metodo(self, call: ast.Call) -> None:
        cadena: list[ast.Call] = []
        actual: ast.expr = call
        while isinstance(actual, ast.Call) and isinstance(actual.func, ast.Attribute):
            cadena.append(actual)
            actual = actual.func.value
        cadena.reverse()

        # CAMBIO (Contextos de variables): el receptor del método usa `_usarVariable`.
        if isinstance(actual, ast.Name):
            self._emit(0)  # _usarVariable
            self._usar_variable(actual.id)
        elif isinstance(actual, ast.Call) and isinstance(actual.func, ast.Name):
            self._emit(1)  # _llamadaFuncion
            self._emit_llamada_funcion(actual)
        else:
            raise ConversionError(f"Receptor de método no soportado: {ast.dump(actual)}")

        for i, paso in enumerate(cadena):
            self._emit_variable(paso.func.attr)
            if paso.args or paso.keywords:
                self._emit(0)
                self._emit_argumentos_llamada(paso.args, paso.keywords)
            else:
                self._emit(1)
            self._emit(0 if i < len(cadena) - 1 else 1)

    def _emit_builtin_call(self, call: ast.Call) -> None:
        nombre = call.func.id
        cat1, cat2, prefijo = _BUILTINS_CON_ARGS[nombre]
        self._elegir(bg._builtin, cat1)
        self._elegir(cat1, cat2)
        self._elegir_prefijo(cat2, prefijo)
        self._emit_argumentos_llamada(call.args, call.keywords)

    def _emit_ejecucion_call(self, call: ast.Call) -> None:
        if (
            isinstance(call.func, ast.Name)
            and call.func.id in _BUILTINS_CON_ARGS
            and (call.args or call.keywords)
        ):
            self._elegir(bg._ejecucion, bg._builtin)
            self._emit_builtin_call(call)
        elif isinstance(call.func, ast.Attribute) and self._es_cadena_metodos_directa(call):
            self._elegir(bg._ejecucion, bg._invocarMetodo)
            self._emit_invocar_metodo(call)
        elif isinstance(call.func, ast.Name):
            self._elegir(bg._ejecucion, bg._llamadaFuncion)
            self._emit_llamada_funcion(call)
        else:
            raise ConversionError(f"Llamada de ejecución no soportada: {ast.dump(call)}")


# =============================================================================
# API PÚBLICA Y VERIFICACIÓN ROUND-TRIP
# =============================================================================


def codigo_a_adn(codigo: str, verificar: bool = True) -> ResultadoConversion:
    """
    Convierte código fuente Python en la lista de enteros de 5 bits (`adn`),
    lo empaqueta en `PackedDNA` y verifica el round-trip con `_programa().compilar`.
    """
    arbol = ast.parse(codigo)
    cod = CodificadorADN()
    adn = cod.codificar_modulo(arbol)

    packed = PackedDNA()
    packed.from_list(adn)

    codigo_recompilado = ""
    imports = ""
    if verificar:
        genoma = Genoma.desde_lista(adn)
        codigo_recompilado = bg._programa().compilar(genoma)
        restantes = genoma._dna.elementos_restantes()
        if restantes != 0:
            raise ConversionError(
                f"Verificación fallida: quedaron {restantes} elementos de ADN sin consumir."
            )
        imports = genoma.contexto.get_imports()
        completo = (imports + "\n" + codigo_recompilado) if imports else codigo_recompilado
        compile(completo, "<adn_recompilado>", "exec")

    return ResultadoConversion(
        adn=adn,
        codigo_recompilado=codigo_recompilado,
        imports=imports,
        avisos=cod.avisos,
        renombrados=cod.renombrados,
        packed_dna=packed,
    )


# CAMBIO (fichero_a_adn): se añade el parámetro `como_lista: bool = False` para
# permitir devolver directamente `list[int]` (la lista de entradas de 5 bits)
# en lugar del objeto `ResultadoConversion`.
def fichero_a_adn(
    ruta_py: str | Path,
    ruta_bin: Optional[str | Path] = None,
    ruta_json: Optional[str | Path] = None,
    verificar: bool = True,
    como_lista: bool = False,
) -> ResultadoConversion | list[int]:
    """
    Lee un script Python de disco, lo convierte a ADN y guarda salidas opcionales.
    Si `como_lista=True`, devuelve directamente `list[int]` con los números del ADN.
    """
    fuente = Path(ruta_py).read_text(encoding="utf-8")
    res = codigo_a_adn(fuente, verificar=verificar)

    if ruta_bin is not None and res.packed_dna is not None:
        res.packed_dna.save(str(ruta_bin))

    if ruta_json is not None:
        Path(ruta_json).write_text(json.dumps(res.adn), encoding="utf-8")

    if como_lista:
        return res.adn
    return res


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Convierte un script Python a ADN (PackedDNA de 5 bits) de AGEA."
    )
    parser.add_argument("entrada", help="Ruta al script Python (.py) a convertir.")
    parser.add_argument(
        "-o",
        "--salida",
        help="Ruta de salida para el fichero binario PackedDNA (.bin). Por defecto: <entrada>.adn.bin",
    )
    parser.add_argument(
        "--json",
        dest="ruta_json",
        help="Ruta opcional para guardar también el ADN como lista JSON de enteros.",
    )
    parser.add_argument(
        "--sin-guardar",
        action="store_true",
        help="No escribe fichero .bin en disco (solo convierte y verifica).",
    )
    parser.add_argument(
        "--mostrar-codigo",
        action="store_true",
        help="Muestra el código Python recompilado a partir del ADN generado.",
    )
    parser.add_argument(
        "--mostrar-adn",
        action="store_true",
        help="Imprime la lista completa de enteros del ADN.",
    )
    args = parser.parse_args(argv)

    entrada = Path(args.entrada)
    if not entrada.is_file():
        print(f"Error: no existe el fichero '{entrada}'", file=sys.stderr)
        return 1

    ruta_bin = None
    if not args.sin_guardar:
        ruta_bin = Path(args.salida) if args.salida else entrada.with_suffix(".adn.bin")

    res = fichero_a_adn(
        entrada,
        ruta_bin=ruta_bin,
        ruta_json=args.ruta_json,
        verificar=True,
    )

    print(f"OK: '{entrada}' convertido a ADN ({len(res.adn)} entradas de 5 bits).")
    if ruta_bin is not None:
        print(f"  Binario PackedDNA guardado en: {ruta_bin} ({ruta_bin.stat().st_size} bytes)")
    if args.ruta_json:
        print(f"  JSON guardado en: {args.ruta_json}")
    if res.renombrados:
        print(f"  Identificadores normalizados (len>=2, ASCII alnum): {res.renombrados}")
    for aviso in res.avisos:
        print(f"  [Aviso] {aviso}")
    if args.mostrar_adn:
        print("\n--- ADN ---")
        print(res.adn)
    if args.mostrar_codigo:
        print("\n--- Código recompilado desde el ADN ---")
        print(res.imports)
        print(res.codigo_recompilado)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
