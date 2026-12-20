# Core/Entities/Elementos/Simples/Bot/Candidatos/06_11_2026_01.py
#
# CAMBIO: se añade `from ... import Epigenoma` y `epi = Epigenoma()` para que el
# script sea ejecutable y válido directamente sin pasar por `inyeccion.py`
# (al pasarlo a ADN, `python_a_adn.py` omite esa inicialización porque ya la
# inyecta `_codigoInyectado` con el estado basal o heredado).

<<<<<<< HEAD
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.epigenetica import Epigenoma
=======
from Core.Entities.Elementos.Simples.Bot.ADN.epigenetica import Epigenoma
>>>>>>> f2cfb429a01d856b5b2b72050950e56fdf5ea3cf

epi = Epigenoma()


# =============================================================================
# FUNCIONES QUE USA LA ANN (DATOS, ACCIONES Y API DEL MUNDO)
# =============================================================================

# Obtiene los datos mínimos del mundo para alimentar la ANN
def leerEntorno(world):
    # energia = world.get_own_energy() / world.get_max_energy()
    # recurso = 1.0 if world.scan_nearest_resource() is not None else 0.0
    energia = 0.5
    recurso = 0.0
    return [energia, recurso]


# Función 0 disponible para la ANN (ejemplo: recolectar recurso vía API mundo)
def accionCero(world, intensidad):
    # world.collect_nearest_resource()
    return 0.0


# Función 1 disponible para la ANN (ejemplo: moverse/reproducirse vía API mundo)
def accionUno(world, intensidad):
    # world.move(intensidad, 0.0)
    return 0.0


# =============================================================================
# RED NEURONAL MÍNIMA (CODIFICACIÓN DIRECTA + PLASTICIDAD HEBBIANA + EPIGENÉTICA)
# =============================================================================

# Activación acotada en (-1, 1) sin dependencias externas ni overflow
def activar(valor):
    return valor / (1.0 + abs(valor))


# Evalúa la ANN mínima sobre `entradas`, aplica plasticidad Hebbiana local
# y respeta el silenciamiento epigenético por canal (`epi.activo`).
def evaluarAnn(entradas):
    salidas = []
    for neu in neuronas:
        nid = neu[0]
        canal = neu[1]
        sesgo = neu[2]
        if epi.activo(canal):
            suma = sesgo
            for sin in sinapsis:
                if sin[1] == nid:
                    inp = entradas[sin[0]]
                    suma = suma + inp * sin[2]
            out = activar(suma)
            # Regla Hebbiana modulada: dw = eta * (A*x*y + B*x + C*y + D)
            for sin in sinapsis:
                if sin[1] == nid:
                    eta = sin[3]
                    if eta != 0.0:
                        inp = entradas[sin[0]]
                        dw = eta * (sin[4] * inp * out + sin[5] * inp + sin[6] * out + sin[7])
                        sin[2] = sin[2] + dw
            salidas = salidas + [out]
        else:
            salidas = salidas + [0.0]
    return salidas


# Despacha las salidas de la ANN hacia las funciones del bot y devuelve su retorno
def ejecutarFunciones(world, salidas):
    retornos = [0.0, 0.0]
    if salidas[0] > 0.0:
        retornos[0] = accionCero(world, salidas[0])
    if salidas[1] > 0.0:
        retornos[1] = accionUno(world, salidas[1])
    return retornos


# =============================================================================
# CICLO (AÚN NO DECIDIDO)
# =============================================================================

def tick(world):
    global ticks, ultimoRetorno
    ticks = ticks + 1
    entradas = leerEntorno(world)
    salidas = evaluarAnn(entradas)
    ultimoRetorno = ejecutarFunciones(world, salidas)


# =============================================================================
# DATOS NEUTROS Y MÍNIMOS (STATS + GENOMA ANN + ESTADO)
# =============================================================================

# Stats base neutros (alineados con bot.py y epigenetica.py)
stats = {
    "tamanho": 1,
    "grasa": 1,
    "movilidad": 1,
    "percepcion": 1,
    "armadura": 1,
    "metabolismo": 1,
    "agresividad": 1,
    "longevidad": 1,
    "temperatura_optima": 1,
}

# Neuronas: [id, canalEpigenetico, sesgoInicial]
neuronas = [
    [0, 0, 0.0],
    [1, 0, 0.0],
]

# Sinapsis: [idEntrada, idNeurona, pesoW0, eta, A, B, C, D] (todo neutro a 0.0)
sinapsis = [
    [0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    [1, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    [0, 1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    [1, 1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
]

ticks = 0
ultimoRetorno = [0.0, 0.0]
