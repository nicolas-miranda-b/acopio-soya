"""Pronóstico probabilístico del acopio: cuantiles por semana y su calibración fuera de muestra.

El pronóstico del caso es un número por campaña: el modelo de rendimiento con la lluvia de
noviembre a marzo. Para decidir antes de la cosecha hace falta otra cosa: **qué tan seguro** es
ese número en el momento en que se decide. Aquí se arma, para cada campaña dejada fuera, un
conjunto de cosechas posibles (un «ensamble») en tres momentos:

* ``antes`` (al sembrar, en octubre): no se sabe nada de la lluvia de la campaña. Cada una de las
  otras 22 campañas aporta su lluvia de noviembre a marzo, zona por zona (así se respeta que las
  cinco zonas llueven juntas).
* ``enero``: ya llovieron noviembre y diciembre de la campaña. Cada una de las otras 22 aporta su
  lluvia de enero a marzo, que se suma a la de noviembre y diciembre que ya se conoce.
* ``cosecha`` (mediados de marzo): la lluvia de la campaña es conocida; solo queda el error del
  modelo y del rinde.

En los tres, el modelo de rendimiento (la familia elegida) se ajusta **sin** la campaña, y a cada
lluvia posible se le suma cada uno de los 22 errores del modelo en las otras campañas (el error
de las cinco zonas de una campaña, junto). Esos errores también son fuera de muestra: el de la
campaña ``c`` sale de un modelo ajustado sin ``c`` y sin la campaña que se pronostica (validación
anidada). Con 22 lluvias × 22 errores, el ensamble tiene 484 miembros de igual peso; en
``cosecha``, 22. No hay azar: el ensamble es una lista fija y dos corridas dan lo mismo.

Se compara con lo que de verdad llegó (la cosecha simulada, con su ruido) y contra la línea base
sin modelo: la **climatología**, lo que llegó en cada una de las otras 22 campañas.

Puntajes:

* **CRPS** (puntaje de probabilidad continua, en t): ``E|X − y| − ½ E|X − X'|`` con ``X``, ``X'``
  del ensamble e ``y`` lo que llegó. Premia a la vez acertar y no ser más ancho de lo necesario;
  con un solo miembro es el error absoluto. Menos es mejor. **Habilidad** = 1 − CRPS / CRPS de
  la climatología: cuánto mejora sobre no usar modelo (0 = nada, 1 = perfecto).
* **Cobertura**: en cuántas campañas (o campañas × semanas) lo que llegó cae dentro del
  intervalo central del 50, 80 y 90 %. Un pronóstico calibrado cubre lo nominal.
* **PIT**: la probabilidad que el ensamble le daba a quedar por debajo de lo que llegó. Si está
  calibrado, los PIT de las 23 campañas se reparten parejo entre 0 y 1.

Lo que no hace: la curva de llegada es fija, así que dentro de una campaña la incertidumbre de
cada semana es la del total repartida con la misma curva (la cobertura semanal no es
independiente de la del total); y la lluvia posible son las 22 campañas que ocurrieron, no un
generador de clima.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import partial
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.stats import binom

from acopio.config import LIMITES_RENDIMIENTO, Planta, Zona
from acopio.lluvia import MESES_ENERO, MESES_LLENADO, lluvia_meses
from acopio.modelos import Ajustador, Modelo, ajustador_sin
from acopio.simulacion import Registro

Vector = npt.NDArray[np.float64]
Matriz = npt.NDArray[np.float64]

MOMENTOS = ("antes", "enero", "cosecha")
TITULO_MOMENTO = {
    "antes": "Al sembrar (octubre)",
    "enero": "En enero (con nov. y dic.)",
    "cosecha": "Al cosechar (lluvia conocida)",
    "clima": "Climatología (sin modelo)",
}
#: Cuantiles que se informan (por semana y del total).
NIVELES = (0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95)
#: Intervalos centrales cuya cobertura se mide.
INTERVALOS = (0.5, 0.8, 0.9)
#: Ancho del núcleo del índice ONI (°C): fijado antes de mirar el resultado, no ajustado.
ANCHO_ONI = 0.5
#: Tolerancia al acumular pesos (con 484 pesos iguales la suma no da exacto 0,5).
_EPS = 1e-9


def cuantiles(valores: Vector, pesos: Vector, niveles: Sequence[float]) -> Vector:
    """Cuantiles de una distribución discreta con pesos: el menor valor con F(v) ≥ p.

    Es la inversa de la función de distribución acumulada del ensamble, sin interpolar: siempre
    devuelve un miembro, así que no depende del último bit de una interpolación.
    """
    orden = np.argsort(valores, kind="stable")
    v, acumulado = valores[orden], np.cumsum(pesos[orden])
    acumulado /= acumulado[-1]
    indices = np.searchsorted(acumulado, np.asarray(niveles) - _EPS, side="left")
    return np.asarray(v[np.minimum(indices, v.size - 1)], dtype=np.float64)


def crps(valores: Vector, pesos: Vector, observado: float) -> float:
    """CRPS de un ensamble con pesos: ``E|X − y| − ½ E|X − X'|`` (toneladas).

    ``E|X − X'| = 2 Σ_i w_i x_i (2 C_{i−1} + w_i − 1)`` con los miembros ordenados y ``C`` el peso
    acumulado: exacto y en orden ``n log n``.
    """
    orden = np.argsort(valores, kind="stable")
    x = valores[orden]
    w = pesos[orden] / pesos.sum()
    antes = np.cumsum(w) - w
    dispersion = 2 * float(np.sum(w * x * (2 * antes + w - 1)))
    return float(np.sum(w * np.abs(x - observado))) - 0.5 * dispersion


def pit(valores: Vector, pesos: Vector, observado: float) -> float:
    """Probabilidad que el ensamble da a quedar por debajo de ``observado`` (media en empates)."""
    w = pesos / pesos.sum()
    return float(w[valores < observado].sum() + 0.5 * w[valores == observado].sum())


def dentro(valores: Vector, pesos: Vector, observado: float, intervalo: float) -> bool:
    """Si ``observado`` cae en el intervalo central ``intervalo`` (extremos incluidos)."""
    bajo, alto = cuantiles(valores, pesos, [(1 - intervalo) / 2, (1 + intervalo) / 2])
    return bool(bajo <= observado <= alto)


@dataclass(frozen=True)
class Ensamble:
    """Cosechas posibles de una campaña: llegada a la planta por miembro y semana, con pesos."""

    semanal: Matriz = field(repr=False)  # miembro × semana (t)
    pesos: Vector = field(repr=False)  # suman 1

    @property
    def total(self) -> Vector:
        return np.asarray(self.semanal.sum(axis=1), dtype=np.float64)

    def cuantiles_total(self, niveles: Sequence[float] = NIVELES) -> Vector:
        return cuantiles(self.total, self.pesos, niveles)

    def cuantiles_semana(self, niveles: Sequence[float] = NIVELES) -> Matriz:
        """Semana × nivel."""
        return np.array(
            [
                cuantiles(self.semanal[:, s], self.pesos, niveles)
                for s in range(self.semanal.shape[1])
            ]
        )

    def prob_sobre(self, capacidad_semana: float) -> Vector:
        """Por semana, la probabilidad de que llegue más de lo que la planta recibe."""
        return np.asarray(
            ((self.semanal > capacidad_semana) * self.pesos[:, None]).sum(axis=0), dtype=np.float64
        )


def ensamble(
    *,
    predecir: Matriz,
    residuos: Matriz,
    zonas: Sequence[Zona],
    planta: Planta,
    curvas: Mapping[str, Vector],
    pesos_lluvia: Vector | None = None,
) -> Ensamble:
    """Cada lluvia posible (filas de ``predecir``: t/ha relativas por zona) con cada error.

    ``residuos`` es error × zona (t/ha relativas). El rinde relativo de un miembro es la predicción
    más el error, recortado a ``LIMITES_RENDIMIENTO`` como en el pronóstico puntual. Los pesos de
    las lluvias (por defecto iguales) se reparten parejo entre los errores.
    """
    bajo, alto = LIMITES_RENDIMIENTO
    relativo = np.clip(predecir[:, None, :] + residuos[None, :, :], bajo, alto)
    relativo = relativo.reshape(-1, len(zonas))
    escala = np.array([z.ha * z.factor * planta.participacion for z in zonas])
    curva = np.array([curvas[z.nombre] for z in zonas])  # zona × semana
    semanal = (relativo * escala) @ curva
    n_lluvia, n_error = predecir.shape[0], residuos.shape[0]
    w = (
        np.full(n_lluvia, 1 / n_lluvia)
        if pesos_lluvia is None
        else pesos_lluvia / pesos_lluvia.sum()
    )
    pesos = np.repeat(w, n_error) / n_error
    return Ensamble(np.asarray(semanal, dtype=np.float64), np.asarray(pesos, dtype=np.float64))


@dataclass(frozen=True)
class FilaProbabilistica:
    """Una campaña dejada fuera: lo que llegó y cada pronóstico (momento o línea base)."""

    campana: int
    llegado_semanal: Vector = field(repr=False)  # semana (t): la cosecha simulada
    ensambles: dict[str, Ensamble] = field(repr=False)  # momento -> ensamble

    @property
    def llegado(self) -> float:
        return float(self.llegado_semanal.sum())

    def crps(self, momento: str) -> float:
        e = self.ensambles[momento]
        return crps(e.total, e.pesos, self.llegado)

    def pit(self, momento: str) -> float:
        e = self.ensambles[momento]
        return pit(e.total, e.pesos, self.llegado)


@dataclass(frozen=True)
class Probabilistico:
    """El pronóstico probabilístico de las 23 campañas, cada una dejada fuera."""

    filas: list[FilaProbabilistica]
    momentos: tuple[str, ...]  # los que se comparan, con la línea base «clima» al final
    capacidad_semana: float

    def crps_medio(self, momento: str) -> float:
        return float(np.mean([f.crps(momento) for f in self.filas]))

    def habilidad(self, momento: str, base: str = "clima") -> float:
        """1 − CRPS / CRPS de la base: cuánto mejora sobre ella (0 = nada)."""
        return 1 - self.crps_medio(momento) / self.crps_medio(base)

    def cobertura_total(self, momento: str, intervalo: float) -> int:
        """En cuántas campañas el acopio que llegó cae dentro del intervalo central."""
        return sum(
            dentro(f.ensambles[momento].total, f.ensambles[momento].pesos, f.llegado, intervalo)
            for f in self.filas
        )

    def cobertura_semanal(self, momento: str, intervalo: float) -> tuple[int, int]:
        """(semanas cubiertas, semanas) en todas las campañas."""
        cubiertas = total = 0
        for f in self.filas:
            e = f.ensambles[momento]
            for s, llego in enumerate(f.llegado_semanal):
                cubiertas += dentro(e.semanal[:, s], e.pesos, float(llego), intervalo)
                total += 1
        return cubiertas, total

    def ancho_medio(self, momento: str, intervalo: float = 0.8) -> float:
        """Ancho medio del intervalo central del acopio total (t)."""
        anchos = []
        for f in self.filas:
            e = f.ensambles[momento]
            bajo, alto = cuantiles(e.total, e.pesos, [(1 - intervalo) / 2, (1 + intervalo) / 2])
            anchos.append(alto - bajo)
        return float(np.mean(anchos))

    def fila(self, campana: int) -> FilaProbabilistica:
        return next(f for f in self.filas if f.campana == campana)


def residuos_anidados(
    ajustar_sin: Callable[[Iterable[int]], Modelo],
    x: Vector,
    y: Vector,
    grupos: npt.NDArray[np.int_],
    sin: int,
    zonas: Sequence[str],
    zona_fila: Sequence[str],
) -> dict[int, Vector]:
    """Error del modelo en cada campaña ``c ≠ sin``, ajustado sin ``c`` y sin ``sin``.

    Devuelve campaña -> error por zona (en el orden de ``zonas``), en t/ha relativas.
    """
    errores: dict[int, Vector] = {}
    for c in sorted({int(g) for g in grupos} - {sin}):
        prueba = np.flatnonzero(grupos == c)
        error = y[prueba] - ajustar_sin({c, sin}).predecir(x[prueba])
        por_zona = {zona_fila[int(i)]: float(e) for i, e in zip(prueba, error, strict=True)}
        errores[c] = np.array([por_zona[z] for z in zonas], dtype=np.float64)
    return errores


def pesos_oni(oni: Mapping[int, float], campana: int, otras: Sequence[int], ancho: float) -> Vector:
    """Peso de cada campaña análoga según cuánto se parece su El Niño al de ``campana``.

    Núcleo gaussiano sobre la diferencia del índice ONI: ``exp(−½ (Δ / ancho)²)``.
    """
    dif = np.array([oni[c] - oni[campana] for c in otras], dtype=np.float64)
    return np.asarray(np.exp(-0.5 * (dif / ancho) ** 2), dtype=np.float64)


def pronosticar_probabilistico(
    *,
    ajustador: Ajustador,
    x: Vector,
    y: Vector,
    grupos: npt.NDArray[np.int_],
    historia: Sequence[Registro],
    zonas: Sequence[Zona],
    planta: Planta,
    curvas: Mapping[str, Vector],
    lluvia: Mapping[str, Mapping[int, float]],
    mensual: Mapping[str, Mapping[str, float]],
    campanas: Sequence[int],
    oni: Mapping[int, float] | None = None,
    ancho_oni: float = ANCHO_ONI,
) -> Probabilistico:
    """Los tres momentos y la climatología para cada campaña, dejándola fuera.

    Con ``oni`` (campaña -> índice), agrega ``antes_oni`` y ``enero_oni``: los mismos ensambles
    con las campañas análogas pesadas por su parecido en El Niño.
    """
    nombres = [z.nombre for z in zonas]
    zona_fila = [r.zona for r in historia]
    curva = np.array([curvas[n] for n in nombres])
    escala = np.array([z.ha * planta.participacion for z in zonas])
    t_ha = {(r.campana, r.zona): r.t_ha for r in historia}
    llegado = {c: (np.array([t_ha[(c, n)] for n in nombres]) * escala) @ curva for c in campanas}
    enero_conocido = {
        n: {c: lluvia_meses(mensual[n], c, MESES_ENERO) for c in campanas} for n in nombres
    }
    resto = {n: {c: lluvia_meses(mensual[n], c, MESES_LLENADO) for c in campanas} for n in nombres}

    ajustar_sin = ajustador_sin(ajustador, x, y, grupos)
    momentos: tuple[str, ...] = MOMENTOS + (("antes_oni", "enero_oni") if oni else ()) + ("clima",)
    filas = []
    for t in campanas:
        otras = [c for c in campanas if c != t]
        modelo = ajustador(x[grupos != t], y[grupos != t])
        errores = residuos_anidados(ajustar_sin, x, y, grupos, t, nombres, zona_fila)
        residuos = np.array([errores[c] for c in otras])

        def predecir(mm: Matriz, m: Modelo = modelo) -> Matriz:
            return np.asarray(m.predecir(mm / 1000), dtype=np.float64)

        lluvias = {
            "antes": np.array([[lluvia[n][c] for n in nombres] for c in otras]),
            "enero": np.array(
                [[enero_conocido[n][t] + resto[n][c] for n in nombres] for c in otras]
            ),
            "cosecha": np.array([[lluvia[n][t] for n in nombres]]),
        }
        armar = partial(ensamble, residuos=residuos, zonas=zonas, planta=planta, curvas=curvas)
        ensambles = {m: armar(predecir=predecir(lluvias[m])) for m in MOMENTOS}
        if oni:
            w = pesos_oni(oni, t, otras, ancho_oni)
            for m in ("antes", "enero"):
                ensambles[f"{m}_oni"] = armar(predecir=predecir(lluvias[m]), pesos_lluvia=w)
        ensambles["clima"] = Ensamble(
            np.array([llegado[c] for c in otras]), np.full(len(otras), 1 / len(otras))
        )
        filas.append(FilaProbabilistica(t, np.asarray(llegado[t]), ensambles))
    return Probabilistico(filas, momentos, planta.capacidad_semana)


def _t(valor: float) -> int:
    """Toneladas enteras, sin «−0»."""
    return round(valor) if abs(valor) >= 0.5 else 0


def calibracion(p: Probabilistico) -> dict[str, dict[str, Any]]:
    """Por momento: CRPS medio, habilidad, cobertura de los intervalos y ancho del 80 %."""
    n = len(p.filas)
    salida: dict[str, dict[str, Any]] = {}
    for m in p.momentos:
        semanal = {f"{i:g}": p.cobertura_semanal(m, i) for i in INTERVALOS}
        salida[m] = {
            "crps_t": _t(p.crps_medio(m)),
            "habilidad": round(p.habilidad(m), 3),
            "cobertura": {f"{i:g}": p.cobertura_total(m, i) for i in INTERVALOS},
            "cobertura_semanal": {k: round(c / t, 3) for k, (c, t) in semanal.items()},
            "ancho_80_t": _t(p.ancho_medio(m, 0.8)),
            "pit": [round(f.pit(m), 3) for f in p.filas],
            "n_campanas": n,
        }
    return salida


def resumen_probabilistico(
    p: Probabilistico, *, oni: Mapping[int, float], detalle: bool
) -> dict[str, Any]:
    """Las cifras del pronóstico probabilístico; ``detalle`` agrega los cuantiles por campaña."""
    datos: dict[str, Any] = {
        "criterio": "cada campaña dejada fuera: modelo y errores ajustados sin ella; lluvia "
        "posible = la de las otras campañas (todo nov-mar al sembrar, ene-mar en enero)",
        "momentos": list(p.momentos),
        "titulos": {m: TITULO_MOMENTO.get(m, m) for m in p.momentos},
        "niveles": list(NIVELES),
        "intervalos": list(INTERVALOS),
        "capacidad_semana_t": _t(p.capacidad_semana),
        "calibracion": calibracion(p),
        # Cuántas campañas cubriría un pronóstico perfectamente calibrado, 90 % de las veces.
        "azar_90": {
            f"{i:g}": [int(binom.ppf(0.05, len(p.filas), i)), int(binom.ppf(0.95, len(p.filas), i))]
            for i in INTERVALOS
        },
        "oni": {
            "fuente": "NOAA CPC, Oceanic Niño Index (ONI)",
            "temporada": "ASO del año anterior a la cosecha",
            "ancho_nucleo_c": ANCHO_ONI,
            "por_campana": {str(c): v for c, v in oni.items()},
        },
    }
    if detalle:
        datos["campanas"] = [
            {
                "campana": f.campana,
                "llegado_t": _t(f.llegado),
                "llegado_semanal_t": [_t(float(v)) for v in f.llegado_semanal],
                "momentos": {
                    m: {
                        "total_t": [_t(float(v)) for v in f.ensambles[m].cuantiles_total()],
                        "semanal_t": [
                            [_t(float(v)) for v in fila]
                            for fila in f.ensambles[m].cuantiles_semana()
                        ],
                        "prob_sobre_capacidad": [
                            round(float(v), 3)
                            for v in f.ensambles[m].prob_sobre(p.capacidad_semana)
                        ],
                        "pit": round(f.pit(m), 3),
                        "crps_t": _t(f.crps(m)),
                    }
                    for m in (*MOMENTOS, "clima")
                },
            }
            for f in p.filas
        ]
    return datos
