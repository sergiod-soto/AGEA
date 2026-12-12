# Core/Entities/Elementos/Simples/Bot/Funciones/mutador_adn.py

"""
Mutador y operadores genéticos sobre ADN y árbol de nodos para AGEA.

Diseñado para ejecutarse externamente al bot (mundo / hypervisor / gestor de
generaciones) aprovechando los offsets exactos `[adn_offset_min, adn_offset_max]`
y `nodo.nombre` registrados por `elementos.py`, sin modificar `elementos.py`.

Operadores incluidos:
  - `mutar_subarbol`: reemplaza un subárbol `Nodo` por nuevo ADN válido
    generado para esa misma regla gramatical.
  - `mutar_eleccion_puntual`: cambia una `Nodo.Eleccion` concreta dentro de un
    nodo conservando el resto de ramas hermanas.
  - `insertar_en_lista` / `borrar_en_lista`: inserción y borrado estructural en
    listas recursivas de la gramática (`_codigo*`, `_funciones`, etc.).
  - `cruzar_subarboles`: transferencia de subárbol compatible (HGT / cruce)
    con hook opcional para registrar cuarentena en `Epigenoma`.
"""

from __future__ import annotations

import argparse
import random
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

# CAMBIO (Ejecución directa desde CLI): `mutador_adn.py` está 7 niveles bajo
# `python/` (`parents[6]`), asegurando el import de `Core.*` sin `-m`.
_RAIZ_PYTHON = Path(__file__).resolve().parents[6]
if str(_RAIZ_PYTHON) not in sys.path:
    sys.path.insert(0, str(_RAIZ_PYTHON))

from Core.Entities.Elementos.Simples.Bot.ADN.empaquetador import (
    ADNSobranteError,
    PackedDNA,
)
from Core.Entities.Elementos.Simples.Bot.ADN.epigenetica import Epigenoma
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica import base_gramatica
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.elementos import Genoma, Nodo
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.epigenetica_gramatica import (
    envolver_codigo_hgt,
)
from Core.Entities.Elementos.Simples.Bot.Funciones.generador_adn import (
    _INF,
    IndiceGramatica,
    _generar_elemento,
    _modulo_corto,
    generar_sub_adn,
    obtener_indice_gramatica,
)


class ErrorMutacionADN(Exception):
    """Error al localizar nodos, desambiguar reglas o mutar ADN."""


@dataclass
class ResultadoMutacion:
    """Resultado de aplicar un operador de mutación sobre un ADN."""

    adn: list[int]
    tipo: str
    regla: str
    modulo: str
    rango_original: tuple[int, int]
    rango_nuevo: tuple[int, int]
    codigo: Optional[str] = None
    imports: Optional[str] = None
    arbol: Optional[Nodo] = None
    packed_dna: Optional[PackedDNA] = None


@dataclass
class ResultadoHGT:
    """Resultado de transferir un subárbol compatible de donante a receptor."""

    adn: list[int]
    id_bloque: int
    regla: str
    modulo: str
    rango_receptor: tuple[int, int]
    rango_donante: tuple[int, int]
    rango_insertado: tuple[int, int]
    marca_cuarentena: Optional[float] = None
    codigo: Optional[str] = None
    imports: Optional[str] = None
    codigo_hgt_envuelto: Optional[str] = None
    arbol: Optional[Nodo] = None
    packed_dna: Optional[PackedDNA] = None


def _a_lista_adn(adn: list[int] | PackedDNA) -> list[int]:
    if isinstance(adn, PackedDNA):
        if adn.length <= 0:
            return []
        return adn.leer_rango(0, adn.length - 1)
    return list(adn)


def _empaquetar_si_aplica(adn: list[int], devolver_packed: bool) -> Optional[PackedDNA]:
    if not devolver_packed:
        return None
    packed = PackedDNA()
    packed.from_list(adn)
    return packed


# CAMBIO (Control de intensidad [0.0, 1.0]): se añaden utilidades para normalizar
# la intensidad y ponderar la selección de nodos por tamaño de subárbol sin
# limitar la longitud/profundidad máxima de la generación.
def _normalizar_intensidad(intensidad: float) -> float:
    valor = float(intensidad)
    if valor <= 0.0:
        return 0.0
    if valor >= 1.0:
        return 1.0
    return valor


def _elegir_por_intensidad(
    items: list[Any],
    intensidad: float,
    rng: random.Random,
    clave_tamano: Callable[[Any], int],
) -> Any:
    if len(items) == 1 or abs(intensidad - 0.5) < 1e-9:
        return rng.choice(items)

    ordenados = sorted(items, key=clave_tamano)
    n = len(ordenados)
    pesos: list[float] = []
    for i in range(n):
        r = i / (n - 1)
        if intensidad < 0.5:
            alpha = (0.5 - intensidad) * 6.0
            pesos.append((1.0 - r + 0.05) ** alpha)
        else:
            alpha = (intensidad - 0.5) * 4.0
            pesos.append((r + 0.10) ** alpha)
    return rng.choices(ordenados, weights=pesos, k=1)[0]


def _resultado_sin_mutacion(
    lista: list[int],
    verificar: bool,
    empaquetar: bool,
    estado_epigenetico: Optional[dict],
) -> ResultadoMutacion:
    return _finalizar_mutacion(
        list(lista),
        "ninguna",
        base_gramatica._programa,
        (-1, -1),
        (-1, -1),
        verificar,
        empaquetar,
        estado_epigenetico,
    )


def compilar_arbol(
    adn: list[int] | PackedDNA,
    estado_epigenetico: Optional[dict] = None,
    *,
    validar_sintaxis: bool = True,
) -> tuple[Nodo, str, Genoma]:
    """
    Compila `adn` desde `_programa` y verifica consumo del 100% sin sobrantes.

    Nota: usa `Genoma.desde_lista(...)` sin context manager (`with`) porque en
    `elementos.py` la variante en memoria asigna `object()` a `_file`.
    """
    lista = _a_lista_adn(adn)
    genoma = Genoma.desde_lista(lista, estado_epigenetico=estado_epigenetico)
    programa = base_gramatica._programa()
    codigo = programa.compilar(genoma)

    restantes = genoma._dna.elementos_restantes()
    if restantes > 0:
        raise ADNSobranteError(
            f"Compilacion terminada pero quedan {restantes} elementos de ADN sin consumir"
        )

    if validar_sintaxis:
        imports = genoma.contexto.get_imports()
        fuente = (imports + "\n" + codigo) if imports else codigo
        compile(fuente, "<mutador_adn>", "exec")

    return programa, codigo, genoma


def _construir_mapa_padres(raiz: Nodo) -> dict[int, Optional[Nodo]]:
    """Mapea `id(nodo) -> nodo_padre` para todo el árbol compilado."""
    padres: dict[int, Optional[Nodo]] = {id(raiz): None}
    cola = [raiz]
    while cola:
        actual = cola.pop(0)
        for hijo in actual.hijos:
            if isinstance(hijo, Nodo):
                padres[id(hijo)] = actual
                cola.append(hijo)
    return padres


def _compila_rango_exacto(fn: Callable, trozo: list[int]) -> bool:
    """Comprueba si `fn` consume exactamente `trozo` sin sobrantes ni errores."""
    try:
        genoma = Genoma.desde_lista(trozo)
        fn().compilar(genoma)
        return genoma._dna.elementos_restantes() == 0
    except Exception:
        return False


def resolver_regla_nodo(
    nodo: Nodo,
    padre: Optional[Nodo] = None,
    adn: Optional[list[int]] = None,
    *,
    mapa_padres: Optional[dict[int, Optional[Nodo]]] = None,
    indice: Optional[IndiceGramatica] = None,
) -> Callable:
    """
    Resuelve el constructor gramatical exacto de un `Nodo` sin requerir cambios
    en `elementos.py`.

    Desambiguación en cascada ante colisiones (p. ej. `base_gramatica._control`
    vs `strings_pool._control`):
      1. Si el nombre es único en el índice, retorno directo.
      2. Si hay `padre`, se filtran los candidatos que realmente cuelgan de la
         regla del `padre` en el grafo de la gramática.
      3. Si aún queda ambigüedad y se dispone de `adn` + offsets válidos, se
         valida qué candidato consume exactamente `adn[min : max + 1]`.
    """
    idx = indice if indice is not None else obtener_indice_gramatica()
    candidatos = idx.por_nombre.get(nodo.nombre, [])
    if not candidatos:
        raise ErrorMutacionADN(
            f"No existe ninguna regla constructora para el nodo {nodo.nombre!r}"
        )
    if len(candidatos) == 1:
        return candidatos[0]

    if padre is None and mapa_padres is not None:
        padre = mapa_padres.get(id(nodo))

    if padre is not None:
        abuelo = mapa_padres.get(id(padre)) if mapa_padres is not None else None
        try:
            fn_padre = resolver_regla_nodo(
                padre, abuelo, adn, mapa_padres=mapa_padres, indice=idx
            )
            compatibles = [
                fn for fn in candidatos if fn_padre in idx.padres_validos.get(fn, set())
            ]
        except ErrorMutacionADN:
            compatibles = []
        if len(compatibles) == 1:
            return compatibles[0]
        if compatibles:
            candidatos = compatibles

    if adn is not None and nodo.consume_adn():
        trozo = adn[nodo.adn_offset_min : nodo.adn_offset_max + 1]
        exactos = [fn for fn in candidatos if _compila_rango_exacto(fn, trozo)]
        if len(exactos) == 1:
            return exactos[0]
        if exactos:
            candidatos = exactos

    en_base = [fn for fn in candidatos if _modulo_corto(fn) == "base_gramatica"]
    if en_base:
        return en_base[0]
    return candidatos[0]


def _normalizar_filtro_reglas(
    reglas: Optional[Iterable[Callable | str]],
    indice: IndiceGramatica,
) -> Optional[set[Callable]]:
    if reglas is None:
        return None
    resultado: set[Callable] = set()
    for r in reglas:
        resultado.add(indice.resolver_regla(r))
    return resultado


def listar_nodos_mutables(
    raiz: Nodo,
    *,
    adn: Optional[list[int]] = None,
    reglas_permitidas: Optional[Iterable[Callable | str]] = None,
    excluir_reglas: Optional[Iterable[Callable | str]] = None,
) -> list[tuple[Nodo, Optional[Nodo], Callable]]:
    """
    Recorre el árbol y devuelve `(nodo, padre, fn_regla)` para todo nodo que
    haya consumido al menos una entrada de ADN (`nodo.consume_adn()`).
    """
    indice = obtener_indice_gramatica()
    permitidas = _normalizar_filtro_reglas(reglas_permitidas, indice)
    excluidas = _normalizar_filtro_reglas(excluir_reglas, indice) or set()
    mapa_padres = _construir_mapa_padres(raiz)

    salida: list[tuple[Nodo, Optional[Nodo], Callable]] = []
    cola: list[Nodo] = [raiz]
    while cola:
        actual = cola.pop(0)
        padre = mapa_padres.get(id(actual))
        if actual.consume_adn():
            try:
                fn = resolver_regla_nodo(
                    actual, padre, adn, mapa_padres=mapa_padres, indice=indice
                )
            except ErrorMutacionADN:
                fn = None
            if fn is not None and fn not in excluidas:
                if permitidas is None or fn in permitidas:
                    salida.append((actual, padre, fn))
        for hijo in actual.hijos:
            if isinstance(hijo, Nodo):
                cola.append(hijo)
    return salida


def _finalizar_mutacion(
    nuevo_adn: list[int],
    tipo: str,
    fn: Callable,
    rango_original: tuple[int, int],
    rango_nuevo: tuple[int, int],
    verificar: bool,
    empaquetar: bool,
    estado_epigenetico: Optional[dict],
) -> ResultadoMutacion:
    codigo: Optional[str] = None
    imports: Optional[str] = None
    arbol: Optional[Nodo] = None
    if verificar:
        arbol, codigo, genoma = compilar_arbol(
            nuevo_adn, estado_epigenetico=estado_epigenetico, validar_sintaxis=True
        )
        imports = genoma.contexto.get_imports()
    return ResultadoMutacion(
        adn=nuevo_adn,
        tipo=tipo,
        regla=fn.__name__,
        modulo=_modulo_corto(fn),
        rango_original=rango_original,
        rango_nuevo=rango_nuevo,
        codigo=codigo,
        imports=imports,
        arbol=arbol,
        packed_dna=_empaquetar_si_aplica(nuevo_adn, empaquetar),
    )


# ---------------------------------------------------------------------------
# 1. Mutación de subárbol y mutación puntual de elección
# ---------------------------------------------------------------------------


# CAMBIO (Control de intensidad [0.0, 1.0]): `mutar_subarbol` acepta `intensidad`;
# 0.0 no muta nada y valores mayores desplazan la selección hacia subárboles grandes.
def mutar_subarbol(
    adn: list[int] | PackedDNA,
    nodo: Optional[Nodo] = None,
    *,
    padre: Optional[Nodo] = None,
    arbol: Optional[Nodo] = None,
    reglas_permitidas: Optional[Iterable[Callable | str]] = None,
    excluir_reglas: Optional[Iterable[Callable | str]] = ("_programa",),
    intensidad: float = 0.5,
    max_profundidad: Optional[int] = None,
    max_longitud: Optional[int] = None,
    rng: Optional[random.Random] = None,
    verificar: bool = True,
    empaquetar: bool = False,
    estado_epigenetico: Optional[dict] = None,
) -> ResultadoMutacion:
    """
    Sustituye `adn[min : max+1]` del `nodo` elegido por un nuevo sub-ADN
    generado para esa misma regla gramatical.
    Si `intensidad == 0`, devuelve el ADN intacto sin mutar.
    """
    lista = _a_lista_adn(adn)
    intensidad_norm = _normalizar_intensidad(intensidad)
    if intensidad_norm == 0.0:
        return _resultado_sin_mutacion(lista, verificar, empaquetar, estado_epigenetico)

    generador = rng if rng is not None else random.Random()
    indice = obtener_indice_gramatica()

    if arbol is None:
        arbol, _, _ = compilar_arbol(
            lista, estado_epigenetico=estado_epigenetico, validar_sintaxis=False
        )
    mapa_padres = _construir_mapa_padres(arbol)

    if nodo is None:
        candidatos = listar_nodos_mutables(
            arbol,
            adn=lista,
            reglas_permitidas=reglas_permitidas,
            excluir_reglas=excluir_reglas,
        )
        if not candidatos:
            raise ErrorMutacionADN(
                "No se encontraron nodos mutables con consumo de ADN."
            )
        nodo, padre, fn = _elegir_por_intensidad(
            candidatos,
            intensidad_norm,
            generador,
            lambda c: c[0].adn_offset_max - c[0].adn_offset_min + 1,
        )
    else:
        if not nodo.consume_adn():
            raise ErrorMutacionADN(
                f"El nodo {nodo.nombre!r} no consume ADN y no puede mutarse."
            )
        fn = resolver_regla_nodo(
            nodo, padre, lista, mapa_padres=mapa_padres, indice=indice
        )

    ini, fin = nodo.adn_offset_min, nodo.adn_offset_max
    nuevo_trozo = generar_sub_adn(
        fn,
        max_profundidad=max_profundidad,
        max_longitud=max_longitud,
        rng=generador,
    )
    nuevo_adn = lista[:ini] + nuevo_trozo + lista[fin + 1 :]
    rango_nuevo = (ini, ini + len(nuevo_trozo) - 1) if nuevo_trozo else (-1, -1)

    return _finalizar_mutacion(
        nuevo_adn,
        "subarbol",
        fn,
        (ini, fin),
        rango_nuevo,
        verificar,
        empaquetar,
        estado_epigenetico,
    )


def _registrar_elecciones_directas(
    elemento: Any,
    cursor: list[int],
    trozo: list[int],
    registros: list[tuple[int, int, Nodo.Eleccion, int]],
) -> None:
    """
    Recorre los items propios de una regla (sin entrar en sub-nodos callable)
    para localizar el rango exacto `[ini, fin]` de cada `Nodo.Eleccion` directa.
    """
    if isinstance(elemento, str) or isinstance(elemento, Nodo.Import):
        return
    if callable(elemento):
        genoma = Genoma.desde_lista(trozo[cursor[0] :])
        elemento().compilar(genoma)
        consumidos = genoma.contexto.ite
        cursor[0] += consumidos
        return
    if isinstance(elemento, Nodo.Eleccion):
        ini = cursor[0]
        idx = trozo[ini]
        cursor[0] += 1
        _consumir_opcion_sin_registrar(elemento.opciones[idx], cursor, trozo)
        fin = cursor[0] - 1
        registros.append((ini, fin, elemento, idx))
        return
    if isinstance(
        elemento, (Nodo, Nodo.Tab, Nodo.AmbitoNombres, Nodo.IdentificadorSeguro)
    ):
        for sub in elemento.items:
            _registrar_elecciones_directas(sub, cursor, trozo, registros)
        return
    if isinstance(elemento, Nodo.NombreUnico):
        _registrar_elecciones_directas(elemento.item, cursor, trozo, registros)
        return
    if isinstance(elemento, list):
        for sub in elemento:
            _registrar_elecciones_directas(sub, cursor, trozo, registros)


def _consumir_opcion_sin_registrar(
    elemento: Any, cursor: list[int], trozo: list[int]
) -> None:
    if isinstance(elemento, str) or isinstance(elemento, Nodo.Import):
        return
    if callable(elemento):
        genoma = Genoma.desde_lista(trozo[cursor[0] :])
        elemento().compilar(genoma)
        cursor[0] += genoma.contexto.ite
        return
    if isinstance(elemento, Nodo.Eleccion):
        idx = trozo[cursor[0]]
        cursor[0] += 1
        _consumir_opcion_sin_registrar(elemento.opciones[idx], cursor, trozo)
        return
    if isinstance(
        elemento, (Nodo, Nodo.Tab, Nodo.AmbitoNombres, Nodo.IdentificadorSeguro)
    ):
        for sub in elemento.items:
            _consumir_opcion_sin_registrar(sub, cursor, trozo)
        return
    if isinstance(elemento, Nodo.NombreUnico):
        _consumir_opcion_sin_registrar(elemento.item, cursor, trozo)
        return
    if isinstance(elemento, list):
        for sub in elemento:
            _consumir_opcion_sin_registrar(sub, cursor, trozo)


def _regla_tiene_eleccion_multiple(fn: Callable, indice: IndiceGramatica) -> bool:
    """True si la regla tiene alguna Eleccion directa con >= 2 opciones terminales."""
    plantilla = indice.plantillas.get(fn) or fn()
    pila = list(plantilla.items)
    while pila:
        el = pila.pop(0)
        if isinstance(el, Nodo.Eleccion):
            validas = sum(
                1 for op in el.opciones if indice.profundidad_min_elemento(op) < _INF
            )
            if validas >= 2:
                return True
            for op in el.opciones:
                if not callable(op):
                    pila.append(op)
        elif isinstance(
            el, (Nodo, Nodo.Tab, Nodo.AmbitoNombres, Nodo.IdentificadorSeguro)
        ):
            pila.extend(el.items)
        elif isinstance(el, Nodo.NombreUnico):
            pila.append(el.item)
        elif isinstance(el, list):
            pila.extend(el)
    return False


# CAMBIO (Control de intensidad [0.0, 1.0]): `mutar_eleccion_puntual` acepta
# `intensidad` (0 = sin cambios; >0 pondera la elección de nodo y sub-elección).
def mutar_eleccion_puntual(
    adn: list[int] | PackedDNA,
    nodo: Optional[Nodo] = None,
    *,
    padre: Optional[Nodo] = None,
    arbol: Optional[Nodo] = None,
    intensidad: float = 0.5,
    max_profundidad: Optional[int] = None,
    max_longitud: Optional[int] = None,
    rng: Optional[random.Random] = None,
    verificar: bool = True,
    empaquetar: bool = False,
    estado_epigenetico: Optional[dict] = None,
) -> ResultadoMutacion:
    """
    Cambia una única `Nodo.Eleccion` directa de `nodo` a otra alternativa válida,
    preservando intactas las ramas hermanas dentro del mismo nodo.
    """
    lista = _a_lista_adn(adn)
    intensidad_norm = _normalizar_intensidad(intensidad)
    if intensidad_norm == 0.0:
        return _resultado_sin_mutacion(lista, verificar, empaquetar, estado_epigenetico)

    generador = rng if rng is not None else random.Random()
    indice = obtener_indice_gramatica()

    if arbol is None:
        arbol, _, _ = compilar_arbol(
            lista, estado_epigenetico=estado_epigenetico, validar_sintaxis=False
        )
    mapa_padres = _construir_mapa_padres(arbol)

    if nodo is None:
        candidatos = [
            (n, p, fn)
            for n, p, fn in listar_nodos_mutables(arbol, adn=lista)
            if _regla_tiene_eleccion_multiple(fn, indice)
        ]
        if not candidatos:
            raise ErrorMutacionADN(
                "No se encontraron nodos con Nodo.Eleccion multi-opción."
            )
        nodo, padre, fn = _elegir_por_intensidad(
            candidatos,
            intensidad_norm,
            generador,
            lambda c: c[0].adn_offset_max - c[0].adn_offset_min + 1,
        )
    else:
        if not nodo.consume_adn():
            raise ErrorMutacionADN(f"El nodo {nodo.nombre!r} no consume ADN.")
        fn = resolver_regla_nodo(
            nodo, padre, lista, mapa_padres=mapa_padres, indice=indice
        )

    ini, fin = nodo.adn_offset_min, nodo.adn_offset_max
    trozo = lista[ini : fin + 1]
    registros: list[tuple[int, int, Nodo.Eleccion, int]] = []
    _registrar_elecciones_directas(fn().items, [0], trozo, registros)

    mult = [
        r
        for r in registros
        if sum(
            1
            for i, op in enumerate(r[2].opciones)
            if i != r[3] and indice.profundidad_min_elemento(op) < _INF
        )
        >= 1
    ]
    if not mult:
        raise ErrorMutacionADN(
            f"El nodo {nodo.nombre!r} no tiene elecciones alternativas disponibles."
        )

    rel_ini, rel_fin, eleccion, old_idx = generador.choice(mult)
    alternativas = [
        i
        for i, op in enumerate(eleccion.opciones)
        if i != old_idx and indice.profundidad_min_elemento(op) < _INF
    ]
    new_idx = generador.choice(alternativas)

    nuevo_sub_eleccion = [new_idx]
    _generar_elemento(
        eleccion.opciones[new_idx],
        indice,
        nuevo_sub_eleccion,
        0,
        max_profundidad,
        max_longitud,
        220,
        generador,
    )

    abs_ini = ini + rel_ini
    abs_fin = ini + rel_fin
    nuevo_adn = lista[:abs_ini] + nuevo_sub_eleccion + lista[abs_fin + 1 :]
    rango_nuevo = (abs_ini, abs_ini + len(nuevo_sub_eleccion) - 1)

    return _finalizar_mutacion(
        nuevo_adn,
        "puntual",
        fn,
        (abs_ini, abs_fin),
        rango_nuevo,
        verificar,
        empaquetar,
        estado_epigenetico,
    )


# ---------------------------------------------------------------------------
# 2. Inserción y borrado estructural en listas recursivas
# ---------------------------------------------------------------------------


@dataclass
class _EspecificacionLista:
    fn: Callable
    items_elemento: list[Any]
    pos_eleccion_cola: int
    idx_continuar: int
    idx_stop: int
    envuelto_en_eleccion: bool = False


def _analizar_regla_lista(fn: Callable) -> Optional[_EspecificacionLista]:
    """
    Detecta si `fn` sigue el patrón de lista recursiva de la gramática
    (elemento + `Eleccion([..., fn], _stop)` o `Eleccion([[..., fn], _stop])`).
    """
    plantilla = fn()
    if not isinstance(plantilla, Nodo):
        return None
    items = plantilla.items

    for i in range(len(items) - 1, -1, -1):
        el = items[i]
        if not isinstance(el, Nodo.Eleccion):
            continue
        # Verificar que tras `i` solo hay strings constantes (como "\n" en _funciones).
        if any(not isinstance(posterior, str) for posterior in items[i + 1 :]):
            continue

        idx_stop = None
        idx_cont = None
        for idx, op in enumerate(el.opciones):
            if op is base_gramatica._stop:
                idx_stop = idx
            elif op is fn or (isinstance(op, list) and op and op[-1] is fn):
                idx_cont = idx

        if idx_stop is None or idx_cont is None:
            continue

        if i > 0:
            return _EspecificacionLista(
                fn=fn,
                items_elemento=list(items[:i]),
                pos_eleccion_cola=i,
                idx_continuar=idx_cont,
                idx_stop=idx_stop,
                envuelto_en_eleccion=False,
            )

        op_cont = el.opciones[idx_cont]
        if isinstance(op_cont, list) and len(op_cont) > 1 and op_cont[-1] is fn:
            return _EspecificacionLista(
                fn=fn,
                items_elemento=list(op_cont[:-1]),
                pos_eleccion_cola=0,
                idx_continuar=idx_cont,
                idx_stop=idx_stop,
                envuelto_en_eleccion=True,
            )

    return None


def _recolectar_cadenas_lista(
    raiz: Nodo,
    adn: list[int],
    reglas_lista: Optional[set[Callable]] = None,
) -> list[tuple[list[Nodo], _EspecificacionLista]]:
    """
    Encuentra todas las cadenas completas `[L_0, L_1, ..., L_{k-1}]` de nodos
    de lista recursiva dentro de `raiz` (sin duplicar sufijos).
    """
    indice = obtener_indice_gramatica()
    mapa_padres = _construir_mapa_padres(raiz)
    specs_cache: dict[Callable, Optional[_EspecificacionLista]] = {}
    cadenas: list[tuple[list[Nodo], _EspecificacionLista]] = []

    def _get_spec(fn: Callable) -> Optional[_EspecificacionLista]:
        if fn not in specs_cache:
            specs_cache[fn] = _analizar_regla_lista(fn)
        return specs_cache[fn]

    cola: list[Nodo] = [raiz]
    en_cadena: set[int] = set()
    while cola:
        actual = cola.pop(0)
        for h in actual.hijos:
            if isinstance(h, Nodo):
                cola.append(h)

        if id(actual) in en_cadena or not actual.consume_adn():
            continue

        try:
            fn = resolver_regla_nodo(
                actual,
                mapa_padres.get(id(actual)),
                adn,
                mapa_padres=mapa_padres,
                indice=indice,
            )
        except ErrorMutacionADN:
            continue

        if reglas_lista is not None and fn not in reglas_lista:
            continue

        spec = _get_spec(fn)
        if spec is None:
            continue

        # Construir la cadena completa desde `actual` hacia adelante.
        cadena = [actual]
        en_cadena.add(id(actual))
        cursor = actual
        while cursor.hijos and isinstance(cursor.hijos[-1], Nodo):
            siguiente = cursor.hijos[-1]
            if siguiente.nombre == fn.__name__ and siguiente.consume_adn():
                cadena.append(siguiente)
                en_cadena.add(id(siguiente))
                cursor = siguiente
            else:
                break

        # Solo tratamos cadenas terminadas limpiamente en `_stop` (o en una transición
        # de parámetros, donde el último elemento igualmente cierra con `_stop` o sigue).
        cadenas.append((cadena, spec))

    return cadenas


def _cadena_desde_nodo(
    nodo_lista: Nodo, adn: list[int], padre: Optional[Nodo] = None
) -> tuple[list[Nodo], _EspecificacionLista]:
    indice = obtener_indice_gramatica()
    fn = resolver_regla_nodo(nodo_lista, padre, adn, indice=indice)
    spec = _analizar_regla_lista(fn)
    if spec is None:
        raise ErrorMutacionADN(
            f"La regla {_modulo_corto(fn)}.{fn.__name__} no es una lista recursiva soportada."
        )
    cadena = [nodo_lista]
    cursor = nodo_lista
    while cursor.hijos and isinstance(cursor.hijos[-1], Nodo):
        siguiente = cursor.hijos[-1]
        if siguiente.nombre == fn.__name__ and siguiente.consume_adn():
            cadena.append(siguiente)
            cursor = siguiente
        else:
            break
    return cadena, spec


# CAMBIO (Control de intensidad [0.0, 1.0]): `insertar_en_lista` acepta `intensidad`.
def insertar_en_lista(
    adn: list[int] | PackedDNA,
    nodo_lista: Optional[Nodo] = None,
    *,
    padre: Optional[Nodo] = None,
    arbol: Optional[Nodo] = None,
    reglas_permitidas: Optional[Iterable[Callable | str]] = (
        "_codigo",
        "_codigoFuncion",
        "_codigoBucle",
        "_codigoFuncionAsincrona",
        "_codigoGenerador",
        "_codigoBucleAsincrono",
        "_funciones",
    ),
    posicion: int | str = "aleatoria",
    intensidad: float = 0.5,
    max_profundidad: Optional[int] = None,
    max_longitud: Optional[int] = None,
    rng: Optional[random.Random] = None,
    verificar: bool = True,
    empaquetar: bool = False,
    estado_epigenetico: Optional[dict] = None,
) -> ResultadoMutacion:
    """
    Inserta un nuevo elemento generado en una lista recursiva de la gramática.
    `posicion` puede ser `"inicio"`, `"final"`, `"aleatoria"` o un entero `0..len(cadena)`.
    """
    lista = _a_lista_adn(adn)
    intensidad_norm = _normalizar_intensidad(intensidad)
    if intensidad_norm == 0.0:
        return _resultado_sin_mutacion(lista, verificar, empaquetar, estado_epigenetico)

    generador = rng if rng is not None else random.Random()
    indice = obtener_indice_gramatica()

    if arbol is None:
        arbol, _, _ = compilar_arbol(
            lista, estado_epigenetico=estado_epigenetico, validar_sintaxis=False
        )

    if nodo_lista is not None:
        cadena, spec = _cadena_desde_nodo(nodo_lista, lista, padre)
    else:
        reglas = _normalizar_filtro_reglas(reglas_permitidas, indice)
        cadenas = _recolectar_cadenas_lista(arbol, lista, reglas)
        if not cadenas:
            raise ErrorMutacionADN(
                "No se encontraron listas recursivas elegibles para inserción."
            )
        cadena, spec = _elegir_por_intensidad(
            cadenas,
            intensidad_norm,
            generador,
            lambda par: par[0][-1].adn_offset_max - par[0][0].adn_offset_min + 1,
        )

    # Descartar inserción al final si el último nodo de la cadena no cierra en `_stop`
    # (p. ej. `_parametrosPosicionales` que transiciona a `_parametrosDesdeDefault`).
    ultimo = cadena[-1]
    termina_en_stop = (
        bool(ultimo.hijos)
        and isinstance(ultimo.hijos[-1], Nodo)
        and ultimo.hijos[-1].nombre == "_stop"
    )

    max_pos = len(cadena) if termina_en_stop else len(cadena) - 1
    if posicion == "inicio":
        pos = 0
    elif posicion == "final":
        pos = max_pos
    elif posicion == "aleatoria":
        pos = generador.randint(0, max_pos)
    elif isinstance(posicion, int):
        pos = max(0, min(posicion, max_pos))
    else:
        raise ErrorMutacionADN(f"Posición de inserción inválida: {posicion!r}")

    elem_adn: list[int] = []
    _generar_elemento(
        spec.items_elemento,
        indice,
        elem_adn,
        0,
        max_profundidad,
        max_longitud,
        220,
        generador,
    )

    if pos < len(cadena):
        objetivo = cadena[pos]
        offset = objetivo.adn_offset_min
        if spec.envuelto_en_eleccion:
            inserto = [spec.idx_continuar] + elem_adn
        else:
            inserto = elem_adn + [spec.idx_continuar]
        nuevo_adn = lista[:offset] + inserto + lista[offset:]
        rango_orig = (offset, offset - 1)
        rango_nuevo = (offset, offset + len(inserto) - 1)
    else:
        # Insertar al final: cambiar `_stop` del último nodo por `idx_continuar`
        # y añadir el nuevo elemento cerrado con `_stop`.
        if spec.envuelto_en_eleccion:
            raise ErrorMutacionADN(
                f"Inserción al final no soportada en lista envuelta {spec.fn.__name__}"
            )
        offset_stop = ultimo.adn_offset_max
        bloque = [spec.idx_continuar] + elem_adn + [spec.idx_stop]
        nuevo_adn = lista[:offset_stop] + bloque + lista[offset_stop + 1 :]
        rango_orig = (offset_stop, offset_stop)
        rango_nuevo = (offset_stop, offset_stop + len(bloque) - 1)

    return _finalizar_mutacion(
        nuevo_adn,
        "insercion",
        spec.fn,
        rango_orig,
        rango_nuevo,
        verificar,
        empaquetar,
        estado_epigenetico,
    )


# CAMBIO (Control de intensidad [0.0, 1.0]): `borrar_en_lista` acepta `intensidad`.
def borrar_en_lista(
    adn: list[int] | PackedDNA,
    nodo_lista: Optional[Nodo] = None,
    *,
    padre: Optional[Nodo] = None,
    arbol: Optional[Nodo] = None,
    reglas_permitidas: Optional[Iterable[Callable | str]] = (
        "_codigo",
        "_codigoFuncion",
        "_codigoBucle",
        "_codigoFuncionAsincrona",
        "_codigoGenerador",
        "_codigoBucleAsincrono",
        "_funciones",
    ),
    indice_elemento: Optional[int] = None,
    intensidad: float = 0.5,
    rng: Optional[random.Random] = None,
    verificar: bool = True,
    empaquetar: bool = False,
    estado_epigenetico: Optional[dict] = None,
) -> ResultadoMutacion:
    """
    Elimina un elemento de una lista recursiva con >= 2 elementos (las listas
    de la gramática exigen al menos 1 elemento, o bien terminan en `_stop`).
    """
    lista = _a_lista_adn(adn)
    intensidad_norm = _normalizar_intensidad(intensidad)
    if intensidad_norm == 0.0:
        return _resultado_sin_mutacion(lista, verificar, empaquetar, estado_epigenetico)

    generador = rng if rng is not None else random.Random()
    indice = obtener_indice_gramatica()

    if arbol is None:
        arbol, _, _ = compilar_arbol(
            lista, estado_epigenetico=estado_epigenetico, validar_sintaxis=False
        )

    if nodo_lista is not None:
        cadena, spec = _cadena_desde_nodo(nodo_lista, lista, padre)
        if len(cadena) < 2 and not spec.envuelto_en_eleccion:
            raise ErrorMutacionADN(
                f"La lista {spec.fn.__name__} solo tiene {len(cadena)} elemento(s) "
                "y no puede quedar vacía."
            )
    else:
        reglas = _normalizar_filtro_reglas(reglas_permitidas, indice)
        cadenas = [
            (c, s)
            for c, s in _recolectar_cadenas_lista(arbol, lista, reglas)
            if len(c) >= 2
        ]
        if not cadenas:
            raise ErrorMutacionADN(
                "No hay listas recursivas con >= 2 elementos para borrar."
            )
        cadena, spec = _elegir_por_intensidad(
            cadenas,
            intensidad_norm,
            generador,
            lambda par: par[0][-1].adn_offset_max - par[0][0].adn_offset_min + 1,
        )

    ultimo = cadena[-1]
    termina_en_stop = (
        bool(ultimo.hijos)
        and isinstance(ultimo.hijos[-1], Nodo)
        and ultimo.hijos[-1].nombre == "_stop"
    )

    max_idx = len(cadena) - 1 if termina_en_stop else len(cadena) - 2
    if max_idx < 0:
        raise ErrorMutacionADN(
            f"La cadena de {spec.fn.__name__} no permite borrado seguro."
        )

    pos = (
        generador.randint(0, max_idx)
        if indice_elemento is None
        else max(0, min(indice_elemento, max_idx))
    )

    objetivo = cadena[pos]
    if pos < len(cadena) - 1:
        siguiente = cadena[pos + 1]
        ini, fin = objetivo.adn_offset_min, siguiente.adn_offset_min - 1
        nuevo_adn = lista[:ini] + lista[fin + 1 :]
        rango_orig = (ini, fin)
        rango_nuevo = (ini, ini - 1)
    else:
        # Borrar el último elemento cuando cierra en `_stop`: el penúltimo pasa a `_stop`.
        if spec.envuelto_en_eleccion:
            ini, fin = objetivo.adn_offset_min, objetivo.adn_offset_max
            nuevo_adn = lista[:ini] + [spec.idx_stop] + lista[fin + 1 :]
            rango_orig = (ini, fin)
            rango_nuevo = (ini, ini)
        else:
            offset_cola_prev = objetivo.adn_offset_min - 1
            fin = objetivo.adn_offset_max
            nuevo_adn = lista[:offset_cola_prev] + [spec.idx_stop] + lista[fin + 1 :]
            rango_orig = (offset_cola_prev, fin)
            rango_nuevo = (offset_cola_prev, offset_cola_prev)

    return _finalizar_mutacion(
        nuevo_adn,
        "borrado",
        spec.fn,
        rango_orig,
        rango_nuevo,
        verificar,
        empaquetar,
        estado_epigenetico,
    )


# ---------------------------------------------------------------------------
# 3. Cruce / Transferencia Génica Horizontal (HGT)
# ---------------------------------------------------------------------------


# CAMBIO (Control de intensidad [0.0, 1.0]): `cruzar_subarboles` acepta `intensidad`
# (0 = sin transferencia; >0 escala el tamaño de nodo seleccionado).
def cruzar_subarboles(
    adn_receptor: list[int] | PackedDNA,
    adn_donante: list[int] | PackedDNA,
    *,
    reglas_compatibles: Optional[Iterable[Callable | str]] = None,
    nodo_receptor: Optional[Nodo] = None,
    nodo_donante: Optional[Nodo] = None,
    epi_receptor: Optional[Epigenoma] = None,
    id_bloque: Optional[int] = None,
    defensa_inmune: float = 0.85,
    intensidad: float = 0.5,
    rng: Optional[random.Random] = None,
    verificar: bool = True,
    empaquetar: bool = False,
    estado_epigenetico: Optional[dict] = None,
) -> ResultadoHGT:
    """
    Inyecta un subárbol del donante sobre un nodo compatible (misma regla
    gramatical resuelta) del receptor.

    Si se proporciona `epi_receptor`, registra el fragmento en cuarentena
    epigenética (`epi_receptor.registrar_cuarentena`) y genera la versión
    envuelta opcionalmente con `envolver_codigo_hgt` del código compilado del
    bloque donante.
    """
    lista_rec = _a_lista_adn(adn_receptor)
    intensidad_norm = _normalizar_intensidad(intensidad)
    if intensidad_norm == 0.0:
        codigo_noop: Optional[str] = None
        imports_noop: Optional[str] = None
        arbol_noop: Optional[Nodo] = None
        if verificar:
            arbol_noop, codigo_noop, gen_noop = compilar_arbol(
                lista_rec, estado_epigenetico=estado_epigenetico, validar_sintaxis=True
            )
            imports_noop = gen_noop.contexto.get_imports()
        return ResultadoHGT(
            adn=list(lista_rec),
            id_bloque=0,
            regla="_programa",
            modulo="base_gramatica",
            rango_receptor=(-1, -1),
            rango_donante=(-1, -1),
            rango_insertado=(-1, -1),
            marca_cuarentena=None,
            codigo=codigo_noop,
            imports=imports_noop,
            codigo_hgt_envuelto=None,
            arbol=arbol_noop,
            packed_dna=_empaquetar_si_aplica(lista_rec, empaquetar),
        )

    lista_don = _a_lista_adn(adn_donante)
    generador = rng if rng is not None else random.Random()
    indice = obtener_indice_gramatica()

    arbol_rec, _, _ = compilar_arbol(
        lista_rec, estado_epigenetico=estado_epigenetico, validar_sintaxis=False
    )
    arbol_don, _, _ = compilar_arbol(lista_don, validar_sintaxis=False)

    if nodo_receptor is not None and nodo_donante is not None:
        if not nodo_receptor.consume_adn() or not nodo_donante.consume_adn():
            raise ErrorMutacionADN("Ambos nodos en HGT deben consumir ADN.")
        fn_rec = resolver_regla_nodo(
            nodo_receptor,
            _construir_mapa_padres(arbol_rec).get(id(nodo_receptor)),
            lista_rec,
            indice=indice,
        )
        fn_don = resolver_regla_nodo(
            nodo_donante,
            _construir_mapa_padres(arbol_don).get(id(nodo_donante)),
            lista_don,
            indice=indice,
        )
        if fn_rec is not fn_don:
            raise ErrorMutacionADN(
                f"Reglas incompatibles en HGT: {fn_rec.__name__} vs {fn_don.__name__}"
            )
        fn = fn_rec
    else:
        nodos_rec = listar_nodos_mutables(
            arbol_rec,
            adn=lista_rec,
            reglas_permitidas=reglas_compatibles,
            excluir_reglas=("_programa",),
        )
        nodos_don = listar_nodos_mutables(
            arbol_don,
            adn=lista_don,
            reglas_permitidas=reglas_compatibles,
            excluir_reglas=("_programa",),
        )
        por_fn_don: dict[Callable, list[Nodo]] = {}
        for n, _, fn_d in nodos_don:
            por_fn_don.setdefault(fn_d, []).append(n)

        parejas = [
            (n_r, fn_r, por_fn_don[fn_r])
            for n_r, _, fn_r in nodos_rec
            if fn_r in por_fn_don
        ]
        if not parejas:
            raise ErrorMutacionADN(
                "No existen nodos compatibles entre receptor y donante para HGT."
            )
        nodo_receptor, fn, lista_candidatos_don = _elegir_por_intensidad(
            parejas,
            intensidad_norm,
            generador,
            lambda p: p[0].adn_offset_max - p[0].adn_offset_min + 1,
        )
        nodo_donante = _elegir_por_intensidad(
            lista_candidatos_don,
            intensidad_norm,
            generador,
            lambda n: n.adn_offset_max - n.adn_offset_min + 1,
        )

    r_ini, r_fin = nodo_receptor.adn_offset_min, nodo_receptor.adn_offset_max
    d_ini, d_fin = nodo_donante.adn_offset_min, nodo_donante.adn_offset_max
    trozo_don = lista_don[d_ini : d_fin + 1]

    nuevo_adn = lista_rec[:r_ini] + trozo_don + lista_rec[r_fin + 1 :]
    rango_insertado = (r_ini, r_ini + len(trozo_don) - 1)

    bloque_id = (
        int(id_bloque)
        if id_bloque is not None
        else (abs(hash((fn.__name__, r_ini, d_ini, len(trozo_don)))) % 1_000_000) + 1
    )

    marca_cuarentena: Optional[float] = None
    if epi_receptor is not None:
        marca_cuarentena = epi_receptor.registrar_cuarentena(
            bloque_id, defensa_inmune=defensa_inmune
        )

    codigo: Optional[str] = None
    imports: Optional[str] = None
    arbol_nuevo: Optional[Nodo] = None
    if verificar:
        arbol_nuevo, codigo, genoma = compilar_arbol(
            nuevo_adn, estado_epigenetico=estado_epigenetico, validar_sintaxis=True
        )
        imports = genoma.contexto.get_imports()

    # Compilar solo el fragmento donante para entregar versión envuelta con guarda HGT.
    gen_frag = Genoma.desde_lista(trozo_don, estado_epigenetico=estado_epigenetico)
    codigo_frag = fn().compilar(gen_frag)
    codigo_hgt_envuelto = envolver_codigo_hgt(codigo_frag, bloque_id)

    return ResultadoHGT(
        adn=nuevo_adn,
        id_bloque=bloque_id,
        regla=fn.__name__,
        modulo=_modulo_corto(fn),
        rango_receptor=(r_ini, r_fin),
        rango_donante=(d_ini, d_fin),
        rango_insertado=rango_insertado,
        marca_cuarentena=marca_cuarentena,
        codigo=codigo,
        imports=imports,
        codigo_hgt_envuelto=codigo_hgt_envuelto,
        arbol=arbol_nuevo,
        packed_dna=_empaquetar_si_aplica(nuevo_adn, empaquetar),
    )


# ---------------------------------------------------------------------------
# 4. Selector unificado de mutación aleatoria
# ---------------------------------------------------------------------------


# CAMBIO (Control de intensidad [0.0, 1.0]): `mutar_aleatorio` escala número de
# mutaciones (0 con intensidad=0 hasta `max_mutaciones` con intensidad=1), pesos
# de operadores y alcance estructural sobre el árbol.
def mutar_aleatorio(
    adn: list[int] | PackedDNA,
    *,
    intensidad: float = 0.5,
    max_mutaciones: int = 5,
    max_profundidad: Optional[int] = None,
    max_longitud: Optional[int] = None,
    rng: Optional[random.Random] = None,
    verificar: bool = True,
    empaquetar: bool = False,
    estado_epigenetico: Optional[dict] = None,
) -> ResultadoMutacion:
    """
    Aplica entre 0 (`intensidad=0`) y `max_mutaciones` (`intensidad=1`)
    mutaciones ponderadas por intensidad (`puntual`, `subarbol`, `insercion`, `borrado`).
    """
    lista = _a_lista_adn(adn)
    intensidad_norm = _normalizar_intensidad(intensidad)
    if intensidad_norm == 0.0:
        return _resultado_sin_mutacion(lista, verificar, empaquetar, estado_epigenetico)

    generador = rng if rng is not None else random.Random()
    tope = max(1, int(max_mutaciones))
    n_mutaciones = max(1, round(1 + (tope - 1) * intensidad_norm))

    pesos_op = {
        "puntual": max(0.15, 1.0 - 0.65 * intensidad_norm),
        "insercion": 0.25 + 0.55 * intensidad_norm,
        "borrado": 0.25 + 0.55 * intensidad_norm,
        "subarbol": 0.10 + 0.90 * intensidad_norm,
    }

    actual = lista
    arbol_actual: Optional[Nodo] = None
    ultimo_res: Optional[ResultadoMutacion] = None
    tipos_aplicados: list[str] = []

    for paso in range(n_mutaciones):
        es_ultimo = paso == n_mutaciones - 1
        if arbol_actual is None:
            arbol_actual, _, _ = compilar_arbol(
                actual, estado_epigenetico=estado_epigenetico, validar_sintaxis=False
            )

        pendientes = list(pesos_op.keys())
        ultimo_error: Optional[Exception] = None
        res_paso: Optional[ResultadoMutacion] = None
        while pendientes:
            elegido = generador.choices(
                pendientes, weights=[pesos_op[k] for k in pendientes], k=1
            )[0]
            pendientes.remove(elegido)
            try:
                if elegido == "puntual":
                    res_paso = mutar_eleccion_puntual(
                        actual,
                        arbol=arbol_actual,
                        intensidad=intensidad_norm,
                        max_profundidad=max_profundidad,
                        max_longitud=max_longitud,
                        rng=generador,
                        verificar=es_ultimo and verificar,
                        empaquetar=es_ultimo and empaquetar,
                        estado_epigenetico=estado_epigenetico,
                    )
                elif elegido == "subarbol":
                    res_paso = mutar_subarbol(
                        actual,
                        arbol=arbol_actual,
                        intensidad=intensidad_norm,
                        max_profundidad=max_profundidad,
                        max_longitud=max_longitud,
                        rng=generador,
                        verificar=es_ultimo and verificar,
                        empaquetar=es_ultimo and empaquetar,
                        estado_epigenetico=estado_epigenetico,
                    )
                elif elegido == "insercion":
                    res_paso = insertar_en_lista(
                        actual,
                        arbol=arbol_actual,
                        intensidad=intensidad_norm,
                        max_profundidad=max_profundidad,
                        max_longitud=max_longitud,
                        rng=generador,
                        verificar=es_ultimo and verificar,
                        empaquetar=es_ultimo and empaquetar,
                        estado_epigenetico=estado_epigenetico,
                    )
                else:
                    res_paso = borrar_en_lista(
                        actual,
                        arbol=arbol_actual,
                        intensidad=intensidad_norm,
                        rng=generador,
                        verificar=es_ultimo and verificar,
                        empaquetar=es_ultimo and empaquetar,
                        estado_epigenetico=estado_epigenetico,
                    )
                break
            except ErrorMutacionADN as exc:
                ultimo_error = exc

        if res_paso is None:
            if ultimo_res is not None:
                break
            raise ErrorMutacionADN(
                f"Ningún operador de mutación pudo aplicarse al ADN: {ultimo_error}"
            )

        actual = res_paso.adn
        arbol_actual = res_paso.arbol
        ultimo_res = res_paso
        tipos_aplicados.append(res_paso.tipo)

    assert ultimo_res is not None
    if len(tipos_aplicados) == 1:
        return ultimo_res

    return ResultadoMutacion(
        adn=ultimo_res.adn,
        tipo="compuesta",
        regla=ultimo_res.regla,
        modulo=ultimo_res.modulo,
        rango_original=ultimo_res.rango_original,
        rango_nuevo=ultimo_res.rango_nuevo,
        codigo=ultimo_res.codigo,
        imports=ultimo_res.imports,
        arbol=ultimo_res.arbol,
        packed_dna=ultimo_res.packed_dna,
    )


# ---------------------------------------------------------------------------
# 5. Capa de cromosomas (bloques de primer nivel en `_funciones` y `_codigo`)
# ---------------------------------------------------------------------------
# CAMBIO (Modelo por cromosomas): se añade la vista del genoma como bloques
# cromosómicos top-level (`_funciones` y `_codigo`) para añadir nuevos cromosomas
# y/o modificar cromosomas actuales de forma localizada según `intensidad`.


@dataclass
class Cromosoma:
    """Bloque top-level del genoma (`_funcion` en `_funciones` o sentencia en `_codigo`)."""

    id: int
    tipo: str  # "funcion" | "codigo"
    indice_en_seccion: int
    nombre_regla: str
    etiqueta: str
    nodo: Nodo
    nodo_lista: Nodo
    padre_lista: Optional[Nodo]
    rango_adn: tuple[int, int]


def _etiqueta_cromosoma(
    tipo: str, idx_sec: int, nodo_bloque: Nodo, trozo: list[int], fn_regla: Callable
) -> str:
    """Extrae una etiqueta legible del bloque sin recompilar todo el programa."""
    try:
        gen = Genoma.desde_lista(trozo)
        codigo_frag = fn_regla().compilar(gen)
        primera = next(
            (ln.strip() for ln in codigo_frag.splitlines() if ln.strip()),
            nodo_bloque.nombre,
        )
        if len(primera) > 48:
            primera = primera[:45] + "..."
        return f"{tipo}[{idx_sec}]:{primera}"
    except Exception:
        return f"{tipo}[{idx_sec}]:{nodo_bloque.nombre}"


def listar_cromosomas(
    adn: list[int] | PackedDNA,
    *,
    arbol: Optional[Nodo] = None,
    estado_epigenetico: Optional[dict] = None,
    con_etiquetas: bool = True,
) -> list[Cromosoma]:
    """
    Devuelve la lista ordenada de cromosomas del genoma: cada función de
    `_funciones` (`tipo="funcion"`) y cada sentencia top-level de `_codigo`
    (`tipo="codigo"`).
    """
    lista = _a_lista_adn(adn)
    if arbol is None:
        arbol, _, _ = compilar_arbol(
            lista, estado_epigenetico=estado_epigenetico, validar_sintaxis=False
        )

    indice = obtener_indice_gramatica()
    mapa_padres = _construir_mapa_padres(arbol)
    cromosomas: list[Cromosoma] = []
    cid = 0

    for hijo in arbol.hijos:
        if not isinstance(hijo, Nodo) or not hijo.consume_adn():
            continue
        if hijo.nombre == "_funciones":
            tipo = "funcion"
        elif hijo.nombre == "_codigo":
            tipo = "codigo"
        else:
            continue

        cursor: Optional[Nodo] = hijo
        idx_sec = 0
        while (
            cursor is not None and cursor.nombre == hijo.nombre and cursor.consume_adn()
        ):
            if not cursor.hijos or not isinstance(cursor.hijos[0], Nodo):
                break
            bloque = cursor.hijos[0]
            if bloque.consume_adn():
                fn_bloque = resolver_regla_nodo(
                    bloque,
                    cursor,
                    lista,
                    mapa_padres=mapa_padres,
                    indice=indice,
                )
                rango = (bloque.adn_offset_min, bloque.adn_offset_max)
                if con_etiquetas:
                    trozo = lista[rango[0] : rango[1] + 1]
                    etiqueta = _etiqueta_cromosoma(
                        tipo, idx_sec, bloque, trozo, fn_bloque
                    )
                else:
                    etiqueta = f"{tipo}[{idx_sec}]:{bloque.nombre}"

                cromosomas.append(
                    Cromosoma(
                        id=cid,
                        tipo=tipo,
                        indice_en_seccion=idx_sec,
                        nombre_regla=fn_bloque.__name__,
                        etiqueta=etiqueta,
                        nodo=bloque,
                        nodo_lista=cursor,
                        padre_lista=mapa_padres.get(id(cursor)),
                        rango_adn=rango,
                    )
                )
                cid += 1
                idx_sec += 1

            if len(cursor.hijos) > 1 and isinstance(cursor.hijos[1], Nodo):
                siguiente = cursor.hijos[1]
                cursor = siguiente if siguiente.nombre == hijo.nombre else None
            else:
                break

    return cromosomas


def _buscar_raiz_seccion(arbol: Nodo, nombre_seccion: str) -> Optional[Nodo]:
    for h in arbol.hijos:
        if isinstance(h, Nodo) and h.nombre == nombre_seccion and h.consume_adn():
            return h
    return None


def anadir_cromosoma(
    adn: list[int] | PackedDNA,
    *,
    arbol: Optional[Nodo] = None,
    seccion: str = "aleatoria",
    posicion: int | str = "aleatoria",
    intensidad: float = 0.5,
    max_profundidad: Optional[int] = None,
    max_longitud: Optional[int] = None,
    rng: Optional[random.Random] = None,
    verificar: bool = True,
    empaquetar: bool = False,
    estado_epigenetico: Optional[dict] = None,
) -> ResultadoMutacion:
    """
    Añade un nuevo cromosoma en `_funciones` (`seccion="funcion"`) o en `_codigo`
    (`seccion="codigo"`). Con `intensidad == 0` no realiza cambios.
    """
    lista = _a_lista_adn(adn)
    intensidad_norm = _normalizar_intensidad(intensidad)
    if intensidad_norm == 0.0:
        return _resultado_sin_mutacion(lista, verificar, empaquetar, estado_epigenetico)

    generador = rng if rng is not None else random.Random()
    if arbol is None:
        arbol, _, _ = compilar_arbol(
            lista, estado_epigenetico=estado_epigenetico, validar_sintaxis=False
        )

    nodo_funcs = _buscar_raiz_seccion(arbol, "_funciones")
    nodo_cod = _buscar_raiz_seccion(arbol, "_codigo")

    if seccion == "funcion":
        objetivo = nodo_funcs
        etiqueta_tipo = "cromosoma_nuevo_funcion"
    elif seccion == "codigo":
        objetivo = nodo_cod
        etiqueta_tipo = "cromosoma_nuevo_codigo"
    elif seccion == "aleatoria":
        disponibles = [
            (n, t)
            for n, t in (
                (nodo_funcs, "cromosoma_nuevo_funcion"),
                (nodo_cod, "cromosoma_nuevo_codigo"),
            )
            if n is not None
        ]
        if not disponibles:
            raise ErrorMutacionADN(
                "El ADN no contiene secciones `_funciones` ni `_codigo`."
            )
        objetivo, etiqueta_tipo = generador.choice(disponibles)
    else:
        raise ErrorMutacionADN(f"Sección cromosómica inválida: {seccion!r}")

    if objetivo is None:
        raise ErrorMutacionADN(f"No se encontró la sección {seccion!r} en el genoma.")

    res = insertar_en_lista(
        lista,
        nodo_lista=objetivo,
        padre=arbol,
        arbol=arbol,
        posicion=posicion,
        intensidad=intensidad_norm,
        max_profundidad=max_profundidad,
        max_longitud=max_longitud,
        rng=generador,
        verificar=verificar,
        empaquetar=empaquetar,
        estado_epigenetico=estado_epigenetico,
    )
    return ResultadoMutacion(
        adn=res.adn,
        tipo=etiqueta_tipo,
        regla=res.regla,
        modulo=res.modulo,
        rango_original=res.rango_original,
        rango_nuevo=res.rango_nuevo,
        codigo=res.codigo,
        imports=res.imports,
        arbol=res.arbol,
        packed_dna=res.packed_dna,
    )


def _mutar_dentro_cromosoma(
    lista: list[int],
    cromosoma: Cromosoma,
    arbol: Nodo,
    intensidad_norm: float,
    max_profundidad: Optional[int],
    max_longitud: Optional[int],
    rng: random.Random,
    verificar: bool,
    empaquetar: bool,
    estado_epigenetico: Optional[dict],
) -> ResultadoMutacion:
    """
    Aplica una mutación localizada dentro de `cromosoma.nodo` escalada por `intensidad_norm`.
    """
    indice = obtener_indice_gramatica()
    mapa_padres = _construir_mapa_padres(arbol)
    todos_nodos = listar_nodos_mutables(cromosoma.nodo, adn=lista)
    internos = [item for item in todos_nodos if item[0] is not cromosoma.nodo]

    # Nodos aptos para cada operador interno dentro del cromosoma
    aptos_puntual = [
        (n, p if p is not None else mapa_padres.get(id(n)), fn)
        for n, p, fn in todos_nodos
        if _regla_tiene_eleccion_multiple(fn, indice)
    ]
    cadenas_internas = _recolectar_cadenas_lista(cromosoma.nodo, lista)

    # A baja intensidad protegemos el nodo raíz del cromosoma (firma/tipo)
    pool_subarbol = (
        todos_nodos if (intensidad_norm >= 0.85 or not internos) else internos
    )

    pesos: dict[str, float] = {}
    if aptos_puntual:
        pesos["puntual"] = max(0.20, 1.0 - 0.55 * intensidad_norm)
    if cadenas_internas:
        pesos["insercion"] = 0.25 + 0.55 * intensidad_norm
        if any(len(c) >= 2 for c, _ in cadenas_internas):
            pesos["borrado"] = 0.20 + 0.45 * intensidad_norm
    if pool_subarbol:
        pesos["subarbol"] = 0.15 + 0.85 * intensidad_norm

    pendientes = list(pesos.keys())
    ultimo_err: Optional[Exception] = None
    while pendientes:
        elegido = rng.choices(pendientes, weights=[pesos[k] for k in pendientes], k=1)[
            0
        ]
        pendientes.remove(elegido)
        try:
            if elegido == "puntual":
                nodo_obj, padre_obj, _ = _elegir_por_intensidad(
                    aptos_puntual,
                    intensidad_norm,
                    rng,
                    lambda c: c[0].adn_offset_max - c[0].adn_offset_min + 1,
                )
                return mutar_eleccion_puntual(
                    lista,
                    nodo=nodo_obj,
                    padre=padre_obj,
                    arbol=arbol,
                    intensidad=intensidad_norm,
                    max_profundidad=max_profundidad,
                    max_longitud=max_longitud,
                    rng=rng,
                    verificar=verificar,
                    empaquetar=empaquetar,
                    estado_epigenetico=estado_epigenetico,
                )
            if elegido == "insercion":
                cadena_obj, _ = _elegir_por_intensidad(
                    cadenas_internas,
                    intensidad_norm,
                    rng,
                    lambda par: par[0][-1].adn_offset_max
                    - par[0][0].adn_offset_min
                    + 1,
                )
                return insertar_en_lista(
                    lista,
                    nodo_lista=cadena_obj[0],
                    padre=mapa_padres.get(id(cadena_obj[0])),
                    arbol=arbol,
                    intensidad=intensidad_norm,
                    max_profundidad=max_profundidad,
                    max_longitud=max_longitud,
                    rng=rng,
                    verificar=verificar,
                    empaquetar=empaquetar,
                    estado_epigenetico=estado_epigenetico,
                )
            if elegido == "borrado":
                borrables = [(c, s) for c, s in cadenas_internas if len(c) >= 2]
                cadena_obj, _ = _elegir_por_intensidad(
                    borrables,
                    intensidad_norm,
                    rng,
                    lambda par: par[0][-1].adn_offset_max
                    - par[0][0].adn_offset_min
                    + 1,
                )
                return borrar_en_lista(
                    lista,
                    nodo_lista=cadena_obj[0],
                    padre=mapa_padres.get(id(cadena_obj[0])),
                    arbol=arbol,
                    intensidad=intensidad_norm,
                    rng=rng,
                    verificar=verificar,
                    empaquetar=empaquetar,
                    estado_epigenetico=estado_epigenetico,
                )
            # subarbol dentro del cromosoma
            nodo_obj, padre_obj, _ = _elegir_por_intensidad(
                pool_subarbol,
                intensidad_norm,
                rng,
                lambda c: c[0].adn_offset_max - c[0].adn_offset_min + 1,
            )
            return mutar_subarbol(
                lista,
                nodo=nodo_obj,
                padre=(
                    padre_obj
                    if padre_obj is not None
                    else mapa_padres.get(id(nodo_obj))
                ),
                arbol=arbol,
                intensidad=intensidad_norm,
                max_profundidad=max_profundidad,
                max_longitud=max_longitud,
                rng=rng,
                verificar=verificar,
                empaquetar=empaquetar,
                estado_epigenetico=estado_epigenetico,
            )
        except ErrorMutacionADN as exc:
            ultimo_err = exc

    raise ErrorMutacionADN(
        f"No pudo modificarse el cromosoma {cromosoma.etiqueta!r}: {ultimo_err}"
    )


def modificar_cromosoma(
    adn: list[int] | PackedDNA,
    cromosoma: Optional[Cromosoma] = None,
    *,
    indice_cromosoma: Optional[int] = None,
    tipo_cromosoma: Optional[str] = None,
    arbol: Optional[Nodo] = None,
    intensidad: float = 0.5,
    max_profundidad: Optional[int] = None,
    max_longitud: Optional[int] = None,
    rng: Optional[random.Random] = None,
    verificar: bool = True,
    empaquetar: bool = False,
    estado_epigenetico: Optional[dict] = None,
) -> ResultadoMutacion:
    """
    Modifica un cromosoma existente (de `_funciones` o `_codigo`) respetando
    su frontera de bloque. Con `intensidad == 0` no realiza cambios.
    """
    lista = _a_lista_adn(adn)
    intensidad_norm = _normalizar_intensidad(intensidad)
    if intensidad_norm == 0.0:
        return _resultado_sin_mutacion(lista, verificar, empaquetar, estado_epigenetico)

    generador = rng if rng is not None else random.Random()
    if arbol is None:
        arbol, _, _ = compilar_arbol(
            lista, estado_epigenetico=estado_epigenetico, validar_sintaxis=False
        )

    if cromosoma is None:
        cromosomas = listar_cromosomas(
            lista,
            arbol=arbol,
            estado_epigenetico=estado_epigenetico,
            con_etiquetas=False,
        )
        if tipo_cromosoma is not None:
            cromosomas = [c for c in cromosomas if c.tipo == tipo_cromosoma]
        if not cromosomas:
            raise ErrorMutacionADN("No hay cromosomas disponibles para modificar.")
        if indice_cromosoma is not None:
            if not (0 <= indice_cromosoma < len(cromosomas)):
                raise ErrorMutacionADN(
                    f"Índice de cromosoma fuera de rango: {indice_cromosoma}"
                )
            cromosoma = cromosomas[indice_cromosoma]
        else:
            cromosoma = generador.choice(cromosomas)

    res = _mutar_dentro_cromosoma(
        lista,
        cromosoma,
        arbol,
        intensidad_norm,
        max_profundidad,
        max_longitud,
        generador,
        verificar,
        empaquetar,
        estado_epigenetico,
    )
    return ResultadoMutacion(
        adn=res.adn,
        tipo=f"cromosoma_modificado({res.tipo})",
        regla=cromosoma.etiqueta,
        modulo=res.modulo,
        rango_original=res.rango_original,
        rango_nuevo=res.rango_nuevo,
        codigo=res.codigo,
        imports=res.imports,
        arbol=res.arbol,
        packed_dna=res.packed_dna,
    )


def mutar_por_cromosomas(
    adn: list[int] | PackedDNA,
    *,
    intensidad: float = 0.5,
    prob_anadir: float = 0.35,
    max_operaciones: int = 4,
    seccion_nuevo: str = "aleatoria",
    cromosomas_protegidos: Optional[Iterable[str]] = None,
    max_profundidad: Optional[int] = None,
    max_longitud: Optional[int] = None,
    rng: Optional[random.Random] = None,
    verificar: bool = True,
    empaquetar: bool = False,
    estado_epigenetico: Optional[dict] = None,
) -> ResultadoMutacion:
    """
    Mutación orientada a cromosomas: partiendo del genoma del bot dividido en
    bloques (`_funciones` y `_codigo`), añade nuevos cromosomas y/o modifica
    cromosomas actuales según `intensidad` (`0.0` = sin cambios, `1.0` = máximo).
    """
    lista = _a_lista_adn(adn)
    intensidad_norm = _normalizar_intensidad(intensidad)
    if intensidad_norm == 0.0:
        return _resultado_sin_mutacion(lista, verificar, empaquetar, estado_epigenetico)

    generador = rng if rng is not None else random.Random()
    tope = max(1, int(max_operaciones))
    n_ops = max(1, round(1 + (tope - 1) * intensidad_norm))
    protegidos = set(cromosomas_protegidos) if cromosomas_protegidos else set()

    actual = lista
    arbol_actual: Optional[Nodo] = None
    ultimo_res: Optional[ResultadoMutacion] = None
    acciones: list[str] = []

    for paso in range(n_ops):
        es_ultimo = paso == n_ops - 1
        if arbol_actual is None:
            arbol_actual, _, _ = compilar_arbol(
                actual, estado_epigenetico=estado_epigenetico, validar_sintaxis=False
            )

        elegir_anadir = generador.random() < prob_anadir
        res_paso: Optional[ResultadoMutacion] = None

        if elegir_anadir:
            try:
                res_paso = anadir_cromosoma(
                    actual,
                    arbol=arbol_actual,
                    seccion=seccion_nuevo,
                    intensidad=intensidad_norm,
                    max_profundidad=max_profundidad,
                    max_longitud=max_longitud,
                    rng=generador,
                    verificar=es_ultimo and verificar,
                    empaquetar=es_ultimo and empaquetar,
                    estado_epigenetico=estado_epigenetico,
                )
            except ErrorMutacionADN:
                res_paso = None

        if res_paso is None:
            cromosomas = listar_cromosomas(
                actual,
                arbol=arbol_actual,
                estado_epigenetico=estado_epigenetico,
                con_etiquetas=bool(protegidos),
            )
            if protegidos:
                filtrados = [
                    c
                    for c in cromosomas
                    if not any(prot in c.etiqueta for prot in protegidos)
                ]
                if filtrados:
                    cromosomas = filtrados

            if cromosomas:
                elegido_c = generador.choice(cromosomas)
                res_paso = modificar_cromosoma(
                    actual,
                    cromosoma=elegido_c,
                    arbol=arbol_actual,
                    intensidad=intensidad_norm,
                    max_profundidad=max_profundidad,
                    max_longitud=max_longitud,
                    rng=generador,
                    verificar=es_ultimo and verificar,
                    empaquetar=es_ultimo and empaquetar,
                    estado_epigenetico=estado_epigenetico,
                )
            else:
                res_paso = anadir_cromosoma(
                    actual,
                    arbol=arbol_actual,
                    seccion=seccion_nuevo,
                    intensidad=intensidad_norm,
                    max_profundidad=max_profundidad,
                    max_longitud=max_longitud,
                    rng=generador,
                    verificar=es_ultimo and verificar,
                    empaquetar=es_ultimo and empaquetar,
                    estado_epigenetico=estado_epigenetico,
                )

        actual = res_paso.adn
        arbol_actual = res_paso.arbol
        ultimo_res = res_paso
        acciones.append(res_paso.tipo)

    assert ultimo_res is not None
    if len(acciones) == 1:
        return ultimo_res

    return ResultadoMutacion(
        adn=ultimo_res.adn,
        tipo="cromosomas_mixto",
        regla="; ".join(acciones),
        modulo=ultimo_res.modulo,
        rango_original=ultimo_res.rango_original,
        rango_nuevo=ultimo_res.rango_nuevo,
        codigo=ultimo_res.codigo,
        imports=ultimo_res.imports,
        arbol=ultimo_res.arbol,
        packed_dna=ultimo_res.packed_dna,
    )


# ---------------------------------------------------------------------------
# 6. Ejecución única (función y CLI para mutar un bot una sola vez)
# ---------------------------------------------------------------------------
# CAMBIO (Mutación única): se añade `mutar_una_vez` y entrada CLI para mutar
# una sola vez un ADN, `PackedDNA`, `.adn.bin` o script `.py`.


def _cargar_adn_desde_origen(
    origen: list[int] | PackedDNA | str | Path,
) -> list[int]:
    if isinstance(origen, (list, PackedDNA)):
        return _a_lista_adn(origen)

    ruta = Path(origen)
    if not ruta.is_file():
        raise FileNotFoundError(f"No se encontró el archivo de entrada: {ruta}")

    if ruta.suffix == ".py":
        from python_a_adn import fichero_a_adn

        return fichero_a_adn(str(ruta), como_lista=True)

    packed = PackedDNA()
    packed.load(str(ruta))
    return _a_lista_adn(packed)


# CAMBIO (Mutación única estricta): se garantiza 1 sola operación de mutación
# (`max_operaciones=1` / `max_mutaciones=1`) y se añade `verificar: bool = True`.
def mutar_una_vez(
    origen: list[int] | PackedDNA | str | Path,
    *,
    modo: str = "cromosomas",
    intensidad: float = 0.5,
    prob_anadir: float = 0.35,
    max_profundidad: Optional[int] = None,
    max_longitud: Optional[int] = None,
    rng: Optional[random.Random] = None,
    verificar: bool = True,
    salida_py: Optional[str | Path] = None,
    salida_adn: Optional[str | Path] = None,
    empaquetar: bool = False,
    estado_epigenetico: Optional[dict] = None,
    repeticiones: int = 1,
) -> ResultadoMutacion:
    """
    Ejecuta exactamente 1 única mutación sobre `origen` (lista, `PackedDNA`,
    `.adn.bin` o `.py`) y opcionalmente guarda el resultado en disco.
    """
    res = None
    for i in range(repeticiones):
        print("mutacion #" + str(i))
        adn = _cargar_adn_desde_origen(origen)
        generador = rng if rng is not None else random.Random()
        quiere_packed = empaquetar or salida_adn is not None
        necesita_compilar = verificar or salida_py is not None

        if modo == "cromosomas":
            res = mutar_por_cromosomas(
                adn,
                intensidad=intensidad,
                prob_anadir=prob_anadir,
                max_operaciones=1,
                max_profundidad=max_profundidad,
                max_longitud=max_longitud,
                rng=generador,
                verificar=necesita_compilar,
                empaquetar=quiere_packed,
                estado_epigenetico=estado_epigenetico,
            )
        elif modo == "libre":
            res = mutar_aleatorio(
                adn,
                intensidad=intensidad,
                max_mutaciones=1,
                max_profundidad=max_profundidad,
                max_longitud=max_longitud,
                rng=generador,
                verificar=necesita_compilar,
                empaquetar=quiere_packed,
                estado_epigenetico=estado_epigenetico,
            )
        else:
            raise ErrorMutacionADN(f"Modo de mutación desconocido: {modo!r}")

        if salida_py is not None:
            fuente = (
                (res.imports + "\n\n" + (res.codigo or ""))
                if res.imports
                else (res.codigo or "")
            )
            ruta_py = Path(salida_py)
            ruta_py.parent.mkdir(parents=True, exist_ok=True)
            ruta_py.write_text(fuente, encoding="utf-8")

        if salida_adn is not None and res.packed_dna is not None:
            ruta_bin = Path(salida_adn)
            ruta_bin.parent.mkdir(parents=True, exist_ok=True)
            res.packed_dna.save(str(ruta_bin))

    return res


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ejecuta una sola mutación sobre un bot (.py o .adn.bin) en AGEA."
    )
    parser.add_argument(
        "origen",
        help="Ruta al archivo fuente (.py) o binario (.adn.bin) a mutar una vez.",
    )
    parser.add_argument(
        "--modo",
        choices=("cromosomas", "libre"),
        default="cromosomas",
        help="Estrategia de mutación (por defecto: cromosomas).",
    )
    parser.add_argument(
        "--intensidad",
        type=float,
        default=0.5,
        help="Intensidad en [0.0, 1.0] (0=sin cambios, 1=máximo).",
    )
    parser.add_argument(
        "-o",
        "--salida-py",
        default=None,
        help="Ruta opcional donde guardar el Python mutado.",
    )
    parser.add_argument(
        "--adn-out",
        default=None,
        help="Ruta opcional donde guardar el .adn.bin mutado.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Semilla aleatoria opcional para reproducibilidad.",
    )
    args = parser.parse_args()

    rng = random.Random(args.seed) if args.seed is not None else None
    res = mutar_una_vez(
        args.origen,
        modo=args.modo,
        intensidad=args.intensidad,
        rng=rng,
        salida_py=args.salida_py,
        salida_adn=args.adn_out,
        empaquetar=args.adn_out is not None,
    )
    print(
        f"Mutación completada | tipo={res.tipo} | regla={res.regla} "
        f"| adn_len={len(res.adn)}"
    )


if __name__ == "__main__":
    main()
