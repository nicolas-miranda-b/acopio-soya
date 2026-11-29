"""De la lluvia a la planta: producción por zona, llegadas semanales, escenarios y capacidad.

* Rendimiento esperado de una zona = modelo(lluvia) × factor de la zona, recortado a
  [0,3; 3,4] t/ha relativas para no extrapolar fuera de lo razonable.
* Producción de la zona = ha × t/ha. Acopio de la planta = producción × participación.
* Llegada semanal = Σ_zonas acopio de la zona × curva de llegada de la zona.
* Escenarios seco, normal y lluvioso: campañas reales elegidas por la lluvia de las cinco zonas
  (la suma ordena igual que la media): la más seca, la mediana y la más lluviosa.
* Capacidad mínima: la menor recepción diaria con la que la peor cola no pasa de N días. La cola
  baja (o se queda igual) cuando sube la capacidad, así que se busca por bisección.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt

from acopio.cola import Cola, simular_cola
from acopio.config import LIMITES_RENDIMIENTO, Planta, Zona
from acopio.modelos import Modelo

Vector = npt.NDArray[np.float64]

NOMBRES_ESCENARIO = ("seco", "normal", "lluvioso")


def rendimiento_esperado(modelo: Modelo, mm: float, factor: float) -> float:
    """t/ha esperadas en una zona con ``mm`` de lluvia de noviembre a marzo."""
    relativo = float(modelo.predecir(np.array([mm / 1000]))[0])
    bajo, alto = LIMITES_RENDIMIENTO
    return min(alto, max(bajo, relativo)) * factor


@dataclass(frozen=True)
class Escenario:
    """Una campaña posible: lluvia por zona, cosecha, llegadas y cola en la planta."""

    nombre: str
    campana: int
    lluvia_pct: float
    lluvia_mm: dict[str, float]
    rendimiento_t_ha: dict[str, float]
    produccion_t: dict[str, float]
    acopio_t: dict[str, float]
    llegadas_zona: dict[str, Vector] = field(repr=False)
    cola: Cola = field(repr=False)

    @property
    def acopio_total(self) -> float:
        return float(sum(self.acopio_t.values()))

    @property
    def produccion_total(self) -> float:
        return float(sum(self.produccion_t.values()))


def pronosticar(
    *,
    nombre: str,
    campana: int,
    lluvia_campana: Mapping[str, float],
    modelo: Modelo,
    zonas: Sequence[Zona],
    planta: Planta,
    curvas: Mapping[str, Vector],
    lluvia_pct: float = 0.0,
    capacidad_dia: float | None = None,
) -> Escenario:
    """Pronóstico completo de una campaña con la lluvia movida ``lluvia_pct`` por ciento."""
    lluvia = {z.nombre: lluvia_campana[z.nombre] * (1 + lluvia_pct / 100) for z in zonas}
    rinde = {z.nombre: rendimiento_esperado(modelo, lluvia[z.nombre], z.factor) for z in zonas}
    produccion = {z.nombre: z.ha * rinde[z.nombre] for z in zonas}
    acopio = {nombre_z: t * planta.participacion for nombre_z, t in produccion.items()}
    llegadas_zona = {z.nombre: acopio[z.nombre] * curvas[z.nombre] for z in zonas}
    llegadas = np.sum(list(llegadas_zona.values()), axis=0)
    cola = simular_cola(
        llegadas,
        planta.recepcion_t_dia if capacidad_dia is None else capacidad_dia,
        planta.dias_semana,
    )
    return Escenario(
        nombre, campana, lluvia_pct, lluvia, rinde, produccion, acopio, llegadas_zona, cola
    )


def elegir_campanas(lluvia_total: Mapping[int, float]) -> dict[str, int]:
    """Campaña más seca, mediana y más lluviosa según la lluvia total de las zonas."""
    orden = sorted(lluvia_total, key=lambda campana: lluvia_total[campana])
    return {"seco": orden[0], "normal": orden[len(orden) // 2], "lluvioso": orden[-1]}


def capacidad_minima(
    llegadas: Vector, dias_semana: int, max_dias_cola: float, precision: float = 0.25
) -> int:
    """Menor recepción diaria (t/día, entera) con la que la cola no supera ``max_dias_cola``."""

    def cumple(capacidad: float) -> bool:
        return simular_cola(llegadas, capacidad, dias_semana).dias_cola <= max_dias_cola + 1e-9

    alto = max(float(np.max(llegadas)) / dias_semana, 1.0)  # con esto nunca hay cola
    bajo = 0.0
    while alto - bajo > precision:
        medio = (alto + bajo) / 2
        if cumple(medio):
            alto = medio
        else:
            bajo = medio
    entera = math.ceil(alto)
    while entera > 1 and cumple(entera - 1):  # por si la bisección quedó corta por redondeo
        entera -= 1
    return entera


@dataclass(frozen=True)
class FilaSensibilidad:
    escenario: str
    campana: int
    lluvia_pct: float
    capacidad_t_dia: float
    acopio_t: float
    semanas_sobre: int
    cola_max_t: float
    dias_cola: float
    cola_final_t: float
    camiones_dia_pico: float


def sensibilidad(
    *,
    campanas: Mapping[str, int],
    lluvia: Mapping[str, Mapping[int, float]],
    modelo: Modelo,
    zonas: Sequence[Zona],
    planta: Planta,
    curvas: Mapping[str, Vector],
    lluvia_pct: Sequence[float],
    capacidades: Sequence[float],
) -> list[FilaSensibilidad]:
    """Grilla lluvia × capacidad para cada escenario."""
    filas = []
    for nombre, campana in campanas.items():
        base = {z.nombre: lluvia[z.nombre][campana] for z in zonas}
        for pct in lluvia_pct:
            for capacidad in capacidades:
                e = pronosticar(
                    nombre=nombre,
                    campana=campana,
                    lluvia_campana=base,
                    modelo=modelo,
                    zonas=zonas,
                    planta=planta,
                    curvas=curvas,
                    lluvia_pct=pct,
                    capacidad_dia=capacidad,
                )
                pico = e.cola.semana_pico
                filas.append(
                    FilaSensibilidad(
                        escenario=nombre,
                        campana=campana,
                        lluvia_pct=float(pct),
                        capacidad_t_dia=float(capacidad),
                        acopio_t=e.acopio_total,
                        semanas_sobre=e.cola.semanas_sobre,
                        cola_max_t=e.cola.cola_max,
                        dias_cola=e.cola.dias_cola,
                        cola_final_t=e.cola.cola_final,
                        camiones_dia_pico=float(e.cola.camiones_dia(planta.camion_t)[pico]),
                    )
                )
    return filas
