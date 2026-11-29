"""Rendimientos simulados que responden a la lluvia real.

No hay rendimientos públicos por zona y campaña con el detalle que pide el método, así que se
simulan con una regla explícita (la misma de la demo web):

* rendimiento relativo ``respuesta(mm)``: 1 entre 650 y 900 mm de noviembre a marzo; por debajo
  de 650 mm cae linealmente (−1/520 por mm, piso 0,25); por encima de 900 mm cede despacio por
  exceso de agua, enfermedades y cosecha difícil (−1/1400 por mm, piso 0,7);
* rendimiento de la zona = 2,75 t/ha × factor de la zona × respuesta × ruido, con ruido normal
  multiplicativo de media 1 y desvío 0,06, y un mínimo de 0,4 t/ha;
* se registra como se anotaría: lluvia en mm enteros y rendimiento con dos decimales.

Como la respuesta verdadera se conoce, el ajuste del modelo **muestra el método, no un hallazgo**:
sirve para comprobar que el método recupera lo que se simuló.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

import numpy as np
import numpy.typing as npt

from acopio.config import RENDIMIENTO_BASE_T_HA, RENDIMIENTO_MINIMO_T_HA, RUIDO_RELATIVO, Zona

#: Respuesta verdadera, para comparar con lo que estima el modelo por tramos.
QUIEBRE_SECO_MM = 650.0
QUIEBRE_HUMEDO_MM = 900.0
CAIDA_SECA_MM = 520.0
CAIDA_HUMEDA_MM = 1400.0


def respuesta(mm: float) -> float:
    """Rendimiento relativo (0 a 1) según la lluvia de noviembre a marzo."""
    if mm < QUIEBRE_SECO_MM:
        return max(0.25, 1 - (QUIEBRE_SECO_MM - mm) / CAIDA_SECA_MM)
    if mm > QUIEBRE_HUMEDO_MM:
        return max(0.7, 1 - (mm - QUIEBRE_HUMEDO_MM) / CAIDA_HUMEDA_MM)
    return 1.0


@dataclass(frozen=True)
class ReglaSimulada:
    """La regla con que se simularon los rendimientos, con la misma interfaz que un ``Modelo``.

    Sin ruido: predice el rendimiento relativo (t/ha con factor 1) a partir de ``x`` en miles de
    mm. Sirve para comparar lo que dice el modelo estimado con lo que habría dicho la regla.
    """

    nombre: ClassVar[str] = "regla"
    titulo: ClassVar[str] = "Regla con que se simuló"
    n_parametros: ClassVar[int] = 0

    def predecir(self, x: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
        mm = np.atleast_1d(np.asarray(x, dtype=np.float64)) * 1000
        return np.array([RENDIMIENTO_BASE_T_HA * respuesta(float(v)) for v in mm])

    def parametros(self) -> dict[str, float]:
        return {}


@dataclass(frozen=True)
class Registro:
    """Una zona en una campaña, como quedaría anotada."""

    zona: str
    campana: int
    mm: int  # lluvia de noviembre a marzo, mm enteros
    t_ha: float  # rendimiento simulado, dos decimales
    factor: float

    @property
    def relativo(self) -> float:
        """Rendimiento llevado a la base de la región (t/ha con factor 1)."""
        return self.t_ha / self.factor


def simular_historia(
    zonas: tuple[Zona, ...],
    campanas: list[int],
    lluvia: dict[str, dict[int, float]],
    rng: np.random.Generator,
) -> list[Registro]:
    """Rendimiento simulado de cada zona en cada campaña (zona por zona, campaña por campaña)."""
    historia = []
    for zona in zonas:
        for campana in campanas:
            mm = lluvia[zona.nombre][campana]
            ruido = float(rng.normal(1, RUIDO_RELATIVO))
            t_ha = RENDIMIENTO_BASE_T_HA * zona.factor * respuesta(mm) * ruido
            historia.append(
                Registro(
                    zona=zona.nombre,
                    campana=campana,
                    mm=round(mm),
                    t_ha=round(max(t_ha, RENDIMIENTO_MINIMO_T_HA), 2),
                    factor=zona.factor,
                )
            )
    return historia
