"""Todo el cálculo en un solo lugar: de ``lluvia_scz.json`` al resultado que escriben las salidas.

Es determinista: la única fuente de azar es el ruido de los rendimientos simulados, con semilla
fija. Los programas de la red (``red.py``) se resuelven con HiGHS hasta el óptimo y, cuando hay
varios óptimos, con un desempate explícito (el que menos grano deja esperando y, si aún empatan,
el orden de la lista), así que la solución no depende de cuál encuentra primero el solver. Correrlo dos veces da lo mismo.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
import numpy.typing as npt

from acopio.config import (
    ACOPIO_TERCEROS,
    CAPACIDADES_T_DIA,
    DIAS_COLA_OBJETIVO,
    LLUVIA_PCT,
    PLANTA,
    PRIMERA_CAMPANA,
    SEMILLA_ACOPIO,
    SUPUESTOS_RED,
    ULTIMA_CAMPANA,
    ZONAS,
    AcopioTerceros,
    Planta,
    SupuestosRed,
    Zona,
)
from acopio.llegada import curva_zona
from acopio.lluvia import campanas_completas, lluvia_campana
from acopio.modelos import AJUSTADORES, Validacion, elegir, validar
from acopio.nasa_power import FUENTE, cargar_lluvia
from acopio.pronostico import (
    Escenario,
    FilaSensibilidad,
    capacidad_minima,
    elegir_campanas,
    pronosticar,
    sensibilidad,
)
from acopio.prueba_fuera import probar_fuera
from acopio.red import ResultadoRed, calcular_red
from acopio.simulacion import Registro, ReglaSimulada, simular_historia

Vector = npt.NDArray[np.float64]


@dataclass(frozen=True)
class Resultado:
    """Lo que sale del cálculo; las salidas solo lo dan formato."""

    fuente: str
    zonas: tuple[Zona, ...]
    planta: Planta
    campanas: list[int]
    lluvia: dict[str, dict[int, float]]  # zona -> campaña -> mm de nov a mar
    mensual: dict[str, dict[str, float]] = field(repr=False)
    historia: list[Registro] = field(repr=False)
    validaciones: dict[str, Validacion] = field(repr=False)
    elegido: Validacion = field(repr=False)
    motivo: str = ""
    curvas: dict[str, Vector] = field(default_factory=dict, repr=False)
    campanas_escenario: dict[str, int] = field(default_factory=dict)
    escenarios: dict[str, Escenario] = field(default_factory=dict, repr=False)
    sensibilidad: list[FilaSensibilidad] = field(default_factory=list, repr=False)
    capacidad_minima: dict[str, dict[float, int]] = field(default_factory=dict)
    #: Acopio de cada escenario según el cambio de lluvia, con la regla con que se simuló (para
    #: separar lo que dice la lluvia de lo que agrega el modelo estimado).
    acopio_regla: dict[str, dict[float, float]] = field(default_factory=dict)
    red: ResultadoRed | None = field(default=None, repr=False)

    @property
    def red_calculada(self) -> ResultadoRed:
        """La red de acopio; ``calcular`` siempre la calcula."""
        if self.red is None:
            raise ValueError("este resultado no tiene la red de acopio calculada")
        return self.red

    def lluvia_total(self, campana: int) -> float:
        return float(sum(self.lluvia[z.nombre][campana] for z in self.zonas))


def datos_modelo(
    historia: list[Registro],
) -> tuple[Vector, Vector, npt.NDArray[np.int_]]:
    """``x`` (miles de mm), ``y`` (t/ha relativas) y la campaña de cada fila."""
    x = np.array([r.mm for r in historia], dtype=np.float64) / 1000
    y = np.array([r.relativo for r in historia], dtype=np.float64)
    grupos = np.array([r.campana for r in historia], dtype=np.int_)
    return x, y, grupos


def calcular(
    archivo_lluvia: Path,
    *,
    zonas: tuple[Zona, ...] = ZONAS,
    planta: Planta = PLANTA,
    terceros: AcopioTerceros = ACOPIO_TERCEROS,
    supuestos_red: SupuestosRed = SUPUESTOS_RED,
    semilla: int = SEMILLA_ACOPIO,
) -> Resultado:
    """Corre el método completo."""
    mensual = cargar_lluvia(archivo_lluvia)
    disponibles = campanas_completas(mensual)
    campanas = [c for c in range(PRIMERA_CAMPANA, ULTIMA_CAMPANA + 1) if c in disponibles]
    lluvia = {z.nombre: {c: lluvia_campana(mensual[z.nombre], c) for c in campanas} for z in zonas}

    historia = simular_historia(zonas, campanas, lluvia, np.random.default_rng(semilla))
    x, y, grupos = datos_modelo(historia)
    validaciones = {nombre: validar(f, x, y, grupos) for nombre, f in AJUSTADORES.items()}
    elegido, motivo = elegir(list(validaciones.values()))

    curvas = {z.nombre: curva_zona(z.atraso) for z in zonas}
    totales = {c: sum(lluvia[z.nombre][c] for z in zonas) for c in campanas}
    elegidas = elegir_campanas(totales)
    escenarios = {
        nombre: pronosticar(
            nombre=nombre,
            campana=campana,
            lluvia_campana={z.nombre: lluvia[z.nombre][campana] for z in zonas},
            modelo=elegido.modelo,
            zonas=zonas,
            planta=planta,
            curvas=curvas,
        )
        for nombre, campana in elegidas.items()
    }
    grilla = sensibilidad(
        campanas=elegidas,
        lluvia=lluvia,
        modelo=elegido.modelo,
        zonas=zonas,
        planta=planta,
        curvas=curvas,
        lluvia_pct=LLUVIA_PCT,
        capacidades=CAPACIDADES_T_DIA,
    )
    minima = {
        nombre: {
            dias: capacidad_minima(e.cola.llegadas, planta.dias_semana, dias)
            for dias in DIAS_COLA_OBJETIVO
        }
        for nombre, e in escenarios.items()
    }
    regla = ReglaSimulada()
    acopio_regla = {
        nombre: {
            float(pct): pronosticar(
                nombre=nombre,
                campana=campana,
                lluvia_campana={z.nombre: lluvia[z.nombre][campana] for z in zonas},
                modelo=regla,
                zonas=zonas,
                planta=planta,
                curvas=curvas,
                lluvia_pct=pct,
            ).acopio_total
            for pct in LLUVIA_PCT
        }
        for nombre, campana in elegidas.items()
    }
    red = calcular_red(
        zonas=zonas,
        planta=planta,
        terceros=terceros,
        supuestos=supuestos_red,
        escenarios=escenarios,
        campanas=campanas,
        lluvia=lluvia,
        modelo=elegido.modelo,
        curvas=curvas,
    )
    fuera = probar_fuera(
        ajustador=AJUSTADORES[elegido.nombre],
        x=x,
        y=y,
        grupos=grupos,
        historia=historia,
        red=red.red,
        zonas=zonas,
        planta=planta,
        curvas=curvas,
        lluvia=lluvia,
        campanas=campanas,
    )
    red = replace(red, fuera=fuera)
    return Resultado(
        fuente=FUENTE,
        zonas=zonas,
        planta=planta,
        campanas=campanas,
        lluvia=lluvia,
        mensual=mensual,
        historia=historia,
        validaciones=validaciones,
        elegido=elegido,
        motivo=motivo,
        curvas=curvas,
        campanas_escenario=elegidas,
        escenarios=escenarios,
        sensibilidad=grilla,
        capacidad_minima=minima,
        acopio_regla=acopio_regla,
        red=red,
    )
