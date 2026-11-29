"""Simulación semanal de la cola de recepción.

Cada semana la planta recibe como máximo su capacidad (t/día × días de recepción). Lo que llega y
no se recibe queda esperando (camiones en fila, grano en silos bolsa del productor o acopio
postergado) y pasa a la semana siguiente:

    disponible_s = cola_{s−1} + llegada_s
    recibido_s   = min(capacidad_semana, disponible_s)
    cola_s       = disponible_s − recibido_s

Así se conserva el grano: lo que llegó hasta la semana s es lo recibido hasta s más la cola de s.

Con ``max_dias_cola`` (lo usa el plan habitual de la red, ``red.py``), la cola tiene un tope de
``max_dias_cola × capacidad_dia``: lo que pasa de ahí no espera y queda **sin atender**
(se va a otra planta). Entonces lo que llegó es lo recibido más la cola más lo sin atender.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt

Vector = npt.NDArray[np.float64]

#: Por debajo de esto (toneladas) se considera que no hay cola; evita restos de redondeo.
TOLERANCIA_T = 1e-6


@dataclass(frozen=True)
class Cola:
    """La campaña semana a semana frente a la capacidad de recepción."""

    llegadas: Vector = field(repr=False)
    recibido: Vector = field(repr=False)
    cola: Vector = field(repr=False)  # al cierre de cada semana
    capacidad_dia: float
    dias_semana: int
    sin_atender: Vector = field(repr=False)  # lo que pasó del tope de cola (ceros sin tope)

    @property
    def capacidad_semana(self) -> float:
        return self.capacidad_dia * self.dias_semana

    @property
    def sobre_capacidad(self) -> npt.NDArray[np.bool_]:
        """Semanas en que llega más de lo que la planta puede recibir."""
        return self.llegadas > self.capacidad_semana + TOLERANCIA_T

    @property
    def semanas_sobre(self) -> int:
        return int(self.sobre_capacidad.sum())

    @property
    def semanas_con_cola(self) -> int:
        return int((self.cola > TOLERANCIA_T).sum())

    @property
    def cola_max(self) -> float:
        maximo = float(self.cola.max())
        return maximo if maximo > TOLERANCIA_T else 0.0

    @property
    def dias_cola(self) -> float:
        """La peor cola expresada en días de recepción: cuánto tarda en vaciarse a toda marcha."""
        return self.cola_max / self.capacidad_dia

    @property
    def cola_final(self) -> float:
        final = float(self.cola[-1])
        return final if final > TOLERANCIA_T else 0.0

    @property
    def semana_pico(self) -> int:
        """Índice (desde 0) de la semana con más llegadas."""
        return int(np.argmax(self.llegadas))

    def camiones_dia(self, camion_t: float) -> Vector:
        """Camiones que llegan por día de recepción en cada semana."""
        return np.asarray(self.llegadas / self.dias_semana / camion_t, dtype=np.float64)


def simular_cola(
    llegadas: Vector,
    capacidad_dia: float,
    dias_semana: int,
    *,
    max_dias_cola: float | None = None,
) -> Cola:
    """Recorre las semanas recibiendo hasta la capacidad y arrastrando lo que no entra.

    Con ``max_dias_cola``, lo que pasa de esa cola (en días de recepción) queda sin atender.
    """
    if capacidad_dia <= 0 or dias_semana <= 0:
        raise ValueError("la capacidad y los días de recepción tienen que ser positivos")
    if max_dias_cola is not None and max_dias_cola < 0:
        raise ValueError("la cola tolerada no puede ser negativa")
    llegadas = np.asarray(llegadas, dtype=np.float64)
    if (llegadas < 0).any():
        raise ValueError("no puede llegar una cantidad negativa")
    tope = capacidad_dia * dias_semana
    tope_cola = np.inf if max_dias_cola is None else max_dias_cola * capacidad_dia
    recibido = np.zeros_like(llegadas)
    cola = np.zeros_like(llegadas)
    sin_atender = np.zeros_like(llegadas)
    pendiente = 0.0
    for semana, llega in enumerate(llegadas):
        disponible = pendiente + float(llega)
        recibido[semana] = min(tope, disponible)
        pendiente = disponible - recibido[semana]
        sin_atender[semana] = max(0.0, pendiente - tope_cola)
        pendiente -= sin_atender[semana]
        cola[semana] = pendiente
    return Cola(llegadas, recibido, cola, float(capacidad_dia), int(dias_semana), sin_atender)
