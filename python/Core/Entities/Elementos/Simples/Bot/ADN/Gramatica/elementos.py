# Core/Entities/Elementos/Simples/Bot/ADN/Gramatica/elementos.py
from __future__ import annotations

import builtins
import keyword
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from typing import Any, Protocol, runtime_checkable

from Core.Entities.Elementos.Simples.Bot.ADN.empaquetador import (
    ADNAgotadoError,
    ADNSobranteError,
    PackedDNA,
)


class ADNInvalidoError(ValueError):
    """Se lanza cuando el ADN apunta a un contexto, pagina o slot sin variable valida."""


@runtime_checkable
class Compilable(Protocol):
    """Contrato comun para cualquier elemento de la gramatica."""

    def compilar(self, genoma: Genoma, padre: Nodo | None = None) -> str: ...


# CAMBIO (Corrección `with Genoma.desde_lista(...)`): centinela ligero con `.close()`
# para que `PackedDNA.close()` no falle al salir del context manager en memoria.
class _MemoriaFile:
    def close(self) -> None:
        pass


class Genoma:
    """
    Individualiza la gramatica de un bot con su propio estado de compilacion.
    Soporta lectura desde fichero por chunks o desde lista en memoria.
    """

    def __init__(
        self,
        packed_dna: PackedDNA,
        estado_epigenetico: dict[str, Any] | None = None,
        contexto_inicial: Nodo.PaginaContexto | None = None,
    ) -> None:
        self._dna = packed_dna
        self.librerias_usadas: defaultdict[str | None, set[str]] = defaultdict(set)
        self.estado_epigenetico = estado_epigenetico
        self.contexto = Genoma.Contexto(self, contexto_inicial=contexto_inicial)

    # --------------------------------------------------
    # Constructores alternativos
    # --------------------------------------------------
    @classmethod
    def desde_lista(
        cls,
        adn: list[int],
        estado_epigenetico: dict[str, Any] | None = None,
        contexto_inicial: Nodo.PaginaContexto | None = None,
    ) -> Genoma:
        """Crea un Genoma desde una lista de enteros en memoria."""
        dna = PackedDNA()
        dna.from_list(adn)
        # CAMBIO (Corrección lectura en memoria): inicializa buffer y `_file`
        # requeridos por `PackedDNA.next()` al leer desde lista sin fichero.
        dna._buf = adn
        dna._buf_pos = 0
        dna._global_pos = 0
        dna.length = len(adn)
        dna._file = _MemoriaFile()
        return cls(
            dna,
            estado_epigenetico=estado_epigenetico,
            contexto_inicial=contexto_inicial,
        )

    @classmethod
    def desde_fichero(
        cls,
        filepath: str,
        chunk_size: int = 4096,
        estado_epigenetico: dict[str, Any] | None = None,
        contexto_inicial: Nodo.PaginaContexto | None = None,
    ) -> Genoma:
        """Abre el fichero y crea el Genoma para lectura por chunks."""
        dna = PackedDNA()
        dna.open(filepath, chunk_size)
        return cls(
            dna,
            estado_epigenetico=estado_epigenetico,
            contexto_inicial=contexto_inicial,
        )

    # --------------------------------------------------
    # Context manager
    # --------------------------------------------------
    def __enter__(self) -> Genoma:
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> bool:
        try:
            if exc_type is None:
                restantes = self._dna.elementos_restantes()
                if restantes > 0:
                    pos_actual = self._dna.length - restantes
                    raise ADNSobranteError(
                        f"Compilacion terminada pero quedan {restantes} "
                        f"elementos de ADN sin consumir "
                        f"(posicion {pos_actual} de {self._dna.length})"
                    )
        finally:
            self._dna.close()

        return False

    # --------------------------------------------------
    # Consultas de ADN y costes
    # --------------------------------------------------
    def leer_rango(self, inicio: int, fin: int) -> list[int]:
        """Delega en PackedDNA para leer un rango por offset absoluto."""
        return self._dna.leer_rango(inicio, fin)

    def get_tamanho(self) -> int:
        """Devuelve el tamano total del genoma en entradas de 5 bits."""
        return self._dna.length

    def get_desglose_coste_imports(
        self, costes: dict[str, float] | None = None
    ) -> dict[str, float]:
        """
        Devuelve `{libreria: coste}` para las librerias penalizadas usadas en
        este genoma. Las no listadas tienen coste 0 y se omiten.
        """
        if costes is None:
            from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.librerias import (
                COSTES_LIBRERIAS,
            )

            costes = COSTES_LIBRERIAS

        desglose: dict[str, float] = {}
        for libreria, paquetes in self.librerias_usadas.items():
            candidatos: Iterable[str] = paquetes if libreria is None else (libreria,)
            for mod in candidatos:
                if mod in costes:
                    clave = mod
                else:
                    raiz = mod.split(".", 1)[0]
                    if raiz not in costes:
                        continue
                    clave = raiz
                desglose[clave] = costes[clave]
        return desglose

    def get_coste_imports(self, costes: dict[str, float] | None = None) -> float:
        """Devuelve la suma total del coste de los imports penalizados usados."""
        return sum(self.get_desglose_coste_imports(costes).values())

    class Contexto:
        def __init__(
            self,
            genoma: Genoma,
            contexto_inicial: Nodo.PaginaContexto | None = None,
        ) -> None:
            self._dna = genoma._dna
            self.librerias_usadas = genoma.librerias_usadas
            self.estado_epigenetico = genoma.estado_epigenetico
            self.ite = 0
            self.nivel_tab = 0
            self.pila_nombres: list[set[str]] = []
            self.contexto_actual: Nodo.PaginaContexto | None = (
                contexto_inicial.clonar() if contexto_inicial is not None else None
            )

        def next_adn(self) -> int:
            """Consume y devuelve el siguiente elemento del ADN."""
            valor = self._dna.next()
            self.ite += 1
            return valor

        # CAMBIO (Corrección `get_current_adn`): `PackedDNA` no implementa `peek()`;
        # se lee el elemento actual desde `_buf` o `leer_rango` según el modo.
        def get_current_adn(self) -> int:
            """Devuelve el elemento actual sin consumirlo."""
            if self._dna.elementos_restantes() <= 0:
                raise ADNAgotadoError(
                    f"No hay elemento actual — ADN agotado en posicion {self.ite}"
                )
            if self._dna._buf_pos < len(self._dna._buf):
                return self._dna._buf[self._dna._buf_pos]
            pos = self._dna._global_pos
            return self._dna.leer_rango(pos, pos)[0]

        def get_imports(self) -> str:
            partes: list[str] = []
            for libreria, paquetes in self.librerias_usadas.items():
                if libreria is None:
                    for paquete in sorted(paquetes):
                        partes.append(f"import {paquete}")
                else:
                    paquetes_str = ", ".join(sorted(paquetes))
                    partes.append(f"from {libreria} import {paquetes_str}")
            return "\n".join(partes)


class Nodo:
    """Nodo estructural de la gramatica generativa."""

    _NOMBRES_PROTEGIDOS_DEF: frozenset[str] = frozenset(dir(builtins)) | {
        "epi",
        "Epigenoma",
    }

    @staticmethod
    def _normalizar_items(
        items: ElementoGramatica | Sequence[ElementoGramatica],
    ) -> list[ElementoGramatica]:
        return list(items) if isinstance(items, list) else [items]

    @staticmethod
    def _compilar_item(
        item: ElementoGramatica,
        genoma: Genoma,
        padre: Nodo | None = None,
        *,
        origen: str = "Nodo",
        permitir_listas: bool = True,
        nombre_lista: str = "_lista",
    ) -> str:
        """Despacho unico para compilar cualquier elemento valido de la gramatica."""
        if isinstance(item, str):
            return item

        if callable(item) and (isinstance(item, type) or not isinstance(item, Compilable)):
            nodo = item()
            resultado = nodo.compilar(genoma)
            if padre is not None:
                padre.hijos.append(nodo)
            return resultado

        if isinstance(item, Nodo):
            resultado = item.compilar(genoma)
            if padre is not None:
                padre.hijos.append(item)
            return resultado

        if isinstance(item, Compilable):
            return item.compilar(genoma, padre)

        if isinstance(item, list):
            if not permitir_listas:
                raise TypeError(f"No se permiten listas directas en {origen}")
            nodo_lista = Nodo(nombre_lista, item)
            resultado = nodo_lista.compilar(genoma)
            if padre is not None:
                padre.hijos.extend(nodo_lista.hijos)
            return resultado

        raise TypeError(f"Elemento no reconocido en {origen}: {type(item)}")

    @classmethod
    def _compilar_secuencia(
        cls,
        items: Sequence[ElementoGramatica],
        genoma: Genoma,
        padre: Nodo | None = None,
        *,
        origen: str = "Nodo",
        permitir_listas: bool = True,
    ) -> str:
        return "".join(
            cls._compilar_item(
                item,
                genoma,
                padre,
                origen=origen,
                permitir_listas=permitir_listas,
            )
            for item in items
        )

    # --------------------------------------------------
    # Primitivas de gramatica
    # --------------------------------------------------
    class Eleccion:
        def __init__(self, opciones: Sequence[ElementoGramatica]) -> None:
            self.opciones = list(opciones)

        def compilar(self, genoma: Genoma, padre: Nodo | None = None) -> str:
            item = self.opciones[genoma.contexto.next_adn()]
            return Nodo._compilar_item(
                item,
                genoma,
                padre,
                origen="Eleccion",
                nombre_lista="_eleccion_lista",
            )

    class Tab:
        def __init__(
            self, items: ElementoGramatica | Sequence[ElementoGramatica]
        ) -> None:
            self.items = Nodo._normalizar_items(items)

        def compilar(self, genoma: Genoma, padre: Nodo | None = None) -> str:
            genoma.contexto.nivel_tab += 1
            try:
                bloque = Nodo._compilar_secuencia(
                    self.items,
                    genoma,
                    padre,
                    origen="Tab",
                    permitir_listas=False,
                )
                return "".join(
                    ("\t" + linea if linea.strip() else linea)
                    for linea in bloque.splitlines(keepends=True)
                )
            finally:
                genoma.contexto.nivel_tab -= 1

    class Import:
        """
        Uso:
            Import(None, ["y1", "y2"]) -> "import y1 \\n import y2"
            Import("x", ["y1", "y2"])  -> "from x import y1, y2"
        """

        def __init__(self, _from: str | None, _import: Sequence[str] | None) -> None:
            self._from = _from
            self._import = list(_import) if _import is not None else None

        def compilar(self, genoma: Genoma, padre: Nodo | None = None) -> str:
            if self._from is None and self._import is None:
                return genoma.contexto.get_imports()

            if self._import is not None:
                for paquete in self._import:
                    genoma.contexto.librerias_usadas[self._from].add(paquete)
            return ""

    class AmbitoNombres:
        def __init__(
            self,
            items: ElementoGramatica | Sequence[ElementoGramatica],
            reservados: Iterable[str] = (),
        ) -> None:
            self.items = Nodo._normalizar_items(items)
            self.reservados = tuple(reservados)

        def compilar(self, genoma: Genoma, padre: Nodo | None = None) -> str:
            genoma.contexto.pila_nombres.append(set(self.reservados))
            try:
                return Nodo._compilar_secuencia(
                    self.items, genoma, padre, origen="AmbitoNombres"
                )
            finally:
                genoma.contexto.pila_nombres.pop()

    class NombreUnico:
        def __init__(self, item: ElementoGramatica) -> None:
            self.item = item

        def compilar(self, genoma: Genoma, padre: Nodo | None = None) -> str:
            nombre = Nodo._compilar_item(
                self.item, genoma, padre, origen="NombreUnico", permitir_listas=False
            )

            if not genoma.contexto.pila_nombres:
                return nombre

            usados = genoma.contexto.pila_nombres[-1]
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

    class IdentificadorSeguro:
        def __init__(
            self,
            items: ElementoGramatica | Sequence[ElementoGramatica],
            proteger_builtins: bool = False,
        ) -> None:
            self.items = Nodo._normalizar_items(items)
            self.proteger_builtins = proteger_builtins

        def compilar(self, genoma: Genoma, padre: Nodo | None = None) -> str:
            nombre = Nodo._compilar_secuencia(
                self.items,
                genoma,
                padre,
                origen="IdentificadorSeguro",
                permitir_listas=False,
            )
            if keyword.iskeyword(nombre):
                return f"{nombre}_"
            if self.proteger_builtins and nombre in Nodo._NOMBRES_PROTEGIDOS_DEF:
                return f"{nombre}_"
            return nombre

    class PaginaContexto:
        """
        Contexto paginado de hasta 32 paginas x 32 variables (1024 ranuras),
        enlazado opcionalmente a un contexto padre para busqueda jerarquica.
        """

        NUM_PAGINAS = 32
        TAM_PAGINA = 32

        def __init__(
            self,
            padre: Nodo.PaginaContexto | None = None,
            iniciales: Iterable[str] = (),
        ) -> None:
            self.padre = padre
            self.paginas: list[list[str]] = [[] for _ in range(self.NUM_PAGINAS)]
            self._cursor_pagina: int = 0
            self._ubicaciones: dict[str, tuple[int, int]] = {}

            for nombre in dict.fromkeys(iniciales):
                self.registrar(nombre)

        def registrar(self, nombre: str) -> tuple[int, int]:
            if nombre in self._ubicaciones:
                return self._ubicaciones[nombre]

            orden_paginas = list(range(self._cursor_pagina, self.NUM_PAGINAS)) + list(
                range(0, self._cursor_pagina)
            )
            for p in orden_paginas:
                pagina = self.paginas[p]
                if len(pagina) < self.TAM_PAGINA:
                    slot = len(pagina)
                    pagina.append(nombre)
                    self._ubicaciones[nombre] = (p, slot)
                    self._cursor_pagina = p
                    return (p, slot)

            raise ADNInvalidoError(
                f"Contexto lleno: se supero el limite de "
                f"{self.NUM_PAGINAS * self.TAM_PAGINA} variables."
            )

        def tiene_variables_locales(self) -> bool:
            return bool(self._ubicaciones)

        def clonar(self) -> Nodo.PaginaContexto:
            padre_clon = self.padre.clonar() if self.padre is not None else None
            copia = Nodo.PaginaContexto(padre=padre_clon)
            copia.paginas = [list(p) for p in self.paginas]
            copia._cursor_pagina = self._cursor_pagina
            copia._ubicaciones = dict(self._ubicaciones)
            return copia

        def resolver_con_adn(self, genoma: Genoma) -> str:
            pagina_idx = genoma.contexto.next_adn() % self.NUM_PAGINAS
            slot_idx = genoma.contexto.next_adn() % self.TAM_PAGINA

            actual: Nodo.PaginaContexto | None = self
            while actual is not None:
                pagina = actual.paginas[pagina_idx]
                if slot_idx < len(pagina):
                    return pagina[slot_idx]
                actual = actual.padre

            raise ADNInvalidoError(
                f"ADN no valido: no hay variable en pagina {pagina_idx}, slot {slot_idx} "
                f"en el contexto actual ni en sus padres."
            )

    class ContextoVariables:
        """
        Abre un nuevo `PaginaContexto` enlazado al contexto actual como padre,
        lo establece como activo durante `items` y restaura el anterior al salir.
        """

        def __init__(
            self,
            items: ElementoGramatica | Sequence[ElementoGramatica],
            iniciales: Iterable[str] = (),
        ) -> None:
            self.items = Nodo._normalizar_items(items)
            self.iniciales = list(dict.fromkeys(iniciales))

        def compilar(self, genoma: Genoma, padre: Nodo | None = None) -> str:
            contexto_anterior = genoma.contexto.contexto_actual
            genoma.contexto.contexto_actual = Nodo.PaginaContexto(
                padre=contexto_anterior,
                iniciales=self.iniciales,
            )
            try:
                return Nodo._compilar_secuencia(
                    self.items, genoma, padre, origen="ContextoVariables"
                )
            finally:
                genoma.contexto.contexto_actual = contexto_anterior

    class DefinirVariable:
        """Compila el nombre de la variable y la registra en el `PaginaContexto` activo."""

        def __init__(self, item: ElementoGramatica) -> None:
            self.item = item

        def compilar(self, genoma: Genoma, padre: Nodo | None = None) -> str:
            nombre = Nodo._compilar_item(
                self.item,
                genoma,
                padre,
                origen="DefinirVariable",
                permitir_listas=False,
            )
            if nombre in Nodo._NOMBRES_PROTEGIDOS_DEF:
                nombre = f"{nombre}_"
            ctx = genoma.contexto.contexto_actual
            if ctx is None:
                raise ADNInvalidoError(
                    "No hay un ContextoVariables activo para registrar la variable."
                )
            ctx.registrar(nombre)
            return nombre

    class UsarVariable:
        """Resuelve una variable usando el `PaginaContexto` activo y sus padres."""

        def compilar(self, genoma: Genoma, padre: Nodo | None = None) -> str:
            ctx = genoma.contexto.contexto_actual
            if ctx is None:
                raise ADNInvalidoError(
                    "No hay un ContextoVariables activo para usar variables."
                )
            return ctx.resolver_con_adn(genoma)

    # --------------------------------------------------
    # Nodo contenedor principal
    # --------------------------------------------------
    def __init__(self, nombre: str, items: Sequence[ElementoGramatica]) -> None:
        self.nombre = nombre
        self.items = list(items)
        self.hijos: list[Nodo] = []
        self.adn_offset_min = -1
        self.adn_offset_max = -1
        self.contexto_entrada: Nodo.PaginaContexto | None = None

    def compilar(self, genoma: Genoma) -> str:
        self.adn_offset_min = genoma.contexto.ite
        ctx_act = genoma.contexto.contexto_actual
        self.contexto_entrada = ctx_act.clonar() if ctx_act is not None else None

        resultado = self._compilar_secuencia(
            self.items, genoma, padre=self, origen=f"compilar [{self.nombre}]"
        )

        if genoma.contexto.ite == self.adn_offset_min:
            self.adn_offset_min = -1
            self.adn_offset_max = -1
        else:
            self.adn_offset_max = genoma.contexto.ite - 1

        return resultado

    def get_hijos(self) -> list[Nodo]:
        return self.hijos

    def get_nombre(self) -> str:
        return self.nombre

    def get_offsets(self) -> tuple[int, int]:
        return self.adn_offset_min, self.adn_offset_max

    def consume_adn(self) -> bool:
        """Indica si este nodo consumio al menos una entrada de ADN."""
        return self.adn_offset_min >= 0 and self.adn_offset_max >= self.adn_offset_min

    def imprimir_arbol(self, nivel: int = 0) -> None:
        """Imprime el arbol de nodos con sus offsets para depuracion."""
        sangria = "  " * nivel
        rango = (
            f"[{self.adn_offset_min} - {self.adn_offset_max}]"
            if self.consume_adn()
            else "[sin ADN]"
        )
        print(f"{sangria}{self.nombre}: {rango}")
        for hijo in self.hijos:
            hijo.imprimir_arbol(nivel + 1)

    def __repr__(self) -> str:
        return (
            f"Nodo({self.nombre!r}, "
            f"offsets=[{self.adn_offset_min}-{self.adn_offset_max}], "
            f"hijos={len(self.hijos)})"
        )


ElementoGramatica = str | Nodo | Compilable | Callable[[], Nodo] | list[Any]
