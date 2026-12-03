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

**Sensibilidad a cómo llegan los camiones.** El perfil del día, la variación entre días y la
paciencia son supuestos, no mediciones. ``sensibilidad_horaria`` repite la comparación con otros
(``supuestos_alternativos``): no vuelve a resolver ningún programa, solo vuelve a pasar por la
simulación los mismos planes (las cuatro reglas dentro de muestra, y el programa semanal y la
regla revisada fuera de muestra), con las mismas semillas y menos réplicas
(``REPLICAS_SENSIBILIDAD``). Dice qué regla elegiría la simulación y cuánto vale la regla revisada
frente al programa semanal con cada supuesto.

**La decisión revisada** (``resumen_decision``) junta lo que se recomienda: los turnos de la regla
elegida, con los del programa semanal al lado, lo que vale fuera de muestra y esa sensibilidad.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import Any

import numpy as np
import numpy.typing as npt

from acopio.camiones import HORAS_DIA, Simulacion, simular_lote
from acopio.config import AcopioTerceros, Planta, SupuestosCamiones, SupuestosRed, Zona
from acopio.formato import num
from acopio.red import Plan, Red, armar_red, contratar, costo, operar, plan_habitual

Vector = npt.NDArray[np.float64]

#: Cola tolerada al cierre de la semana (días de recepción) de cada regla que se compara.
DIAS_COLA_REGLAS = (0.0, 0.5, 1.0, 2.0)
#: Planes que se muestran hora por hora en el año normal.
MOSTRADOS = ("habitual", "robusto", "revisado")
#: Una campaña «pierde de verdad» si en promedio se le van más de estas toneladas de la fila.
UMBRAL_CORTA_T = 500.0
#: Réplicas por campaña en la sensibilidad a los supuestos de llegada: menos que en la evaluación
#: (``SupuestosCamiones.replicas_evaluacion``) para no alargar el cálculo.
REPLICAS_SENSIBILIDAD = 20
#: Variación entre días (± sobre el peso de cada día) que se prueba además de la del caso.
VARIACIONES_SENSIBILIDAD = (0.0, 0.5)
#: Paciencia en la fila (horas) que se prueba además de la del caso.
PACIENCIAS_SENSIBILIDAD_H = (12, 36, 48)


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


@dataclass(frozen=True)
class Lote:
    """Un plan por campaña, con lo que hace falta para pasarlo por la simulación hora por hora.

    ``llegadas`` (t por semana a la planta), ``turnos``, el costo y lo sin atender del plan
    semanal, por campaña. En el habitual lo sin atender semanal es el de la fila y se reemplaza;
    en los demás es lo que el plan deja sin atender fuera de la planta y se suma.
    """

    margen_bs_t: float
    campanas: list[int]
    llegadas: list[Vector] = field(repr=False)
    turnos: list[Vector] = field(repr=False)
    costo_semanal: list[float] = field(repr=False)
    sin_atender_semanal: list[float] = field(repr=False)
    habitual: bool = False


def lote_de_planes(red: Red, planes: Mapping[int, Plan], *, habitual: bool) -> Lote:
    """El lote de un plan semanal por campaña."""
    lista = list(planes.values())
    return Lote(
        margen_bs_t=margen(red),
        campanas=list(planes),
        llegadas=[llegada_planta(p, red, habitual=habitual) for p in lista],
        turnos=[np.asarray(p.turnos, dtype=np.float64) for p in lista],
        costo_semanal=[costo(p, red).total for p in lista],
        sin_atender_semanal=[p.total_sin_atender for p in lista],
        habitual=habitual,
    )


def evaluar_lotes(lotes: Mapping[str, Lote], s: SupuestosCamiones) -> dict[str, Evaluacion]:
    """Simula todos los lotes juntos (semilla por campaña) y cobra lo perdido en la fila.

    Cada campaña sortea con su propia semilla, así que el resultado de un lote no depende de con
    qué otros se simule: juntarlos solo ahorra tiempo.
    """
    nombres = [n for n, lote in lotes.items() if lote.campanas]
    if not nombres:
        return {}
    sims = simular_lote(
        np.array([e for n in nombres for e in lotes[n].llegadas]),
        np.array([t for n in nombres for t in lotes[n].turnos]),
        s,
        [(s.semilla, c) for n in nombres for c in lotes[n].campanas],
    )
    resultado = {}
    desde = 0
    for n in nombres:
        lote = lotes[n]
        tramo = sims[desde : desde + len(lote.campanas)]
        desde += len(lote.campanas)
        perdido = np.array([x.sin_atender_medio_t for x in tramo])
        semanal = np.asarray(lote.sin_atender_semanal, dtype=np.float64)
        costo_semanal = np.asarray(lote.costo_semanal, dtype=np.float64)
        ya_cobrado = semanal if lote.habitual else np.zeros_like(semanal)
        resultado[n] = Evaluacion(
            campanas=list(lote.campanas),
            costo_semanal=costo_semanal,
            costo_revisado=costo_semanal + lote.margen_bs_t * (perdido - ya_cobrado),
            sin_atender_semanal=semanal,
            sin_atender_horario=perdido + (0.0 if lote.habitual else semanal),
            espera_media_h=np.array([x.espera_media_h for x in tramo]),
            parte_mas_12h=np.array([x.parte_espera_mayor(12) for x in tramo]),
        )
    return resultado


def evaluar(
    red: Red,
    planes: Mapping[int, Plan],
    s: SupuestosCamiones,
    *,
    habitual: bool,
) -> Evaluacion:
    """``evaluar_lotes`` con un plan semanal por campaña."""
    return evaluar_lotes({"plan": lote_de_planes(red, planes, habitual=habitual)}, s)["plan"]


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
    #: Los planes de cada regla (cola tolerada -> lote), para volver a simularlos con otros
    #: supuestos de llegada sin resolver de nuevo el programa (``sensibilidad_horaria``).
    lotes: dict[float, Lote] = field(default_factory=dict, repr=False)
    #: La regla elegida en cada campaña (el plan semanal completo) y su red, para dibujarla.
    planes_elegida: dict[int, Plan] = field(default_factory=dict, repr=False)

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
    lotes: dict[float, Lote] = {}
    for dias in DIAS_COLA_REGLAS:
        if dias == supuestos.dias_cola:
            red_d, silo, turnos, planes = red, silo_caso, turnos_caso, dict(robusto)
        else:
            red_d = red_con_cola(zonas, planta, terceros, supuestos, dias)
            contrato = contratar(red_d, lista, pesos)
            silo, turnos = contrato.silo, contrato.turnos
            planes = {c: operar(red_d, h, silo, turnos) for c, h in cosechas.items()}
        planes_regla[dias] = planes
        lotes[dias] = lote_de_planes(red_d, planes, habitual=False)
        reglas.append(
            Regla(dias, silo, turnos, evaluar_lotes({"regla": lotes[dias]}, evaluacion)["regla"])
        )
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
        lotes=lotes,
        planes_elegida=dict(planes_regla[elegida]),
    )


@dataclass(frozen=True)
class SupuestoHorario:
    """Un juego de supuestos de llegada de la sensibilidad (``supuestos_alternativos``)."""

    clave: str
    grupo: str  # «Perfil del día», «Variación entre días», «Paciencia en la fila»…
    base: str  # el valor del caso, para leer: «cargado a la tarde» (vacío si no hay uno solo)
    valor: str  # el valor que se prueba: «parejo de 6 a 22 h»
    frase: str  # para decirlo en una oración: «si los camiones llegan parejo de 6 a 22 h»
    perfil: str  # "tarde" (el del caso), "parejo_recepcion" o "parejo_24h"
    supuestos: SupuestosCamiones = field(repr=False)

    @property
    def cambio(self) -> str:
        """«cargado a la tarde → parejo de 6 a 22 h»; en el caso, vacío."""
        if self.clave == "caso":
            return ""
        return f"{self.base} → {self.valor}" if self.base else self.valor


def supuestos_alternativos(s: SupuestosCamiones) -> list[SupuestoHorario]:
    """El caso y, de a uno, otro perfil del día, otra variación entre días y otra paciencia.

    El último junta los dos cambios que más acercan la simulación a la cuenta semanal: llegadas
    parejas en el horario de recepción y todos los días iguales.
    """
    abre, cierra = s.horas_recepcion
    de_dia = tuple(1.0 if abre <= h < cierra else 0.0 for h in range(HORAS_DIA))
    variacion = f"±{num(s.variacion_diaria * 100)} %"
    lista = [
        SupuestoHorario(
            "caso",
            "Caso",
            "",
            f"cargado a la tarde, {variacion} entre días, {s.paciencia_h} h de paciencia",
            "con los supuestos del caso",
            "tarde",
            s,
        ),
        SupuestoHorario(
            "perfil_recepcion",
            "Perfil del día",
            "cargado a la tarde",
            f"parejo de {abre} a {cierra} h",
            f"si los camiones llegan parejo de {abre} a {cierra} h",
            "parejo_recepcion",
            replace(s, perfil_llegada=de_dia),
        ),
        SupuestoHorario(
            "perfil_24h",
            "Perfil del día",
            "cargado a la tarde",
            "parejo las 24 h",
            "si los camiones llegan parejo las 24 h",
            "parejo_24h",
            replace(s, perfil_llegada=(1.0,) * HORAS_DIA),
        ),
    ]
    for v in VARIACIONES_SENSIBILIDAD:
        if v == s.variacion_diaria:
            continue
        iguales = v == 0
        lista.append(
            SupuestoHorario(
                f"variacion_{round(v * 100)}",
                "Variación entre días",
                variacion,
                "todos los días iguales" if iguales else f"±{num(v * 100)} %",
                "si todos los días de la semana llega lo mismo"
                if iguales
                else f"si los días cambian ±{num(v * 100)} %",
                "tarde",
                replace(s, variacion_diaria=v),
            )
        )
    for horas in PACIENCIAS_SENSIBILIDAD_H:
        if horas == s.paciencia_h:
            continue
        lista.append(
            SupuestoHorario(
                f"paciencia_{horas}",
                "Paciencia en la fila",
                f"{s.paciencia_h} h",
                f"{horas} h",
                f"si el camión espera hasta {horas} h antes de irse",
                "tarde",
                replace(s, paciencia_h=horas),
            )
        )
    lista.append(
        SupuestoHorario(
            "parejo",
            "Perfil y variación",
            "",
            f"parejo de {abre} a {cierra} h y todos los días iguales",
            f"si los camiones llegan parejo de {abre} a {cierra} h y todos los días igual",
            "parejo_recepcion",
            replace(s, perfil_llegada=de_dia, variacion_diaria=0.0),
        )
    )
    return lista


@dataclass(frozen=True)
class FilaHoraria:
    """La comparación de reglas repetida con otros supuestos de llegada."""

    supuesto: SupuestoHorario
    caso: float  # la cola tolerada del programa semanal
    revisada_dias: float  # la de la regla revisada (la elegida con los supuestos del caso)
    replicas: int  # sorteos por campaña
    #: Dentro de muestra: cada regla (cola tolerada -> evaluación) con estos supuestos.
    reglas: dict[float, Evaluacion] = field(repr=False)
    #: Fuera de muestra: el programa semanal y la regla revisada, decididos sin cada campaña.
    semanal: Evaluacion = field(repr=False)
    revisada: Evaluacion = field(repr=False)

    @property
    def elegida(self) -> float:
        """La regla de menor costo revisado con estos supuestos (empate: la primera)."""
        return min(self.reglas, key=lambda d: self.reglas[d].costo_medio)

    @property
    def ahorro_dentro(self) -> float:
        """Lo que la regla revisada cuesta de menos que el programa semanal, dentro de muestra."""
        return self.reglas[self.caso].costo_medio - self.reglas[self.revisada_dias].costo_medio

    @property
    def ahorro_fuera(self) -> float:
        """Ídem fuera de muestra (negativo: la regla revisada cuesta más)."""
        return self.semanal.costo_medio - self.revisada.costo_medio

    @property
    def gana(self) -> bool:
        """La regla revisada le gana al programa semanal fuera de muestra (en Bs enteros)."""
        return _t(self.ahorro_fuera) > 0


def sensibilidad_horaria(
    rev: RevisionHoraria,
    fuera: Mapping[str, Lote],
    *,
    replicas: int = REPLICAS_SENSIBILIDAD,
) -> list[FilaHoraria]:
    """Repite la revisión con cada juego de ``supuestos_alternativos``, sin resolver programas.

    ``fuera`` son los lotes fuera de muestra del programa semanal (``"robusto"``) y de la regla
    revisada (``"revisado"``). Vacío si falta alguno o si la revisión no cambió la regla.
    """
    if rev.elegida == rev.caso or not rev.lotes or not {"robusto", "revisado"} <= set(fuera):
        return []
    lotes = {f"regla {dias:g}": lote for dias, lote in rev.lotes.items()}
    lotes["robusto"], lotes["revisado"] = fuera["robusto"], fuera["revisado"]
    filas = []
    for supuesto in supuestos_alternativos(rev.supuestos):
        ev = evaluar_lotes(lotes, replace(supuesto.supuestos, replicas=replicas))
        filas.append(
            FilaHoraria(
                supuesto=supuesto,
                caso=rev.caso,
                revisada_dias=rev.elegida,
                replicas=replicas,
                reglas={dias: ev[f"regla {dias:g}"] for dias in rev.lotes},
                semanal=ev["robusto"],
                revisada=ev["revisado"],
            )
        )
    return filas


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


def _sensibilidad_dict(
    rev: RevisionHoraria, filas: Sequence[FilaHoraria], replicas: int
) -> dict[str, Any]:
    otras = [f for f in filas if f.supuesto.clave != "caso"]
    return {
        "criterio": "los mismos planes (no se vuelve a resolver el programa) pasados por la "
        "simulación con otros supuestos de llegada, las mismas semillas y `replicas` sorteos por "
        "campaña; `dias_cola_elegida` es la regla de menor costo revisado dentro de muestra y el "
        "ahorro compara la regla revisada con el programa semanal",
        "replicas": replicas,
        "se_sostiene": all(f.gana for f in otras),
        "no_gana": [f.supuesto.clave for f in otras if not f.gana],
        "filas": [
            {
                "clave": f.supuesto.clave,
                "supuesto": f.supuesto.grupo,
                "valor": f.supuesto.valor,
                "cambio": f.supuesto.cambio,
                "frase": f.supuesto.frase,
                "perfil": f.supuesto.perfil,
                "variacion_diaria": f.supuesto.supuestos.variacion_diaria,
                "paciencia_h": f.supuesto.supuestos.paciencia_h,
                "dias_cola_elegida": f.elegida,
                "turnos_elegidos": int(rev.regla(f.elegida).turnos.sum()),
                "silo_elegido_t": _t(float(rev.regla(f.elegida).silo.sum())),
                "ahorro_frente_a_semanal_bs": {
                    "dentro": _t(f.ahorro_dentro),
                    "fuera": _t(f.ahorro_fuera),
                },
                "sin_atender_t": {
                    "semanal": _t(f.semanal.sin_atender_medio),
                    "revisada": _t(f.revisada.sin_atender_medio),
                },
                "espera_media_h": {
                    "semanal": round(f.semanal.espera_media, 2),
                    "revisada": round(f.revisada.espera_media, 2),
                },
                "gana": f.gana,
            }
            for f in filas
        ],
    }


def resumen_decision(
    rev: RevisionHoraria,
    fuera: Mapping[str, Evaluacion],
    sensibilidad: Sequence[FilaHoraria],
    red: Red,
    inicio: date,
    turnos_fuera: tuple[int, int] | None = None,
) -> dict[str, Any]:
    """La decisión revisada: lo que se recomienda contratar, con el programa semanal al lado.

    Los turnos y el silo son los de la regla elegida (``rev.elegida``); ``programa_semanal`` repite
    los del caso (``red.decision``) para comparar. ``turnos_fuera`` es el rango de turnos que la
    regla revisada habría reservado decidiendo sin cada campaña.
    """
    s = rev.supuestos
    caso, elegida = rev.regla(rev.caso), rev.regla(rev.elegida)
    datos: dict[str, Any] = {
        "aviso": "Los turnos salen del programa semanal con la cola tolerada que eligió una "
        "simulación de la fila hora por hora. El perfil del día, la variación entre días y la "
        "paciencia de los camiones son supuestos simulados, no medidos: `sensibilidad_horaria` "
        "dice con cuáles cambia la recomendación.",
        "criterio": "el mismo programa entero en dos etapas de `red.decision`, resuelto con cada "
        "cola tolerada de `reglas_comparadas`; se recomienda la de menor costo una vez cobrada la "
        "soya que se va de la fila hora por hora (elección dentro de muestra)",
        "dias_cola": elegida.dias_cola,
        "silo_t": {z: _t(float(t)) for z, t in zip(red.zonas, elegida.silo, strict=True)},
        "silo_total_t": _t(float(elegida.silo.sum())),
        "turnos": [int(t) for t in elegida.turnos],
        "turnos_total": int(elegida.turnos.sum()),
        "semanas_con_turnos": [
            {"semana": (inicio + timedelta(weeks=i)).isoformat(), "turnos": int(t)}
            for i, t in enumerate(elegida.turnos)
            if t > 0
        ],
        "costo_contratado_bs": _t(
            red.silo_bs_t * float(elegida.silo.sum()) + red.turno_bs * float(elegida.turnos.sum())
        ),
        "programa_semanal": {
            "dias_cola": caso.dias_cola,
            "turnos": [int(t) for t in caso.turnos],
            "turnos_total": int(caso.turnos.sum()),
            "silo_total_t": _t(float(caso.silo.sum())),
        },
        "reglas_comparadas": [r.dias_cola for r in rev.reglas],
        "dentro_de_muestra": {
            "criterio": "las campañas con que se decide, cada una con su cosecha pronosticada; "
            "la regla se eligió con estas mismas campañas",
            "n_campanas": len(rev.habitual.campanas),
            "replicas": s.replicas_evaluacion,
            "ahorro_frente_a_semanal_bs": _t(
                caso.evaluacion.costo_medio - elegida.evaluacion.costo_medio
            ),
            "ahorro_frente_a_habitual_bs": _t(
                rev.habitual.costo_medio - elegida.evaluacion.costo_medio
            ),
            "revisada": _evaluacion_dict(elegida.evaluacion, detalle=False),
            "semanal": _evaluacion_dict(caso.evaluacion, detalle=False),
            "habitual": _evaluacion_dict(rev.habitual, detalle=False),
        },
    }
    if {"habitual", "robusto", "revisado"} <= set(fuera):
        semanal, revisada = fuera["robusto"], fuera["revisado"]
        ahorro = semanal.costo_medio - revisada.costo_medio
        toneladas = semanal.sin_atender_medio - revisada.sin_atender_medio
        datos["fuera_de_muestra"] = {
            "criterio": "cada campaña decidida sin ella (con la misma cola tolerada), operada "
            "con su cosecha simulada y revisada hora por hora",
            "n_campanas": len(revisada.campanas),
            "replicas": s.replicas_evaluacion,
            "ahorro_frente_a_semanal_bs": _t(ahorro),
            "ahorro_frente_a_habitual_bs": _t(fuera["habitual"].costo_medio - revisada.costo_medio),
            # Lo que la regla revisada cuesta de más en la cuenta semanal sola, que no ve la fila.
            "costo_semanal_extra_bs": _t(
                revisada.costo_semanal_medio - semanal.costo_semanal_medio
            ),
            # Con los dos planes fijos, el margen por tonelada perdida con que cuestan lo mismo:
            # cada tonelada que se va cuesta el margen, así que el ahorro baja en esa proporción.
            "margen_indiferencia_bs_t": (
                round(rev.margen_bs_t - ahorro / toneladas, 1) if toneladas > 0 else None
            ),
            "turnos": None
            if turnos_fuera is None
            else {"min": turnos_fuera[0], "max": turnos_fuera[1]},
            "revisada": _evaluacion_dict(revisada, detalle=False),
            "semanal": _evaluacion_dict(semanal, detalle=False),
            "habitual": _evaluacion_dict(fuera["habitual"], detalle=False),
        }
    if sensibilidad:
        datos["sensibilidad_horaria"] = _sensibilidad_dict(
            rev, sensibilidad, sensibilidad[0].replicas
        )
    return datos
