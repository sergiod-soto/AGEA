# Core/Entities/Elementos/Simples/Bot/Funciones/generador_adn.py

"""
Generador de ADN válido (enteros de 5 bits en [0, 31]) para AGEA.

Diseñado para ejecutarse externamente al bot (sistema / mundo / hypervisor).
Construye un índice dinámico sobre la gramática viva partiendo de `_programa`,
precalcula las profundidades mínimas de terminación de cada regla y genera
secuencias de ADN que:
  1. Respetan el rango de 5 bits (`0 <= v < 32`) y `0 <= v < len(opciones)`.
  2. Consumen el 100% del ADN al compilarse sin `SyntaxError`.
  3. No sesgan ni limitan artificialmente la longitud o profundidad por defecto,
     aplicando únicamente un corte de seguridad ante recursión infinita.

Convención de nombres ante colisiones entre módulos:
  - Las reglas de `base_gramatica` se resuelven directamente por su nombre
    (p. ej. `"_control"`, `"_codigo"`, `"_programa"`).
  - Las reglas de `strings_pool` se referencian siempre con ruta de módulo
    (p. ej. `"strings_pool._control"`).
"""

from __future__ import annotations

import inspect
import random
from dataclasses import dataclass
from typing import Any, Callable, Optional

from Core.Entities.Elementos.Simples.Bot.ADN.empaquetador import PackedDNA
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica import (
    base_gramatica,
    epigenetica_gramatica,
    inyeccion,
    librerias,
    strings_pool,
)
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.Capacidades import (
    Capacidades,
    acceso_recurso,
)
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.Capacidades.API_Mundo import (
    api_mundo,
)
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.elementos import Genoma, Nodo


_INF = 10**9
_MODULOS_GRAMATICA = (
    base_gramatica,
    strings_pool,
    librerias,
    inyeccion,
    epigenetica_gramatica,
    Capacidades,
    acceso_recurso,
    api_mundo,
)


class ErrorGeneracionADN(Exception):
    """Error al resolver reglas o generar ADN válido para la gramática."""


@dataclass
class ResultadoGeneracion:
    """Resultado completo de una generación de ADN desde una regla."""

    adn: list[int]
    regla: str
    modulo: str
    codigo: Optional[str] = None
    imports: Optional[str] = None
    arbol: Optional[Nodo] = None
    packed_dna: Optional[PackedDNA] = None


def _modulo_corto(fn: Callable) -> str:
    return fn.__module__.rsplit(".", 1)[-1]


def _extraer_items_hijos(elemento: Any) -> list[Any]:
    """Devuelve los subelementos gramaticales contenidos en una primitiva."""
    if isinstance(elemento, Nodo.Eleccion):
        return list(elemento.opciones)
    if isinstance(
        elemento, (Nodo, Nodo.Tab, Nodo.AmbitoNombres, Nodo.IdentificadorSeguro)
    ):
        return list(elemento.items)
    if isinstance(elemento, Nodo.NombreUnico):
        return [elemento.item]
    if isinstance(elemento, list):
        return list(elemento)
    return []


class IndiceGramatica:
    """
    Índice dinámico del grafo vivo de la gramática.

    Al recorrer desde `base_gramatica._programa` captura exactamente los
    callables que usa el compilador en tiempo de ejecución (incluyendo
    definiciones sobrescritas dentro de un mismo módulo) y registra las
    relaciones padre -> hijo para desambiguar colisiones de nombres.
    """

    def __init__(self) -> None:
        self.callables_alcanzables: set[Callable] = set()
        self.plantillas: dict[Callable, Nodo] = {}
        self.por_nombre: dict[str, list[Callable]] = {}
        self.por_ruta: dict[str, Callable] = {}
        self.padres_validos: dict[Callable, set[Callable]] = {}
        self.hijos_validos: dict[Callable, set[Callable]] = {}
        self.min_profundidad: dict[Callable, int] = {}

        self._construir_grafo()
        self._calcular_min_profundidades()

    def _registrar_callable(self, fn: Callable, alcanzable: bool) -> None:
        ruta = f"{_modulo_corto(fn)}.{fn.__name__}"
        self.por_ruta[ruta] = fn
        lista = self.por_nombre.setdefault(fn.__name__, [])
        if fn not in lista:
            lista.append(fn)
        self.padres_validos.setdefault(fn, set())
        self.hijos_validos.setdefault(fn, set())
        if alcanzable:
            self.callables_alcanzables.add(fn)

    def _construir_grafo(self) -> None:
        cola: list[Callable] = [base_gramatica._programa]
        visitados: set[Callable] = set()

        while cola:
            fn = cola.pop(0)
            if fn in visitados:
                continue
            visitados.add(fn)
            self._registrar_callable(fn, alcanzable=True)

            nodo = fn()
            if isinstance(nodo, Nodo):
                self.plantillas[fn] = nodo

            pila_items = list(nodo.items) if isinstance(nodo, Nodo) else [nodo]
            while pila_items:
                item = pila_items.pop(0)
                if callable(item):
                    self._registrar_callable(item, alcanzable=True)
                    self.hijos_validos[fn].add(item)
                    self.padres_validos[item].add(fn)
                    if item not in visitados:
                        cola.append(item)
                else:
                    pila_items.extend(_extraer_items_hijos(item))

        # Registrar también reglas auxiliares de los módulos que no cuelguen
        # de `_programa` (siempre sin parámetros obligatorios).
        for mod in _MODULOS_GRAMATICA:
            for nombre, obj in inspect.getmembers(mod, inspect.isfunction):
                if obj.__module__ != mod.__name__ or not nombre.startswith("_"):
                    continue
                if obj in self.plantillas:
                    continue
                try:
                    sig = inspect.signature(obj)
                    if any(
                        p.default is inspect.Parameter.empty
                        and p.kind
                        in (
                            inspect.Parameter.POSITIONAL_ONLY,
                            inspect.Parameter.POSITIONAL_OR_KEYWORD,
                        )
                        for p in sig.parameters.values()
                    ):
                        continue
                    nodo = obj()
                except Exception:
                    continue
                if isinstance(nodo, Nodo):
                    self._registrar_callable(obj, alcanzable=False)
                    self.plantillas[obj] = nodo

    def profundidad_min_elemento(self, elemento: Any) -> int:
        """Profundidad mínima para cerrar `elemento` (sin contar su propio nodo)."""
        if isinstance(elemento, str) or isinstance(elemento, Nodo.Import):
            return 0
        if isinstance(elemento, Nodo):
            if not elemento.items:
                return 0
            return max(
                (self.profundidad_min_elemento(sub) for sub in elemento.items),
                default=0,
            )
        if callable(elemento):
            return self.min_profundidad.get(elemento, _INF)
        if isinstance(elemento, Nodo.Eleccion):
            if not elemento.opciones:
                return _INF
            return min(self.profundidad_min_elemento(op) for op in elemento.opciones)
        if isinstance(
            elemento, (Nodo.Tab, Nodo.AmbitoNombres, Nodo.IdentificadorSeguro)
        ):
            return max(
                (self.profundidad_min_elemento(sub) for sub in elemento.items),
                default=0,
            )
        if isinstance(elemento, Nodo.NombreUnico):
            return self.profundidad_min_elemento(elemento.item)
        if isinstance(elemento, list):
            return max(
                (self.profundidad_min_elemento(sub) for sub in elemento),
                default=0,
            )
        return 0

    def _calcular_min_profundidades(self) -> None:
        for fn in self.plantillas:
            self.min_profundidad[fn] = _INF

        cambiado = True
        while cambiado:
            cambiado = False
            for fn, nodo in self.plantillas.items():
                d = max(
                    (self.profundidad_min_elemento(sub) for sub in nodo.items),
                    default=0,
                )
                if d < _INF:
                    d += 1
                if d < self.min_profundidad[fn]:
                    self.min_profundidad[fn] = d
                    cambiado = True

    def resolver_regla(self, regla: Callable | str) -> Callable:
        """
        Resuelve una regla por Callable o nombre siguiendo la política de rutas:
        - Nombres simples (sin `.`) resuelven prioritariamente `base_gramatica`.
        - Reglas de `strings_pool` requieren ruta explícita (`strings_pool.<regla>`).
        - Cualquier regla también acepta ruta `modulo.<regla>`.
        """
        if callable(regla):
            if regla not in self.plantillas:
                nodo = regla()
                if isinstance(nodo, Nodo):
                    self._registrar_callable(regla, alcanzable=False)
                    self.plantillas[regla] = nodo
                    self._calcular_min_profundidades()
            return regla

        if not isinstance(regla, str) or not regla:
            raise ErrorGeneracionADN(f"Regla inválida: {regla!r}")

        if "." in regla:
            if regla in self.por_ruta:
                return self.por_ruta[regla]
            raise ErrorGeneracionADN(f"Regla cualificada no encontrada: {regla!r}")

        candidatos = self.por_nombre.get(regla, [])
        if not candidatos:
            raise ErrorGeneracionADN(f"Regla no encontrada en la gramática: {regla!r}")

        # `base_gramatica` siempre tiene prioridad directa sin prefijo de módulo.
        en_base = [fn for fn in candidatos if _modulo_corto(fn) == "base_gramatica"]
        if en_base:
            return en_base[0]

        no_pool = [fn for fn in candidatos if _modulo_corto(fn) != "strings_pool"]
        if len(no_pool) == 1:
            return no_pool[0]
        if len(no_pool) > 1:
            rutas = [f"{_modulo_corto(fn)}.{fn.__name__}" for fn in no_pool]
            raise ErrorGeneracionADN(
                f"Nombre de regla ambiguo {regla!r}; especifica la ruta: {rutas}"
            )

        # Solo existe en `strings_pool`: exigir ruta explícita.
        raise ErrorGeneracionADN(
            f"La regla {regla!r} pertenece a `strings_pool` y requiere ruta "
            f"explícita: 'strings_pool.{regla}'"
        )


_INDICE_CACHE: Optional[IndiceGramatica] = None


def obtener_indice_gramatica() -> IndiceGramatica:
    """Devuelve el índice singleton cacheado de la gramática."""
    global _INDICE_CACHE
    if _INDICE_CACHE is None:
        _INDICE_CACHE = IndiceGramatica()
    return _INDICE_CACHE


def _empaquetar_lista(adn: list[int]) -> PackedDNA:
    packed = PackedDNA()
    packed.from_list(adn)
    return packed


# CAMBIO (Salvaguarda anti-explosión combinatoria): se añade `limite_seguridad_longitud`
# para cerrar ramas que entren en explosión exponencial sin sesgar la generación normal.
def _elegir_indice_opcion(
    eleccion: Nodo.Eleccion,
    indice: IndiceGramatica,
    profundidad: int,
    adn_len: int,
    max_profundidad: Optional[int],
    max_longitud: Optional[int],
    limite_seguridad_profundidad: int,
    limite_seguridad_longitud: int,
    rng: random.Random,
) -> int:
    """
    Elige un índice válido en `eleccion.opciones`.

    Por defecto (`max_profundidad=None` y `max_longitud=None`) muestrea de forma
    uniforme sin sesgar longitud ni profundidad; solo restringe hacia opciones
    de mínima profundidad cuando se alcanza el corte de seguridad anti-recursión
    o un límite explícito del llamador.
    """
    opciones = eleccion.opciones
    if not opciones:
        raise ErrorGeneracionADN(
            "Se alcanzó una Nodo.Eleccion vacía (sin opciones disponibles)."
        )
    if len(opciones) > 32:
        raise ErrorGeneracionADN(
            f"Nodo.Eleccion con {len(opciones)} opciones excede el límite de 5 bits (32)."
        )

    profundidades = [indice.profundidad_min_elemento(op) for op in opciones]
    validas = [i for i, d in enumerate(profundidades) if d < _INF]
    if not validas:
        raise ErrorGeneracionADN(
            "Ninguna opción de Nodo.Eleccion tiene camino terminal válido."
        )

    forzar_cierre = (
        profundidad >= limite_seguridad_profundidad
        or adn_len >= limite_seguridad_longitud
    )
    if max_profundidad is not None:
        restante = max_profundidad - profundidad
        dentro_presupuesto = [i for i in validas if profundidades[i] <= restante]
        if dentro_presupuesto and restante <= 2:
            # Solo filtramos cerca del borde para no sesgar niveles intermedios.
            validas = dentro_presupuesto
        elif not dentro_presupuesto:
            forzar_cierre = True

    if max_longitud is not None and adn_len >= max_longitud:
        forzar_cierre = True

    if forzar_cierre:
        min_d = min(profundidades[i] for i in validas)
        candidatos = [i for i in validas if profundidades[i] == min_d]
        return rng.choice(candidatos)

    return rng.choice(validas)


def _generar_elemento(
    elemento: Any,
    indice: IndiceGramatica,
    adn: list[int],
    profundidad: int,
    max_profundidad: Optional[int],
    max_longitud: Optional[int],
    limite_seguridad_profundidad: int,
    rng: random.Random,
    limite_seguridad_longitud: int = 10_000,
) -> None:
    if isinstance(elemento, str) or isinstance(elemento, Nodo.Import):
        return

    if callable(elemento):
        nodo = elemento()
        if not isinstance(nodo, Nodo):
            raise ErrorGeneracionADN(
                f"La regla {elemento!r} no devolvió un Nodo: {type(nodo)}"
            )
        for sub in nodo.items:
            _generar_elemento(
                sub,
                indice,
                adn,
                profundidad + 1,
                max_profundidad,
                max_longitud,
                limite_seguridad_profundidad,
                rng,
                limite_seguridad_longitud,
            )
        return

    if isinstance(elemento, Nodo.Eleccion):
        idx = _elegir_indice_opcion(
            elemento,
            indice,
            profundidad,
            len(adn),
            max_profundidad,
            max_longitud,
            limite_seguridad_profundidad,
            limite_seguridad_longitud,
            rng,
        )
        adn.append(idx)
        _generar_elemento(
            elemento.opciones[idx],
            indice,
            adn,
            profundidad,
            max_profundidad,
            max_longitud,
            limite_seguridad_profundidad,
            rng,
            limite_seguridad_longitud,
        )
        return

    if isinstance(
        elemento, (Nodo, Nodo.Tab, Nodo.AmbitoNombres, Nodo.IdentificadorSeguro)
    ):
        for sub in elemento.items:
            _generar_elemento(
                sub,
                indice,
                adn,
                profundidad,
                max_profundidad,
                max_longitud,
                limite_seguridad_profundidad,
                rng,
                limite_seguridad_longitud,
            )
        return

    if isinstance(elemento, Nodo.NombreUnico):
        _generar_elemento(
            elemento.item,
            indice,
            adn,
            profundidad,
            max_profundidad,
            max_longitud,
            limite_seguridad_profundidad,
            rng,
            limite_seguridad_longitud,
        )
        return

    if isinstance(elemento, list):
        for sub in elemento:
            _generar_elemento(
                sub,
                indice,
                adn,
                profundidad,
                max_profundidad,
                max_longitud,
                limite_seguridad_profundidad,
                rng,
                limite_seguridad_longitud,
            )
        return

    raise ErrorGeneracionADN(
        f"Elemento gramatical no soportado en generación: {type(elemento)}"
    )


def generar_sub_adn(
    regla: Callable | str = "_programa",
    *,
    max_profundidad: Optional[int] = None,
    max_longitud: Optional[int] = None,
    limite_seguridad_profundidad: int = 220,
    limite_seguridad_longitud: int = 10_000,
    rng: Optional[random.Random] = None,
) -> list[int]:
    """
    Genera una lista de enteros de 5 bits válida para la regla indicada.

    Por defecto no limita longitud ni profundidad (`None`); `limite_seguridad_profundidad`
    y `limite_seguridad_longitud` actúan solo como salvaguardas ante explosión combinatoria.
    """
    indice = obtener_indice_gramatica()
    fn = indice.resolver_regla(regla)
    if indice.min_profundidad.get(fn, _INF) >= _INF:
        raise ErrorGeneracionADN(
            f"La regla {_modulo_corto(fn)}.{fn.__name__} no tiene camino terminal."
        )

    generador = rng if rng is not None else random.Random()
    adn: list[int] = []
    _generar_elemento(
        fn,
        indice,
        adn,
        0,
        max_profundidad,
        max_longitud,
        limite_seguridad_profundidad,
        generador,
        limite_seguridad_longitud,
    )
    return adn


def generar_adn(
    regla: Callable | str = "_programa",
    *,
    max_profundidad: Optional[int] = None,
    max_longitud: Optional[int] = None,
    limite_seguridad_profundidad: int = 220,
    limite_seguridad_longitud: int = 10_000,
    rng: Optional[random.Random] = None,
    compilar: bool = False,
    empaquetar: bool = False,
    estado_epigenetico: Optional[dict] = None,
) -> ResultadoGeneracion:
    """
    Genera ADN válido para cualquier regla de la gramática (por defecto `_programa`).

    Si `compilar=True`, verifica además el consumo del 100% del ADN compilando
    la regla y, en el caso de `_programa`, comprobando `compile(..., "exec")`.
    """
    indice = obtener_indice_gramatica()
    fn = indice.resolver_regla(regla)
    adn = generar_sub_adn(
        fn,
        max_profundidad=max_profundidad,
        max_longitud=max_longitud,
        limite_seguridad_profundidad=limite_seguridad_profundidad,
        limite_seguridad_longitud=limite_seguridad_longitud,
        rng=rng,
    )

    codigo: Optional[str] = None
    imports: Optional[str] = None
    arbol: Optional[Nodo] = None
    if compilar:
        genoma = Genoma.desde_lista(adn, estado_epigenetico=estado_epigenetico)
        arbol = fn()
        codigo = arbol.compilar(genoma)
        restantes = genoma._dna.elementos_restantes()
        if restantes != 0:
            raise ErrorGeneracionADN(
                f"ADN generado no se consumió íntegro en {fn.__name__}: "
                f"restantes={restantes}"
            )
        imports = genoma.contexto.get_imports()
        if fn is base_gramatica._programa:
            fuente = (imports + "\n" + codigo) if imports else codigo
            compile(fuente, f"<generado:{fn.__name__}>", "exec")

    packed = _empaquetar_lista(adn) if empaquetar else None
    return ResultadoGeneracion(
        adn=adn,
        regla=fn.__name__,
        modulo=_modulo_corto(fn),
        codigo=codigo,
        imports=imports,
        arbol=arbol,
        packed_dna=packed,
    )
