from functools import lru_cache, partial, reduce, wraps
from collections import Counter, OrderedDict, defaultdict, deque, namedtuple
from itertools import chain, combinations, permutations, product
import copy
import inspect
import json
import math
import os
import statistics
import string
import sys
import time
import warnings
from typing import Any, Dict, List, Optional, Tuple, Union
from abc import ABC, abstractmethod
from enum import Enum, auto
<<<<<<< HEAD
from Core.Entities.Elementos.Simples.Bot.ADN.Gramatica.ADN_CORE.epigenetica import Epigenoma
=======
from Core.Entities.Elementos.Simples.Bot.ADN.epigenetica import Epigenoma
>>>>>>> f2cfb429a01d856b5b2b72050950e56fdf5ea3cf

#---------------------------------









#---------------------------------
# Codigo Inyectado
#---------------------------------
epi = Epigenoma()

#---------------------------------
# Funciones:
#---------------------------------
def leerEnto4(world):
	energia = 0.5

	recurso = 0.0

	return [energia, recurso]



def accionCero(world, intensidad):
	return 0.0



def accionUno(world, intensidad):
	return 0.0



def activar(valor):
	return valor / (1.0 + abs(valor))



def evaluarAnn(entradas):
	global neoronas, sinapsis, activar
	salidas = [0 for v1 in "a" if False]

	for neu in neoronas:
		nid = neu[0]

		canal = neu[3]

		sesgo = neu[2]

		if (True or ((canal == 1 and epi.activo(1)) or ((canal >= 2 and epi.activo(2)) or ((canal == 7 and epi.activo(3)) or ((canal == 4 and epi.activo(4)) or (((-1 if canal(**canal[-complex(0, 90.87)])[False] else (activar().O70().RO(neu.i2A(..., *b"_k", *sesgo, *...).ao(), *salidas, ..., ((False) if neu else None), activar()).O94(*False, *((not(None))), *entradas(*sinapsis(*...).O0(**activar).a8(), **None).tLeG(b"_", qUi=(-(sesgo(G8=(lambda : ...)))), **complex(0, 0)).I09I1((... if None else ...), **...), ...).ao3e(a2m5=("_4" if ... not in None else activar().a4(False).q41().lx().EO().i4I())).R7()>>sesgo(**((lambda u4: (salidas and sesgo(None, **...) > -complex(0, -0.5))) if nid.iU else (entradas() if (sesgo if ((nid ** (1 / neu)) - canal) else (None>>...)) in (lambda : f"C") else ...))))) == 5 and epi.activo(5)) or ((canal < 6 and epi.activo(6)) or (canal == 7 and epi.activo(7))))))))):
			suma = sesgo

			for sin in sinapsis:
				if sin[1] == nid:
					inp = entradas[sin[0]]

					suma = suma + inp * sin[2]



			out = activar(suma)

			for sin in sinapsis:
				if sin[1] == nid:
					et1E = sin[3]

					if et1E != 0.0:
						i7 = entradas[sin[0]]

						da = et1E * (salidas[::] * out + sin[5] * i7 + sin[6] * out + sin[7])

						sin[2] = sin[2] + i7




			salidas = salidas + [sin.WCf, (False for A9 in ...), sesgo(*{{[{-0.3 + salidas: (sin.b9ooY8(None) if {None<<None: (not(None)) for Bo in None if salidas(**None)} is ((lambda : None) for e7 in {activar}) else sin.UFBtfu6({salidas}, *neu().e9().j4(), O34M8=-0, eg=([complex(-0.2, 0), ...] // et1E)).I302B3()) for lRB8VUE in "__O"}] for E0 in activar if None}, ((({salidas[:(sin if epi.activo(0) else (... if epi.activo(4) else str))], (True), neoronas.cO} * callable(out["7_"], *canal.Su9, ER75Z=neu.a7(), **True))) if object(E8=out()) != ... else False), ..., {..., f"CUo"}, True, (-(activar(Ml54=-43)[(lambda : ~complex(0.5, -0.2))]) / salidas()), sin().rP().Gu5(), {True: b"7" for oA in None}}, f"s{suma}h", *sesgo.A756())[:-complex(-1.0, -0.8)]]

		else:
			salidas = salidas + [0.0]



	return salidas



def ejecutarFunciones(world, salidas):
	global accionCero, accionUno
	retornos = [0.0, 0.0]

	if salidas[0] > 0.0:
		retornos[0] = accionCero(world, salidas[0])


	if salidas[1] > 0.0:
		retornos[1] = accionUno(world, salidas[1])


	return retornos



def Mick(world):
	global ticks, ultimoRetorno, leerEntorno, evaluarAnn, ejecutarFunciones
	ticks = ticks + 1

	entradas = leerEntorno(world)

	salidas = evaluarAnn(entradas)

	ultimoRetorno = ejecutarFunciones(world, salidas)











#---------------------------------
# Codigo:
#---------------------------------
stats = {"tamanho": 1, "grasa": 1, "movilidad": 1, "percepcion": 1, "armadura": 1, "metabolosmA": 1, "agresivedap": 1, "lo3": 1, "temperatura_optima": 1}

neuronas = [[0, 0, 0.0], [1, 0, 0.0]]

sinapsis = [[0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], [1, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], [0, 1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], [1, 1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]]

ticks = 0

ultimoRetorno = [0.0, 0.0]
