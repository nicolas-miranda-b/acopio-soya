"""Todo el cálculo en un solo lugar: de ``lluvia_scz.json`` al resultado que escriben las salidas.

Es determinista: la única fuente de azar es el ruido de los rendimientos simulados, con semilla
fija. Los programas de la red (``red.py``) se resuelven con HiGHS hasta el óptimo y, cuando hay
varios óptimos, con un desempate explícito (el que menos grano deja esperando y, si aún empatan,
el orden de la lista), así que la solución no depende de cuál encuentra primero el solver.
Correrlo dos veces da lo mismo.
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
    SUPUESTOS_CAMIONES,
    SUPUESTOS_RED,
    ULTIMA_CAMPANA,
    ZONAS,
    AcopioTerceros,
    Planta,
    SupuestosCamiones,
    SupuestosRed,
    Zona,
)
from acopio.hora_a_hora import (
    Evaluacion,
    FilaHoraria,
    Lote,
    RevisionHoraria,
    evaluar_lotes,
    margen,
    red_con_cola,
    revisar,
    sensibilidad_horaria,
)
from acopio.llegada import curva_zona
from acopio.lluvia import campanas_completas, lluvia_campana
from acopio.modelos import AJUSTADORES, Validacion, elegir, validar
from acopio.nasa_power import FUENTE, cargar_lluvia
from acopio.oni import obtener as obtener_oni
from acopio.oni import por_campana as oni_por_campana
from acopio.probabilistico import Probabilistico, pronosticar_probabilistico
from acopio.pronostico import (
    Escenario,
    FilaSensibilidad,
    capacidad_minima,
    elegir_campanas,
    pronosticar,
    sensibilidad,
)
from acopio.prueba_fuera import probar_fuera
from acopio.red import FilaFuera, PruebaFuera, Red, ResultadoRed, calcular_red, curva_turnos
from acopio.simulacion import Registro, ReglaSimulada, simular_historia

Vector = npt.NDArray[np.float64]

#: La curva de costo según los turnos reservados va de 0 a este número.
HASTA_TURNOS = 16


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
    #: Pronóstico probabilístico de cada campaña dejada fuera (``probabilistico.py``).
    probabilistico: Probabilistico | None = field(default=None, repr=False)
    #: El índice de El Niño (ASO del año anterior) de cada campaña, si está el archivo de la NOAA.
    oni: dict[int, float] = field(default_factory=dict)
    #: Costo medio por campaña (modelo semanal) según cuántos turnos se reservan.
    curva_turnos: dict[int, float] = field(default_factory=dict)
    #: La decisión revisada hora por hora (``hora_a_hora.py``).
    horaria: RevisionHoraria | None = field(default=None, repr=False)
    #: Fuera de muestra, hora por hora: habitual, robusto y revisado (``hora_a_hora.Evaluacion``).
    fuera_horaria: dict[str, Evaluacion] = field(default_factory=dict, repr=False)
    #: La red con la cola tolerada de la regla elegida (para dibujar su plan semana a semana).
    red_revisada: Red | None = field(default=None, repr=False)
    #: La revisión repetida con otros supuestos de llegada de los camiones.
    sensibilidad_horaria: list[FilaHoraria] = field(default_factory=list, repr=False)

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
    supuestos_camiones: SupuestosCamiones = SUPUESTOS_CAMIONES,
    semilla: int = SEMILLA_ACOPIO,
    archivo_oni: Path | None = None,
) -> Resultado:
    """Corre el método completo.

    El índice de El Niño se lee de ``archivo_oni`` (por defecto ``noaa/oni.ascii.txt`` junto al
    archivo de lluvia); si no está, el pronóstico probabilístico se hace sin él.
    """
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
    ruta_oni = (
        archivo_lluvia.parent / "noaa" / "oni.ascii.txt" if archivo_oni is None else archivo_oni
    )
    oni = oni_por_campana(obtener_oni(ruta_oni), campanas) if ruta_oni.exists() else {}
    probabilistico = pronosticar_probabilistico(
        ajustador=AJUSTADORES[elegido.nombre],
        x=x,
        y=y,
        grupos=grupos,
        historia=historia,
        zonas=zonas,
        planta=planta,
        curvas=curvas,
        lluvia=lluvia,
        mensual=mensual,
        campanas=campanas,
        oni=oni or None,
    )
    cosechas = {int(c): p.cosecha for c, p in red.robusto.planes.items()}
    curva = curva_turnos(red.red, list(cosechas.values()), HASTA_TURNOS)
    horaria = revisar(
        zonas=zonas,
        planta=planta,
        terceros=terceros,
        supuestos=supuestos_red,
        s=supuestos_camiones,
        cosechas=cosechas,
        robusto={int(c): p for c, p in red.robusto.planes.items()},
        silo_caso=red.robusto.silo,
        turnos_caso=red.robusto.turnos,
        campana_mostrada=elegidas["normal"],
    )
    red_revisada = red_con_cola(zonas, planta, terceros, supuestos_red, horaria.elegida)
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
        mensual=mensual,
        red_revisada=red_revisada,
    )
    red = replace(red, fuera=fuera)
    fuera_horaria = evaluar_fuera_horaria(fuera, red.red, red_revisada, supuestos_camiones)
    sensibilidad_camiones = sensibilidad_horaria(horaria, lotes_fuera(fuera, red.red, red_revisada))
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
        probabilistico=probabilistico,
        oni=oni,
        curva_turnos=curva,
        horaria=horaria,
        fuera_horaria=fuera_horaria,
        red_revisada=red_revisada,
        sensibilidad_horaria=sensibilidad_camiones,
    )


def _turnos(f: FilaFuera) -> Vector:
    if f.turnos_semana is None:
        raise ValueError(f"la campaña {f.campana} no guardó los turnos de su decisión")
    return f.turnos_semana


def lotes_fuera(fuera: PruebaFuera, red: Red, red_revisada: Red) -> dict[str, Lote]:
    """Las campañas dejadas fuera, listas para la simulación: habitual, robusto y revisado."""
    filas = fuera.filas
    campanas = [f.campana for f in filas]
    lotes = {
        "habitual": Lote(
            margen_bs_t=margen(red),
            campanas=campanas,
            llegadas=[f.llegada_planta["habitual"] for f in filas],
            turnos=[np.zeros_like(f.llegada_planta["habitual"]) for f in filas],
            costo_semanal=[f.costo["habitual"] for f in filas],
            sin_atender_semanal=[f.sin_atender["habitual"] for f in filas],
            habitual=True,
        ),
        "robusto": Lote(
            margen_bs_t=margen(red),
            campanas=campanas,
            llegadas=[f.llegada_planta["robusto"] for f in filas],
            turnos=[_turnos(f) for f in filas],
            costo_semanal=[f.costo["robusto"] for f in filas],
            sin_atender_semanal=[f.sin_atender["robusto"] for f in filas],
        ),
    }
    if all("revisado" in f.alternativas for f in filas):
        alt = [f.alternativas["revisado"] for f in filas]
        lotes["revisado"] = Lote(
            margen_bs_t=margen(red_revisada),
            campanas=campanas,
            llegadas=[a.llegada_planta for a in alt],
            turnos=[a.turnos for a in alt],
            costo_semanal=[a.costo for a in alt],
            sin_atender_semanal=[a.sin_atender for a in alt],
        )
    return lotes


def evaluar_fuera_horaria(
    fuera: PruebaFuera, red: Red, red_revisada: Red, s: SupuestosCamiones
) -> dict[str, Evaluacion]:
    """Las campañas dejadas fuera, hora por hora: habitual, robusto (el caso) y revisado."""
    return evaluar_lotes(
        lotes_fuera(fuera, red, red_revisada), replace(s, replicas=s.replicas_evaluacion)
    )
