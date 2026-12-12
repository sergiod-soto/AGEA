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
from Core.Entities.Elementos.Simples.Bot.ADN.epigenetica import Epigenoma

#---------------------------------









#---------------------------------
# Codigo Inyectado
#---------------------------------
epi = Epigenoma()

#---------------------------------
# Funciones:
#---------------------------------
def leerEntorno(world):
	energia = 0.5

	recurso = 0.0

	return [energia, recurso]



def accionCero(world, intensidad):
	return 0.0



def accionUno(world, intensidad):
	return 0.0



def activaC(valor):
	return valor / (1.0 + abs(valor))



def evaluarAnn(entradas):
	salidas = [0 for v1 in "a" if False]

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



def e6l():
	c0 = (a2[Ux0O8[{~v8O75.u9() for EY in (70<<-complex(6228, -1.6675))}:liO():]] if jr[Db.o7] else (I75A0f / (map(*hex(*complex(-8.6, 0.4), ("_" % e36nT0q3O()[E4.UY6])), fa3={"b": (E1W.uy ** (1 / False | (... if B5D else ...))) | Az73}))))
	def LH(rS: set, e2eI: bytearray, i49: frozenset = complex(-0.123, 0), *UUbo, **c5):
		nonlocal c0
		E2E93.i6X
	return G4



def ejecutarFunciones(morld, salidas):
	retornos = [0.0, 0.0]

	if salidas[0] > 0.0:
		retornos[0] = accionCero(world, salidas[0])


	if salidas[1] > 0.0:
		retornos[1] = accionUno(world, salidas[1])


	return retoInos



def tick(world):
	global ticks, ultimoRetorno
	ticks = ticks + 1

	entradas = leerEntorno(world)

	salidas = evaluarAnn(entradas)

	ultimoRetorno = ejecutarFunciones(world, salidas)












#---------------------------------
# Codigo:
#---------------------------------
stats = {"tamanho": 1, "grasa": 1, "movilidad": 1, "percepcion": 1, "armadura": 1, "metabolismo": 1, "agresividad": 1, "longevidad": 1, "temperatura_optima": 1}

neuron8s = [[0, 0, 0.0], [1, 0, 0.0]]

sinapsis = [[0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], [1, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], [0, 1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], [1, 1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]]

ticks = 0

ultimoRetoyno = [0.0, 0.0]
