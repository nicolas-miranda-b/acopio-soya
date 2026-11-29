"""La decisión probada fuera de muestra: cada campaña decidida sin ella.

La decisión del caso se toma con las 23 campañas y se evalúa con esas mismas campañas, cada una
con su cosecha **pronosticada**: es un desempeño dentro de muestra, que no dice qué pasaría en una
campaña nueva. Aquí, para cada campaña:

1. el modelo de rendimiento (la familia que eligió la validación) se ajusta sin ella;
2. con ese modelo se pronostican las otras 22 y se decide el silo y los turnos con ellas, peso
   igual, como en el caso;
3. la campaña se opera con lo que **de verdad** cosechó: el rendimiento simulado, con su ruido
   del 6 %, no el pronosticado. Se comparan el habitual, el robusto (con lo que se habría
   contratado sin ella) y el perfecto (sabiendo el año).

No es una prueba en el tiempo: para decidir una campaña se usan también las que vinieron
después. Con 23 campañas, dejar una fuera es lo que permite probar en las 23.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np
import numpy.typing as npt

from acopio.config import Planta, Zona
from acopio.modelos import Ajustador
from acopio.pronostico import pronosticar
from acopio.red import (
    FilaFuera,
    PruebaFuera,
    Red,
    contratar,
    costo,
    matriz_cosecha,
    operar,
    plan_habitual,
    plan_perfecto,
)
from acopio.simulacion import Registro

Vector = npt.NDArray[np.float64]


def cosecha_simulada(
    historia: Sequence[Registro],
    campana: int,
    zonas: Sequence[Zona],
    planta: Planta,
    curvas: Mapping[str, Vector],
) -> Vector:
    """Zona × semana con el rendimiento simulado de la campaña: lo que de verdad llegó."""
    t_ha = {r.zona: r.t_ha for r in historia if r.campana == campana}
    return np.array(
        [z.ha * t_ha[z.nombre] * planta.participacion * curvas[z.nombre] for z in zonas],
        dtype=np.float64,
    )


def decidir_sin(
    campana: int,
    *,
    ajustador: Ajustador,
    x: Vector,
    y: Vector,
    grupos: npt.NDArray[np.int_],
    red: Red,
    zonas: Sequence[Zona],
    planta: Planta,
    curvas: Mapping[str, Vector],
    lluvia: Mapping[str, Mapping[int, float]],
    campanas: Sequence[int],
) -> tuple[Vector, Vector, float]:
    """Silo y turnos decididos sin ``campana``, y el acopio que le pronosticaba ese modelo."""
    modelo = ajustador(x[grupos != campana], y[grupos != campana])
    nombres = [z.nombre for z in zonas]

    def llegadas(c: int) -> tuple[Vector, float]:
        e = pronosticar(
            nombre=str(c),
            campana=c,
            lluvia_campana={z: lluvia[z][c] for z in nombres},
            modelo=modelo,
            zonas=zonas,
            planta=planta,
            curvas=curvas,
        )
        return matriz_cosecha(e.llegadas_zona, nombres), e.acopio_total

    otras = [llegadas(c)[0] for c in campanas if c != campana]
    contrato = contratar(red, otras, [1 / len(otras)] * len(otras))
    return contrato.silo, contrato.turnos, llegadas(campana)[1]


def probar_fuera(
    *,
    ajustador: Ajustador,
    x: Vector,
    y: Vector,
    grupos: npt.NDArray[np.int_],
    historia: Sequence[Registro],
    red: Red,
    zonas: Sequence[Zona],
    planta: Planta,
    curvas: Mapping[str, Vector],
    lluvia: Mapping[str, Mapping[int, float]],
    campanas: Sequence[int],
) -> PruebaFuera:
    """Cada campaña decidida sin ella y operada con su cosecha simulada."""
    filas = []
    for campana in campanas:
        silo, turnos, pronosticado = decidir_sin(
            campana,
            ajustador=ajustador,
            x=x,
            y=y,
            grupos=grupos,
            red=red,
            zonas=zonas,
            planta=planta,
            curvas=curvas,
            lluvia=lluvia,
            campanas=campanas,
        )
        real = cosecha_simulada(historia, campana, zonas, planta, curvas)
        planes = {
            "habitual": plan_habitual(red, real),
            "robusto": operar(red, real, silo, turnos),
            "perfecto": plan_perfecto(red, real),
        }
        filas.append(
            FilaFuera(
                campana=campana,
                acopio_t=float(real.sum()),
                pronosticado_t=pronosticado,
                silo_t=float(silo.sum()),
                turnos=float(turnos.sum()),
                costo={p: costo(plan, red).total for p, plan in planes.items()},
                sin_atender={p: plan.total_sin_atender for p, plan in planes.items()},
            )
        )
    return PruebaFuera(filas)
