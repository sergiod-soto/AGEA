# Tests/Entities/Elementos/Bot/test_generador_y_mutador_adn.py

from __future__ import annotations

import random
import warnings

import pytest

from Core.Entities.Elementos.Simples.Bot.ADN.empaquetador import PackedDNA
from Core.Entities.Elementos.Simples.Bot.ADN.epigenetica import Epigenoma
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica import (
    base_gramatica,
    strings_pool,
)
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.elementos import Genoma, Nodo
from Core.Entities.Elementos.Simples.Bot.Candidatos.generar_generaciones import (
    ConfigGeneraciones,
    _evaluar_runtime_seguro,
    ejecutar_evolucion,
)
from Core.Entities.Elementos.Simples.Bot.Funciones.generador_adn import (
    ErrorGeneracionADN,
    generar_adn,
    generar_sub_adn,
    obtener_indice_gramatica,
)
# CAMBIO (Modelo por cromosomas): se importan los operadores cromosómicos para tests.
from Core.Entities.Elementos.Simples.Bot.Funciones.mutador_adn import (
    ErrorMutacionADN,
    anadir_cromosoma,
    borrar_en_lista,
    compilar_arbol,
    cruzar_subarboles,
    insertar_en_lista,
    listar_cromosomas,
    listar_nodos_mutables,
    modificar_cromosoma,
    mutar_aleatorio,
    mutar_eleccion_puntual,
    mutar_por_cromosomas,
    mutar_subarbol,
    mutar_una_vez,
    resolver_regla_nodo,
)
from python_a_adn import fichero_a_adn


@pytest.fixture(autouse=True)
def _ignorar_syntax_warnings_aleatorios():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        yield


def test_resolucion_colisiones_base_vs_strings_pool():
    indice = obtener_indice_gramatica()

    # Nombre simple siempre resuelve a base_gramatica
    assert indice.resolver_regla("_control") is base_gramatica._control
    assert indice.resolver_regla("base_gramatica._control") is base_gramatica._control

    # strings_pool requiere ruta explícita
    assert indice.resolver_regla("strings_pool._control") is strings_pool._control
    assert indice.resolver_regla("strings_pool._tipos") is strings_pool._tipos

    with pytest.raises(ErrorGeneracionADN, match="strings_pool._tipos"):
        indice.resolver_regla("_tipos")


def test_generar_adn_subreglas_y_programa_completo():
    rng = random.Random(2026)

    for regla in (
        "_dato",
        "_condicion",
        "_asignacion",
        "_epigenetica",
        "_funcion",
        "strings_pool._control",
    ):
        res = generar_adn(regla, rng=rng, compilar=True, empaquetar=True)
        assert len(res.adn) > 0
        assert all(0 <= v < 32 for v in res.adn)
        assert isinstance(res.packed_dna, PackedDNA)
        assert res.packed_dna.leer_rango(0, len(res.adn) - 1) == res.adn

    # Programa completo con límite explícito de profundidad opcional
    prog = generar_adn(
        "_programa",
        max_profundidad=10,
        rng=rng,
        compilar=True,
        empaquetar=True,
    )
    assert prog.modulo == "base_gramatica"
    assert prog.regla == "_programa"
    assert prog.codigo is not None
    assert "epi = Epigenoma()" in prog.codigo


def test_desambiguacion_control_en_arbol_sin_tocar_elementos():
    # Construimos un nodo _control de strings_pool dentro de su padre real (_logica)
    adn_pool = generar_sub_adn("strings_pool._logica", rng=random.Random(7))
    g_pool = Genoma.desde_lista(adn_pool)
    n_logica = strings_pool._logica()
    n_logica.compilar(g_pool)
    assert g_pool._dna.elementos_restantes() == 0

    # Si tocó _control de strings_pool, probamos padre y fallback por rango;
    # en caso de elegir otra rama de _logica, forzamos la opción 0 (_control)
    adn_ctrl_pool = [0] + generar_sub_adn("strings_pool._control", rng=random.Random(9))
    g_logica = Genoma.desde_lista(adn_ctrl_pool)
    n_logica = strings_pool._logica()
    n_logica.compilar(g_logica)
    n_ctrl_pool = n_logica.hijos[0]
    assert n_ctrl_pool.nombre == "_control"

    # Y un _control de base_gramatica dentro de _codigo
    adn_ctrl_base = [3] + generar_sub_adn("_control", max_profundidad=5, rng=random.Random(11)) + [1]
    g_cod = Genoma.desde_lista(adn_ctrl_base)
    n_cod = base_gramatica._codigo()
    n_cod.compilar(g_cod)
    n_ctrl_base = n_cod.hijos[0]
    assert n_ctrl_base.nombre == "_control"

    # Con padre
    assert resolver_regla_nodo(n_ctrl_pool, padre=n_logica) is strings_pool._control
    assert resolver_regla_nodo(n_ctrl_base, padre=n_cod) is base_gramatica._control

    # Sin padre (desambiguación por recompilación exacta de rango)
    assert (
        resolver_regla_nodo(n_ctrl_pool, padre=None, adn=adn_ctrl_pool)
        is strings_pool._control
    )
    assert (
        resolver_regla_nodo(n_ctrl_base, padre=None, adn=adn_ctrl_base)
        is base_gramatica._control
    )


def _adn_seed_minimo() -> list[int]:
    return fichero_a_adn(
        "Core/Entities/Elementos/Simples/Bot/Candidatos/2026_11_07_001/seed.py",
        como_lista=True,
    )


def test_mutar_subarbol_y_puntual_sobre_seed():
    adn_seed = _adn_seed_minimo()
    rng = random.Random(101)

    res_sub = mutar_subarbol(
        adn_seed,
        reglas_permitidas=("_asignacion", "_operacion", "_comparacion"),
        max_profundidad=5,
        rng=rng,
        verificar=True,
    )
    assert res_sub.tipo == "subarbol"
    assert res_sub.adn != adn_seed
    assert res_sub.codigo is not None

    res_punt = mutar_eleccion_puntual(
        adn_seed,
        max_profundidad=5,
        rng=rng,
        verificar=True,
    )
    assert res_punt.tipo == "puntual"
    assert res_punt.adn != adn_seed
    assert res_punt.codigo is not None


def test_insercion_y_borrado_estructural_en_listas():
    adn_seed = _adn_seed_minimo()
    rng = random.Random(303)

    # Contar funciones iniciales en _funciones
    arbol0, _, _ = compilar_arbol(adn_seed)
    nodo_funciones = next(
        n for n, _, fn in listar_nodos_mutables(arbol0) if fn is base_gramatica._funciones
    )

    def _contar_cadena(nodo: Nodo) -> int:
        c = 1
        cur = nodo
        while cur.hijos and isinstance(cur.hijos[-1], Nodo) and cur.hijos[-1].nombre == nodo.nombre:
            c += 1
            cur = cur.hijos[-1]
        return c

    n_funcs_0 = _contar_cadena(nodo_funciones)

    # Inserción al inicio, final y aleatoria en _funciones y _codigo
    for pos in ("inicio", "final", "aleatoria"):
        res_ins = insertar_en_lista(
            adn_seed,
            reglas_permitidas=("_funciones",),
            posicion=pos,
            max_profundidad=5,
            rng=rng,
            verificar=True,
        )
        arbol_ins = res_ins.arbol
        assert arbol_ins is not None
        nf_ins = next(
            n for n, _, fn in listar_nodos_mutables(arbol_ins) if fn is base_gramatica._funciones
        )
        assert _contar_cadena(nf_ins) == n_funcs_0 + 1

    # Borrado en _funciones (primero y último)
    res_del_0 = borrar_en_lista(
        adn_seed,
        nodo_lista=nodo_funciones,
        indice_elemento=0,
        rng=rng,
        verificar=True,
    )
    nf_del_0 = next(
        n for n, _, fn in listar_nodos_mutables(res_del_0.arbol) if fn is base_gramatica._funciones
    )
    assert _contar_cadena(nf_del_0) == n_funcs_0 - 1

    res_del_ult = borrar_en_lista(
        adn_seed,
        nodo_lista=nodo_funciones,
        indice_elemento=n_funcs_0 - 1,
        rng=rng,
        verificar=True,
    )
    nf_del_ult = next(
        n for n, _, fn in listar_nodos_mutables(res_del_ult.arbol) if fn is base_gramatica._funciones
    )
    assert _contar_cadena(nf_del_ult) == n_funcs_0 - 1

    # Lista de 1 solo elemento no permite borrado
    adn_1_stmt = generar_sub_adn("_programa", max_profundidad=8, rng=random.Random(1))
    arbol_1, _, _ = compilar_arbol(adn_1_stmt)
    cods = [n for n, _, fn in listar_nodos_mutables(arbol_1) if fn is base_gramatica._codigo]
    if cods and _contar_cadena(cods[0]) == 1:
        with pytest.raises(ErrorMutacionADN):
            borrar_en_lista(adn_1_stmt, nodo_lista=cods[0], verificar=True)


def test_hgt_y_hook_cuarentena_epigenetica():
    adn_rec = _adn_seed_minimo()
    adn_don = generar_sub_adn("_programa", max_profundidad=9, rng=random.Random(55))
    epi = Epigenoma()

    res_hgt = cruzar_subarboles(
        adn_rec,
        adn_don,
        reglas_compatibles=("_funcion", "_asignacion", "_codigo"),
        epi_receptor=epi,
        id_bloque=777,
        defensa_inmune=0.9,
        rng=random.Random(77),
        verificar=True,
        empaquetar=True,
    )
    assert res_hgt.id_bloque == 777
    assert res_hgt.marca_cuarentena == pytest.approx(0.1)
    assert epi.bloque_hgt_activo(777) is False
    assert res_hgt.codigo_hgt_envuelto is not None
    assert res_hgt.codigo_hgt_envuelto.startswith("if epi.bloque_hgt_activo(777):\n")
    assert isinstance(res_hgt.packed_dna, PackedDNA)
    assert res_hgt.packed_dna.leer_rango(0, len(res_hgt.adn) - 1) == res_hgt.adn


# CAMBIO (Estabilidad de test unitario): se acota `max_profundidad=6` en el test
# para evitar explosión combinatoria aleatoria en CI manteniendo el default sin límite en código.
def test_cadena_generacional_mutar_aleatorio_desde_seed():
    adn = _adn_seed_minimo()
    rng = random.Random(999)

    for _ in range(5):
        res = mutar_aleatorio(adn, max_profundidad=6, rng=rng, verificar=True)
        adn = res.adn

    # Debe compilar íntegro incluso tras múltiples mutaciones encadenadas
    arbol, codigo, genoma = compilar_arbol(adn)
    assert genoma._dna.elementos_restantes() == 0
    assert arbol.consume_adn()
    assert len(codigo) > 0


# CAMBIO (Orquestador en Candidatos): se añaden pruebas de integración sobre
# `generar_generaciones.py` para verificar carpetas `gen_001..gen_003`,
# persistencia `.py`/`.adn.bin`/JSON, parada por umbral y sandbox runtime.
def test_ejecutar_evolucion_carpetas_umbral_y_sandbox(tmp_path):
    from pathlib import Path
    import json
    import shutil

    lote = tmp_path / "lote_test"
    lote.mkdir()
    seed_src = Path(
        "Core/Entities/Elementos/Simples/Bot/Candidatos/2026_11_07_001/seed.py"
    )
    shutil.copy2(seed_src, lote / "seed.py")

    # Simular que gen_001 y gen_002 ya existen previamente y contienen restos
    gen1 = lote / "generaciones" / "gen_001"
    gen2 = lote / "generaciones" / "gen_002"
    gen1.mkdir(parents=True)
    gen2.mkdir(parents=True)
    (gen1 / "bot_999.py").write_text("obsoleto = 1\n", encoding="utf-8")

    # 1) Parada por umbral de éxito tras MIN_GENERACIONES_ANTES_PARADA
    cfg_umbral = ConfigGeneraciones(
        carpeta_lote=lote,
        bots_por_generacion=3,
        max_generaciones=5,
        umbral_exito_parada_pct=50.0,
        min_generaciones_antes_parada=2,
        max_intentos_por_generacion=60,
        mutaciones_por_candidato=1,
        operadores_permitidos=("puntual",),
        validar_runtime=False,
        semilla_aleatoria=123,
    )
    res_umbral = ejecutar_evolucion(cfg_umbral, verbose=False)
    assert res_umbral.generaciones_completadas == 2
    assert res_umbral.motivo_parada.startswith("umbral_superado_")
    assert not (gen1 / "bot_999.py").exists()
    assert (gen1 / "bot_001.py").is_file()
    assert (gen1 / "bot_001.adn.bin").is_file()
    assert (gen2 / "resumen_generacion.json").is_file()

    # Verificar que los .adn.bin guardados compilan íntegros
    packed = PackedDNA()
    packed.load(str(gen1 / "bot_001.adn.bin"))
    compilar_arbol(packed, validar_sintaxis=True)

    # 2) Sin parada temprana: crea gen_003 automáticamente y valida runtime real
    cfg_completo = ConfigGeneraciones(
        carpeta_lote=lote,
        bots_por_generacion=3,
        max_generaciones=3,
        umbral_exito_parada_pct=None,
        max_intentos_por_generacion=80,
        mutaciones_por_candidato=1,
        operadores_permitidos=("puntual", "subarbol"),
        validar_runtime=True,
        exigir_contrato_seed=True,
        max_profundidad_mutacion=5,
        semilla_aleatoria=456,
    )
    res_comp = ejecutar_evolucion(cfg_completo, verbose=False)
    assert res_comp.generaciones_completadas == 3
    assert (lote / "generaciones" / "gen_003" / "bot_003.py").is_file()
    registro = json.loads(
        (lote / "generaciones" / "registro_evolucion.json").read_text(encoding="utf-8")
    )
    assert registro["generaciones_completadas"] == 3
    assert len(registro["generaciones"]) == 3


def test_sandbox_runtime_corta_bucles_infinitos_e_io():
    ok_loop, motivo_loop = _evaluar_runtime_seguro(
        "stats = {}\ndef tick(w):\n    while True:\n        pass\n",
        exigir_contrato_seed=True,
        max_pasos=500,
        timeout_s=1.0,
    )
    assert ok_loop is False
    assert motivo_loop == "_TimeoutEvaluacionError"

    ok_io, _ = _evaluar_runtime_seguro(
        "open('no_debe_crearse.txt', 'w')\n",
        exigir_contrato_seed=False,
        max_pasos=500,
        timeout_s=1.0,
    )
    assert ok_io is False


# CAMBIO (Control de intensidad [0.0, 1.0]): se prueba que intensidad=0.0 no
# muta el ADN en ningún operador y que intensidad=1.0 produce mayor cambio/alcance
# que intensidad baja (0.05).
def test_intensidad_mutacion_cero_media_maxima():
    adn_seed = _adn_seed_minimo()
    rng = random.Random(2027)

    # intensidad = 0.0 -> sin cambio en todos los operadores
    for fn_op in (
        lambda: mutar_subarbol(adn_seed, intensidad=0.0, rng=rng, verificar=True),
        lambda: mutar_eleccion_puntual(adn_seed, intensidad=0.0, rng=rng, verificar=True),
        lambda: insertar_en_lista(adn_seed, intensidad=0.0, rng=rng, verificar=True),
        lambda: borrar_en_lista(adn_seed, intensidad=0.0, rng=rng, verificar=True),
        lambda: mutar_aleatorio(adn_seed, intensidad=0.0, rng=rng, verificar=True),
    ):
        res = fn_op()
        assert res.adn == adn_seed
        assert res.tipo == "ninguna"
        assert res.rango_original == (-1, -1)

    res_hgt_0 = cruzar_subarboles(adn_seed, adn_seed, intensidad=0.0, verificar=True)
    assert res_hgt_0.adn == adn_seed
    assert res_hgt_0.id_bloque == 0

    # Comparar tamaño medio del nodo mutado en mutar_subarbol entre baja (0.05) y alta (1.0)
    arbol, _, _ = compilar_arbol(adn_seed)
    tams_baja = []
    tams_alta = []
    for k in range(30):
        r_baja = mutar_subarbol(
            adn_seed, arbol=arbol, intensidad=0.05, max_profundidad=4, rng=random.Random(k), verificar=False
        )
        r_alta = mutar_subarbol(
            adn_seed, arbol=arbol, intensidad=1.0, max_profundidad=4, rng=random.Random(k), verificar=False
        )
        tams_baja.append(r_baja.rango_original[1] - r_baja.rango_original[0] + 1)
        tams_alta.append(r_alta.rango_original[1] - r_alta.rango_original[0] + 1)
    assert sum(tams_alta) / len(tams_alta) > sum(tams_baja) / len(tams_baja)

    # mutar_aleatorio con intensidad=1.0 aplica mutación compuesta y sigue compilando
    res_max = mutar_aleatorio(
        adn_seed, intensidad=1.0, max_profundidad=5, rng=random.Random(77), verificar=True
    )
    assert res_max.tipo == "compuesta"
    assert res_max.adn != adn_seed
    assert res_max.codigo is not None


# CAMBIO (Modelo por cromosomas): pruebas de listar, añadir y modificar
# cromosomas individuales sin corromper los demás bloques de la seed.
def test_listar_anadir_y_modificar_cromosomas_sobre_seed():
    adn_seed = _adn_seed_minimo()
    croms = listar_cromosomas(adn_seed)
    funcs = [c for c in croms if c.tipo == "funcion"]
    cods = [c for c in croms if c.tipo == "codigo"]
    assert len(funcs) == 7
    assert len(cods) == 5
    assert "tick" in funcs[-1].etiqueta
    assert "stats" in cods[0].etiqueta

    # Añadir un cromosoma de función y otro de código
    res_add_f = anadir_cromosoma(
        adn_seed, seccion="funcion", max_profundidad=5, rng=random.Random(10), verificar=True
    )
    assert res_add_f.tipo == "cromosoma_nuevo_funcion"
    croms_f = listar_cromosomas(res_add_f.adn, arbol=res_add_f.arbol)
    assert len([c for c in croms_f if c.tipo == "funcion"]) == 8
    assert len([c for c in croms_f if c.tipo == "codigo"]) == 5

    res_add_c = anadir_cromosoma(
        adn_seed, seccion="codigo", max_profundidad=5, rng=random.Random(11), verificar=True
    )
    assert res_add_c.tipo == "cromosoma_nuevo_codigo"
    croms_c = listar_cromosomas(res_add_c.adn, arbol=res_add_c.arbol)
    assert len([c for c in croms_c if c.tipo == "codigo"]) == 6

    # Modificar solo el cromosoma 0 (leerEntorno) deja intactos los cromosomas de código finales
    res_mod = modificar_cromosoma(
        adn_seed,
        indice_cromosoma=0,
        intensidad=0.3,
        max_profundidad=4,
        rng=random.Random(22),
        verificar=True,
    )
    assert res_mod.tipo.startswith("cromosoma_modificado(")
    croms_mod = listar_cromosomas(res_mod.adn, arbol=res_mod.arbol)
    assert len(croms_mod) == len(croms)
    # El último cromosoma (ultimoRetorno) conserva exactamente su sub-ADN
    ult_orig = adn_seed[croms[-1].rango_adn[0] : croms[-1].rango_adn[1] + 1]
    ult_nuevo = res_mod.adn[croms_mod[-1].rango_adn[0] : croms_mod[-1].rango_adn[1] + 1]
    assert ult_nuevo == ult_orig

    # mutar_por_cromosomas con intensidad=0 no cambia nada; con 0.6 muta y compila
    res_0 = mutar_por_cromosomas(adn_seed, intensidad=0.0, verificar=True)
    assert res_0.adn == adn_seed
    assert res_0.tipo == "ninguna"

    res_mix = mutar_por_cromosomas(
        adn_seed,
        intensidad=0.6,
        max_profundidad=5,
        rng=random.Random(33),
        verificar=True,
    )
    assert res_mix.adn != adn_seed
    assert res_mix.codigo is not None


def test_evolucion_modo_cromosomas_rapido(tmp_path):
    from pathlib import Path
    import shutil
    import time

    lote = tmp_path / "lote_cromosomas"
    lote.mkdir()
    shutil.copy2(
        Path("Core/Entities/Elementos/Simples/Bot/Candidatos/2026_11_07_001/seed.py"),
        lote / "seed.py",
    )
    cfg = ConfigGeneraciones(
        carpeta_lote=lote,
        bots_por_generacion=4,
        max_generaciones=2,
        umbral_exito_parada_pct=None,
        max_intentos_por_generacion=60,
        intensidad_mutacion=0.5,
        modo_mutacion="cromosomas",
        validar_runtime=True,
        exigir_contrato_seed=True,
        semilla_aleatoria=7,
    )
    t0 = time.perf_counter()
    res = ejecutar_evolucion(cfg, verbose=False)
    dt = time.perf_counter() - t0
    assert res.generaciones_completadas == 2
    assert dt < 15.0


# CAMBIO (Mutación única): se valida `mutar_una_vez` (.py -> .py / .adn.bin)
# y `solo_mutar_una_vez=True` en `ConfigGeneraciones`.
def test_mutar_una_sola_vez_y_orquestador(tmp_path):
    from pathlib import Path
    import shutil
    import subprocess
    import sys

    seed_src = Path("Core/Entities/Elementos/Simples/Bot/Candidatos/2026_11_07_001/seed.py")
    out_py = tmp_path / "mutado.py"
    out_bin = tmp_path / "mutado.adn.bin"

    res_py = mutar_una_vez(
        seed_src,
        intensidad=1.0,
        max_profundidad=5,
        rng=random.Random(15),
        salida_py=out_py,
        salida_adn=out_bin,
    )
    assert out_py.is_file()
    assert out_bin.is_file()
    assert res_py.codigo is not None
    assert res_py.tipo not in ("cromosomas_mixto", "compuesta")

    # También debe aceptar el .adn.bin generado
    res_bin = mutar_una_vez(
        out_bin,
        intensidad=0.4,
        max_profundidad=5,
        rng=random.Random(16),
    )
    assert len(res_bin.adn) > 0

    # CLI directo de mutador_adn.py
    cli_py = tmp_path / "cli_mutado.py"
    proc = subprocess.run(
        [
            sys.executable,
            "Core/Entities/Elementos/Simples/Bot/Funciones/mutador_adn.py",
            str(seed_src),
            "--intensidad",
            "0.2",
            "--seed",
            "42",
            "-o",
            str(cli_py),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Mutación completada" in proc.stdout
    assert cli_py.is_file()

    # Modo solo_mutar_una_vez en generar_generaciones.py: exactamente 1 intento y 1 gen
    lote = tmp_path / "lote_una_vez"
    lote.mkdir()
    shutil.copy2(seed_src, lote / "seed.py")
    cfg = ConfigGeneraciones(
        carpeta_lote=lote,
        bots_por_generacion=20,
        max_generaciones=10,
        max_intentos_por_generacion=400,
        solo_mutar_una_vez=True,
        validar_runtime=False,
        semilla_aleatoria=19,
    )
    res_evo = ejecutar_evolucion(cfg, verbose=False)
    assert res_evo.generaciones_completadas == 1
    assert res_evo.generaciones[0].intentos_totales == 1
    assert res_evo.generaciones[0].viables_guardados == 1
    assert res_evo.motivo_parada == "ejecucion_unica_completada"


# CAMBIO (Ampliación gramática Bloques 1 y 2): valida expresiones limpias en seed.py
# sin `True and` / `next(iter)` / `chr(95)`, nuevas reglas (`//`, `-x`, `+=`, `*=`)
# y recompilación parcial consistente en todos los nodos nuevos.
def test_gramatica_ampliada_bloques_1_y_2():
    from python_a_adn import codigo_a_adn

    adn_seed = _adn_seed_minimo()
    _, cod_seed, _ = compilar_arbol(adn_seed)
    assert "True and" not in cod_seed
    assert "next(iter(" not in cod_seed
    assert "chr(95)" not in cod_seed
    assert "dict([" not in cod_seed
    assert "if epi.activo(canal):" in cod_seed
    assert "return valor / (1.0 + abs(valor))" in cod_seed

    script = """
def calc(aa, bb):
    cc = aa // bb
    dd = -(aa)
    aa += 2
    xs = [1, 2, 3]
    xs[0] *= 5
    if xs[0] and not ("z_a" in {"x": 1}):
        return cc + dd + xs[0]
    return 0

resPos = calc(7, 2)
resNeg = calc(-7, 2)
msg = "hola_mundo 2"
"""
    conv = codigo_a_adn(script)
    assert "True and" not in conv.codigo_recompilado
    assert "next(iter(" not in conv.codigo_recompilado
    assert "chr(95)" not in conv.codigo_recompilado
    assert " // " in conv.codigo_recompilado
    assert " += " in conv.codigo_recompilado
    assert " *= " in conv.codigo_recompilado

    ns: dict = {}
    exec(conv.imports + "\n" + conv.codigo_recompilado, ns)
    assert ns["resPos"] == (3 - 7 + 5)
    assert ns["resNeg"] == (-4 + 7 + 5)
    assert ns["msg"] == "hola_mundo 2"

    # Recompilación parcial sobre todos los nodos mutables del árbol ampliado
    arbol, _, _ = compilar_arbol(conv.adn)
    for nodo, _, fn in listar_nodos_mutables(arbol, adn=conv.adn):
        trozo = conv.adn[nodo.adn_offset_min : nodo.adn_offset_max + 1]
        g = Genoma.desde_lista(trozo)
        fn().compilar(g)
        assert g._dna.elementos_restantes() == 0
