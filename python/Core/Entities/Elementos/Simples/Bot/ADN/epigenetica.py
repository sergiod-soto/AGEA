# Core/Entities/Elementos/Simples/Bot/ADN/epigenetica.py

"""
Capa de epigenética para AGEA.

Responsabilidades:
- Gestionar canales epigenéticos regulables (0..NUM_CANALES-1) compartidos entre
  ADN de código, clústeres de la ANN y (opcionalmente) stats físicos.
- Gestionar moduladores epigenéticos específicos por stat físico.
- Aplicar inercia, coste energético por remodelación, biestabilidad (memoria
  celular) y desestabilización inducida por estrés.
- Gestionar cuarentena de bloques recién recibidos por infección (HGT).
- Soportar herencia atenuada (división somática vs. reprogramación germinal).

Sin dependencias del compilador ni de gRPC: diseñado para importarse de forma
gratuita y ligera dentro de cada bot compilado desde inyeccion.py.
"""

from __future__ import annotations

import random
from typing import Callable, Optional


# =============================================================================
# CONFIGURACIÓN GLOBAL (ampliable a futuro cambiando NUM_CANALES)
# =============================================================================

NUM_CANALES: int = 8

STATS_REGULABLES: tuple[str, ...] = (
    "tamanho",
    "grasa",
    "movilidad",
    "percepcion",
    "armadura",
    "metabolismo",
    "agresividad",
    "longevidad",
    "temperatura_optima",
)

# Umbrales con histéresis para evitar parpadeo ON/OFF en el borde
UMBRAL_ACTIVACION: float = 0.35
UMBRAL_SILENCIO: float = 0.20

# Dinámica de remodelación activa (herramientas del bot)
PASO_REMODELACION: float = 0.08
COSTE_REMODELACION: float = 1.0
COSTE_REPROGRAMACION: float = 6.0
MAX_CAMBIOS_POR_TICK: int = 4

# Dinámica pasiva por tick (biestabilidad + deriva + estrés)
COEF_BIESTABILIDAD: float = 0.04   # empuja hacia 0 o 1 (memoria celular)
COEF_DERIVA_BASAL: float = 0.002   # retorno muy lento hacia el estado basal
UMBRAL_ESTRES: float = 0.70        # a partir de aquí se desestabiliza metilación
FUERZA_ESTRES: float = 0.08        # empuje hacia 0.5 y ruido bajo estrés severo

# Herencia por defecto al dividirse
FIDELIDAD_SOMATICA: float = 0.88
FIDELIDAD_GERMINAL: float = 0.25
RUIDO_HERENCIA: float = 0.02


def _clamp(valor: float, minimo: float = 0.0, maximo: float = 1.0) -> float:
    if valor < minimo:
        return minimo
    if valor > maximo:
        return maximo
    return valor


class Epigenoma:
    """
    Estado epigenético de un bot.

    - Consultar estado (`activo`, `nivel`, `factor_stat`, `cluster_activo`) es gratis y O(1).
    - Modificar estado (`activar`, `silenciar`, `reprogramar`) tiene inercia,
      límite por tick y acumula coste energético (o llama al callback `consumir_energia`).
    """

    def __init__(
        self,
        num_canales: int = NUM_CANALES,
        marcas_iniciales: Optional[list[float]] = None,
        basales: Optional[list[float]] = None,
        stats_iniciales: Optional[dict[str, float]] = None,
        stats_basales: Optional[dict[str, float]] = None,
        cuarentena: Optional[dict[int, float]] = None,
        consumir_energia: Optional[Callable[[float], bool]] = None,
    ):
        self.num_canales: int = num_canales
        self._consumir_energia = consumir_energia

        self.basales: list[float] = (
            [_clamp(v) for v in basales[:num_canales]]
            if basales is not None
            else [0.5] * num_canales
        )
        if len(self.basales) < num_canales:
            self.basales.extend([0.5] * (num_canales - len(self.basales)))

        self.marcas: list[float] = (
            [_clamp(v) for v in marcas_iniciales[:num_canales]]
            if marcas_iniciales is not None
            else list(self.basales)
        )
        if len(self.marcas) < num_canales:
            self.marcas.extend(self.basales[len(self.marcas) :])

        self.stats_basales: dict[str, float] = {
            s: _clamp(stats_basales[s]) if stats_basales and s in stats_basales else 0.7
            for s in STATS_REGULABLES
        }
        self.stats_marcas: dict[str, float] = {
            s: _clamp(stats_iniciales[s])
            if stats_iniciales and s in stats_iniciales
            else self.stats_basales[s]
            for s in STATS_REGULABLES
        }

        # Bloques/fragmentos recién llegados por infección (HGT): id_bloque -> [0.0, 1.0]
        self.cuarentena: dict[int, float] = (
            {int(k): _clamp(v) for k, v in cuarentena.items()}
            if cuarentena is not None
            else {}
        )

        # Caché booleana rápida para `epi.activo(canal)`
        self._activos: list[bool] = [m >= UMBRAL_ACTIVACION for m in self.marcas]

        # Control metabólico y de inercia por tick
        self.coste_pendiente: float = 0.0
        self._cambios_tick: int = 0

    # =========================================================================
    # API DE LECTURA PARA EL BOT (GRATUITA, O(1), TOLERANTE A FALLOS)
    # =========================================================================

    def activo(self, canal: int) -> bool:
        """Indica si el canal epigenético está expresado (ON) o silenciado (OFF)."""
        if not isinstance(canal, int) or canal < 0 or canal >= self.num_canales:
            return False
        return self._activos[canal]

    def nivel(self, canal: int) -> float:
        """Devuelve el nivel continuo [0.0, 1.0] de expresión del canal."""
        if not isinstance(canal, int) or canal < 0 or canal >= self.num_canales:
            return 0.0
        return self.marcas[canal]

    def nivel_stat(self, stat: str) -> float:
        """Devuelve el nivel epigenético [0.0, 1.0] de un stat físico."""
        return self.stats_marcas.get(stat, 0.0)

    # =========================================================================
    # API DE ESCRITURA / HERRAMIENTAS DEL BOT (CON COSTE E INERCIA)
    # =========================================================================

    def _pagar_remodelacion(self, coste: float) -> bool:
        if self._cambios_tick >= MAX_CAMBIOS_POR_TICK:
            return False
        if self._consumir_energia is not None:
            if not self._consumir_energia(coste):
                return False
        self.coste_pendiente += coste
        self._cambios_tick += 1
        return True

    def _actualizar_activo(self, canal: int) -> None:
        val = self.marcas[canal]
        if self._activos[canal]:
            if val <= UMBRAL_SILENCIO:
                self._activos[canal] = False
        else:
            if val >= UMBRAL_ACTIVACION:
                self._activos[canal] = True

    def activar(self, canal: int, intensidad: float = 1.0) -> bool:
        """Empuja un canal hacia la expresión (1.0) con inercia y coste energético."""
        if not isinstance(canal, int) or canal < 0 or canal >= self.num_canales:
            return False
        factor = _clamp(float(intensidad), 0.1, 1.0)
        if not self._pagar_remodelacion(COSTE_REMODELACION * factor):
            return False
        self.marcas[canal] = _clamp(self.marcas[canal] + PASO_REMODELACION * factor)
        self._actualizar_activo(canal)
        return True

    def silenciar(self, canal: int, intensidad: float = 1.0) -> bool:
        """Empuja un canal hacia el silenciamiento (0.0) con inercia y coste energético."""
        if not isinstance(canal, int) or canal < 0 or canal >= self.num_canales:
            return False
        factor = _clamp(float(intensidad), 0.1, 1.0)
        if not self._pagar_remodelacion(COSTE_REMODELACION * factor):
            return False
        self.marcas[canal] = _clamp(self.marcas[canal] - PASO_REMODELACION * factor)
        self._actualizar_activo(canal)
        return True

    def activar_stat(self, stat: str, intensidad: float = 1.0) -> bool:
        """Aumenta la expresión epigenética de un stat físico."""
        if stat not in self.stats_marcas:
            return False
        factor = _clamp(float(intensidad), 0.1, 1.0)
        if not self._pagar_remodelacion(COSTE_REMODELACION * factor):
            return False
        self.stats_marcas[stat] = _clamp(
            self.stats_marcas[stat] + PASO_REMODELACION * factor
        )
        return True

    def silenciar_stat(self, stat: str, intensidad: float = 1.0) -> bool:
        """Atenúa la expresión epigenética de un stat físico para ahorrar energía."""
        if stat not in self.stats_marcas:
            return False
        factor = _clamp(float(intensidad), 0.1, 1.0)
        if not self._pagar_remodelacion(COSTE_REMODELACION * factor):
            return False
        self.stats_marcas[stat] = _clamp(
            self.stats_marcas[stat] - PASO_REMODELACION * factor
        )
        return True

    def reprogramar(self, fuerza: float = 0.8) -> bool:
        """
        Devuelve el epigenoma hacia el estado basal (vuelta a célula madre / totipotencia).
        Tiene un coste energético elevado.
        """
        f = _clamp(float(fuerza), 0.1, 1.0)
        if not self._pagar_remodelacion(COSTE_REPROGRAMACION * f):
            return False
        for i in range(self.num_canales):
            self.marcas[i] = _clamp(
                (1.0 - f) * self.marcas[i] + f * self.basales[i]
            )
            self._actualizar_activo(i)
        for s in self.stats_marcas:
            self.stats_marcas[s] = _clamp(
                (1.0 - f) * self.stats_marcas[s] + f * self.stats_basales[s]
            )
        return True

    # =========================================================================
    # ACOPLAMIENTO CON ANN Y STATS FÍSICOS (USO DEL MOTOR DEL BOT)
    # =========================================================================

    def cluster_activo(self, canal: int) -> bool:
        """Indica si el clúster neuronal asociado a `canal` debe evaluarse y pagar coste."""
        return self.activo(canal)

    def canales_activos(self) -> tuple[int, ...]:
        """Devuelve los índices de los canales actualmente expresados (ON)."""
        return tuple(i for i, on in enumerate(self._activos) if on)

    def ratio_canales_activos(self) -> float:
        """Proporción de canales activos en [0.0, 1.0] (útil para medir especialización)."""
        if self.num_canales <= 0:
            return 0.0
        return sum(1 for on in self._activos if on) / self.num_canales

    def coste_neuronal_activo(self, costes_por_canal: dict[int, float]) -> float:
        """
        Calcula el coste metabólico por tick de la ANN sumando solo los clústeres
        activos. Los clústeres silenciados epigenéticamente pagan 0.
        """
        return sum(
            coste
            for canal, coste in costes_por_canal.items()
            if self.cluster_activo(canal)
        )

    def factor_plasticidad(self, canal: int, minimo: float = 0.1) -> float:
        """Modulador de la tasa de aprendizaje Hebbiana (eta) para un clúster neuronal."""
        if not self.activo(canal):
            return 0.0
        return minimo + (1.0 - minimo) * self.marcas[canal]

    def factor_stat(self, stat: str, minimo: float = 0.3) -> float:
        """
        Factor multiplicativo [minimo, 1.0] para modular un stat físico a partir
        de su valor genético base.
        """
        if stat not in self.stats_marcas:
            return 1.0
        return minimo + (1.0 - minimo) * self.stats_marcas[stat]

    # =========================================================================
    # INFECCIÓN / TRANSFERENCIA GÉNICA HORIZONTAL (HGT) Y CUARENTENA
    # =========================================================================

    def registrar_cuarentena(
        self, id_bloque: int, defensa_inmune: float = 0.85
    ) -> float:
        """
        Registra un bloque recién inyectado por HGT con una activación inicial
        inversa a la defensa epigenética del receptor.
        """
        marca_inicial = _clamp(1.0 - _clamp(defensa_inmune))
        self.cuarentena[int(id_bloque)] = marca_inicial
        return marca_inicial

    def bloque_hgt_activo(self, id_bloque: int) -> bool:
        """
        Devuelve False si el bloque foráneo sigue silenciado en cuarentena;
        True si no está en cuarentena o si se ha desmetilado por encima del umbral.
        """
        marca = self.cuarentena.get(int(id_bloque))
        if marca is None:
            return True
        return marca >= UMBRAL_ACTIVACION

    def liberar_cuarentena(self, id_bloque: int) -> None:
        """Elimina un bloque de la lista de cuarentena (integración completa)."""
        self.cuarentena.pop(int(id_bloque), None)

    # =========================================================================
    # DINÁMICA PERIÓDICA (LLAMAR CADA K TICKS DESDE EL BUCLE DEL BOT)
    # =========================================================================

    def tick(self, nivel_estres: float = 0.0) -> float:
        """
        Actualiza la dinámica pasiva del epigenoma:
        1. Biestabilidad (estabiliza roles celulares cerca de 0 o 1).
        2. Deriva muy lenta hacia el estado basal.
        3. Desmetilación por estrés severo (puede despertar canales y HGT dormidos).

        Devuelve la energía acumulada en remodelaciones desde el último tick
        y la resetea a 0.
        """
        estres = _clamp(float(nivel_estres))
        exceso_estres = (
            (estres - UMBRAL_ESTRES) / (1.0 - UMBRAL_ESTRES)
            if estres > UMBRAL_ESTRES
            else 0.0
        )

        # 1. Canales principales (código + ANN)
        for i in range(self.num_canales):
            m = self.marcas[i]
            # Pozo doble: empuja >0.5 hacia 1 y <0.5 hacia 0
            biestable = COEF_BIESTABILIDAD * m * (1.0 - m) * (m - 0.5)
            deriva = -COEF_DERIVA_BASAL * (m - self.basales[i])
            delta_estres = 0.0
            if exceso_estres > 0.0:
                empuje = FUERZA_ESTRES * exceso_estres * (0.5 - m)
                ruido = random.uniform(-1.0, 1.0) * (FUERZA_ESTRES * 0.5 * exceso_estres)
                delta_estres = empuje + ruido

            self.marcas[i] = _clamp(m + biestable + deriva + delta_estres)
            self._actualizar_activo(i)

        # 2. Stats físicos (deriva suave + estrés)
        for s, m in self.stats_marcas.items():
            deriva = -COEF_DERIVA_BASAL * (m - self.stats_basales[s])
            delta_estres = 0.0
            if exceso_estres > 0.0:
                delta_estres = random.uniform(-1.0, 1.0) * (
                    FUERZA_ESTRES * 0.25 * exceso_estres
                )
            self.stats_marcas[s] = _clamp(m + deriva + delta_estres)

        # 3. Cuarentena HGT: bajo estrés severo la metilación defensiva cede
        if exceso_estres > 0.0 and self.cuarentena:
            for id_bloque, m in self.cuarentena.items():
                desmetilacion = FUERZA_ESTRES * exceso_estres * (0.6 - m)
                ruido = random.uniform(-0.5, 1.0) * (FUERZA_ESTRES * 0.5 * exceso_estres)
                self.cuarentena[id_bloque] = _clamp(m + desmetilacion + ruido)

        coste = self.coste_pendiente
        self.coste_pendiente = 0.0
        self._cambios_tick = 0
        return coste

    # =========================================================================
    # HERENCIA Y SERIALIZACIÓN
    # =========================================================================

    def heredar(
        self,
        reprogramar_germinal: bool = False,
        fidelidad: Optional[float] = None,
        ruido: float = RUIDO_HERENCIA,
    ) -> dict:
        """
        Genera el estado epigenético inicial para una célula hija.
        - `reprogramar_germinal=False`: mitosis somática (mantiene identidad celular).
        - `reprogramar_germinal=True`: reprogramación germinal/sexual (vuelve cerca del basal).
        """
        lam = (
            _clamp(fidelidad)
            if fidelidad is not None
            else (FIDELIDAD_GERMINAL if reprogramar_germinal else FIDELIDAD_SOMATICA)
        )

        marcas_hija = [
            _clamp(
                lam * self.marcas[i]
                + (1.0 - lam) * self.basales[i]
                + random.uniform(-ruido, ruido)
            )
            for i in range(self.num_canales)
        ]
        stats_hija = {
            s: _clamp(
                lam * self.stats_marcas[s]
                + (1.0 - lam) * self.stats_basales[s]
                + random.uniform(-ruido, ruido)
            )
            for s in STATS_REGULABLES
        }
        cuarentena_hija = {
            k: _clamp(v + random.uniform(-ruido, ruido))
            for k, v in self.cuarentena.items()
        }

        return {
            "num_canales": self.num_canales,
            "marcas": marcas_hija,
            "basales": list(self.basales),
            "stats_marcas": stats_hija,
            "stats_basales": dict(self.stats_basales),
            "cuarentena": cuarentena_hija,
        }

    def serializar(self) -> dict:
        """Devuelve una copia serializable del estado epigenético actual."""
        return {
            "num_canales": self.num_canales,
            "marcas": list(self.marcas),
            "basales": list(self.basales),
            "stats_marcas": dict(self.stats_marcas),
            "stats_basales": dict(self.stats_basales),
            "cuarentena": dict(self.cuarentena),
        }

    @classmethod
    def desde_estado(
        cls,
        estado: dict,
        consumir_energia: Optional[Callable[[float], bool]] = None,
    ) -> "Epigenoma":
        """Reconstruye un Epigenoma a partir de un estado serializado o heredado."""
        return cls(
            num_canales=estado.get("num_canales", NUM_CANALES),
            marcas_iniciales=estado.get("marcas"),
            basales=estado.get("basales"),
            stats_iniciales=estado.get("stats_marcas"),
            stats_basales=estado.get("stats_basales"),
            cuarentena=estado.get("cuarentena"),
            consumir_energia=consumir_energia,
        )

    def __repr__(self) -> str:
        activos = "".join("1" if a else "0" for a in self._activos)
        return f"Epigenoma(canales={self.num_canales}, activos={activos}, hgt={len(self.cuarentena)})"
