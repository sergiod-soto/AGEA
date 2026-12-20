import sys
from pathlib import Path

# CAMBIO (Asegurar raíz en sys.path y rutas absolutas): permite ejecutar `zzzzzz.py`
# desde cualquier directorio de trabajo (p. ej. `d:\AGEA` en el IDE o `d:\AGEA\python`).
_RAIZ_PYTHON = Path(__file__).resolve().parent
if str(_RAIZ_PYTHON) not in sys.path:
    sys.path.insert(0, str(_RAIZ_PYTHON))

from Core.Entities.Elementos.Simples.Bot.Funciones.mutador_adn import mutar_una_vez

# Acepta list[int], PackedDNA, ruta .adn.bin o ruta .py
res = mutar_una_vez(
    _RAIZ_PYTHON / "Core/Entities/Elementos/Simples/Bot/Candidatos/2026_11_06_001/seed.py",
    veces=5,               # ejecuta 5 mutaciones encadenadas
    intensidad=0.5,         # controla el peso por profundidad (0 = sin cambios)
    verificar=True,
    salida_py=_RAIZ_PYTHON / "Core/Entities/Elementos/Simples/Bot/Candidatos/2026_19_06_001/seed_2.py",  # opcional: ruta .py de salida
    salida_adn=None,        # opcional: ruta .adn.bin de salida
)
