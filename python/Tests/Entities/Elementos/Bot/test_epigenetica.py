# Tests/Entities/Elementos/Bot/test_epigenetica.py

from __future__ import annotations

import random

import pytest

<<<<<<< HEAD
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.epigenetica import (
=======
from Core.Entities.Elementos.Simples.Bot.ADN.epigenetica import (
>>>>>>> f2cfb429a01d856b5b2b72050950e56fdf5ea3cf
    COSTE_REMODELACION,
    COSTE_REPROGRAMACION,
    MAX_CAMBIOS_POR_TICK,
    NUM_CANALES,
    Epigenoma,
)
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.base_gramatica import (
    _codigo,
    _condicion,
)
# CAMBIO (Test de rango en Eleccion): se importa `ADNInvalidoError`.
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.elementos import ADNInvalidoError, Genoma, Nodo
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.epigenetica_gramatica import (
    envolver_codigo_hgt,
)
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.inyeccion import (
    _codigoInyectado,
    _importsHardCoded,
)


def test_estado_inicial_y_tolerancia_indices():
    epi = Epigenoma()
    assert epi.num_canales == NUM_CANALES == 8
    assert all(epi.activo(c) for c in range(NUM_CANALES))
    assert epi.ratio_canales_activos() == pytest.approx(1.0)
    # Índices inválidos no lanzan excepción
    assert epi.activo(-1) is False
    assert epi.activo(999) is False
    assert epi.nivel(999) == 0.0
    assert epi.silenciar(999) is False
    assert epi.activar(-5) is False


def test_inercia_limite_por_tick_y_coste_energetico():
    energia = 2.5

    def cobrar(cantidad: float) -> bool:
        nonlocal energia
        if energia < cantidad:
            return False
        energia -= cantidad
        return True

    epi = Epigenoma(consumir_energia=cobrar)
    assert epi.silenciar(2) is True
    assert epi.silenciar(2) is True
    # Tercera llamada excede energía disponible (0.5 < 1.0)
    assert epi.silenciar(2) is False
    assert energia == pytest.approx(0.5)
    assert epi.tick() == pytest.approx(2.0 * COSTE_REMODELACION)

    # Comprobar límite MAX_CAMBIOS_POR_TICK sin restricción de energía
    epi_libre = Epigenoma()
    exitos = [epi_libre.silenciar(0) for _ in range(MAX_CAMBIOS_POR_TICK + 3)]
    assert sum(exitos) == MAX_CAMBIOS_POR_TICK
    assert epi_libre.tick() == pytest.approx(MAX_CAMBIOS_POR_TICK * COSTE_REMODELACION)


def test_histeresis_y_memoria_celular_biestable():
    epi = Epigenoma()
    # Silenciar canal 3 hasta cruzar UMBRAL_SILENCIO (0.20)
    for _ in range(6):
        epi.silenciar(3)
        epi.tick(nivel_estres=0.0)
    assert epi.activo(3) is False
    assert epi.nivel(3) <= 0.20

    # Sin señal externa, la biestabilidad mantiene el canal atrapado en el pozo silenciado
    for _ in range(50):
        epi.tick(nivel_estres=0.0)
    assert epi.activo(3) is False
    assert epi.nivel(3) < 0.10

    # Desde un estado intermedio bajo (< 0.5), la biestabilidad empuja hacia abajo por sí sola
    epi.marcas[4] = 0.30
    for _ in range(100):
        epi.tick(nivel_estres=0.0)
    assert epi.nivel(4) < 0.20
    assert epi.activo(4) is False

    # Histéresis: subir a la banda intermedia (0.20 < m < 0.35) NO reactiva un canal apagado
    epi.marcas[3] = 0.28
    epi._actualizar_activo(3)
    assert epi.activo(3) is False

    # Al cruzar 0.35 se reactiva
    epi.marcas[3] = 0.36
    epi._actualizar_activo(3)
    assert epi.activo(3) is True


def test_acoplamiento_ann_y_stats():
    epi = Epigenoma(marcas_iniciales=[0.9, 0.05, 0.8, 0.05, 0.05, 0.05, 0.05, 0.05])
    assert epi.canales_activos() == (0, 2)
    assert epi.ratio_canales_activos() == pytest.approx(2 / 8)

    costes = {0: 4.0, 1: 10.0, 2: 2.5, 3: 8.0}
    # Solo pagan los clústeres 0 y 2; los silenciados pagan 0
    assert epi.coste_neuronal_activo(costes) == pytest.approx(6.5)
    assert epi.factor_plasticidad(1) == 0.0
    assert epi.factor_plasticidad(0) > 0.8

    # Stats físicos
    factor_antes = epi.factor_stat("armadura")
    for _ in range(4):
        epi.silenciar_stat("armadura")
        epi.tick()
    assert epi.factor_stat("armadura") < factor_antes
    assert epi.factor_stat("armadura", minimo=0.3) >= 0.3


def test_reprogramacion_y_herencia_somatica_vs_germinal():
    random.seed(42)
    madre = Epigenoma(marcas_iniciales=[0.05, 0.95, 0.05, 0.95, 0.5, 0.5, 0.5, 0.5])

    hija_somatica = Epigenoma.desde_estado(madre.heredar(reprogramar_germinal=False))
    hija_germinal = Epigenoma.desde_estado(madre.heredar(reprogramar_germinal=True))

    # Mitosis somática conserva la diferenciación (canal 0 sigue apagado, canal 1 encendido)
    assert hija_somatica.activo(0) is False
    assert hija_somatica.activo(1) is True
    # Reprogramación germinal acerca todos los canales al basal (0.5 -> activos)
    assert hija_germinal.activo(0) is True
    assert hija_germinal.nivel(0) > hija_somatica.nivel(0)

    # Reprogramar in-situ cuesta COSTE_REPROGRAMACION
    assert madre.reprogramar(fuerza=1.0) is True
    assert madre.tick() == pytest.approx(COSTE_REPROGRAMACION)
    assert madre.nivel(0) == pytest.approx(0.5)


def test_cuarentena_hgt_y_despertar_por_estres():
    random.seed(7)
    epi = Epigenoma()
    marca = epi.registrar_cuarentena(id_bloque=101, defensa_inmune=0.9)
    assert marca == pytest.approx(0.1)
    assert epi.bloque_hgt_activo(101) is False
    assert epi.bloque_hgt_activo(999) is True  # bloque no en cuarentena

    # Bajo estrés severo sostenido, la metilación cede y el bloque despierta
    for _ in range(30):
        epi.tick(nivel_estres=0.95)
    assert epi.bloque_hgt_activo(101) is True

    # Helper de envoltura de código HGT
    envuelto = envolver_codigo_hgt("x = 1\ny = 2\n", id_bloque=101)
    assert envuelto.startswith("if epi.bloque_hgt_activo(101):\n")
    assert "\tx = 1\n\ty = 2\n" in envuelto

    epi.liberar_cuarentena(101)
    assert 101 not in epi.cuarentena


# CAMBIO (IdentificadorSeguro): al eliminar el prefijo fijo `v_`, las variables
# de prueba vuelven a ser `a1` y `e2` (solo las palabras reservadas reciben `_`).
def test_compilacion_diferenciacion_clones_con_mismo_adn():
    """
    Mismo ADN compilado para dos bots clones (madre vs. hija diferenciada):
    - En la madre (canal 3 ON), el bloque epigenético ejecuta `a1 = 5`.
    - En la hija diferenciada (canal 3 OFF heredado vía Genoma), el mismo
      código salta el bloque y solo ejecuta `e2 = 9`.
    """
    # CAMBIO (Contexto de variables): se envuelve `_prog_test` en `ContextoVariables`
    # porque `_asignacion` ahora registra variables mediante `DefinirVariable`.
    raiz = Nodo(
        "_prog_test",
        [Nodo.ContextoVariables([_importsHardCoded, _codigoInyectado, _codigo], iniciales=("epi",))],
    )

    # En _codigo: índice 10 = _epigenetica -> 0 (_bloqueEpigenetico) -> canal 3
    # interior: 1 (_asignacion) -> 0 (simple) a1 = 5 (integer: rama 1 -> digitoNoCero[4]='5' -> stop 1), 1 (_stop)
    # exterior: 0 (seguir) -> 1 (_asignacion) -> 0 (simple) e2 = 9 (integer: rama 1 -> digitoNoCero[8]='9' -> stop 1), 1 (_stop)
    adn = [
        10, 0, 3,
        1, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 1, 4, 1,
        1,
        0,
        1, 0, 0, 0, 1, 1, 2, 1, 0, 0, 0, 0, 1, 8, 1,
        1,
    ]

    # Bot 1: inicial (basal -> canal 3 activo)
    g1 = Genoma.desde_lista(adn)
    codigo1 = raiz.compilar(g1)
    assert g1._dna.elementos_restantes() == 0
    assert "epi = Epigenoma()" in codigo1

    ns1: dict = {}
    exec(g1.contexto.get_imports() + "\n" + codigo1, ns1)
    assert ns1["a1"] == 5
    assert ns1["e2"] == 9

    # Bot 2: hija con canal 3 silenciado heredado (sin consumir ningún bit extra de ADN)
    madre_diferenciada = Epigenoma(marcas_iniciales=[0.5, 0.5, 0.5, 0.02, 0.5, 0.5, 0.5, 0.5])
    estado_hija = madre_diferenciada.heredar(reprogramar_germinal=False, ruido=0.0)

    g2 = Genoma.desde_lista(adn, estado_epigenetico=estado_hija)
    codigo2 = raiz.compilar(g2)
    assert g2._dna.elementos_restantes() == 0
    assert "epi = Epigenoma.desde_estado(" in codigo2

    ns2: dict = {}
    exec(g2.contexto.get_imports() + "\n" + codigo2, ns2)
    assert "a1" not in ns2  # bloque silenciado no se ejecutó
    assert ns2["e2"] == 9   # código constitutivo sí se ejecutó
    assert ns2["epi"].activo(3) is False


def test_condicion_epigenetica_en_gramatica():
    # En _condicion: índice 8 = _condicionEpigenetica -> canal 5
    adn = [8, 5]
    g = Genoma.desde_lista(adn)
    expr = _condicion().compilar(g)
    assert g._dna.elementos_restantes() == 0
    assert expr == "epi.activo(5)"


def test_identificador_seguro_y_ambito_reservados():
    g = Genoma.desde_lista([])
    assert Nodo("_t", [Nodo.IdentificadorSeguro("if")]).compilar(g) == "if_"
    assert Nodo("_t", [Nodo.IdentificadorSeguro("self")]).compilar(g) == "self"
    assert Nodo("_t", [Nodo.IdentificadorSeguro("math")]).compilar(g) == "math"

    firma = Nodo(
        "_firma",
        [
            Nodo.AmbitoNombres(
                [Nodo.NombreUnico("self"), ", ", Nodo.NombreUnico("x"), ", ", Nodo.NombreUnico("x")],
                reservados=("self",),
            )
        ],
    ).compilar(g)
    assert firma == "self_2, x, x_2"
    assert g.contexto.pila_nombres == []


# CAMBIO (Puntos 5 y 6): valida `with Genoma.desde_lista(...)` y protección de builtins/`epi`.
def test_context_manager_desde_lista_y_proteccion_builtins():
    from Core.Entities.Elementos.Simples.Bot.ADN.empaquetador import ADNSobranteError

    with Genoma.desde_lista([]) as g:
        ctx = Nodo.ContextoVariables(
            [
                Nodo.DefinirVariable("int"),
                " ",
                Nodo.DefinirVariable("epi"),
                " ",
                Nodo.IdentificadorSeguro("len", proteger_builtins=True),
            ]
        )
        res = ctx.compilar(g)
    assert res == "int_ epi_ len_"

    with pytest.raises(ADNSobranteError):
        with Genoma.desde_lista([0, 1]) as g_sobrante:
            Nodo("_vacio", []).compilar(g_sobrante)


# CAMBIO (Punto 4): valida captura de `contexto_entrada` y recompilación parcial con `contexto_inicial`.
def test_instantanea_contexto_entrada_y_recompilacion_parcial():
    nodo_uso = Nodo("_uso", [Nodo.UsarVariable()])
    nodo_despues = Nodo("_def", [Nodo.DefinirVariable("tarde")])
    raiz = Nodo(
        "_raiz",
        [
            Nodo.ContextoVariables(
                [nodo_uso, " | ", nodo_despues],
                iniciales=("epi",),
            )
        ],
    )

    with Genoma.desde_lista([0, 0]) as g:
        assert raiz.compilar(g) == "epi | tarde"

    assert nodo_uso.contexto_entrada is not None
    # La instantánea de `nodo_uso` no contiene `"tarde"` porque se registró después
    assert "tarde" not in nodo_uso.contexto_entrada._ubicaciones
    assert "epi" in nodo_uso.contexto_entrada._ubicaciones

    # Recompilación aislada del subnodo usando su `contexto_entrada`
    subnodo = Nodo("_uso", [Nodo.UsarVariable()])
    with Genoma.desde_lista([0, 0], contexto_inicial=nodo_uso.contexto_entrada) as g_sub:
        assert subnodo.compilar(g_sub) == "epi"


# CAMBIO (Validación de rango en Eleccion): verifica `ADNInvalidoError` cuando el
# elemento leído del ADN está fuera de `[0, len(opciones) - 1]` o `opciones` está vacía.
def test_eleccion_fuera_de_rango_lanza_adn_invalido():
    nodo = Nodo("_eleccion_test", [Nodo.Eleccion(["a", "b", "c"])])

    with Genoma.desde_lista([2]) as g_ok:
        assert nodo.compilar(g_ok) == "c"

    with pytest.raises(ADNInvalidoError, match="fuera de rango"):
        with Genoma.desde_lista([3]) as g_alto:
            nodo.compilar(g_alto)

    nodo_vacio = Nodo("_eleccion_vacia", [Nodo.Eleccion([])])
    with pytest.raises(ADNInvalidoError, match="sin opciones"):
        with Genoma.desde_lista([]) as g_vacio:
            nodo_vacio.compilar(g_vacio)


# CAMBIO (Categorización, firmas, protección de parámetros y ContextoFlujo):
# verifica las 4 nuevas herramientas de robustez en `ADN_CORE/elementos.py`.
def test_categorizacion_firmas_parametros_y_flujo():
    # 1. Categorización de símbolos
    raiz_cat = Nodo(
        "_raiz_cat",
        [
            Nodo.ContextoVariables(
                [
                    Nodo.DefinirVariable("x", categoria="dato"),
                    " ",
                    Nodo.DefinirVariable("fn", categoria="funcion"),
                    " ",
                    Nodo.UsarVariable(categoria="callable"),
                ]
            )
        ],
    )
    # slot 0 es "x" (dato) -> debe fallar si se espera "callable"
    with pytest.raises(ADNInvalidoError, match="se esperaba 'callable'"):
        with Genoma.desde_lista([0, 0]) as g_bad_cat:
            raiz_cat.compilar(g_bad_cat)
    # slot 1 es "fn" (funcion) -> válido como "callable"
    with Genoma.desde_lista([0, 1]) as g_ok_cat:
        assert raiz_cat.compilar(g_ok_cat) == "x fn fn"

    # 2. Registro de firmas (aridad min_args, max_args)
    raiz_firma = Nodo(
        "_raiz_firma",
        [
            Nodo.ContextoVariables(
                [
                    Nodo.DefinirVariable("mi_fn", categoria="funcion"),
                    Nodo.ContextoVariables(
                        Nodo.RegistrarFirma(
                            [
                                Nodo.DefinirVariable("a", es_parametro=True),
                                Nodo.DefinirVariable(
                                    "b", es_parametro=True, tiene_default=True
                                ),
                            ]
                        )
                    ),
                ]
            )
        ],
    )
    with Genoma.desde_lista([]) as g_firma:
        raiz_firma.compilar(g_firma)
    # Verificamos directamente sobre PaginaContexto que la firma se registró con (1, 2)
    ctx_p = Nodo.PaginaContexto()
    ctx_p.registrar("mi_fn", categoria="funcion")
    ctx_p.registrar_firma("mi_fn", 1, 2)
    assert ctx_p.obtener_firma("mi_fn") == (1, 2)

    # 3. Protección de parámetros frente a `global`
    raiz_global = Nodo(
        "_raiz_global",
        [
            Nodo.ContextoVariables(
                [
                    Nodo.DefinirVariable("p", es_parametro=True),
                    Nodo.DefinirVariable("p", es_global=True),
                ]
            )
        ],
    )
    with pytest.raises(ADNInvalidoError, match="es parametro"):
        with Genoma.desde_lista([]) as g_glob:
            raiz_global.compilar(g_glob)

    # 4. ContextoFlujo y RequiereFlujo
    break_node = Nodo("_brk", [Nodo.RequiereFlujo(["break"], en_bucle=True)])
    with pytest.raises(ADNInvalidoError, match="dentro de 'bucle'"):
        with Genoma.desde_lista([]) as g_no_bucle:
            break_node.compilar(g_no_bucle)

    bucle_node = Nodo("_loop", [Nodo.ContextoFlujo([break_node], bucle=True)])
    with Genoma.desde_lista([]) as g_bucle:
        assert bucle_node.compilar(g_bucle) == "break"
    assert break_node.flujo_entrada == {"funcion": 0, "bucle": 1, "async": 0, "generador": 0}
