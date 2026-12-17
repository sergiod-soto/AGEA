# CAMBIO (Nuevo mutador + bucle 50 veces): se adapta a la nueva firma de
# `mutar_una_vez` (`veces=50`, sin `modo`, `prob_anadir` ni `repeticiones`),
# tomando `seed.py` como origen y escribiendo el resultado en `seed_2.py`.
from Core.Entities.Elementos.Simples.Bot.Funciones.mutador_adn import mutar_una_vez

# Acepta list[int], PackedDNA, ruta .adn.bin o ruta .py
res = mutar_una_vez(
    "Core/Entities/Elementos/Simples/Bot/Candidatos/2026_11_06_001/seed.py",
    veces=50,               # ejecuta 50 mutaciones encadenadas
    intensidad=0.5,         # controla el peso por profundidad (0 = sin cambios)
    verificar=True,
    salida_py="Core/Entities/Elementos/Simples/Bot/Candidatos/2026_11_06_001/seed_2.py",  # opcional: ruta .py de salida
    salida_adn=None,        # opcional: ruta .adn.bin de salida
)
