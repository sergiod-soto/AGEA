# Core/Entities/Elementos/Simples/Bot/Funciones/mutador_adn.py

"""
Mutador de ADN para AGEA basado en corte y regeneración sobre el árbol de nodos.

Diseñado para ejecutarse externamente al bot (mundo / hypervisor / gestor de
generaciones) aprovechando `[adn_offset_min, adn_offset_max]`, `nodo.nombre` y
`nodo.contexto_entrada` registrados por `elementos.py`.

Mecanismo principal de mutación:
  1. Compila el ADN para obtener el árbol de nodos con sus offsets y contextos.
  2. Elige un nodo (`cromosoma` en sentido amplio) ponderado por profundidad:
     cuanto más interno es el nodo en el árbol, mayor peso y probabilidad tiene
     de ser elegido.
  3. Elimina `adn[ini : fin + 1]`, muta el primer gen a otro valor válido distinto
     y regenera el resto de elecciones válidas de esa regla (incluyendo crecimiento
     natural cuando un `_stop` muta a encadenar más código, y `(pagina, slot)`
     válidos en `UsarVariable`).
  4. Empalma `adn[:ini] + nuevo_trozo + adn[fin + 1:]` y verifica la compilación.
"""

from __future__ import annotations

import argparse
import random
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Optional

_RAIZ_PYTHON = Path(__file__).resolve().parents[6]
if str(_RAIZ_PYTHON) not in sys.path:
    sys.path.insert(0, str(_RAIZ_PYTHON))

from Core.Entities.Elementos.Simples.Bot.ADN.empaquetador import PackedDNA
<<<<<<< HEAD
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.epigenetica import Epigenoma
=======
from Core.Entities.Elementos.Simples.Bot.ADN.epigenetica import Epigenoma
>>>>>>> f2cfb429a01d856b5b2b72050950e56fdf5ea3cf
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE import base_gramatica
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.elementos import (
    ADNInvalidoError,
    Genoma,
    Nodo,
)
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.epigenetica_gramatica import (
    envolver_codigo_hgt,
)
from Core.Entities.Elementos.Simples.Bot.Funciones.generador_adn import (
    ErrorGeneracionADN,
    IndiceGramatica,
    _modulo_corto,
    generar_sub_adn,
    obtener_indice_gramatica,
)


class ErrorMutacionADN(Exception):
    """Error al localizar nodos, desambiguar reglas o mutar ADN."""


@dataclass
class ResultadoMutacion:
    """Resultado de aplicar una mutación sobre un ADN."""

    adn: list[int]
    tipo: str
    regla: str
    modulo: str
    rango_original: tuple[int, int]
    rango_nuevo: tuple[int, int]
    profundidad: int = 0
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


def _empaquetar_si_aplica(
    adn: list[int], devolver_packed: bool
) -> Optional[PackedDNA]:
    if not devolver_packed:
        return None
    packed = PackedDNA()
    packed.from_list(adn)
    return packed


def _normalizar_intensidad(intensidad: float) -> float:
    valor = float(intensidad)
    if valor <= 0.0:
        return 0.0
    if valor >= 1.0:
        return 1.0
    return valor


def _peso_por_profundidad(profundidad: int, intensidad: float) -> float:
    """
    Devuelve el peso de selección de un nodo según su profundidad en el árbol.
    Cuanto más interno es el nodo (mayor `profundidad`), mayor es su peso.
    """
    exponente = 1.0 + (1.0 - intensidad) * 2.0
    return float((profundidad + 1) ** exponente)


def compilar_arbol(
    adn: list[int] | PackedDNA,
    estado_epigenetico: Optional[dict] = None,
    *,
    validar_sintaxis: bool = True,
) -> tuple[Nodo, str, Genoma]:
    """
    Compila `adn` desde `_programa` usando `with Genoma.desde_lista(...)`
    verificando consumo exacto del 100% del ADN sin sobrantes ni errores de contexto.
    """
    lista = _a_lista_adn(adn)
    with Genoma.desde_lista(
        lista, estado_epigenetico=estado_epigenetico
    ) as genoma:
        programa = base_gramatica._programa()
        codigo = programa.compilar(genoma)

    if validar_sintaxis:
        imports = genoma.contexto.get_imports()
        fuente = (imports + "\n" + codigo) if imports else codigo
        compile(fuente, "<mutador_adn>", "exec")

    return programa, codigo, genoma


def _construir_mapa_padres(raiz: Nodo) -> dict[int, Optional[Nodo]]:
    padres: dict[int, Optional[Nodo]] = {id(raiz): None}
    cola = [raiz]
    while cola:
        actual = cola.pop(0)
        for hijo in actual.hijos:
            if isinstance(hijo, Nodo):
                padres[id(hijo)] = actual
                cola.append(hijo)
    return padres


def _compila_rango_exacto(
    fn: Callable,
    trozo: list[int],
    contexto_inicial: Optional[Nodo.PaginaContexto] = None,
) -> bool:
    try:
        with Genoma.desde_lista(trozo, contexto_inicial=contexto_inicial) as genoma:
            fn().compilar(genoma)
        return True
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
    Resuelve el constructor gramatical exacto de un `Nodo`.
    Desambigua colisiones (`base_gramatica._control` vs `strings_pool._control`)
    por relación padre -> hijo y, si aún hay ambigüedad, por recompilación exacta.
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
        exactos = [
            fn
            for fn in candidatos
            if _compila_rango_exacto(fn, trozo, nodo.contexto_entrada)
        ]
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
    return {indice.resolver_regla(r) for r in reglas}


def listar_nodos_mutables(
    raiz: Nodo,
    *,
    adn: Optional[list[int]] = None,
    reglas_permitidas: Optional[Iterable[Callable | str]] = None,
    excluir_reglas: Optional[Iterable[Callable | str]] = None,
) -> list[tuple[Nodo, Optional[Nodo], Callable, int]]:
    """
    Recorre el árbol y devuelve `(nodo, padre, fn_regla, profundidad)` para todo
    nodo que haya consumido al menos una entrada de ADN (`nodo.consume_adn()`).
    """
    indice = obtener_indice_gramatica()
    permitidas = _normalizar_filtro_reglas(reglas_permitidas, indice)
    excluidas = _normalizar_filtro_reglas(excluir_reglas, indice) or set()
    mapa_padres = _construir_mapa_padres(raiz)

    salida: list[tuple[Nodo, Optional[Nodo], Callable, int]] = []
    cola: list[tuple[Nodo, int]] = [(raiz, 0)]
    while cola:
        actual, prof = cola.pop(0)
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
                    salida.append((actual, padre, fn, prof))
        for hijo in actual.hijos:
            if isinstance(hijo, Nodo):
                cola.append((hijo, prof + 1))
    return salida


def _resultado_sin_mutacion(
    lista: list[int],
    verificar: bool,
    empaquetar: bool,
    estado_epigenetico: Optional[dict],
) -> ResultadoMutacion:
    codigo: Optional[str] = None
    imports: Optional[str] = None
    arbol: Optional[Nodo] = None
    if verificar:
        arbol, codigo, genoma = compilar_arbol(
            lista, estado_epigenetico=estado_epigenetico, validar_sintaxis=True
        )
        imports = genoma.contexto.get_imports()
    return ResultadoMutacion(
        adn=list(lista),
        tipo="ninguna",
        regla="_programa",
        modulo="base_gramatica",
        rango_original=(-1, -1),
        rango_nuevo=(-1, -1),
        profundidad=0,
        codigo=codigo,
        imports=imports,
        arbol=arbol,
        packed_dna=_empaquetar_si_aplica(lista, empaquetar),
    )


def _mutar_nodo_en_adn(
    lista: list[int],
    nodo: Nodo,
    fn: Callable,
    profundidad: int,
    *,
    max_profundidad: Optional[int],
    max_longitud: Optional[int],
    rng: random.Random,
    verificar: bool,
    empaquetar: bool,
    estado_epigenetico: Optional[dict],
) -> ResultadoMutacion:
    """
    Corta `lista[ini : fin + 1]`, muta el primer gen a otro válido aleatorio
    y regenera el resto de elecciones válidas del nodo con `nodo.contexto_entrada`.
    """
    ini, fin = nodo.adn_offset_min, nodo.adn_offset_max
    primer_gen_original = lista[ini]

    # CAMBIO (ContextoFlujo + Seguridad de pila): pasa `flujo_inicial=nodo.flujo_entrada`
    # para respetar bucles/funciones/async y descuenta profundidad acumulada.
    limite_prof_seguro = max(8, 70 - profundidad)
    nuevo_trozo = generar_sub_adn(
        fn,
        contexto_inicial=nodo.contexto_entrada,
        flujo_inicial=nodo.flujo_entrada,
        primer_gen_evitar=primer_gen_original,
        max_profundidad=max_profundidad,
        max_longitud=max_longitud,
        limite_seguridad_profundidad=limite_prof_seguro,
        rng=rng,
    )
    nuevo_adn = lista[:ini] + nuevo_trozo + lista[fin + 1 :]
    rango_nuevo = (ini, ini + len(nuevo_trozo) - 1) if nuevo_trozo else (-1, -1)

    codigo: Optional[str] = None
    imports: Optional[str] = None
    arbol_nuevo: Optional[Nodo] = None
    if verificar:
        try:
            arbol_nuevo, codigo, genoma = compilar_arbol(
                nuevo_adn, estado_epigenetico=estado_epigenetico, validar_sintaxis=True
            )
            imports = genoma.contexto.get_imports()
        except (ADNInvalidoError, SyntaxError, Exception) as exc:
            raise ErrorMutacionADN(
                f"La mutación de {fn.__name__} en [{ini}-{fin}] invalidó el genoma: {exc}"
            ) from exc

    return ResultadoMutacion(
        adn=nuevo_adn,
        tipo="mutacion_nodo",
        regla=fn.__name__,
        modulo=_modulo_corto(fn),
        rango_original=(ini, fin),
        rango_nuevo=rango_nuevo,
        profundidad=profundidad,
        codigo=codigo,
        imports=imports,
        arbol=arbol_nuevo,
        packed_dna=_empaquetar_si_aplica(nuevo_adn, empaquetar),
    )


def mutar_nodo(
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
    max_reintentos: int = 8,
) -> ResultadoMutacion:
    """
    Muta un nodo (cromosoma) elegido aleatoriamente con peso creciente según su
    profundidad en el árbol (nodos más internos tienen mayor probabilidad).

    Para el nodo elegido:
      1. Elimina todos los elementos de ADN `adn[ini : fin + 1]` del nodo.
      2. Muta el primer gen a otro valor válido aleatorio.
      3. Continúa eligiendo valores aleatorios válidos en cada `Eleccion` y
         `UsarVariable` de esa regla.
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

    if nodo is not None:
        if not nodo.consume_adn():
            raise ErrorMutacionADN(
                f"El nodo {nodo.nombre!r} no consume ADN y no puede mutarse."
            )
        fn = resolver_regla_nodo(
            nodo, padre, lista, mapa_padres=mapa_padres, indice=indice
        )
        return _mutar_nodo_en_adn(
            lista,
            nodo,
            fn,
            0,
            max_profundidad=max_profundidad,
            max_longitud=max_longitud,
            rng=generador,
            verificar=verificar,
            empaquetar=empaquetar,
            estado_epigenetico=estado_epigenetico,
        )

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

    pesos = [_peso_por_profundidad(prof, intensidad_norm) for _, _, _, prof in candidatos]
    disponibles = list(range(len(candidatos)))
    ultimo_error: Optional[Exception] = None

    intentos = min(max(1, max_reintentos), len(disponibles))
    for _ in range(intentos):
        pesos_act = [pesos[i] for i in disponibles]
        elegido_pos = generador.choices(disponibles, weights=pesos_act, k=1)[0]
        disponibles.remove(elegido_pos)
        nodo_c, _, fn_c, prof_c = candidatos[elegido_pos]
        try:
            return _mutar_nodo_en_adn(
                lista,
                nodo_c,
                fn_c,
                prof_c,
                max_profundidad=max_profundidad,
                max_longitud=max_longitud,
                rng=generador,
                verificar=verificar,
                empaquetar=empaquetar,
                estado_epigenetico=estado_epigenetico,
            )
        except (ErrorMutacionADN, ErrorGeneracionADN) as exc:
            ultimo_error = exc

    raise ErrorMutacionADN(
        f"No se pudo mutar ningún nodo candidato tras {intentos} intentos: {ultimo_error}"
    )


# Alias semántico para mantener compatibilidad con llamadas existentes
mutar_subarbol = mutar_nodo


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
    Aplica entre 0 (`intensidad=0`) y `max_mutaciones` (`intensidad=1`) mutaciones
    de corte y regeneración ponderadas por profundidad.
    """
    lista = _a_lista_adn(adn)
    intensidad_norm = _normalizar_intensidad(intensidad)
    if intensidad_norm == 0.0:
        return _resultado_sin_mutacion(lista, verificar, empaquetar, estado_epigenetico)

    generador = rng if rng is not None else random.Random()
    tope = max(1, int(max_mutaciones))
    n_mutaciones = max(1, round(1 + (tope - 1) * intensidad_norm))

    actual = lista
    arbol_actual: Optional[Nodo] = None
    ultimo_res: Optional[ResultadoMutacion] = None

    for paso in range(n_mutaciones):
        es_ultimo = paso == n_mutaciones - 1
        res_paso = mutar_nodo(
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
        actual = res_paso.adn
        arbol_actual = res_paso.arbol
        ultimo_res = res_paso

    assert ultimo_res is not None
    if n_mutaciones == 1:
        return ultimo_res

    return ResultadoMutacion(
        adn=ultimo_res.adn,
        tipo="compuesta",
        regla=ultimo_res.regla,
        modulo=ultimo_res.modulo,
        rango_original=ultimo_res.rango_original,
        rango_nuevo=ultimo_res.rango_nuevo,
        profundidad=ultimo_res.profundidad,
        codigo=ultimo_res.codigo,
        imports=ultimo_res.imports,
        arbol=ultimo_res.arbol,
        packed_dna=ultimo_res.packed_dna,
    )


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
    Inyecta un subárbol del donante sobre un nodo compatible del receptor (HGT),
    con hook opcional para registrar cuarentena en `Epigenoma`.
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
        por_fn_don: dict[Callable, list[tuple[Nodo, int]]] = {}
        for n, _, fn_d, p_d in nodos_don:
            por_fn_don.setdefault(fn_d, []).append((n, p_d))

        parejas = [
            (n_r, fn_r, p_r, por_fn_don[fn_r])
            for n_r, _, fn_r, p_r in nodos_rec
            if fn_r in por_fn_don
        ]
        if not parejas:
            raise ErrorMutacionADN(
                "No existen nodos compatibles entre receptor y donante para HGT."
            )
        pesos_p = [_peso_por_profundidad(p[2], intensidad_norm) for p in parejas]
        nodo_receptor, fn, _, lista_don_compat = generador.choices(
            parejas, weights=pesos_p, k=1
        )[0]
        pesos_d = [_peso_por_profundidad(d[1], intensidad_norm) for d in lista_don_compat]
        nodo_donante = generador.choices(lista_don_compat, weights=pesos_d, k=1)[0][0]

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

    with Genoma.desde_lista(
        trozo_don,
        estado_epigenetico=estado_epigenetico,
        contexto_inicial=nodo_donante.contexto_entrada,
    ) as gen_frag:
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


def mutar_una_vez(
    origen: list[int] | PackedDNA | str | Path,
    *,
    veces: int = 1,
    intensidad: float = 0.5,
    max_profundidad: Optional[int] = None,
    max_longitud: Optional[int] = None,
    rng: Optional[random.Random] = None,
    verificar: bool = True,
    salida_py: Optional[str | Path] = None,
    salida_adn: Optional[str | Path] = None,
    empaquetar: bool = False,
    estado_epigenetico: Optional[dict] = None,
) -> ResultadoMutacion:
    """
    Ejecuta 1 mutación (o `veces` mutaciones secuenciales en memoria) sobre `origen`
    (lista, `PackedDNA`, `.adn.bin` o `.py`) y opcionalmente guarda el resultado.
    """
    adn = _cargar_adn_desde_origen(origen)
    generador = rng if rng is not None else random.Random()
    quiere_packed = empaquetar or salida_adn is not None
    necesita_compilar = verificar or salida_py is not None
    repeticiones = max(0, int(veces))

    if repeticiones == 0 or _normalizar_intensidad(intensidad) == 0.0:
        res = _resultado_sin_mutacion(
            adn, necesita_compilar, quiere_packed, estado_epigenetico
        )
    else:
        actual = adn
        arbol_actual: Optional[Nodo] = None
        res_paso: Optional[ResultadoMutacion] = None

        for paso in range(repeticiones):
            es_ultimo = paso == repeticiones - 1
            # CAMBIO (Verificación por paso): reutiliza el árbol compilado en cada paso
            # y permite que `max_reintentos` descarte mutaciones intermedias inválidas.
            res_paso = mutar_nodo(
                actual,
                arbol=arbol_actual,
                intensidad=intensidad,
                max_profundidad=max_profundidad,
                max_longitud=max_longitud,
                rng=generador,
                verificar=necesita_compilar,
                empaquetar=es_ultimo and quiere_packed,
                estado_epigenetico=estado_epigenetico,
            )
            actual = res_paso.adn
            arbol_actual = res_paso.arbol

        assert res_paso is not None
        res = res_paso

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
        description="Muta un bot (.py o .adn.bin) en AGEA por corte y regeneración."
    )
    parser.add_argument(
        "origen",
        help="Ruta al archivo fuente (.py) o binario (.adn.bin).",
    )
    parser.add_argument(
        "--veces",
        type=int,
        default=1,
        help="Número de mutaciones secuenciales a aplicar (por defecto: 1).",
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
        veces=args.veces,
        intensidad=args.intensidad,
        rng=rng,
        salida_py=args.salida_py,
        salida_adn=args.adn_out,
        empaquetar=args.adn_out is not None,
    )
    print(
        f"Mutación completada | tipo={res.tipo} | regla={res.regla} "
        f"| prof={res.profundidad} | adn_len={len(res.adn)}"
    )


if __name__ == "__main__":
    main()
