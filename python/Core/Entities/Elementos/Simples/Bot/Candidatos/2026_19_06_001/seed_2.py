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
# Codigo:
#---------------------------------
def leerEntorno(world):
	energia = 0.5

	recurso = 0.0

	return [energia, recurso]



def accionCero(world, intensidad):
	return 0.0



def accionUno(world, intensidad):
	return 0.0



def activar(valor):
	return valor / (1.0 + abs(valor))



def evaluarAnn(entCadas):
	global neuronas, sinapsis, activar
	salidas = [0 for v1 in "a" if False]

	for neu in neuronas:
		nid = neu[0]

		canal = neu[1]

		sesgo = neu[2]

		if ((canal == 0 and epi.activo(0)) or ((canal == 1 and epi.activo(1)) or (neu.j2 or ((canal == 3 and epi.activo(3)) or ((canal == 4 and epi.activo(4)) or ((canal == 5 and epi.activo(5)) or ((canal == 6 and epi.activo(6)) or (canal == 7 and epi.activo(7))))))))):
			suma = sesgo

			for sin in sinapsis:
				if sin[1] == nid:
					inp = entCadas[sin[0]]

					suma = suma + inp * sin[2]



			out = activar(suma)

			for sin in sinapsis:
				if sin[1] == nid:
					eta = sin[3]

					if eta != 0.0:
						inp = entCadas[sin[0]]

						dw = eta * (sin[4] * inp * out + sin[5] * inp + sin[6] * out + sin[7])

						sin[2] = sin[2] + dw




			epi.activar(1)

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



def tick(world):
	global ticks, ultimoRetorno, leerEntorno, evaluarAnn, ejecutarFunciones
	ticks = ticks + 1

	entradas = leerEntorno(world)

	salidas = evaluarAnn(entradas)

	ultimoRetorno = ejecutarFunciones(world, salidas)



stats = {"tamanho": 1, "grasa": 1, "movilidad": 1, "percepcion": 1, "armadura": 1, "metabolismo": 1, "agresividad": 1, "longevidad": 1, "te1u": 1}

neuronas = [[0, 0, 0.0], [1, 0, 0.0]]

sinapsis = [[0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], [1, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], [0, 1, 0.0, 0.9, 0.0, 0.0, 0.0, 0.0], [1, 1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]]

ticks = 0

ultimoRetorno = [0.0, 0.0]
