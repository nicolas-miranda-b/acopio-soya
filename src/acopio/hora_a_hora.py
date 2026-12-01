"""La decisión revisada camión por camión: ¿alcanzan los turnos del programa semanal?

El programa de la red (``red.py``) decide con semanas y con una cola tolerada al cierre de cada
semana (1 día de recepción). Esa cola se ve inofensiva en la cuenta semanal, pero dentro de la
semana los camiones llegan amontonados de tarde y unos días más que otros: con la planta justa,
los que llegan en el peor momento esperan más de un día y se van. Aquí cada plan se pasa por la
simulación hora por hora (``camiones.py``) y se le cobra lo que de verdad se pierde ahí.

**Costo revisado.** Una tonelada que llega a la planta y se va de la fila no paga el flete a la
planta pero sí la penalidad, que es el margen más ese flete (``red.armar_red``): cambia flete por
penalidad y cuesta el margen ``m`` de más. Entonces

    costo revisado = costo del plan semanal + m × (perdido en la fila hora por hora)

y, en el plan habitual, cuya pérdida semanal ya es la de la fila, se descuenta antes esa pérdida
(``m ×`` lo sin atender semanal) para no contarla dos veces.

**Reglas que se comparan.** El programa en dos etapas con la cola tolerada al cierre de la semana
en 0, ½, 1 (el caso) y 2 días: cuanto menos cola deja el programa, más turnos reserva. Cada regla
decide con las 23 campañas, como el caso, y se evalúa hora por hora en esas mismas campañas; la
de menor costo revisado se vuelve a probar fuera de muestra (``prueba_fuera.py``). Elegir entre
cuatro reglas con las mismas campañas es una elección dentro de muestra, y se dice.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np
import numpy.typing as npt

from acopio.camiones import Simulacion, simular_lote
from acopio.config import AcopioTerceros, Planta, SupuestosCamiones, SupuestosRed, Zona
from acopio.red import Plan, Red, armar_red, contratar, costo, operar, plan_habitual

Vector = npt.NDArray[np.float64]

#: Cola tolerada al cierre de la semana (días de recepción) de cada regla que se compara.
DIAS_COLA_REGLAS = (0.0, 0.5, 1.0, 2.0)
#: Planes que se muestran hora por hora en el año normal.
MOSTRADOS = ("habitual", "robusto", "revisado")
#: Una campaña «pierde de verdad» si en promedio se le van más de estas toneladas de la fila.
UMBRAL_CORTA_T = 500.0


def margen(red: Red) -> float:
    """Lo que cuesta de más una tonelada perdida en la fila de la planta: penalidad − flete."""
    valores = red.penalidad_bs_t - red.flete_bs_t[:, red.turnos_en]
    if not np.allclose(valores, valores[0]):
        raise ValueError("la penalidad menos el flete a la planta tiene que ser igual en las zonas")
    return float(valores[0])


def llegada_planta(plan: Plan, red: Red, *, habitual: bool) -> Vector:
    """Toneladas por semana que llegan a la balanza de la planta propia.

    En el habitual llega toda la cosecha (lo que la cuenta semanal da por perdido también hizo la
    fila); en los planes optimizados, lo que el plan manda a la planta.
    """
    if habitual:
        return np.asarray(plan.cosecha.sum(axis=0), dtype=np.float64)
    return np.asarray(plan.envio[:, red.turnos_en, :].sum(axis=0), dtype=np.float64)


def costo_revisado(plan: Plan, red: Red, perdido_t: float, *, habitual: bool) -> float:
    """Costo de la campaña cobrando lo perdido en la fila hora por hora (ver el módulo)."""
    m = margen(red)
    semanal = costo(plan, red).total
    ya_cobrado = plan.total_sin_atender if habitual else 0.0
    return semanal + m * (perdido_t - ya_cobrado)


@dataclass(frozen=True)
class Evaluacion:
    """Un plan por campaña, pasado por la simulación hora por hora."""

    campanas: list[int]
    costo_semanal: Vector = field(repr=False)  # por campaña (Bs)
    costo_revisado: Vector = field(repr=False)  # por campaña (Bs)
    sin_atender_semanal: Vector = field(repr=False)  # por campaña (t)
    #: Por campaña: lo que el plan semanal deja fuera de la planta más lo perdido en la fila
    #: (t, media de las réplicas).
    sin_atender_horario: Vector = field(repr=False)
    espera_media_h: Vector = field(repr=False)  # por campaña
    parte_mas_12h: Vector = field(repr=False)  # por campaña: fracción que esperó 12 h o más

    @property
    def costo_medio(self) -> float:
        return float(self.costo_revisado.mean())

    @property
    def costo_semanal_medio(self) -> float:
        return float(self.costo_semanal.mean())

    @property
    def sin_atender_medio(self) -> float:
        return float(self.sin_atender_horario.mean())

    @property
    def espera_media(self) -> float:
        return float(self.espera_media_h.mean())

    def cortas(self, umbral_t: float = UMBRAL_CORTA_T) -> list[int]:
        """Campañas en que se pierden, en promedio, más de ``umbral_t`` toneladas."""
        return [
            c for c, t in zip(self.campanas, self.sin_atender_horario, strict=True) if t > umbral_t
        ]


def evaluar_llegadas(
    red: Red,
    campanas: Sequence[int],
    llegadas: Sequence[Vector],
    turnos: Sequence[Vector],
    costo_semanal: Sequence[float],
    sin_atender_semanal: Sequence[float],
    s: SupuestosCamiones,
    *,
    habitual: bool,
) -> Evaluacion:
    """Simula cada campaña hora por hora (semilla por campaña) y cobra lo perdido en la fila.

    ``llegadas`` (t por semana a la planta), ``turnos``, el costo y lo sin atender del plan
    semanal, por campaña. En el habitual lo sin atender semanal es el de la fila y se reemplaza;
    en los demás es lo que el plan deja sin atender fuera de la planta y se suma.
    """
    sims = simular_lote(np.array(llegadas), np.array(turnos), s, [(s.semilla, c) for c in campanas])
    perdido = np.array([x.sin_atender_medio_t for x in sims])
    semanal = np.asarray(sin_atender_semanal, dtype=np.float64)
    m = margen(red)
    ya_cobrado = semanal if habitual else np.zeros_like(semanal)
    return Evaluacion(
        campanas=list(campanas),
        costo_semanal=np.asarray(costo_semanal, dtype=np.float64),
        costo_revisado=np.asarray(costo_semanal, dtype=np.float64) + m * (perdido - ya_cobrado),
        sin_atender_semanal=semanal,
        sin_atender_horario=perdido + (0.0 if habitual else semanal),
        espera_media_h=np.array([x.espera_media_h for x in sims]),
        parte_mas_12h=np.array([x.parte_espera_mayor(12) for x in sims]),
    )


def evaluar(
    red: Red,
    planes: Mapping[int, Plan],
    s: SupuestosCamiones,
    *,
    habitual: bool,
) -> Evaluacion:
    """``evaluar_llegadas`` con un plan semanal por campaña."""
    lista = list(planes.values())
    return evaluar_llegadas(
        red,
        list(planes),
        [llegada_planta(p, red, habitual=habitual) for p in lista],
        [p.turnos for p in lista],
        [costo(p, red).total for p in lista],
        [p.total_sin_atender for p in lista],
        s,
        habitual=habitual,
    )


@dataclass(frozen=True)
class Regla:
    """El programa en dos etapas con una cola tolerada, y cómo le va hora por hora."""

    dias_cola: float
    silo: Vector = field(repr=False)  # t por zona
    turnos: Vector = field(repr=False)  # por semana
    evaluacion: Evaluacion = field(repr=False)


@dataclass(frozen=True)
class RevisionHoraria:
    """Las reglas comparadas hora por hora y la simulación del año normal para mostrar."""

    supuestos: SupuestosCamiones
    margen_bs_t: float
    habitual: Evaluacion = field(repr=False)
    reglas: list[Regla] = field(repr=False)
    caso: float  # la cola tolerada del caso (la de la decisión publicada)
    elegida: float  # la de menor costo revisado
    campana_mostrada: int
    mostrados: dict[str, Simulacion] = field(repr=False)  # habitual, robusto, revisado
    llegada_mostrada: dict[str, Vector] = field(repr=False)  # t por semana a la planta
    turnos_mostrados: dict[str, Vector] = field(repr=False)

    def regla(self, dias: float) -> Regla:
        return next(r for r in self.reglas if r.dias_cola == dias)


def red_con_cola(
    zonas: Sequence[Zona],
    planta: Planta,
    terceros: AcopioTerceros,
    supuestos: SupuestosRed,
    dias: float,
) -> Red:
    """La red del caso con otra cola tolerada al cierre de la semana."""
    return armar_red(zonas, planta, terceros, replace(supuestos, dias_cola=dias))


def revisar(
    *,
    zonas: Sequence[Zona],
    planta: Planta,
    terceros: AcopioTerceros,
    supuestos: SupuestosRed,
    s: SupuestosCamiones,
    cosechas: Mapping[int, Vector],
    robusto: Mapping[int, Plan],
    silo_caso: Vector,
    turnos_caso: Vector,
    campana_mostrada: int,
) -> RevisionHoraria:
    """Compara las reglas de ``DIAS_COLA_REGLAS`` hora por hora en las campañas de la decisión.

    ``robusto`` son los planes de la decisión del caso (cola de ``supuestos.dias_cola``), que no
    se vuelven a calcular.
    """
    red = armar_red(zonas, planta, terceros, supuestos)
    evaluacion = replace(s, replicas=s.replicas_evaluacion)
    lista = [cosechas[c] for c in cosechas]
    pesos = [1 / len(lista)] * len(lista)
    habitual_planes = {c: plan_habitual(red, h) for c, h in cosechas.items()}
    reglas = []
    planes_regla: dict[float, dict[int, Plan]] = {}
    for dias in DIAS_COLA_REGLAS:
        if dias == supuestos.dias_cola:
            red_d, silo, turnos, planes = red, silo_caso, turnos_caso, dict(robusto)
        else:
            red_d = red_con_cola(zonas, planta, terceros, supuestos, dias)
            contrato = contratar(red_d, lista, pesos)
            silo, turnos = contrato.silo, contrato.turnos
            planes = {c: operar(red_d, h, silo, turnos) for c, h in cosechas.items()}
        planes_regla[dias] = planes
        reglas.append(Regla(dias, silo, turnos, evaluar(red_d, planes, evaluacion, habitual=False)))
    elegida = min(reglas, key=lambda r: r.evaluacion.costo_medio).dias_cola  # empate: la primera

    mostrar = {
        "habitual": (habitual_planes[campana_mostrada], True),
        "robusto": (robusto[campana_mostrada], False),
        "revisado": (planes_regla[elegida][campana_mostrada], False),
    }
    llegadas = {n: llegada_planta(p, red, habitual=h) for n, (p, h) in mostrar.items()}
    turnos_m = {n: np.asarray(p.turnos, dtype=np.float64) for n, (p, _) in mostrar.items()}
    sims = simular_lote(
        np.array([llegadas[n] for n in MOSTRADOS]),
        np.array([turnos_m[n] for n in MOSTRADOS]),
        s,
        [(s.semilla, campana_mostrada)] * len(MOSTRADOS),
        guardar_fila=True,
    )
    return RevisionHoraria(
        supuestos=s,
        margen_bs_t=margen(red),
        habitual=evaluar(red, habitual_planes, evaluacion, habitual=True),
        reglas=reglas,
        caso=supuestos.dias_cola,
        elegida=elegida,
        campana_mostrada=campana_mostrada,
        mostrados=dict(zip(MOSTRADOS, sims, strict=True)),
        llegada_mostrada=llegadas,
        turnos_mostrados=turnos_m,
    )


def _t(valor: float) -> int:
    return round(valor) if abs(valor) >= 0.5 else 0


def _evaluacion_dict(e: Evaluacion, *, detalle: bool) -> dict[str, Any]:
    datos: dict[str, Any] = {
        "costo_semanal_bs": _t(e.costo_semanal_medio),
        "costo_revisado_bs": _t(e.costo_medio),
        "sin_atender_semanal_t": _t(float(e.sin_atender_semanal.mean())),
        "sin_atender_t": _t(e.sin_atender_medio),
        "espera_media_h": round(e.espera_media, 2),
        "parte_espera_12h_o_mas": round(float(e.parte_mas_12h.mean()), 3),
        "campanas_mas_de_500_t": len(e.cortas(UMBRAL_CORTA_T)),
    }
    if detalle:
        datos["filas"] = [
            {
                "campana": c,
                "costo_revisado_bs": _t(float(cr)),
                "sin_atender_t": _t(float(t)),
                "espera_media_h": round(float(h), 2),
            }
            for c, cr, t, h in zip(
                e.campanas, e.costo_revisado, e.sin_atender_horario, e.espera_media_h, strict=True
            )
        ]
    return datos


def _simulacion_dict(sim: Simulacion, s: SupuestosCamiones) -> dict[str, Any]:
    """Lo que muestra la página del año elegido: fila hora por hora (mediana y p90) y la espera."""
    datos: dict[str, Any] = {
        "replicas": sim.replicas,
        "sin_atender_t": _t(sim.sin_atender_medio_t),
        "sin_atender_p90_t": _t(sim.sin_atender_cuantil_t(0.9)),
        "espera_media_h": round(sim.espera_media_h, 2),
        "espera_p50_h": sim.espera_cuantil_h(0.5),
        "espera_p90_h": sim.espera_cuantil_h(0.9),
        "parte_espera_12h_o_mas": round(sim.parte_espera_mayor(12), 3),
        "fila_max_camiones_p50": _t(float(np.median(sim.fila_max_camiones))),
        "turnos_usados": round(float(sim.turnos_usados.mean()), 2),
        # Toneladas descargadas según las horas de espera (0 … paciencia − 1), suma de réplicas,
        # como fracción: el histograma de la espera.
        "espera_hist": [
            round(float(v), 4) for v in sim.espera_hist_t.sum(axis=0) / sim.espera_hist_t.sum()
        ],
    }
    if sim.fila_t is not None:
        camiones = sim.fila_t / s.camion_t
        datos["fila_camiones"] = {
            "p50": [round(float(v), 1) for v in np.quantile(camiones, 0.5, axis=0, method="lower")],
            "p90": [round(float(v), 1) for v in np.quantile(camiones, 0.9, axis=0, method="lower")],
        }
    return datos


def resumen_horario(
    rev: RevisionHoraria, fuera: Mapping[str, Evaluacion], *, detalle: bool
) -> dict[str, Any]:
    """Las cifras de la revisión hora por hora; ``detalle`` agrega la fila del año mostrado."""
    s = rev.supuestos
    caso, elegida = rev.regla(rev.caso), rev.regla(rev.elegida)
    datos: dict[str, Any] = {
        "aviso": "Simulación hora por hora con llegadas sorteadas: el perfil del día, la variación "
        "entre días, la paciencia y el ritmo nocturno son supuestos.",
        "supuestos": {
            "camion_t": s.camion_t,
            "dias_semana": s.dias_semana,
            "recepcion_t_dia": s.recepcion_t_dia,
            "horas_recepcion": list(s.horas_recepcion),
            "turno_t": s.turno_t,
            "perfil_llegada": list(s.perfil_llegada),
            "variacion_diaria": s.variacion_diaria,
            "paciencia_h": s.paciencia_h,
            "replicas": s.replicas,
            "replicas_evaluacion": s.replicas_evaluacion,
            "semilla": s.semilla,
        },
        "margen_bs_t": round(rev.margen_bs_t, 2),
        "dias_cola_caso": rev.caso,
        "dias_cola_elegida": rev.elegida,
        "habitual": _evaluacion_dict(rev.habitual, detalle=False),
        "reglas": [
            {
                "dias_cola": r.dias_cola,
                "silo_t": _t(float(r.silo.sum())),
                "turnos": [int(t) for t in r.turnos],
                "turnos_total": int(r.turnos.sum()),
                **_evaluacion_dict(r.evaluacion, detalle=False),
            }
            for r in rev.reglas
        ],
        "ahorro_revisado_bs": _t(caso.evaluacion.costo_medio - elegida.evaluacion.costo_medio),
        "fuera_de_muestra": {n: _evaluacion_dict(e, detalle=detalle) for n, e in fuera.items()},
    }
    if "robusto" in fuera and "revisado" in fuera:
        datos["fuera_de_muestra"]["ahorro_revisado_bs"] = _t(
            fuera["robusto"].costo_medio - fuera["revisado"].costo_medio
        )
    datos["campana_mostrada"] = rev.campana_mostrada
    datos["mostrados"] = {
        n: {
            "llegada_planta_t": [_t(float(v)) for v in rev.llegada_mostrada[n]],
            "turnos": [int(t) for t in rev.turnos_mostrados[n]],
            **(_simulacion_dict(sim, s) if detalle else {}),
        }
        for n, sim in rev.mostrados.items()
    }
    if not detalle:
        for n, sim in rev.mostrados.items():
            resumen_sim = _simulacion_dict(sim, s)
            resumen_sim.pop("espera_hist")
            resumen_sim.pop("fila_camiones", None)
            datos["mostrados"][n].update(resumen_sim)
    return datos
