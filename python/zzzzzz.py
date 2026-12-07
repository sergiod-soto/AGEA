from Core.Entities.Elementos.Simples.Bot.Funciones.mutador_adn import mutar_una_vez

# Acepta list[int], PackedDNA, ruta .adn.bin o ruta .py
res = mutar_una_vez(
    "Core/Entities/Elementos/Simples/Bot/Candidatos/2026_11_06_001/seed_asdf.py",
    modo="cromosomas",      # o "libre"
    intensidad=0.5,         # controla el alcance de esa única mutación (0 = sin cambios)
    prob_anadir=0.35,
    verificar=True,
    salida_py="Core/Entities/Elementos/Simples/Bot/Candidatos/2026_11_06_001/seed_asdf.py",         # opcional: ruta .py de salida
    salida_adn=None,        # opcional: ruta .adn.bin de salida
)

