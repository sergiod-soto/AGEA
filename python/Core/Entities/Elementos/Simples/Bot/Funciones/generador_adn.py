# Core/Entities/Elementos/Simples/Bot/Funciones/generador_adn.py

"""
Generador de ADN válido (enteros de 5 bits en [0, 31]) para AGEA.

Diseñado para ejecutarse externamente al bot (sistema / mundo / hypervisor).
Construye un índice dinámico sobre la gramática viva partiendo de `_programa`,
precalcula las profundidades mínimas de terminación (con y sin uso de variables)
y genera secuencias de ADN que:
  1. Respetan el rango de 5 bits (`0 <= v < 32`) y `0 <= v < len(opciones)`.
  2. Simulan `ContextoVariables`, `DefinirVariable`, `UsarVariable`,
     `AmbitoNombres`, `NombreUnico` e `IdentificadorSeguro` para emitir pares
     `(pagina, slot)` siempre válidos.
  3. Consumen el 100% del ADN al compilarse sin `SyntaxError` ni `ADNInvalidoError`.
  4. No sesgan ni limitan artificialmente la longitud o profundidad por defecto,
     aplicando únicamente salvaguardas ante explosión combinatoria.

Convención de nombres ante colisiones entre módulos:
  - Las reglas de `base_gramatica` se resuelven directamente por su nombre
    (p. ej. `"_control"`, `"_codigo"`, `"_programa"`).
  - Las reglas de `strings_pool` se referencian siempre con ruta de módulo
    (p. ej. `"strings_pool._control"`).
"""

from __future__ import annotations

import inspect
import keyword
import random
from dataclasses import dataclass
from typing import Any, Callable, Optional

from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE import epigenetica_gramatica
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE import base_gramatica
from Core.Entities.Elementos.Simples.Bot.ADN.empaquetador import PackedDNA
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica import (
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
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.elementos import Genoma, Nodo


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
        elemento,
        (
            Nodo,
            Nodo.Tab,
            Nodo.AmbitoNombres,
            Nodo.IdentificadorSeguro,
            Nodo.ContextoVariables,
        ),
    ):
        return list(elemento.items)
    if isinstance(elemento, (Nodo.NombreUnico, Nodo.DefinirVariable)):
        return [elemento.item]
    if isinstance(elemento, list):
        return list(elemento)
    return []


class IndiceGramatica:
    """
    Índice dinámico del grafo vivo de la gramática.

    Al recorrer desde `base_gramatica._programa` captura exactamente los
    callables que usa el compilador en tiempo de ejecución y precalcula:
      - `min_profundidad`: profundidad mínima de terminación.
      - `min_profundidad_sin_usar`: profundidad mínima sin pasar por `UsarVariable`
        (usada cuando aún no hay variables definidas en el contexto).
    """

    def __init__(self) -> None:
        self.callables_alcanzables: set[Callable] = set()
        self.plantillas: dict[Callable, Nodo] = {}
        self.por_nombre: dict[str, list[Callable]] = {}
        self.por_ruta: dict[str, Callable] = {}
        self.padres_validos: dict[Callable, set[Callable]] = {}
        self.hijos_validos: dict[Callable, set[Callable]] = {}
        self.min_profundidad: dict[Callable, int] = {}
        self.min_profundidad_sin_usar: dict[Callable, int] = {}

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
                if callable(item) and (
                    isinstance(item, type) or not hasattr(item, "compilar")
                ):
                    self._registrar_callable(item, alcanzable=True)
                    self.hijos_validos[fn].add(item)
                    self.padres_validos[item].add(fn)
                    if item not in visitados:
                        cola.append(item)
                else:
                    pila_items.extend(_extraer_items_hijos(item))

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

    def profundidad_min_elemento(
        self, elemento: Any, *, evitar_usar_var: bool = False
    ) -> int:
        """Profundidad mínima para cerrar `elemento` (sin contar su propio nodo)."""
        if isinstance(elemento, (str, Nodo.Import)):
            return 0
        if isinstance(elemento, Nodo.UsarVariable):
            return _INF if evitar_usar_var else 0
        if isinstance(elemento, Nodo.ContextoVariables):
            # Si abre un contexto con `iniciales`, dentro ya hay variables disponibles.
            evitar_interno = evitar_usar_var and not bool(elemento.iniciales)
            return max(
                (
                    self.profundidad_min_elemento(sub, evitar_usar_var=evitar_interno)
                    for sub in elemento.items
                ),
                default=0,
            )
        if isinstance(elemento, Nodo):
            if not elemento.items:
                return 0
            return max(
                (
                    self.profundidad_min_elemento(sub, evitar_usar_var=evitar_usar_var)
                    for sub in elemento.items
                ),
                default=0,
            )
        if callable(elemento) and (
            isinstance(elemento, type) or not hasattr(elemento, "compilar")
        ):
            tabla = (
                self.min_profundidad_sin_usar
                if evitar_usar_var
                else self.min_profundidad
            )
            return tabla.get(elemento, _INF)
        if isinstance(elemento, Nodo.Eleccion):
            if not elemento.opciones:
                return _INF
            return min(
                self.profundidad_min_elemento(op, evitar_usar_var=evitar_usar_var)
                for op in elemento.opciones
            )
        # CAMBIO (Nuevas primitivas en IndiceGramatica): incluye `RegistrarFirma`,
        # `ContextoFlujo` y `RequiereFlujo` para calcular profundidades mínimas exactas.
        if isinstance(
            elemento,
            (
                Nodo.Tab,
                Nodo.AmbitoNombres,
                Nodo.IdentificadorSeguro,
                Nodo.RegistrarFirma,
                Nodo.ContextoFlujo,
                Nodo.RequiereFlujo,
            ),
        ):
            return max(
                (
                    self.profundidad_min_elemento(sub, evitar_usar_var=evitar_usar_var)
                    for sub in elemento.items
                ),
                default=0,
            )
        if isinstance(elemento, (Nodo.NombreUnico, Nodo.DefinirVariable)):
            return self.profundidad_min_elemento(
                elemento.item, evitar_usar_var=evitar_usar_var
            )
        if isinstance(elemento, list):
            return max(
                (
                    self.profundidad_min_elemento(sub, evitar_usar_var=evitar_usar_var)
                    for sub in elemento
                ),
                default=0,
            )
        return 0

    def _calcular_min_profundidades(self) -> None:
        for fn in self.plantillas:
            self.min_profundidad[fn] = _INF
            self.min_profundidad_sin_usar[fn] = _INF

        for evitar, tabla in (
            (False, self.min_profundidad),
            (True, self.min_profundidad_sin_usar),
        ):
            cambiado = True
            while cambiado:
                cambiado = False
                for fn, nodo in self.plantillas.items():
                    d = max(
                        (
                            self.profundidad_min_elemento(sub, evitar_usar_var=evitar)
                            for sub in nodo.items
                        ),
                        default=0,
                    )
                    if d < _INF:
                        d += 1
                    if d < tabla[fn]:
                        tabla[fn] = d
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


class _EstadoGeneracion:
    """Estado mutable compartido durante una pasada de generación de ADN."""

    # CAMBIO (Categorías, firmas y flujo en generación): registra `flujo_inicial`
    # y filtra `(pagina, slot)` según la categoría esperada (`dato`, `callable`, `clase`).
    def __init__(
        self,
        *,
        indice: IndiceGramatica,
        rng: random.Random,
        max_profundidad: Optional[int],
        max_longitud: Optional[int],
        limite_seguridad_profundidad: int,
        limite_seguridad_longitud: int,
        contexto_inicial: Optional[Nodo.PaginaContexto],
        primer_gen_evitar: Optional[int],
        flujo_inicial: Optional[dict[str, int]] = None,
    ) -> None:
        self.indice = indice
        self.rng = rng
        self.max_profundidad = max_profundidad
        self.max_longitud = max_longitud
        self.limite_seguridad_profundidad = limite_seguridad_profundidad
        self.limite_seguridad_longitud = limite_seguridad_longitud
        self.adn: list[int] = []
        self.contexto_actual: Optional[Nodo.PaginaContexto] = (
            contexto_inicial.clonar() if contexto_inicial is not None else None
        )
        self.pila_nombres: list[set[str]] = []
        self.primer_gen_evitar: Optional[int] = primer_gen_evitar
        base_flujo = {"funcion": 0, "bucle": 0, "async": 0, "generador": 0}
        if flujo_inicial:
            for k, v in flujo_inicial.items():
                if k in base_flujo:
                    base_flujo[k] = int(v)
        self.flujo: dict[str, int] = base_flujo

    def tiene_variables_disponibles(self, categoria: Optional[str] = None) -> bool:
        return bool(self.pares_variables_validos(categoria=categoria))

    def pares_variables_validos(
        self, categoria: Optional[str] = None
    ) -> list[tuple[int, int]]:
        """
        Devuelve los pares `(pagina, slot)` válidos para `categoria` en el contexto
        activo (respetando sombreado de padres por el contexto más cercano).
        """
        if self.contexto_actual is None:
            return []

        pares: list[tuple[int, int]] = []
        for p_idx in range(Nodo.PaginaContexto.NUM_PAGINAS):
            for s_idx in range(Nodo.PaginaContexto.TAM_PAGINA):
                actual: Optional[Nodo.PaginaContexto] = self.contexto_actual
                encontrado: Optional[tuple[str, str]] = None
                while actual is not None:
                    pagina = actual.paginas[p_idx]
                    if s_idx < len(pagina):
                        nom = pagina[s_idx]
                        cat = actual.categorias.get(nom, "dato")
                        encontrado = (nom, cat)
                        break
                    actual = actual.padre
                if encontrado is None:
                    continue
                if Nodo.PaginaContexto._categoria_compatible(encontrado[1], categoria):
                    pares.append((p_idx, s_idx))
        return pares


def _opcion_compatible_estado(elemento: Any, estado: _EstadoGeneracion) -> bool:
    """Comprueba de forma conservadora si `elemento` cumple flujo y categoría requeridos."""
    if isinstance(elemento, Nodo.RequiereFlujo):
        for k, req in elemento.requisitos.items():
            if req and estado.flujo.get(k, 0) <= 0:
                return False
        return all(_opcion_compatible_estado(sub, estado) for sub in elemento.items)
    if isinstance(elemento, Nodo.UsarVariable):
        return estado.tiene_variables_disponibles(categoria=elemento.categoria)
    if isinstance(elemento, list):
        return all(_opcion_compatible_estado(sub, estado) for sub in elemento)
    if callable(elemento) and (
        isinstance(elemento, type) or not hasattr(elemento, "compilar")
    ):
        plantilla = estado.indice.plantillas.get(elemento)
        if plantilla is not None:
            return all(_opcion_compatible_estado(sub, estado) for sub in plantilla.items)
    return True


def _elegir_indice_opcion(
    eleccion: Nodo.Eleccion,
    estado: _EstadoGeneracion,
    profundidad: int,
) -> int:
    opciones = eleccion.opciones
    if not opciones:
        raise ErrorGeneracionADN(
            "Se alcanzó una Nodo.Eleccion vacía (sin opciones disponibles)."
        )
    if len(opciones) > 32:
        raise ErrorGeneracionADN(
            f"Nodo.Eleccion con {len(opciones)} opciones excede el límite de 5 bits (32)."
        )

    sin_vars = not estado.tiene_variables_disponibles()
    profundidades = [
        estado.indice.profundidad_min_elemento(op, evitar_usar_var=sin_vars)
        for op in opciones
    ]
    validas = [
        i
        for i, d in enumerate(profundidades)
        if d < _INF and _opcion_compatible_estado(opciones[i], estado)
    ]
    if not validas:
        validas = [i for i, d in enumerate(profundidades) if d < _INF]
    if not validas and sin_vars:
        profundidades = [
            estado.indice.profundidad_min_elemento(op, evitar_usar_var=False)
            for op in opciones
        ]
        validas = [i for i, d in enumerate(profundidades) if d < _INF]

    if not validas:
        raise ErrorGeneracionADN(
            "Ninguna opción de Nodo.Eleccion tiene camino terminal válido."
        )

    forzar_cierre = (
        profundidad >= estado.limite_seguridad_profundidad
        or len(estado.adn) >= estado.limite_seguridad_longitud
    )
    if estado.max_profundidad is not None:
        restante = estado.max_profundidad - profundidad
        dentro_presupuesto = [i for i in validas if profundidades[i] <= restante]
        if dentro_presupuesto and restante <= 2:
            validas = dentro_presupuesto
        elif not dentro_presupuesto:
            forzar_cierre = True

    if estado.max_longitud is not None and len(estado.adn) >= estado.max_longitud:
        forzar_cierre = True

    if forzar_cierre:
        min_d = min(profundidades[i] for i in validas)
        candidatos = [i for i in validas if profundidades[i] == min_d]
    else:
        candidatos = validas

    if estado.primer_gen_evitar is not None:
        distintos = [i for i in candidatos if i != estado.primer_gen_evitar]
        if distintos:
            candidatos = distintos
        estado.primer_gen_evitar = None

    return estado.rng.choice(candidatos)


def _generar_elemento(
    elemento: Any,
    estado: _EstadoGeneracion,
    profundidad: int,
) -> str:
    if isinstance(elemento, str):
        return elemento

    if isinstance(elemento, Nodo.Import):
        return ""

    if callable(elemento) and (
        isinstance(elemento, type) or not hasattr(elemento, "compilar")
    ):
        nodo = elemento()
        if not isinstance(nodo, Nodo):
            raise ErrorGeneracionADN(
                f"La regla {elemento!r} no devolvió un Nodo: {type(nodo)}"
            )
        return "".join(
            _generar_elemento(sub, estado, profundidad + 1) for sub in nodo.items
        )

    if isinstance(elemento, Nodo.Eleccion):
        idx = _elegir_indice_opcion(elemento, estado, profundidad)
        estado.adn.append(idx)
        return _generar_elemento(elemento.opciones[idx], estado, profundidad)

    if isinstance(elemento, Nodo.ContextoVariables):
        ctx_ant = estado.contexto_actual
        estado.contexto_actual = Nodo.PaginaContexto(
            padre=ctx_ant, iniciales=elemento.iniciales
        )
        try:
            return "".join(
                _generar_elemento(sub, estado, profundidad) for sub in elemento.items
            )
        finally:
            estado.contexto_actual = ctx_ant

    if isinstance(elemento, Nodo.AmbitoNombres):
        estado.pila_nombres.append(set(elemento.reservados))
        try:
            return "".join(
                _generar_elemento(sub, estado, profundidad) for sub in elemento.items
            )
        finally:
            estado.pila_nombres.pop()

    if isinstance(elemento, Nodo.NombreUnico):
        nombre = _generar_elemento(elemento.item, estado, profundidad)
        if not estado.pila_nombres:
            return nombre
        usados = estado.pila_nombres[-1]
        if nombre not in usados:
            usados.add(nombre)
            return nombre
        sufijo = 2
        candidato = f"{nombre}_{sufijo}"
        while candidato in usados:
            sufijo += 1
            candidato = f"{nombre}_{sufijo}"
        usados.add(candidato)
        return candidato

    if isinstance(elemento, Nodo.IdentificadorSeguro):
        nombre = "".join(
            _generar_elemento(sub, estado, profundidad) for sub in elemento.items
        )
        if keyword.iskeyword(nombre):
            return f"{nombre}_"
        if elemento.proteger_builtins and nombre in Nodo._NOMBRES_PROTEGIDOS_DEF:
            return f"{nombre}_"
        return nombre

    # CAMBIO (Categorías, firmas y flujo en _generar_elemento): soporta
    # `DefinirVariable` con atributos, `UsarVariable(categoria)`, `RegistrarFirma`,
    # `ContextoFlujo` y `RequiereFlujo`.
    if isinstance(elemento, Nodo.DefinirVariable):
        nombre = _generar_elemento(elemento.item, estado, profundidad)
        if nombre in Nodo._NOMBRES_PROTEGIDOS_DEF:
            nombre = f"{nombre}_"
        if estado.contexto_actual is not None:
            if elemento.es_global and estado.contexto_actual.es_parametro_local(nombre):
                raise ErrorGeneracionADN(
                    f"'{nombre}' es parámetro y no puede declararse global."
                )
            cat_reg = elemento.categoria
            if elemento.es_global and estado.contexto_actual.padre is not None:
                cat_padre = estado.contexto_actual.padre.categoria_de(nombre)
                if cat_padre != "dato":
                    cat_reg = cat_padre
            estado.contexto_actual.registrar(
                nombre,
                categoria=cat_reg,
                es_parametro=elemento.es_parametro,
                tiene_default=elemento.tiene_default,
                es_vararg=elemento.es_vararg,
                es_kwarg=elemento.es_kwarg,
            )
        return nombre

    if isinstance(elemento, Nodo.UsarVariable):
        pares = estado.pares_variables_validos(categoria=elemento.categoria)
        if not pares:
            raise ErrorGeneracionADN(
                f"No hay símbolos disponibles de categoría {elemento.categoria!r} para `UsarVariable`."
            )
        if estado.primer_gen_evitar is not None:
            evitar = estado.primer_gen_evitar
            estado.primer_gen_evitar = None
            distintos = [p for p in pares if p[0] != evitar]
            candidatos = distintos if distintos else pares
        else:
            candidatos = pares
        pagina_idx, slot_idx = estado.rng.choice(candidatos)
        estado.adn.append(pagina_idx)
        estado.adn.append(slot_idx)
        return "var"

    if isinstance(elemento, Nodo.RegistrarFirma):
        ctx = estado.contexto_actual
        if ctx is not None:
            ctx._min_args_acum = 0
            ctx._max_args_acum = 0
        texto = "".join(
            _generar_elemento(sub, estado, profundidad) for sub in elemento.items
        )
        if ctx is not None and ctx.padre is not None and ctx.padre.ultimo_definido:
            ctx.padre.registrar_firma(
                ctx.padre.ultimo_definido,
                ctx._min_args_acum,
                ctx._max_args_acum,
            )
        return texto

    if isinstance(elemento, Nodo.ContextoFlujo):
        activos = [k for k, v in elemento.flags.items() if v]
        for k in activos:
            estado.flujo[k] += 1
        try:
            return "".join(
                _generar_elemento(sub, estado, profundidad) for sub in elemento.items
            )
        finally:
            for k in activos:
                estado.flujo[k] -= 1

    if isinstance(elemento, Nodo.RequiereFlujo):
        for k, req in elemento.requisitos.items():
            if req and estado.flujo.get(k, 0) <= 0:
                raise ErrorGeneracionADN(
                    f"Se requiere flujo '{k}' activo para generar este elemento."
                )
        return "".join(
            _generar_elemento(sub, estado, profundidad) for sub in elemento.items
        )

    if isinstance(elemento, (Nodo, Nodo.Tab)):
        return "".join(
            _generar_elemento(sub, estado, profundidad) for sub in elemento.items
        )

    if isinstance(elemento, list):
        return "".join(
            _generar_elemento(sub, estado, profundidad) for sub in elemento
        )

    raise ErrorGeneracionADN(
        f"Elemento gramatical no soportado en generación: {type(elemento)}"
    )


def generar_sub_adn(
    regla: Callable | str = "_programa",
    *,
    contexto_inicial: Optional[Nodo.PaginaContexto] = None,
    flujo_inicial: Optional[dict[str, int]] = None,
    primer_gen_evitar: Optional[int] = None,
    max_profundidad: Optional[int] = None,
    max_longitud: Optional[int] = None,
    # CAMBIO (Seguridad de pila): 60 nodos de profundidad evita `RecursionError`
    # tanto en generación como al recompilar con `elementos.py` (~6-7 frames/nodo).
    limite_seguridad_profundidad: int = 60,
    limite_seguridad_longitud: int = 10_000,
    rng: Optional[random.Random] = None,
) -> list[int]:
    """
    Genera una lista de enteros de 5 bits válida para la regla indicada.

    Si se pasa `contexto_inicial`, `UsarVariable` y `DefinirVariable` operan sobre
    una copia de ese contexto. Si se pasa `primer_gen_evitar`, la primera decisión
    de la regla evita ese valor siempre que haya otra opción válida.
    """
    indice = obtener_indice_gramatica()
    fn = indice.resolver_regla(regla)
    if indice.min_profundidad.get(fn, _INF) >= _INF:
        raise ErrorGeneracionADN(
            f"La regla {_modulo_corto(fn)}.{fn.__name__} no tiene camino terminal."
        )

    generador = rng if rng is not None else random.Random()
    estado = _EstadoGeneracion(
        indice=indice,
        rng=generador,
        max_profundidad=max_profundidad,
        max_longitud=max_longitud,
        limite_seguridad_profundidad=limite_seguridad_profundidad,
        limite_seguridad_longitud=limite_seguridad_longitud,
        contexto_inicial=contexto_inicial,
        primer_gen_evitar=primer_gen_evitar,
        flujo_inicial=flujo_inicial,
    )
    _generar_elemento(fn, estado, 0)
    return estado.adn


def generar_adn(
    regla: Callable | str = "_programa",
    *,
    contexto_inicial: Optional[Nodo.PaginaContexto] = None,
    flujo_inicial: Optional[dict[str, int]] = None,
    max_profundidad: Optional[int] = None,
    max_longitud: Optional[int] = None,
    # CAMBIO (Seguridad de pila): alineado con `generar_sub_adn` en 60 nodos.
    limite_seguridad_profundidad: int = 60,
    limite_seguridad_longitud: int = 10_000,
    rng: Optional[random.Random] = None,
    compilar: bool = False,
    empaquetar: bool = False,
    estado_epigenetico: Optional[dict] = None,
) -> ResultadoGeneracion:
    """
    Genera ADN válido para cualquier regla de la gramática (por defecto `_programa`).

    Si `compilar=True`, verifica el consumo del 100% del ADN compilando la regla
    con `with Genoma.desde_lista(...)` y, para `_programa`, comprobando `compile`.
    """
    indice = obtener_indice_gramatica()
    fn = indice.resolver_regla(regla)
    adn = generar_sub_adn(
        fn,
        contexto_inicial=contexto_inicial,
        flujo_inicial=flujo_inicial,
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
        with Genoma.desde_lista(
            adn,
            estado_epigenetico=estado_epigenetico,
            contexto_inicial=contexto_inicial,
            flujo_inicial=flujo_inicial,
        ) as genoma:
            arbol = fn()
            codigo = arbol.compilar(genoma)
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
