# Core/Entities/Elementos/Simples/Bot/ADN/Gramatica/elementos.py


import builtins
import keyword
from collections import defaultdict
from typing import List, Optional

from Core.Entities.Elementos.Simples.Bot.ADN.empaquetador import (
    PackedDNA,
    ADNAgotadoError,
    ADNSobranteError,
)


class ADNInvalidoError(ValueError):
    """Se lanza cuando el ADN apunta a un contexto, pagina o slot sin variable valida."""


"""
    # Ejemplo de uso:

    # compilacion normal
    with Genoma.desde_fichero("adn.bin", chunk_size=4096) as genoma:
        codigo = nodo_programa.compilar(genoma)
    # -> ADNSobranteError si queda ADN
    # -> ADNAgotadoError si se agota antes de terminar
    # -> fichero cerrado en cualquier caso

    # consulta de rango sin afectar la compilacion
    adn_trozo = genoma.leer_rango(0, 99)
"""


class _MemoriaFile:
    def close(self) -> None:
        pass


class Genoma:
    """
    Clase usada para individualizar la gramatica de un bot,
    con su propio contexto.
    Soporta lectura desde fichero por chunks o desde lista en memoria.
    """

    def __init__(
        self,
        packed_dna: PackedDNA,
        estado_epigenetico: Optional[dict] = None,
        contexto_inicial: Optional["Nodo.PaginaContexto"] = None,
    ):
        self._dna = packed_dna
        self.librerias_usadas = defaultdict(set)
        self.estado_epigenetico = estado_epigenetico
        self.contexto = Genoma.Contexto(self, contexto_inicial=contexto_inicial)

    # --------------------------------------------------
    # constructores alternativos
    # --------------------------------------------------
    @classmethod
    def desde_lista(
        cls,
        adn: list[int],
        estado_epigenetico: Optional[dict] = None,
        contexto_inicial: Optional["Nodo.PaginaContexto"] = None,
    ) -> "Genoma":
        """Crea un Genoma desde una lista de enteros en memoria."""
        dna = PackedDNA()
        dna.from_list(adn)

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
        estado_epigenetico: Optional[dict] = None,
        contexto_inicial: Optional["Nodo.PaginaContexto"] = None,
    ) -> "Genoma":
        """
        Abre el fichero y crea el Genoma para lectura por chunks.
        Usar con context manager:
            with Genoma.desde_fichero("adn.bin") as genoma:
                nodo.compilar(genoma)
        """
        dna = PackedDNA()
        dna.open(filepath, chunk_size)
        return cls(
            dna,
            estado_epigenetico=estado_epigenetico,
            contexto_inicial=contexto_inicial,
        )

    # --------------------------------------------------
    # context manager — cierra fichero y verifica ADN sobrante
    # --------------------------------------------------
    def __enter__(self) -> "Genoma":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        try:

            if exc_type is None:
                restantes = self._dna.elementos_restantes()
                if restantes > 0:
                    raise ADNSobranteError(
                        f"Compilacion terminada pero quedan {restantes} "
                        f"elementos de ADN sin consumir "
                        f"(posicion {self._dna._global_pos} "
                        f"de {self._dna.length})"
                    )
        finally:
            self._dna.close()

        return False

    # --------------------------------------------------
    # acceso al ADN sobrante para consulta externa
    # --------------------------------------------------
    def leer_rango(self, inicio: int, fin: int) -> list[int]:
        """Delega en PackedDNA para leer un rango por offset absoluto."""
        return self._dna.leer_rango(inicio, fin)

    def get_tamanho(self) -> int:
        """Devuelve el tamaño total del genoma en entradas de 5 bits."""
        return self._dna.length

    def get_desglose_coste_imports(
        self, costes: Optional[dict[str, float]] = None
    ) -> dict[str, float]:
        """
        Devuelve `{libreria: coste}` para las librerias penalizadas usadas en
        este genoma. Las librerias no listadas en la tabla (p. ej. gratuitas de
        `inyeccion.py`) tienen coste 0 y no se incluyen.
        """
        if costes is None:
            from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.librerias import (
                COSTES_LIBRERIAS,
            )

            costes = COSTES_LIBRERIAS

        desglose: dict[str, float] = {}
        for libreria, paquetes in self.librerias_usadas.items():
            candidatos = paquetes if libreria is None else (libreria,)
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

    def get_coste_imports(self, costes: Optional[dict[str, float]] = None) -> float:
        """Devuelve la suma total del coste de los imports penalizados usados."""
        return sum(self.get_desglose_coste_imports(costes).values())

    class Contexto:

        def __init__(
            self,
            genoma: "Genoma",
            contexto_inicial: Optional["Nodo.PaginaContexto"] = None,
        ):
            self._dna = genoma._dna
            self.librerias_usadas = genoma.librerias_usadas
            self.estado_epigenetico = genoma.estado_epigenetico
            self.ite = 0
            self.nivel_tab = 0
            self.pila_nombres: List[set[str]] = []
            # CAMBIO (Punto 4): clona `contexto_inicial` si se aporta para recompilación aislada.
            self.contexto_actual: Optional[Nodo.PaginaContexto] = (
                contexto_inicial.clonar() if contexto_inicial is not None else None
            )

        def next_adn(self) -> int:
            """
            Consume el siguiente elemento del ADN.
            Lanza ADNAgotadoError si el ADN se agota durante la compilacion.
            """
            valor = self._dna.next()
            self.ite += 1
            return valor

        def get_current_adn(self) -> int:
            """Devuelve el elemento actual sin consumirlo."""
            if self._dna._buf_pos < len(self._dna._buf):
                return self._dna._buf[self._dna._buf_pos]
            raise ADNAgotadoError(
                f"No hay elemento actual — ADN agotado en posicion {self.ite}"
            )

        def get_imports(self) -> str:
            partes = []
            for libreria, paquetes in self.librerias_usadas.items():
                if libreria is None:
                    for paquete in sorted(paquetes):
                        partes.append(f"import {paquete}")
                else:
                    paquetes_str = ", ".join(sorted(paquetes))
                    partes.append(f"from {libreria} import {paquetes_str}")
            return "\n".join(partes)


class Nodo:
    """
    Clase general. Se usa para definir la gramatica.
    """

    class Eleccion:

        def __init__(self, opciones: list):
            self.opciones = opciones

        def compilar(self, genoma: Genoma, padre: "Nodo" = None):
            item = self.opciones[genoma.contexto.next_adn()]

            if isinstance(item, str):
                return item

            if isinstance(item, list):
                nodo_lista = Nodo("_eleccion_lista", item)
                resultado = nodo_lista.compilar(genoma)
                if padre is not None:
                    padre.hijos.extend(nodo_lista.hijos)
                return resultado

            if callable(item):
                nodo = item()
                resultado = nodo.compilar(genoma)
                if padre is not None:
                    padre.hijos.append(nodo)
                return resultado

            if hasattr(item, "compilar"):
                return item.compilar(genoma, padre)

            raise TypeError(f"Elemento no reconocido en Eleccion: {type(item)}")

    class Tab:

        def __init__(self, items):
            if isinstance(items, list):
                self.items = items
            else:
                self.items = [items]

        def compilar(self, genoma: Genoma, padre: "Nodo" = None):
            genoma.contexto.nivel_tab += 1
            try:
                partes = []

                for item in self.items:
                    if isinstance(item, str):
                        partes.append(item)
                        continue

                    if callable(item):
                        nodo = item()
                        resultado = nodo.compilar(genoma)
                        if padre is not None:
                            padre.hijos.append(nodo)
                        partes.append(resultado)
                        continue

                    if hasattr(item, "compilar"):
                        partes.append(item.compilar(genoma, padre))
                        continue

                    if isinstance(item, list):
                        raise TypeError("No se permiten listas directas en Tab")

                    raise TypeError(f"Elemento no reconocido en Tab: {type(item)}")

                bloque = "".join(partes)
                return "".join(
                    ("\t" + linea if linea.strip() else linea)
                    for linea in bloque.splitlines(keepends=True)
                )
            finally:
                genoma.contexto.nivel_tab -= 1

    class Import:
        """
        Uso:

        Import(None, [y1, y2]) -> "import y1, y2"
        Import(x, [y1, y2]) -> "from x import y1, y2"



        """

        def __init__(self, _from: str, _import: list):
            self._from = _from
            self._import = _import

        def _agregar(self, libreria: str, paquetes: list, librerias_usadas: dict):
            for paquete in paquetes:
                librerias_usadas[libreria].add(paquete)

        def compilar(self, genoma: Genoma, padre: "Nodo" = None):
            if self._from is None and self._import is None:
                return genoma.contexto.get_imports()

            self._agregar(self._from, self._import, genoma.contexto.librerias_usadas)
            return ""

    class AmbitoNombres:

        def __init__(self, items, reservados=()):
            if isinstance(items, list):
                self.items = items
            else:
                self.items = [items]
            self.reservados = tuple(reservados)

        def compilar(self, genoma: Genoma, padre: "Nodo" = None):
            genoma.contexto.pila_nombres.append(set(self.reservados))
            try:
                partes = []
                for item in self.items:
                    if isinstance(item, str):
                        partes.append(item)
                        continue
                    if callable(item):
                        nodo = item()
                        resultado = nodo.compilar(genoma)
                        if padre is not None:
                            padre.hijos.append(nodo)
                        partes.append(resultado)
                        continue
                    if isinstance(item, Nodo):
                        resultado = item.compilar(genoma)
                        if padre is not None:
                            padre.hijos.append(item)
                        partes.append(resultado)
                        continue
                    if hasattr(item, "compilar"):
                        partes.append(item.compilar(genoma, padre))
                        continue
                    if isinstance(item, list):
                        nodo_lista = Nodo("_lista", item)
                        resultado = nodo_lista.compilar(genoma)
                        if padre is not None:
                            padre.hijos.extend(nodo_lista.hijos)
                        partes.append(resultado)
                        continue
                    raise TypeError(
                        f"Elemento no reconocido en AmbitoNombres: {type(item)}"
                    )
                return "".join(partes)
            finally:
                genoma.contexto.pila_nombres.pop()

    class NombreUnico:

        def __init__(self, item):
            self.item = item

        def compilar(self, genoma: Genoma, padre: "Nodo" = None):
            item = self.item
            if isinstance(item, str):
                nombre = item
            elif callable(item):
                nodo = item()
                nombre = nodo.compilar(genoma)
                if padre is not None:
                    padre.hijos.append(nodo)
            elif isinstance(item, Nodo):
                nombre = item.compilar(genoma)
                if padre is not None:
                    padre.hijos.append(item)
            elif hasattr(item, "compilar"):
                nombre = item.compilar(genoma, padre)
            else:
                raise TypeError(f"Elemento no reconocido en NombreUnico: {type(item)}")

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

    _NOMBRES_PROTEGIDOS_DEF = frozenset(dir(builtins)) | {"epi", "Epigenoma"}

    class IdentificadorSeguro:

        def __init__(self, items, proteger_builtins: bool = False):
            if isinstance(items, list):
                self.items = items
            else:
                self.items = [items]
            self.proteger_builtins = proteger_builtins

        def compilar(self, genoma: Genoma, padre: "Nodo" = None):
            partes = []
            for item in self.items:
                if isinstance(item, str):
                    partes.append(item)
                    continue
                if callable(item):
                    nodo = item()
                    resultado = nodo.compilar(genoma)
                    if padre is not None:
                        padre.hijos.append(nodo)
                    partes.append(resultado)
                    continue
                if isinstance(item, Nodo):
                    resultado = item.compilar(genoma)
                    if padre is not None:
                        padre.hijos.append(item)
                    partes.append(resultado)
                    continue
                if hasattr(item, "compilar"):
                    partes.append(item.compilar(genoma, padre))
                    continue
                raise TypeError(
                    f"Elemento no reconocido en IdentificadorSeguro: {type(item)}"
                )
            nombre = "".join(partes)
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

        def __init__(self, padre: "Nodo.PaginaContexto" = None, iniciales=()):
            self.padre = padre
            # Cada pagina es una lista de hasta 32 nombres de variables
            self.paginas: list[list[str]] = [[] for _ in range(self.NUM_PAGINAS)]
            self._cursor_pagina: int = 0
            # indice rapido para ubicar una variable si ya existe en este contexto
            self._ubicaciones: dict[str, tuple[int, int]] = {}

            for nombre in dict.fromkeys(iniciales):
                self.registrar(nombre)

        def registrar(self, nombre: str) -> tuple[int, int]:
            """
            Registra `nombre` en este contexto si no esta ya presente.
            Devuelve `(pagina, slot)`. Lanza `ADNInvalidoError` si se superan las 1024 ranuras.
            """
            if nombre in self._ubicaciones:
                return self._ubicaciones[nombre]

            # Busca hueco desde `_cursor_pagina` en adelante, y luego desde 0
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
                f"Contexto lleno: se supero el limite de {self.NUM_PAGINAS * self.TAM_PAGINA} variables."
            )

        def tiene_variables_locales(self) -> bool:
            return len(self._ubicaciones) > 0

        # CAMBIO (Punto 4): instantánea inmutable de la cadena de contextos para
        # recompilación parcial de subárboles fuera de `_programa`.
        def clonar(self) -> "Nodo.PaginaContexto":
            padre_clon = self.padre.clonar() if self.padre is not None else None
            copia = Nodo.PaginaContexto(padre=padre_clon)
            copia.paginas = [list(p) for p in self.paginas]
            copia._cursor_pagina = self._cursor_pagina
            copia._ubicaciones = dict(self._ubicaciones)
            return copia

        def resolver_con_adn(self, genoma: "Genoma") -> str:
            """
            Busca una variable empezando por este contexto y subiendo recursivamente
            por `self.padre` hasta encontrar una variable en `(pagina, slot)` o
            quedarse sin contexto padre. Consume 2 genes de 5 bits: `(pagina, slot)`.
            """
            pagina_idx = genoma.contexto.next_adn() % self.NUM_PAGINAS
            slot_idx = genoma.contexto.next_adn() % self.TAM_PAGINA

            actual: Optional[Nodo.PaginaContexto] = self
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
        Abre un nuevo `PaginaContexto` enlazado al contexto actual (si existe)
        como padre, lo establece como activo durante `items` y restaura el anterior al salir.
        """

        def __init__(self, items, iniciales=()):
            if isinstance(items, list):
                self.items = items
            else:
                self.items = [items]
            self.iniciales = list(dict.fromkeys(iniciales))

        def compilar(self, genoma: Genoma, padre: "Nodo" = None):
            contexto_anterior = genoma.contexto.contexto_actual
            nuevo_contexto = Nodo.PaginaContexto(
                padre=contexto_anterior,
                iniciales=self.iniciales,
            )
            genoma.contexto.contexto_actual = nuevo_contexto
            try:
                partes = []
                for item in self.items:
                    if isinstance(item, str):
                        partes.append(item)
                        continue
                    if callable(item):
                        nodo = item()
                        resultado = nodo.compilar(genoma)
                        if padre is not None:
                            padre.hijos.append(nodo)
                        partes.append(resultado)
                        continue
                    if isinstance(item, Nodo):
                        resultado = item.compilar(genoma)
                        if padre is not None:
                            padre.hijos.append(item)
                        partes.append(resultado)
                        continue
                    if hasattr(item, "compilar"):
                        partes.append(item.compilar(genoma, padre))
                        continue
                    if isinstance(item, list):
                        nodo_lista = Nodo("_lista", item)
                        resultado = nodo_lista.compilar(genoma)
                        if padre is not None:
                            padre.hijos.extend(nodo_lista.hijos)
                        partes.append(resultado)
                        continue
                    raise TypeError(
                        f"Elemento no reconocido en ContextoVariables: {type(item)}"
                    )
                return "".join(partes)
            finally:
                genoma.contexto.contexto_actual = contexto_anterior

    class DefinirVariable:
        """
        Compila el nombre de la variable y la registra en el `PaginaContexto` activo.
        """

        def __init__(self, item):
            self.item = item

        def _compilar_item(self, genoma: Genoma, padre: "Nodo" = None) -> str:
            item = self.item
            if isinstance(item, str):
                return item
            if callable(item):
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
            if hasattr(item, "compilar"):
                return item.compilar(genoma, padre)
            raise TypeError(f"Elemento no reconocido en DefinirVariable: {type(item)}")

        def compilar(self, genoma: Genoma, padre: "Nodo" = None) -> str:
            nombre = self._compilar_item(genoma, padre)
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
        """
        Resuelve una variable usando el `PaginaContexto` activo y subiendo a sus padres.
        Si no hay variables o la posicion `(pagina, slot)` no es valida, lanza `ADNInvalidoError`.
        """

        def compilar(self, genoma: Genoma, padre: "Nodo" = None) -> str:
            ctx = genoma.contexto.contexto_actual
            if ctx is None:
                raise ADNInvalidoError(
                    "No hay un ContextoVariables activo para usar variables."
                )
            return ctx.resolver_con_adn(genoma)

    def __init__(self, nombre: str, items: list):
        self.nombre = nombre
        self.items = items
        self.hijos: List["Nodo"] = []
        self.adn_offset_min = -1
        self.adn_offset_max = -1
        # CAMBIO (Punto 4): almacena una instantánea del `PaginaContexto` activo
        # al entrar en `compilar()` para permitir recompilación parcial de subárboles.
        self.contexto_entrada: Optional[Nodo.PaginaContexto] = None

    def compilar(self, genoma: Genoma) -> str:
        self.adn_offset_min = genoma.contexto.ite
        ctx_act = genoma.contexto.contexto_actual
        self.contexto_entrada = ctx_act.clonar() if ctx_act is not None else None

        partes = []

        for elemento in self.items:

            if isinstance(elemento, str):
                partes.append(elemento)
                continue

            if callable(elemento):
                nodo = elemento()
                resultado = nodo.compilar(genoma)
                self.hijos.append(nodo)
                partes.append(resultado)
                continue

            if isinstance(elemento, Nodo.Eleccion):
                partes.append(elemento.compilar(genoma, padre=self))
                continue

            if isinstance(elemento, Nodo.Tab):
                partes.append(elemento.compilar(genoma, padre=self))
                continue

            if isinstance(elemento, Nodo.Import):
                partes.append(elemento.compilar(genoma, padre=self))
                continue

            if isinstance(
                elemento,
                (
                    Nodo.AmbitoNombres,
                    Nodo.NombreUnico,
                    Nodo.IdentificadorSeguro,
                    Nodo.ContextoVariables,
                    Nodo.DefinirVariable,
                    Nodo.UsarVariable,
                ),
            ):
                partes.append(elemento.compilar(genoma, padre=self))
                continue

            if isinstance(elemento, Nodo):
                resultado = elemento.compilar(genoma)
                self.hijos.append(elemento)
                partes.append(resultado)
                continue

            if isinstance(elemento, list):
                nodo_lista = Nodo("_lista", elemento)
                resultado = nodo_lista.compilar(genoma)
                self.hijos.extend(nodo_lista.hijos)
                partes.append(resultado)
                continue

            raise TypeError(
                f"Elemento no reconocido en compilar [{self.nombre}]: {type(elemento)}"
            )

        if genoma.contexto.ite == self.adn_offset_min:
            self.adn_offset_min = -1
            self.adn_offset_max = -1
        else:
            self.adn_offset_max = genoma.contexto.ite - 1

        return "".join(partes)

    def get_hijos(self) -> List["Nodo"]:
        return self.hijos

    def get_nombre(self) -> str:
        return self.nombre

    def get_offsets(self) -> tuple:
        return self.adn_offset_min, self.adn_offset_max

    def consume_adn(self) -> bool:
        """Indica si este nodo consumio al menos una entrada de ADN."""
        return self.adn_offset_min >= 0 and self.adn_offset_max >= self.adn_offset_min

    def imprimir_arbol(self, nivel: int = 0):
        """
        Imprime el arbol de nodos con sus offsets para depuracion.
        Ejemplo:
            _programa: [0 - 42]
              _funciones: [0 - 20]
                _funcion: [0 - 10]
              _codigo: [21 - 42]
        """
        sangria = "  " * nivel
        rango = (
            f"[{self.adn_offset_min} - {self.adn_offset_max}]"
            if self.consume_adn()
            else "[sin ADN]"
        )
        print(f"{sangria}{self.nombre}: {rango}")
        for hijo in self.hijos:
            if isinstance(hijo, Nodo):
                hijo.imprimir_arbol(nivel + 1)

    def __repr__(self):
        return (
            f"Nodo({self.nombre!r}, "
            f"offsets=[{self.adn_offset_min}-{self.adn_offset_max}], "
            f"hijos={len(self.hijos)})"
        )
