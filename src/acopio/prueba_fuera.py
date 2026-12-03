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

Con los mismos pliegues se prueban dos decisiones más (``Alternativa``):

* **enero**: la misma decisión, pero tomada en enero, cuando ya llovieron noviembre y diciembre
  de la campaña. Las otras 22 aportan solo su lluvia de enero a marzo, que se suma a la conocida
  (el ensamble ``enero`` de ``probabilistico.py``, sin el error del modelo, igual que la decisión
  del caso). La diferencia con la decisión de octubre es lo que vale poder contratar más tarde.
* **revisado**: la regla que eligió la revisión hora por hora (``hora_a_hora.py``), con su cola
  tolerada, decidida sin la campaña.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from functools import partial
from typing import Any

import numpy as np
import numpy.typing as npt

from acopio.config import Planta, Zona
from acopio.lluvia import MESES_ENERO, MESES_LLENADO, lluvia_meses
from acopio.modelos import Ajustador
from acopio.pronostico import pronosticar
from acopio.red import (
    Alternativa,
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
    lluvia_otras: Mapping[str, Mapping[int, float]] | None = None,
) -> tuple[Vector, Vector, float]:
    """Silo y turnos decididos sin ``campana``, y el acopio que le pronosticaba ese modelo.

    ``lluvia_otras`` es la lluvia con que se pronostican las otras campañas para decidir (por
    defecto, la de cada una; en enero, la conocida de ``campana`` más la de enero a marzo de cada
    otra). El acopio pronosticado es siempre el de ``campana`` con su lluvia entera.
    """
    modelo = ajustador(x[grupos != campana], y[grupos != campana])
    nombres = [z.nombre for z in zonas]
    para_decidir = lluvia if lluvia_otras is None else lluvia_otras

    def llegadas(c: int, fuente: Mapping[str, Mapping[int, float]]) -> tuple[Vector, float]:
        e = pronosticar(
            nombre=str(c),
            campana=c,
            lluvia_campana={z: fuente[z][c] for z in nombres},
            modelo=modelo,
            zonas=zonas,
            planta=planta,
            curvas=curvas,
        )
        return matriz_cosecha(e.llegadas_zona, nombres), e.acopio_total

    otras = [llegadas(c, para_decidir)[0] for c in campanas if c != campana]
    contrato = contratar(red, otras, [1 / len(otras)] * len(otras))
    return contrato.silo, contrato.turnos, llegadas(campana, lluvia)[1]


def lluvia_en_enero(
    mensual: Mapping[str, Mapping[str, float]], campana: int, campanas: Sequence[int]
) -> dict[str, dict[int, float]]:
    """Zona -> campaña -> mm: noviembre y diciembre de ``campana`` y enero a marzo de cada otra."""
    return {
        z: {
            c: lluvia_meses(meses, campana, MESES_ENERO) + lluvia_meses(meses, c, MESES_LLENADO)
            for c in campanas
            if c != campana
        }
        for z, meses in mensual.items()
    }


def _alternativa(red: Red, real: Vector, silo: Vector, turnos: Vector) -> Alternativa:
    plan = operar(red, real, silo, turnos)
    return Alternativa(
        costo=costo(plan, red).total,
        sin_atender=plan.total_sin_atender,
        silo_t=float(silo.sum()),
        turnos=np.asarray(turnos, dtype=np.float64),
        llegada_planta=np.asarray(plan.envio[:, red.turnos_en, :].sum(axis=0), dtype=np.float64),
    )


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
    mensual: Mapping[str, Mapping[str, float]] | None = None,
    red_revisada: Red | None = None,
) -> PruebaFuera:
    """Cada campaña decidida sin ella y operada con su cosecha simulada.

    Con ``mensual`` agrega la decisión de enero; con ``red_revisada``, la de la regla revisada
    hora por hora (``FilaFuera.alternativas``).
    """
    filas = []
    decidir = partial(
        decidir_sin,
        ajustador=ajustador,
        x=x,
        y=y,
        grupos=grupos,
        zonas=zonas,
        planta=planta,
        curvas=curvas,
        lluvia=lluvia,
        campanas=campanas,
    )
    for campana in campanas:
        silo, turnos, pronosticado = decidir(campana, red=red)
        real = cosecha_simulada(historia, campana, zonas, planta, curvas)
        planes = {
            "habitual": plan_habitual(red, real),
            "robusto": operar(red, real, silo, turnos),
            "perfecto": plan_perfecto(red, real),
        }
        alternativas = {}
        if mensual is not None:
            silo_e, turnos_e, _ = decidir(
                campana, red=red, lluvia_otras=lluvia_en_enero(mensual, campana, campanas)
            )
            alternativas["enero"] = _alternativa(red, real, silo_e, turnos_e)
        if red_revisada is not None:
            silo_r, turnos_r, _ = decidir(campana, red=red_revisada)
            alternativas["revisado"] = _alternativa(red_revisada, real, silo_r, turnos_r)
        filas.append(
            FilaFuera(
                campana=campana,
                acopio_t=float(real.sum()),
                pronosticado_t=pronosticado,
                silo_t=float(silo.sum()),
                turnos=float(turnos.sum()),
                costo={p: costo(plan, red).total for p, plan in planes.items()},
                sin_atender={p: plan.total_sin_atender for p, plan in planes.items()},
                llegada_planta={
                    "habitual": np.asarray(real.sum(axis=0), dtype=np.float64),
                    "robusto": np.asarray(
                        planes["robusto"].envio[:, red.turnos_en, :].sum(axis=0), dtype=np.float64
                    ),
                },
                turnos_semana=np.asarray(turnos, dtype=np.float64),
                alternativas=alternativas,
            )
        )
    return PruebaFuera(filas)


def _t(valor: float) -> int:
    return round(valor) if abs(valor) >= 0.5 else 0


def resumen_enero(fuera: PruebaFuera, *, detalle: bool) -> dict[str, Any] | None:
    """Decidir en octubre o en enero, fuera de muestra (Bs y t por campaña).

    ``valor_esperar_bs`` es cuánto baja el costo medio por decidir en enero: lo máximo que
    convendría pagar de más por reservar tarde.
    """
    if not all("enero" in f.alternativas for f in fuera.filas):
        return None
    enero = [f.alternativas["enero"] for f in fuera.filas]
    costo = {
        "octubre": fuera.promedio("robusto"),
        "enero": float(np.mean([a.costo for a in enero])),
        "perfecto": fuera.promedio("perfecto"),
    }
    sin_atender = {
        "octubre": fuera.sin_atender_promedio("robusto"),
        "enero": float(np.mean([a.sin_atender for a in enero])),
        "perfecto": fuera.sin_atender_promedio("perfecto"),
    }
    turnos = [float(a.turnos.sum()) for a in enero]
    datos: dict[str, Any] = {
        "criterio": "cada campaña decidida sin ella: en octubre con la lluvia entera de las "
        "otras; en enero con nov-dic de la campaña y ene-mar de las otras; operada con su "
        "cosecha simulada",
        "esperado_bs": {k: _t(v) for k, v in costo.items()},
        "sin_atender_esperado_t": {k: _t(v) for k, v in sin_atender.items()},
        "campanas_con_sin_atender": {
            "octubre": len(fuera.cortas("robusto")),
            "enero": sum(1 for a in enero if a.sin_atender > 1e-3),
        },
        "valor_esperar_bs": _t(costo["octubre"] - costo["enero"]),
        "valor_informacion_bs": _t(costo["octubre"] - costo["perfecto"]),
        "turnos_enero": {"min": round(min(turnos)), "max": round(max(turnos))},
    }
    if detalle:
        datos["filas"] = [
            {
                "campana": f.campana,
                "turnos_octubre": round(f.turnos),
                "turnos_enero": round(float(a.turnos.sum())),
                "costo_bs": {
                    "octubre": _t(f.costo["robusto"]),
                    "enero": _t(a.costo),
                    "perfecto": _t(f.costo["perfecto"]),
                },
            }
            for f, a in zip(fuera.filas, enero, strict=True)
        ]
    return datos


def resumen_curva(curva: Mapping[int, float], decididos: float, turno_bs: float) -> dict[str, Any]:
    """Costo medio según los turnos reservados (modelo semanal) y el mínimo."""
    k_min = min(curva, key=lambda k: (curva[k], k))
    return {
        "turnos": list(curva),
        "costo_bs": [_t(v) for v in curva.values()],
        "minimo": k_min,
        "turnos_decididos": round(decididos),
        "turno_bs": _t(turno_bs),
        "criterio": "cada punto: la mejor decisión entera con esa cantidad de turnos, promedio "
        "sobre las campañas con su cosecha pronosticada",
    }
