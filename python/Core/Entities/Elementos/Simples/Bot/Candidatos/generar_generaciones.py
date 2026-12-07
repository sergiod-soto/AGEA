# Core/Entities/Elementos/Simples/Bot/Candidatos/generar_generaciones.py

"""
Generador generacional de bots mutados a partir de un `seed.py` para AGEA.

Ejecutado externamente al entorno de los bots. Parte de un `seed.py`, lo
compila a ADN de 5 bits y produce generaciones sucesivas (`gen_001`, `gen_002`, ...):
  - En cada generación crea intentos mutados hasta reunir `BOTS_POR_GENERACION`
    candidatos válidos (o alcanzar `MAX_INTENTOS_POR_GENERACION`).
  - Guarda cada bot viable en `generaciones/gen_XXX/` (`.py` compilado +
    `.adn.bin` empaquetado) junto con `resumen_generacion.json` y el histórico
    global `registro_evolucion.json`.
  - Registra el `% de éxito` (viables / intentos totales) y detiene el proceso
    cuando se supera `UMBRAL_EXITO_PARADA_PCT` (tras `MIN_GENERACIONES_ANTES_PARADA`)
    o al llegar a `MAX_GENERACIONES`.

Uso desde `d:\\AGEA\\python`:
    .\\venv\\Scripts\\python.exe Core\\Entities\\Elementos\\Simples\\Bot\\Candidatos\\generar_generaciones.py
"""

from __future__ import annotations

import argparse
import builtins
import hashlib
import json
import random
import sys
import time
import warnings
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

# CAMBIO (Corrección de ruta raíz): `Candidatos` tiene 6 niveles bajo `python/`,
# por lo que la raíz es `parents[5]` (antes `parents[4]` apuntaba a `Core/`).
_DIR_ACTUAL = Path(__file__).resolve().parent
_RAIZ_PYTHON = _DIR_ACTUAL.parents[5]
if str(_RAIZ_PYTHON) not in sys.path:
    sys.path.insert(0, str(_RAIZ_PYTHON))

from Core.Entities.Elementos.Simples.Bot.ADN.empaquetador import PackedDNA
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.elementos import Nodo
# CAMBIO (Modelo por cromosomas): se importan los operadores cromosómicos
# (`anadir_cromosoma`, `modificar_cromosoma`, `mutar_por_cromosomas`).
from Core.Entities.Elementos.Simples.Bot.Funciones.mutador_adn import (
    ErrorMutacionADN,
    ResultadoMutacion,
    anadir_cromosoma,
    borrar_en_lista,
    compilar_arbol,
    insertar_en_lista,
    modificar_cromosoma,
    mutar_aleatorio,
    mutar_eleccion_puntual,
    mutar_por_cromosomas,
    mutar_subarbol,
)
from python_a_adn import fichero_a_adn


# =============================================================================
# CONFIGURACIÓN PRINCIPAL (MODIFICAR AQUÍ SEGÚN EL EXPERIMENTO)
# =============================================================================

# Subcarpeta del lote dentro de `Candidatos/` (debe contener el `seed.py`)
CARPETA_LOTE: str = "2026_11_07_001"
NOMBRE_SEED: str = "seed.py"

# Cantidad constante de bots compilables/viables a guardar por generación
BOTS_POR_GENERACION: int = 20

# Tope máximo de generaciones (`gen_001` .. `gen_N`)
MAX_GENERACIONES: int = 10

# Umbral de tasa de éxito (%) a partir del cual se detienen las generaciones:
# si `(viables_guardados / intentos_totales) * 100 >= UMBRAL_EXITO_PARADA_PCT`, para.
# Usar `None` para desactivar la parada por porcentaje y llegar a `MAX_GENERACIONES`.
UMBRAL_EXITO_PARADA_PCT: Optional[float] = 80.0

# Número mínimo de generaciones antes de comprobar `UMBRAL_EXITO_PARADA_PCT`
MIN_GENERACIONES_ANTES_PARADA: int = 2

# Máximo de candidatos a intentar por generación (evita bucles si la tasa es muy baja)
MAX_INTENTOS_POR_GENERACION: int = 400

# CAMBIO (Control de intensidad): se añade `INTENSIDAD_MUTACION` en [0.0, 1.0]
# (0.0 = sin mutación, 1.0 = máxima) y `MUTACIONES_POR_CANDIDATO = None` para
# que la intensidad determine el número de mutaciones salvo que se fije un entero.
INTENSIDAD_MUTACION: float = 0.7
MUTACIONES_POR_CANDIDATO: Optional[int] = None

# CAMBIO (Modelo por cromosomas): por defecto se muta por bloques de cromosomas
# (`"cromosomas"`: añade nuevos cromosomas en `_funciones`/`_codigo` y/o modifica
# cromosomas existentes); usar `"libre"` para el selector antiguo sobre nodos sueltos.
MODO_MUTACION: str = "cromosomas"
PROB_ANADIR_CROMOSOMA: float = 0.35
SECCION_NUEVO_CROMOSOMA: str = "aleatoria"  # "funcion" | "codigo" | "aleatoria"
CROMOSOMAS_PROTEGIDOS: tuple[str, ...] = ()

# Operadores a usar (`None` = automático según `MODO_MUTACION`; en modo `"cromosomas"`
# permite `("anadir_cromosoma", "modificar_cromosoma")`, y en `"libre"` los 4 básicos)
OPERADORES_PERMITIDOS: Optional[tuple[str, ...]] = None

# Validación de viabilidad:
# - `VALIDAR_RUNTIME = True`: además de compilar sintácticamente (`compile`),
#   ejecuta el código en sandbox y llama a `tick(None)`.
# - `EXIGIR_CONTRATO_SEED = True`: exige `tick` invocable y `stats` diccionario.
# - `BLOQUEAR_LIBRERIAS_PESADAS_SANDBOX = True`: evita imports lentos (torch, spacy, etc.).
VALIDAR_RUNTIME: bool = True
EXIGIR_CONTRATO_SEED: bool = True
BLOQUEAR_LIBRERIAS_PESADAS_SANDBOX: bool = True
MAX_PASOS_RUNTIME: int = 50_000
TIMEOUT_EVALUACION_S: float = 1.0

# Evita guardar dos bots con idéntico código compilado en la misma generación
EVITAR_DUPLICADOS_CODIGO: bool = True

# Límites opcionales sobre subárboles generados al mutar (`None` = sin límite ni sesgo)
MAX_PROFUNDIDAD_MUTACION: Optional[int] = None
MAX_LONGITUD_MUTACION: Optional[int] = None

# Persistencia en disco y reproducibilidad
LIMPIAR_GENERACION_AL_SOBRESCRIBIR: bool = True
GUARDAR_ADN_JSON: bool = False
SEMILLA_ALEATORIA: Optional[int] = None

# CAMBIO (Opción de ejecución única): si `SOLO_MUTAR_UNA_VEZ = True` (o flag CLI
# `--una-vez`), ejecuta una sola mutación sobre el seed y termina sin bucle.
SOLO_MUTAR_UNA_VEZ: bool = False


# =============================================================================
# ESTRUCTURAS DE DATOS Y EVALUACIÓN SEGURA
# =============================================================================


class _TimeoutEvaluacionError(Exception):
    """Se lanza si un candidato supera el límite de pasos o tiempo en sandbox."""


@dataclass
class ConfigGeneraciones:
    carpeta_lote: Path
    nombre_seed: str = NOMBRE_SEED
    bots_por_generacion: int = BOTS_POR_GENERACION
    max_generaciones: int = MAX_GENERACIONES
    umbral_exito_parada_pct: Optional[float] = UMBRAL_EXITO_PARADA_PCT
    min_generaciones_antes_parada: int = MIN_GENERACIONES_ANTES_PARADA
    max_intentos_por_generacion: int = MAX_INTENTOS_POR_GENERACION
    # CAMBIO (Control de intensidad y cromosomas): campos de configuración asociados.
    intensidad_mutacion: float = INTENSIDAD_MUTACION
    mutaciones_por_candidato: Optional[int] = MUTACIONES_POR_CANDIDATO
    modo_mutacion: str = MODO_MUTACION
    prob_anadir_cromosoma: float = PROB_ANADIR_CROMOSOMA
    seccion_nuevo_cromosoma: str = SECCION_NUEVO_CROMOSOMA
    cromosomas_protegidos: tuple[str, ...] = CROMOSOMAS_PROTEGIDOS
    operadores_permitidos: Optional[tuple[str, ...]] = OPERADORES_PERMITIDOS
    validar_runtime: bool = VALIDAR_RUNTIME
    exigir_contrato_seed: bool = EXIGIR_CONTRATO_SEED
    bloquear_librerias_pesadas_sandbox: bool = BLOQUEAR_LIBRERIAS_PESADAS_SANDBOX
    max_pasos_runtime: int = MAX_PASOS_RUNTIME
    timeout_evaluacion_s: float = TIMEOUT_EVALUACION_S
    evitar_duplicados_codigo: bool = EVITAR_DUPLICADOS_CODIGO
    max_profundidad_mutacion: Optional[int] = MAX_PROFUNDIDAD_MUTACION
    max_longitud_mutacion: Optional[int] = MAX_LONGITUD_MUTACION
    limpiar_generacion_al_sobrescribir: bool = LIMPIAR_GENERACION_AL_SOBRESCRIBIR
    guardar_adn_json: bool = GUARDAR_ADN_JSON
    semilla_aleatoria: Optional[int] = SEMILLA_ALEATORIA
    # CAMBIO (Opción de ejecución única): fuerza 1 sola mutación y parada inmediata.
    solo_mutar_una_vez: bool = SOLO_MUTAR_UNA_VEZ


@dataclass
class RegistroBot:
    nombre: str
    padre: str
    operadores: list[str]
    longitud_adn: int
    hash_codigo: str
    diferencia_adn_vs_seed: float


@dataclass
class ResumenGeneracion:
    generacion: str
    carpeta: str
    intentos_totales: int
    compilables_sintaxis: int
    viables_guardados: int
    duplicados_descartados: int
    fallos_mutacion: int
    fallos_compilacion: int
    fallos_runtime: int
    porcentaje_exito: float
    porcentaje_sintaxis: float
    diferencia_media_vs_seed: float
    duracion_s: float
    bots: list[RegistroBot] = field(default_factory=list)


@dataclass
class ResultadoEvolucion:
    carpeta_lote: str
    ruta_seed: str
    motivo_parada: str
    generaciones_completadas: int
    generaciones: list[ResumenGeneracion] = field(default_factory=list)


_MODULOS_BLOQUEADOS = frozenset(
    {"subprocess", "socket", "http", "urllib", "requests", "shutil", "pathlib"}
)
# CAMBIO (Protección sandbox): librerías pesadas externas que tardan 10-30s al
# importarse o bloquean ejecución (`time.sleep`).
_LIBRERIAS_PESADAS = frozenset(
    {
        "torch",
        "spacy",
        "sklearn",
        "keras",
        "cv2",
        "PIL",
        "scipy",
        "pandas",
        "polars",
        "nltk",
        "flask",
        "fastapi",
    }
)


def _construir_builtins_seguros(
    *, bloquear_pesadas: bool = True
) -> dict[str, Any]:
    """Construye builtins aislados para evaluar mutantes sin I/O ni bloqueos."""
    seguros = dict(builtins.__dict__)
    import_original = builtins.__import__
    bloqueados = (
        _MODULOS_BLOQUEADOS | _LIBRERIAS_PESADAS
        if bloquear_pesadas
        else _MODULOS_BLOQUEADOS
    )

    def _import_seguro(name, globals=None, locals=None, fromlist=(), level=0):
        raiz = name.split(".", 1)[0]
        if raiz in bloqueados:
            raise PermissionError(f"Módulo bloqueado en sandbox: {name}")
        return import_original(name, globals, locals, fromlist, level)

    def _bloqueado(nombre_fn: str):
        def _fn(*_args, **_kwargs):
            raise PermissionError(f"{nombre_fn}() deshabilitado en sandbox")

        return _fn

    seguros["__import__"] = _import_seguro
    seguros["input"] = _bloqueado("input")
    seguros["open"] = _bloqueado("open")
    seguros["exit"] = _bloqueado("exit")
    seguros["quit"] = _bloqueado("quit")
    seguros["breakpoint"] = _bloqueado("breakpoint")
    seguros["print"] = lambda *_args, **_kwargs: None
    return seguros


def _evaluar_runtime_seguro(
    fuente: str,
    *,
    exigir_contrato_seed: bool,
    max_pasos: int,
    timeout_s: float,
    bloquear_pesadas: bool = True,
) -> tuple[bool, str]:
    """
    Ejecuta el bot compilado en un namespace aislado con límite de pasos y tiempo.
    Devuelve `(es_viable, motivo_si_falla)`.
    """
    ns: dict[str, Any] = {
        "__builtins__": _construir_builtins_seguros(bloquear_pesadas=bloquear_pesadas),
        "__name__": "__agea_candidato__",
    }
    pasos = 0
    inicio = time.monotonic()

    # CAMBIO (Aislamiento del tracer): solo trazar frames del propio candidato
    # (`<candidato_agea>`) para evitar interrumpir callbacks internos de `importlib`.
    def _tracer(frame, event, arg):
        nonlocal pasos
        if frame.f_code.co_filename != "<candidato_agea>":
            return None
        if event == "line":
            pasos += 1
            if pasos > max_pasos:
                raise _TimeoutEvaluacionError("Límite de pasos en runtime excedido")
            if (pasos & 255) == 0 and (time.monotonic() - inicio) > timeout_s:
                raise _TimeoutEvaluacionError("Timeout de evaluación excedido")
        return _tracer

    trace_anterior = sys.gettrace()
    try:
        sys.settrace(_tracer)
        exec(compile(fuente, "<candidato_agea>", "exec"), ns)
        if exigir_contrato_seed:
            tick_fn = ns.get("tick")
            if not callable(tick_fn):
                return False, "sin_tick_invocable"
            if not isinstance(ns.get("stats"), dict):
                return False, "sin_stats_dict"
            tick_fn(None)
        elif callable(ns.get("tick")):
            ns["tick"](None)
        return True, "ok"
    except KeyboardInterrupt:
        raise
    except BaseException as exc:
        return False, type(exc).__name__
    finally:
        sys.settrace(trace_anterior)


def _distancia_adn(adn_a: list[int], adn_b: list[int]) -> float:
    """Distancia normalizada en [0.0, 1.0] entre dos secuencias de ADN."""
    max_len = max(len(adn_a), len(adn_b), 1)
    min_len = min(len(adn_a), len(adn_b))
    diferentes = sum(1 for i in range(min_len) if adn_a[i] != adn_b[i])
    diferentes += max_len - min_len
    return round(diferentes / max_len, 4)


# CAMBIO (Modelo por cromosomas): `_aplicar_operador` soporta los operadores
# cromosómicos (`anadir_cromosoma`, `modificar_cromosoma`) además de los básicos.
def _aplicar_operador(
    adn: list[int],
    operador: Optional[str],
    *,
    arbol: Optional[Nodo],
    intensidad: float,
    seccion_nuevo: str = "aleatoria",
    max_profundidad: Optional[int],
    max_longitud: Optional[int],
    rng: random.Random,
    verificar: bool,
) -> ResultadoMutacion:
    if operador is None:
        return mutar_aleatorio(
            adn,
            intensidad=intensidad,
            max_profundidad=max_profundidad,
            max_longitud=max_longitud,
            rng=rng,
            verificar=verificar,
        )

    dispatch: dict[str, Callable[[], ResultadoMutacion]] = {
        "anadir_cromosoma": lambda: anadir_cromosoma(
            adn,
            arbol=arbol,
            seccion=seccion_nuevo,
            intensidad=intensidad,
            max_profundidad=max_profundidad,
            max_longitud=max_longitud,
            rng=rng,
            verificar=verificar,
        ),
        "modificar_cromosoma": lambda: modificar_cromosoma(
            adn,
            arbol=arbol,
            intensidad=intensidad,
            max_profundidad=max_profundidad,
            max_longitud=max_longitud,
            rng=rng,
            verificar=verificar,
        ),
        "puntual": lambda: mutar_eleccion_puntual(
            adn,
            arbol=arbol,
            intensidad=intensidad,
            max_profundidad=max_profundidad,
            max_longitud=max_longitud,
            rng=rng,
            verificar=verificar,
        ),
        "subarbol": lambda: mutar_subarbol(
            adn,
            arbol=arbol,
            intensidad=intensidad,
            max_profundidad=max_profundidad,
            max_longitud=max_longitud,
            rng=rng,
            verificar=verificar,
        ),
        "insercion": lambda: insertar_en_lista(
            adn,
            arbol=arbol,
            intensidad=intensidad,
            max_profundidad=max_profundidad,
            max_longitud=max_longitud,
            rng=rng,
            verificar=verificar,
        ),
        "borrado": lambda: borrar_en_lista(
            adn,
            arbol=arbol,
            intensidad=intensidad,
            rng=rng,
            verificar=verificar,
        ),
    }
    if operador not in dispatch:
        raise ErrorMutacionADN(f"Operador desconocido: {operador!r}")
    return dispatch[operador]()


# CAMBIO (Modelo por cromosomas): `_mutar_candidato` usa por defecto
# `mutar_por_cromosomas` cuando `config.modo_mutacion == "cromosomas"`.
def _mutar_candidato(
    adn_padre: list[int],
    config: ConfigGeneraciones,
    rng: random.Random,
) -> tuple[list[int], list[str], str]:
    """
    Aplica mutaciones al padre según `config.modo_mutacion` y
    `config.intensidad_mutacion`, devolviendo
    `(nuevo_adn, operadores_usados, fuente_python_compilada)`.
    """
    actual = list(adn_padre)
    intensidad = float(config.intensidad_mutacion)
    if intensidad <= 0.0:
        res_noop = mutar_aleatorio(actual, intensidad=0.0, verificar=True)
        fuente_noop = (
            (res_noop.imports + "\n\n" + (res_noop.codigo or ""))
            if res_noop.imports
            else (res_noop.codigo or "")
        )
        return res_noop.adn, [res_noop.tipo], fuente_noop

    # CAMBIO (Mutación única estricta): en modo `solo_mutar_una_vez` aplica 1 sola operación.
    if config.mutaciones_por_candidato is None and not config.operadores_permitidos:
        if config.modo_mutacion == "cromosomas":
            res = mutar_por_cromosomas(
                actual,
                intensidad=intensidad,
                prob_anadir=config.prob_anadir_cromosoma,
                max_operaciones=1 if config.solo_mutar_una_vez else 4,
                seccion_nuevo=config.seccion_nuevo_cromosoma,
                cromosomas_protegidos=config.cromosomas_protegidos,
                max_profundidad=config.max_profundidad_mutacion,
                max_longitud=config.max_longitud_mutacion,
                rng=rng,
                verificar=True,
            )
        else:
            res = mutar_aleatorio(
                actual,
                intensidad=intensidad,
                max_mutaciones=1 if config.solo_mutar_una_vez else 5,
                max_profundidad=config.max_profundidad_mutacion,
                max_longitud=config.max_longitud_mutacion,
                rng=rng,
                verificar=True,
            )
        fuente = (
            (res.imports + "\n\n" + (res.codigo or ""))
            if res.imports
            else (res.codigo or "")
        )
        return res.adn, [res.tipo], fuente

    usados: list[str] = []
    n_muts = (
        max(1, int(config.mutaciones_por_candidato))
        if config.mutaciones_por_candidato is not None
        else 1
    )
    arbol_actual: Optional[Nodo] = None

    for paso in range(n_muts):
        es_ultimo = paso == n_muts - 1
        if config.operadores_permitidos:
            ops = list(config.operadores_permitidos)
        elif config.modo_mutacion == "cromosomas":
            ops = (
                ["anadir_cromosoma", "modificar_cromosoma"]
                if rng.random() < config.prob_anadir_cromosoma
                else ["modificar_cromosoma", "anadir_cromosoma"]
            )
        else:
            ops = ["puntual", "subarbol", "insercion", "borrado"]
        if config.operadores_permitidos or config.modo_mutacion != "cromosomas":
            rng.shuffle(ops)
        res = None
        ultimo_err: Optional[Exception] = None
        for op in ops:
            try:
                res = _aplicar_operador(
                    actual,
                    op,
                    arbol=arbol_actual,
                    intensidad=intensidad,
                    seccion_nuevo=config.seccion_nuevo_cromosoma,
                    max_profundidad=config.max_profundidad_mutacion,
                    max_longitud=config.max_longitud_mutacion,
                    rng=rng,
                    verificar=es_ultimo,
                )
                break
            except ErrorMutacionADN as err:
                ultimo_err = err
        if res is None:
            raise ErrorMutacionADN(
                f"No pudo aplicarse ningún operador configurado: {ultimo_err}"
            )

        actual = res.adn
        usados.append(res.tipo)
        arbol_actual = res.arbol

    if res.codigo is None:
        _, codigo, genoma = compilar_arbol(actual, validar_sintaxis=True)
        imports = genoma.contexto.get_imports()
    else:
        codigo = res.codigo
        imports = res.imports or ""

    fuente = (imports + "\n\n" + codigo) if imports else codigo
    return actual, usados, fuente


def _limpiar_carpeta_generacion(carpeta_gen: Path) -> None:
    if not carpeta_gen.exists():
        return
    for patron in ("bot_*.py", "bot_*.adn.bin", "bot_*.adn.json", "resumen_generacion.json"):
        for f in carpeta_gen.glob(patron):
            f.unlink(missing_ok=True)


def _guardar_bot(
    carpeta_gen: Path,
    nombre_bot: str,
    adn: list[int],
    fuente: str,
    guardar_json: bool,
) -> None:
    (carpeta_gen / f"{nombre_bot}.py").write_text(fuente, encoding="utf-8")
    packed = PackedDNA()
    packed.from_list(adn)
    packed.save(str(carpeta_gen / f"{nombre_bot}.adn.bin"))
    if guardar_json:
        (carpeta_gen / f"{nombre_bot}.adn.json").write_text(
            json.dumps(adn), encoding="utf-8"
        )


# CAMBIO (Progreso en consola): helper que muestra barra de progreso en vivo
# durante cada intento (en TTY sobrescribe la línea con `\r`; sin TTY imprime
# hitos periódicos) para ver avances y fallos en tiempo real.
def _imprimir_progreso(
    nombre_gen: str,
    viables: int,
    objetivo: int,
    intentos: int,
    max_intentos: int,
    fallos_mut: int,
    fallos_comp: int,
    fallos_rt: int,
    duplicados: int,
    elapsed_s: float,
    *,
    exito_ultimo: bool = False,
) -> None:
    ancho = 16
    ratio = min(1.0, viables / max(objetivo, 1))
    llenos = int(round(ratio * ancho))
    barra = "#" * llenos + "." * (ancho - llenos)
    pct_exito = (viables / intentos) * 100.0 if intentos > 0 else 0.0
    linea = (
        f"[{nombre_gen}] [{barra}] viables {viables}/{objetivo} "
        f"| intento {intentos}/{max_intentos} | exito {pct_exito:.1f}% "
        f"| fallos(mut:{fallos_mut} comp:{fallos_comp} rt:{fallos_rt} dup:{duplicados}) "
        f"| {elapsed_s:.1f}s"
    )
    es_tty = getattr(sys.stdout, "isatty", lambda: False)()
    if es_tty:
        print(f"\r{linea:<120}", end="", flush=True)
    elif exito_ultimo or intentos == 1 or intentos % 10 == 0:
        print(linea, flush=True)


def ejecutar_evolucion(
    config: ConfigGeneraciones, *, verbose: bool = True
) -> ResultadoEvolucion:
    """
    Ejecuta el ciclo generacional completo desde `seed.py` creando o reutilizando
    `generaciones/gen_001`, `gen_002`, ... hasta cumplir el criterio de parada.
    """
    ruta_seed = config.carpeta_lote / config.nombre_seed
    if not ruta_seed.is_file():
        raise FileNotFoundError(f"No se encontró el seed: {ruta_seed}")

    carpeta_gens = config.carpeta_lote / "generaciones"
    carpeta_gens.mkdir(parents=True, exist_ok=True)

    adn_seed = fichero_a_adn(str(ruta_seed), como_lista=True)
    compilar_arbol(adn_seed, validar_sintaxis=True)

    # CAMBIO (Opción de ejecución única): cuando `solo_mutar_una_vez=True` se
    # fuerza exactamente 1 generación con 1 intento de mutación.
    objetivo_bots = 1 if config.solo_mutar_una_vez else config.bots_por_generacion
    max_gens = 1 if config.solo_mutar_una_vez else config.max_generaciones
    max_intentos = 1 if config.solo_mutar_una_vez else config.max_intentos_por_generacion

    if verbose:
        umbral_txt = (
            f"{config.umbral_exito_parada_pct:.1f}%"
            if config.umbral_exito_parada_pct is not None
            else "desactivado"
        )
        print(
            f"Iniciando evolucion | seed={ruta_seed.name} (adn={len(adn_seed)}) "
            f"| modo={config.modo_mutacion} | objetivo={objetivo_bots}/gen "
            f"| max_gens={max_gens} | intensidad={config.intensidad_mutacion:.2f} "
            f"| umbral_parada={umbral_txt} | runtime={'si' if config.validar_runtime else 'no'}"
            f"{' | UNA_VEZ' if config.solo_mutar_una_vez else ''}",
            flush=True,
        )

    rng = random.Random(config.semilla_aleatoria)
    padres: list[tuple[str, list[int]]] = [("seed", adn_seed)]
    resumenes: list[ResumenGeneracion] = []
    motivo_parada = (
        "ejecucion_unica_completada"
        if config.solo_mutar_una_vez
        else "max_generaciones_alcanzado"
    )

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)

        for gen_num in range(1, max_gens + 1):
            nombre_gen = f"gen_{gen_num:03d}"
            carpeta_gen = carpeta_gens / nombre_gen
            carpeta_gen.mkdir(parents=True, exist_ok=True)
            if config.limpiar_generacion_al_sobrescribir:
                _limpiar_carpeta_generacion(carpeta_gen)

            t0 = time.perf_counter()
            intentos = 0
            compilables = 0
            duplicados = 0
            fallos_mut = 0
            fallos_comp = 0
            fallos_rt = 0
            hashes_vistos: set[str] = set()
            registros_bots: list[RegistroBot] = []
            siguientes_padres: list[tuple[str, list[int]]] = []

            if verbose:
                print(
                    f"[{nombre_gen}] Iniciando generacion (padres={len(padres)})...",
                    flush=True,
                )

            while (
                len(registros_bots) < objetivo_bots
                and intentos < max_intentos
            ):
                nombre_padre, adn_padre = padres[intentos % len(padres)]
                intentos += 1
                exito_este = False

                try:
                    nuevo_adn, ops, fuente = _mutar_candidato(adn_padre, config, rng)
                    compilables += 1
                except ErrorMutacionADN:
                    fallos_mut += 1
                    nuevo_adn = []
                except Exception:
                    fallos_comp += 1
                    nuevo_adn = []

                if nuevo_adn:
                    hash_codigo = hashlib.sha256(fuente.encode("utf-8")).hexdigest()[:16]
                    if config.evitar_duplicados_codigo and hash_codigo in hashes_vistos:
                        duplicados += 1
                    elif config.validar_runtime and not _evaluar_runtime_seguro(
                        fuente,
                        exigir_contrato_seed=config.exigir_contrato_seed,
                        max_pasos=config.max_pasos_runtime,
                        timeout_s=config.timeout_evaluacion_s,
                        bloquear_pesadas=config.bloquear_librerias_pesadas_sandbox,
                    )[0]:
                        fallos_rt += 1
                    else:
                        hashes_vistos.add(hash_codigo)
                        nombre_bot = f"bot_{len(registros_bots) + 1:03d}"
                        _guardar_bot(
                            carpeta_gen,
                            nombre_bot,
                            nuevo_adn,
                            fuente,
                            config.guardar_adn_json,
                        )

                        dist_seed = _distancia_adn(nuevo_adn, adn_seed)
                        registros_bots.append(
                            RegistroBot(
                                nombre=nombre_bot,
                                padre=nombre_padre,
                                operadores=ops,
                                longitud_adn=len(nuevo_adn),
                                hash_codigo=hash_codigo,
                                diferencia_adn_vs_seed=dist_seed,
                            )
                        )
                        siguientes_padres.append((f"{nombre_gen}/{nombre_bot}", nuevo_adn))
                        exito_este = True

                if verbose:
                    _imprimir_progreso(
                        nombre_gen,
                        len(registros_bots),
                        objetivo_bots,
                        intentos,
                        max_intentos,
                        fallos_mut,
                        fallos_comp,
                        fallos_rt,
                        duplicados,
                        time.perf_counter() - t0,
                        exito_ultimo=exito_este,
                    )

            if verbose and getattr(sys.stdout, "isatty", lambda: False)():
                print()

            duracion = round(time.perf_counter() - t0, 3)
            pct_exito = (
                round((len(registros_bots) / intentos) * 100.0, 2)
                if intentos > 0
                else 0.0
            )
            pct_sintaxis = (
                round((compilables / intentos) * 100.0, 2) if intentos > 0 else 0.0
            )
            diff_media = (
                round(
                    sum(b.diferencia_adn_vs_seed for b in registros_bots)
                    / len(registros_bots),
                    4,
                )
                if registros_bots
                else 0.0
            )

            resumen = ResumenGeneracion(
                generacion=nombre_gen,
                carpeta=str(carpeta_gen),
                intentos_totales=intentos,
                compilables_sintaxis=compilables,
                viables_guardados=len(registros_bots),
                duplicados_descartados=duplicados,
                fallos_mutacion=fallos_mut,
                fallos_compilacion=fallos_comp,
                fallos_runtime=fallos_rt,
                porcentaje_exito=pct_exito,
                porcentaje_sintaxis=pct_sintaxis,
                diferencia_media_vs_seed=diff_media,
                duracion_s=duracion,
                bots=registros_bots,
            )
            resumenes.append(resumen)

            (carpeta_gen / "resumen_generacion.json").write_text(
                json.dumps(asdict(resumen), indent=2, ensure_ascii=False),
                encoding="utf-8",
            )

            if verbose:
                print(
                    f"[{nombre_gen}] viables={resumen.viables_guardados}/{objetivo_bots} "
                    f"| intentos={intentos} | exito={pct_exito:.2f}% "
                    f"| sintaxis={pct_sintaxis:.2f}% | diff_seed={diff_media:.4f} "
                    f"| {duracion:.2f}s"
                )

            if not siguientes_padres:
                motivo_parada = f"sin_candidatos_viables_en_{nombre_gen}"
                break

            padres = siguientes_padres

            if (
                config.umbral_exito_parada_pct is not None
                and gen_num >= config.min_generaciones_antes_parada
                and pct_exito >= config.umbral_exito_parada_pct
            ):
                motivo_parada = (
                    f"umbral_superado_{pct_exito:.2f}%>={config.umbral_exito_parada_pct:.2f}%"
                )
                break

    resultado = ResultadoEvolucion(
        carpeta_lote=str(config.carpeta_lote),
        ruta_seed=str(ruta_seed),
        motivo_parada=motivo_parada,
        generaciones_completadas=len(resumenes),
        generaciones=resumenes,
    )
    (carpeta_gens / "registro_evolucion.json").write_text(
        json.dumps(asdict(resultado), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return resultado


# CAMBIO (CLI --una-vez): permite activar la mutación única desde línea de comandos
# sin editar la configuración superior del archivo.
def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generador evolutivo de bots mutados a partir de seed.py."
    )
    parser.add_argument(
        "--una-vez",
        action="store_true",
        help="Ejecuta una sola mutación sobre el seed y termina.",
    )
    args = parser.parse_args()

    config = ConfigGeneraciones(
        carpeta_lote=_DIR_ACTUAL / CARPETA_LOTE,
        solo_mutar_una_vez=True if args.una_vez else SOLO_MUTAR_UNA_VEZ,
    )
    resultado = ejecutar_evolucion(config, verbose=True)
    print(
        f"Evolución finalizada ({resultado.motivo_parada}) tras "
        f"{resultado.generaciones_completadas} generación(es). "
        f"Registro en: {Path(resultado.carpeta_lote) / 'generaciones' / 'registro_evolucion.json'}"
    )


if __name__ == "__main__":
    main()
