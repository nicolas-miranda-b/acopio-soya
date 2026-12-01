"""Red de acopio: el plan habitual, el plan optimizado y la decisión antes de la cosecha.

La red es simulada (``config.py``): las cinco zonas, la planta propia y un acopio de terceros que
cobra por tonelada recibida. Se puede contratar silo bolsa en cada zona (guardar en el campo y
entregar semanas después) y turnos extra de recepción en la planta. El flete es por tonelada y
kilómetro, sobre la distancia en línea recta × 1,3 de rodeo. Lo que no se recibe a tiempo se va a
la competencia y se cobra como penalidad.

Tres planes para cada campaña, en las mismas unidades (t por semana, Bs por campaña):

* **habitual** (``plan_habitual``): cada zona entrega todo en la planta propia más cercana, sin
  silo ni turnos; lo que no se recibe en la semana hace cola y lo que pasa de N días de cola queda
  sin atender. Es una simulación con ``cola.simular_cola``, no una optimización.
* **perfecto** (``plan_perfecto``): el programa semanal resuelto sabiendo cómo viene el año.
* **robusto** (``plan_robusto``): un programa en dos etapas. La primera fija el silo por zona y los
  turnos por semana antes de la cosecha; la segunda opera cada campaña con esas capacidades. Se
  minimiza el costo promedio de las 23 campañas históricas, cada una con el mismo peso
  (aproximación por promedio muestral).

Lo que se contrata (bolsas de silo y turnos) es entero en los dos: la primera etapa se resuelve
como programa entero mixto (``scipy.optimize.milp``, HiGHS, con brecha de optimalidad cero) y la
segunda, con eso fijo, como programa lineal. Redondear hacia arriba la solución continua no es
óptimo y, cuando el programa lineal tiene varios óptimos, depende de cuál encuentra el solver.

Los escenarios seco, normal y lluvioso son tres de esas campañas: se muestran, no deciden. Los
promedios (costo esperado, valor de la información, ahorro) son sobre las 23 campañas.

Los tres pasan por ``costo`` y ``verificar``: la misma cuenta y las mismas restricciones. El
habitual cumple las restricciones del programa (sin silo ni turnos, que son enteros), así que el
perfecto nunca cuesta más que él; y el robusto, que fija la primera etapa sin saber el año, nunca
cuesta menos que el perfecto.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field, replace
from datetime import date, timedelta
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from scipy.sparse import coo_matrix, csr_matrix, vstack

from acopio.cola import simular_cola
from acopio.config import AcopioTerceros, Planta, SupuestosRed, Zona
from acopio.modelos import Modelo
from acopio.pronostico import Escenario, pronosticar

Vector = npt.NDArray[np.float64]

RADIO_TIERRA_KM = 6371.0
#: Toneladas (o Bs) por debajo de las cuales una diferencia es redondeo del solver.
TOLERANCIA_T = 1e-3
#: El solver da fracciones y restos de 1e-8: al redondear hacia arriba (solo para comparar con la
#: decisión entera) se descuenta una milésima de turno o de bolsa, para que 2,0000001 sea 2 y no 3.
HOLGURA_REDONDEO = 1e-3
#: Holgura (relativa y absoluta, en Bs) del costo al desempatar: la más chica que acepte HiGHS.
HOLGURAS_DESEMPATE = (1e-11, 1e-9, 1e-7)
#: Lo mismo para el programa entero, que trabaja con tolerancias más gruesas: 1e-9 del costo es
#: un centavo y medio en una campaña de Bs 15 millones.
HOLGURAS_ENTERAS = (1e-9, 1e-7)
NOMBRES_PLAN = ("habitual", "robusto", "perfecto")


def distancia_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia en línea recta entre dos puntos (fórmula del semiverseno), en km."""
    f1, f2 = math.radians(lat1), math.radians(lat2)
    df, dl = f2 - f1, math.radians(lon2 - lon1)
    a = math.sin(df / 2) ** 2 + math.cos(f1) * math.cos(f2) * math.sin(dl / 2) ** 2
    return 2 * RADIO_TIERRA_KM * math.asin(math.sqrt(a))


@dataclass(frozen=True)
class Destino:
    """Un lugar donde se recibe la soya."""

    clave: str
    nombre: str
    lat: float
    lon: float
    capacidad_dia: float  # t/día de recepción
    dias_semana: int
    tarifa_bs_t: float  # Bs por tonelada recibida (0 en la planta propia)
    propio: bool  # la planta de la empresa (el plan habitual solo entrega en las propias)

    @property
    def capacidad_semana(self) -> float:
        return self.capacidad_dia * self.dias_semana


@dataclass(frozen=True)
class Red:
    """Lo que no cambia entre escenarios: zonas, destinos, distancias, costos y topes."""

    zonas: tuple[str, ...]
    destinos: tuple[Destino, ...]
    km: npt.NDArray[np.float64] = field(repr=False)  # zona × destino, ruta (recta × rodeo)
    flete_bs_t: npt.NDArray[np.float64] = field(repr=False)  # zona × destino
    penalidad_bs_t: Vector = field(repr=False)  # por zona
    habitual: tuple[int, ...]  # destino habitual de cada zona
    turnos_en: int  # destino donde se pueden trabajar turnos extra (la planta propia)
    silo_bs_t: float
    silo_tope_t: float
    silo_bolsa_t: float
    turno_bs: float
    turno_t: float
    turnos_tope: float
    dias_cola: float

    @property
    def tarifa_bs_t(self) -> Vector:
        return np.array([d.tarifa_bs_t for d in self.destinos], dtype=np.float64)

    @property
    def capacidad_semana(self) -> Vector:
        return np.array([d.capacidad_semana for d in self.destinos], dtype=np.float64)

    @property
    def tope_cola(self) -> Vector:
        """Cola tolerada en cada destino (t): N días de su recepción diaria."""
        return np.array([self.dias_cola * d.capacidad_dia for d in self.destinos])


def armar_red(
    zonas: Sequence[Zona],
    planta: Planta,
    terceros: AcopioTerceros,
    supuestos: SupuestosRed,
) -> Red:
    """La red del caso: distancias, flete y penalidad por zona.

    La penalidad de una tonelada sin atender es el margen que se pierde más el flete que habría
    pagado hasta su planta habitual: como la tonelada que no llega no paga flete, sin ese término
    perder la soya de la zona más lejana parecería más barato que recibirla.
    """
    destinos = (
        Destino(
            "planta",
            f"Planta propia ({planta.lugar})",
            planta.lat,
            planta.lon,
            planta.recepcion_t_dia,
            planta.dias_semana,
            0.0,
            True,
        ),
        Destino(
            "terceros",
            f"Acopio de terceros ({terceros.lugar})",
            terceros.lat,
            terceros.lon,
            terceros.recepcion_t_dia,
            terceros.dias_semana,
            terceros.tarifa_bs_t,
            False,
        ),
    )
    if any(supuestos.dias_cola >= d.dias_semana for d in destinos):
        raise ValueError("la cola tolerada tiene que ser menor que una semana de recepción")
    km = np.array(
        [
            [distancia_km(z.lat, z.lon, d.lat, d.lon) * supuestos.rodeo for d in destinos]
            for z in zonas
        ]
    )
    flete = km * supuestos.flete_bs_t_km
    propios = [i for i, d in enumerate(destinos) if d.propio]
    habitual = tuple(min(propios, key=lambda d: float(km[z, d])) for z in range(len(zonas)))
    penalidad = supuestos.margen_bs_t + flete[np.arange(len(zonas)), list(habitual)]
    return Red(
        zonas=tuple(z.nombre for z in zonas),
        destinos=destinos,
        km=km,
        flete_bs_t=flete,
        penalidad_bs_t=np.asarray(penalidad, dtype=np.float64),
        habitual=habitual,
        turnos_en=propios[0],
        silo_bs_t=supuestos.silo_bs_t,
        silo_tope_t=supuestos.silo_tope_t,
        silo_bolsa_t=supuestos.silo_bolsa_t,
        turno_bs=supuestos.turno_bs,
        turno_t=supuestos.turno_t,
        turnos_tope=float(supuestos.turnos_tope_semana),
        dias_cola=supuestos.dias_cola,
    )


@dataclass(frozen=True)
class Plan:
    """Una campaña operada, semana a semana. Toneladas al cierre de cada semana."""

    nombre: str
    cosecha: npt.NDArray[np.float64] = field(repr=False)  # zona × semana: lo que se cosecha
    envio: npt.NDArray[np.float64] = field(repr=False)  # zona × destino × semana
    silo: npt.NDArray[np.float64] = field(repr=False)  # zona × semana: guardado en silo bolsa
    cola: npt.NDArray[np.float64] = field(repr=False)  # destino × semana: esperando recepción
    sin_atender: npt.NDArray[np.float64] = field(repr=False)  # zona × semana
    silo_contratado: Vector = field(repr=False)  # t de silo bolsa por zona
    turnos: Vector = field(repr=False)  # turnos extra por semana

    @property
    def recibido(self) -> npt.NDArray[np.float64]:
        """Destino × semana: cola anterior + lo que llega − cola al cierre."""
        llega = self.envio.sum(axis=0)
        anterior = np.concatenate([np.zeros((llega.shape[0], 1)), self.cola[:, :-1]], axis=1)
        return np.asarray(anterior + llega - self.cola, dtype=np.float64)

    @property
    def total_sin_atender(self) -> float:
        return float(self.sin_atender.sum())


def capacidad(plan: Plan, red: Red) -> npt.NDArray[np.float64]:
    """Destino × semana: lo que puede recibir cada destino, con los turnos extra."""
    semanas = plan.turnos.shape[0]
    cap = np.repeat(red.capacidad_semana[:, None], semanas, axis=1)
    cap[red.turnos_en] += red.turno_t * plan.turnos
    return cap


@dataclass(frozen=True)
class Costo:
    """Costo de una campaña, en Bs."""

    flete: float
    tarifas: float
    silo: float
    turnos: float
    penalidad: float

    @property
    def total(self) -> float:
        return self.flete + self.tarifas + self.silo + self.turnos + self.penalidad

    def como_dict(self) -> dict[str, float]:
        return {
            "flete": self.flete,
            "tarifas": self.tarifas,
            "silo": self.silo,
            "turnos": self.turnos,
            "penalidad": self.penalidad,
            "total": self.total,
        }


def costo(plan: Plan, red: Red) -> Costo:
    """Flete y tarifa de lo enviado, silo y turnos contratados, penalidad de lo sin atender."""
    return Costo(
        flete=float((plan.envio * red.flete_bs_t[:, :, None]).sum()),
        tarifas=float((plan.envio * red.tarifa_bs_t[None, :, None]).sum()),
        silo=float(red.silo_bs_t * plan.silo_contratado.sum()),
        turnos=float(red.turno_bs * plan.turnos.sum()),
        penalidad=float((plan.sin_atender * red.penalidad_bs_t[:, None]).sum()),
    )


def verificar(plan: Plan, red: Red, tolerancia: float = TOLERANCIA_T) -> list[str]:
    """Las restricciones del programa lineal: devuelve las que no se cumplen (vacío si todas)."""
    fallas: list[str] = []
    z, d, s = plan.envio.shape
    formas = {
        "cosecha": (plan.cosecha.shape, (z, s)),
        "silo": (plan.silo.shape, (z, s)),
        "cola": (plan.cola.shape, (d, s)),
        "sin_atender": (plan.sin_atender.shape, (z, s)),
        "silo_contratado": (plan.silo_contratado.shape, (z,)),
        "turnos": (plan.turnos.shape, (s,)),
    }
    for nombre, (forma, esperada) in formas.items():
        if forma != esperada:
            return [f"{nombre}: forma {forma}, se esperaba {esperada}"]
    if (z, d) != red.flete_bs_t.shape:
        return [f"el plan tiene {z} zonas y {d} destinos; la red, {red.flete_bs_t.shape}"]

    def revisar(condicion: npt.NDArray[np.bool_] | bool, texto: str) -> None:
        if not np.all(condicion):
            fallas.append(texto)

    for nombre in ("envio", "silo", "cola", "sin_atender", "silo_contratado", "turnos"):
        revisar(getattr(plan, nombre) >= -tolerancia, f"{nombre} negativo")
    silo_antes = np.concatenate([np.zeros((z, 1)), plan.silo[:, :-1]], axis=1)
    balance = plan.cosecha + silo_antes - plan.envio.sum(axis=1) - plan.silo - plan.sin_atender
    revisar(np.abs(balance) <= tolerancia, "no se conserva el grano en alguna zona y semana")
    revisar(np.abs(plan.silo[:, -1]) <= tolerancia, "queda soya en silo al cierre de la campaña")
    revisar(np.abs(plan.cola[:, -1]) <= tolerancia, "queda cola al cierre de la campaña")
    recibido = plan.recibido
    revisar(recibido >= -tolerancia, "un destino recibe una cantidad negativa")
    revisar(recibido <= capacidad(plan, red) + tolerancia, "un destino recibe más que su capacidad")
    revisar(plan.cola <= red.tope_cola[:, None] + tolerancia, "la cola pasa de lo tolerado")
    revisar(
        plan.silo <= plan.silo_contratado[:, None] + tolerancia, "el silo pasa de lo contratado"
    )
    revisar(plan.silo_contratado <= red.silo_tope_t + tolerancia, "el silo pasa del tope por zona")
    revisar(plan.turnos <= red.turnos_tope + tolerancia, "los turnos pasan del tope semanal")
    return fallas


def plan_habitual(red: Red, cosecha: npt.NDArray[np.float64]) -> Plan:
    """Cada zona entrega todo en su planta propia más cercana, sin silo ni turnos.

    La cola de cada planta sale de ``simular_cola`` con el tope de N días. Al cierre de la campaña
    no queda cola: lo que sigue esperando se va. Lo sin atender de cada semana se reparte entre
    las zonas de la planta en proporción a lo que cada una cosechó esa semana (alcanza porque la
    cola tolerada es menor que una semana de recepción: lo perdido nunca pasa de lo que llega).
    """
    zonas, semanas = cosecha.shape
    destinos = len(red.destinos)
    envio = np.zeros((zonas, destinos, semanas))
    cola = np.zeros((destinos, semanas))
    sin_atender = np.zeros((zonas, semanas))
    for d in sorted(set(red.habitual)):
        propias = [z for z in range(zonas) if red.habitual[z] == d]
        llega = cosecha[propias].sum(axis=0)
        destino = red.destinos[d]
        simulada = simular_cola(
            llega, destino.capacidad_dia, destino.dias_semana, max_dias_cola=red.dias_cola
        )
        perdido = simulada.sin_atender.copy()
        espera = simulada.cola.copy()
        perdido[-1] += espera[-1]
        espera[-1] = 0.0
        if (perdido > llega + TOLERANCIA_T).any():
            raise ValueError("lo sin atender no puede pasar de lo que llega en la semana")
        parte = np.divide(
            cosecha[propias], llega, out=np.zeros_like(cosecha[propias]), where=llega > 0
        )
        sin_atender[propias] = parte * perdido
        envio[propias, d, :] = cosecha[propias] - sin_atender[propias]
        cola[d] = espera
    return Plan(
        nombre="habitual",
        cosecha=np.asarray(cosecha, dtype=np.float64),
        envio=envio,
        silo=np.zeros((zonas, semanas)),
        cola=cola,
        sin_atender=sin_atender,
        silo_contratado=np.zeros(zonas),
        turnos=np.zeros(semanas),
    )


@dataclass(frozen=True)
class Solucion:
    """Lo que devuelve el programa: un plan por escenario y la primera etapa común."""

    planes: list[Plan]
    costo_esperado: float  # el objetivo: primera etapa + Σ peso × segunda etapa
    silo: Vector  # t de silo bolsa por zona (primera etapa)
    turnos: Vector  # turnos extra por semana (primera etapa)


class _Variables:
    """Numera las variables del programa lineal por bloques con nombre."""

    def __init__(self) -> None:
        self.n = 0

    def bloque(self, *forma: int) -> npt.NDArray[np.intp]:
        tam = math.prod(forma)
        indices = np.arange(self.n, self.n + tam, dtype=np.intp).reshape(forma)
        self.n += tam
        return indices


class _Filas:
    """Acumula filas de una matriz rala: cada fila es una lista de (columna, coeficiente)."""

    def __init__(self) -> None:
        self.filas: list[npt.NDArray[np.intp]] = []
        self.columnas: list[npt.NDArray[np.intp]] = []
        self.valores: list[Vector] = []
        self.lado: list[float] = []

    def agregar(self, terminos: Sequence[tuple[npt.ArrayLike, float]], lado: float) -> None:
        fila = len(self.lado)
        for columnas, coef in terminos:
            cols = np.atleast_1d(np.asarray(columnas, dtype=np.intp)).ravel()
            self.filas.append(np.full(cols.shape, fila, dtype=np.intp))
            self.columnas.append(cols)
            self.valores.append(np.full(cols.shape, coef, dtype=np.float64))
        self.lado.append(lado)

    def matriz(self, n: int) -> tuple[Any, Vector] | tuple[None, None]:
        if not self.lado:
            return None, None
        datos = np.concatenate(self.valores)
        filas = np.concatenate(self.filas)
        columnas = np.concatenate(self.columnas)
        a = coo_matrix((datos, (filas, columnas)), shape=(len(self.lado), n)).tocsr()
        return a, np.array(self.lado, dtype=np.float64)


Indices = npt.NDArray[np.intp]
#: Por escenario: envío (zona × destino × semana), silo, cola y sin atender.
Bloque = tuple[Indices, Indices, Indices, Indices]


@dataclass(frozen=True)
class _Programa:
    """El programa armado: costos, restricciones, límites y dónde está cada variable."""

    c: Vector
    a_ub: Any
    b_ub: Vector | None
    a_eq: Any
    b_eq: Vector | None
    bajo: Vector
    alto: Vector
    i_bolsas: Indices  # bolsas de silo por zona (primera etapa)
    i_turnos: Indices  # turnos por semana (primera etapa)
    bloques: list[Bloque]
    espera: Vector  # t·semana en cola y en silo, ponderadas: el criterio de desempate

    @property
    def limites(self) -> Vector:
        return np.column_stack([self.bajo, self.alto])


def _armar(
    red: Red,
    cosechas: Sequence[npt.NDArray[np.float64]],
    pesos: Sequence[float],
    fijo: tuple[Vector, Vector] | None,
) -> _Programa:
    """Programa semanal en dos etapas; con ``fijo`` la primera etapa queda fija.

    Variables, por escenario k: envío x[k,z,d,s], silo s[k,z,s], cola w[k,d,s] y sin atender
    u[k,z,s]; comunes a todos: bolsas de silo contratadas por zona y turnos por semana. El silo
    contratado se cuenta en bolsas para que la versión entera sea «bolsas enteras». Ver
    ``docs/metodo.md`` §10.
    """
    if len(cosechas) != len(pesos) or not cosechas:
        raise ValueError("hace falta un peso por escenario")
    nz, nd = red.flete_bs_t.shape
    ns = cosechas[0].shape[1]
    if any(h.shape != (nz, ns) for h in cosechas):
        raise ValueError("todas las cosechas tienen que ser zona × semana")
    var = _Variables()
    i_bolsas, i_turnos = var.bloque(nz), var.bloque(ns)
    bloques: list[Bloque] = [
        (var.bloque(nz, nd, ns), var.bloque(nz, ns), var.bloque(nd, ns), var.bloque(nz, ns))
        for _ in cosechas
    ]
    n = var.n

    c = np.zeros(n)
    c[i_bolsas] = red.silo_bs_t * red.silo_bolsa_t
    c[i_turnos] = red.turno_bs
    unitario = red.flete_bs_t[:, :, None] + red.tarifa_bs_t[None, :, None]
    bajo, alto = np.zeros(n), np.full(n, np.inf)
    alto[i_bolsas] = red.silo_tope_t / red.silo_bolsa_t
    alto[i_turnos] = red.turnos_tope
    if fijo is not None:
        bajo[i_bolsas] = alto[i_bolsas] = np.asarray(fijo[0]) / red.silo_bolsa_t
        bajo[i_turnos] = alto[i_turnos] = fijo[1]

    iguales, menores = _Filas(), _Filas()
    espera = np.zeros(n)
    for (x, s, w, u), cosecha, peso in zip(bloques, cosechas, pesos, strict=True):
        c[x] = peso * np.broadcast_to(unitario, x.shape)
        c[u] = peso * np.broadcast_to(red.penalidad_bs_t[:, None], u.shape)
        espera[s] = peso
        espera[w] = peso
        alto[s[:, -1]] = 0.0  # el silo se vacía antes del cierre
        alto[w] = np.broadcast_to(red.tope_cola[:, None], w.shape)
        alto[w[:, -1]] = 0.0  # y la cola también
        for z in range(nz):
            for t in range(ns):
                # cosecha + silo anterior = enviado + silo al cierre + sin atender
                terminos: list[tuple[npt.ArrayLike, float]] = [(x[z, :, t], 1), (s[z, t], 1)]
                if t > 0:
                    terminos.append((s[z, t - 1], -1))
                terminos.append((u[z, t], 1))
                iguales.agregar(terminos, float(cosecha[z, t]))
                # silo ≤ bolsas contratadas × t por bolsa
                menores.agregar([(s[z, t], 1), (i_bolsas[z], -red.silo_bolsa_t)], 0.0)
        for d in range(nd):
            for t in range(ns):
                anterior = [(w[d, t - 1], 1.0)] if t > 0 else []
                recibido = [*anterior, (x[:, d, t], 1.0), (w[d, t], -1.0)]
                extra = [(i_turnos[t], -red.turno_t)] if d == red.turnos_en else []
                menores.agregar([*recibido, *extra], float(red.capacidad_semana[d]))
                menores.agregar([(col, -coef) for col, coef in recibido], 0.0)  # recibido ≥ 0

    a_eq, b_eq = iguales.matriz(n)
    a_ub, b_ub = menores.matriz(n)
    return _Programa(c, a_ub, b_ub, a_eq, b_eq, bajo, alto, i_bolsas, i_turnos, bloques, espera)


@dataclass(frozen=True)
class Contrato:
    """La primera etapa entera y su costo esperado (el óptimo del programa entero)."""

    silo: Vector  # t de silo bolsa por zona, en bolsas enteras
    turnos: Vector  # turnos enteros por semana
    costo_esperado: float


def _milp(prog: _Programa, objetivo: Vector, extra: list[LinearConstraint]) -> Any:
    """``milp`` con bolsas y turnos enteros, hasta probar el óptimo (``mip_rel_gap = 0``)."""
    enteras = np.zeros(prog.c.shape[0], dtype=np.uint8)
    enteras[prog.i_bolsas] = 1
    enteras[prog.i_turnos] = 1
    restricciones = [LinearConstraint(prog.a_ub, -np.inf, prog.b_ub), *extra]
    if prog.a_eq is not None:
        restricciones.append(LinearConstraint(prog.a_eq, prog.b_eq, prog.b_eq))
    return milp(
        objetivo,
        integrality=enteras,
        bounds=Bounds(prog.bajo, prog.alto),
        constraints=restricciones,
        options={"mip_rel_gap": 0.0},
    )


def contratar(
    red: Red,
    cosechas: Sequence[npt.NDArray[np.float64]],
    pesos: Sequence[float],
    *,
    total_turnos: int | None = None,
) -> Contrato:
    """La primera etapa entera: silo en bolsas enteras (t) y turnos enteros por semana.

    Es el programa en dos etapas con bolsas y turnos enteros, resuelto con ``milp`` (HiGHS) hasta
    probar el óptimo: ni redondeo ni una solución «casi óptima» que pueda cambiar de una
    plataforma a otra. Suele haber varias primeras etapas con el mismo costo, así que se desempata
    en orden (cada criterio entre los empatados en el anterior):

    1. el costo esperado;
    2. las t·semana que el grano espera en cola y en silo, el mismo desempate de la segunda etapa
       (``resolver``): un turno en una semana o en la siguiente puede costar lo mismo si la cola
       pasa el grano de una a otra, pero no hace esperar lo mismo;
    3. el orden de la lista: bolsas en las primeras zonas y turnos en las primeras semanas. Una
       bolsa en una zona o en otra puede costar lo mismo y guardar lo mismo (el grano paga su
       flete igual, la semana que salga); sin este paso, cada plataforma elegía una zona.

    ``total_turnos`` obliga a reservar exactamente esa cantidad de turnos en la campaña (para
    medir cuánto vale un turno más o uno menos).
    """
    prog = _armar(red, cosechas, pesos, None)
    fijas = []
    if total_turnos is not None:
        suma = np.zeros((1, prog.c.shape[0]))
        suma[0, prog.i_turnos] = 1.0
        fijas.append(LinearConstraint(csr_matrix(suma), total_turnos, total_turnos))
    primera = _milp(prog, prog.c, fijas)
    if primera.status != 0:
        raise RuntimeError(f"el programa entero no se resolvió: {primera.message}")
    orden = np.zeros_like(prog.c)
    orden[prog.i_bolsas] = np.arange(1, prog.i_bolsas.size + 1)
    orden[prog.i_turnos] = prog.i_bolsas.size + np.arange(1, prog.i_turnos.size + 1)
    resultado = primera
    anterior, valor = prog.c, float(primera.fun)
    for objetivo in (prog.espera, orden):
        siguiente = None
        for holgura in HOLGURAS_ENTERAS:  # la más justa que el solver acepte
            tope = valor + abs(valor) * holgura + holgura
            cota = LinearConstraint(csr_matrix(anterior[None, :]), -np.inf, tope)
            prueba = _milp(prog, objetivo, [*fijas, cota])
            if prueba.status == 0:
                siguiente = prueba
                fijas.append(cota)
                break
        if siguiente is None:  # el solver no acepta ni la holgura más ancha: queda el anterior
            break
        resultado = siguiente
        anterior, valor = objetivo, float(siguiente.fun)
    x = np.asarray(resultado.x, dtype=np.float64)
    silo = np.round(x[prog.i_bolsas]) * red.silo_bolsa_t
    turnos = np.round(x[prog.i_turnos])
    return Contrato(
        np.asarray(silo, dtype=np.float64),
        np.asarray(turnos, dtype=np.float64),
        float(primera.fun),
    )


def resolver(
    red: Red,
    cosechas: Sequence[npt.NDArray[np.float64]],
    pesos: Sequence[float],
    nombre: str,
    fijo: tuple[Vector, Vector] | None = None,
    *,
    enteros: bool = False,
    desempatar: bool = True,
) -> Solucion:
    """Programa semanal en dos etapas (con un escenario de peso 1, el plan perfecto).

    * ``enteros``: la primera etapa en bolsas y turnos enteros (``contratar``); después se
      resuelve la segunda etapa con eso fijo.
    * ``fijo``: la primera etapa ya decidida (silo en t, turnos), para evaluarla.
    * Sin ninguno de los dos, el programa lineal con fracciones de bolsa y de turno.

    ``desempatar=False`` se salta el desempate cuando solo importa el costo.
    """
    if enteros and fijo is None:
        contrato = contratar(red, cosechas, pesos)
        fijo = (contrato.silo, contrato.turnos)
    prog = _armar(red, cosechas, pesos, fijo)
    primera = _resolver_lp(prog.c, prog.a_ub, prog.b_ub, prog.a_eq, prog.b_eq, prog.limites)
    resultado = primera
    if desempatar:
        # Entre los planes de costo mínimo, el que menos tiempo tiene grano esperando (t·semana
        # en cola y en silo). Sin esto la cola, que no cuesta, podría alargarse sin motivo, y el
        # solver elegiría cualquiera de los óptimos.
        fila = csr_matrix(prog.c[None, :])
        a_ub2 = fila if prog.a_ub is None else vstack([prog.a_ub, fila]).tocsr()
        for holgura in HOLGURAS_DESEMPATE:  # la más justa que el solver acepte
            tope = float(primera.fun) + abs(float(primera.fun)) * holgura + holgura
            b_ub2 = np.array([tope]) if prog.b_ub is None else np.append(prog.b_ub, tope)
            segunda = linprog(
                prog.espera,
                A_ub=a_ub2,
                b_ub=b_ub2,
                A_eq=prog.a_eq,
                b_eq=prog.b_eq,
                bounds=prog.limites,
                method="highs",
            )
            if segunda.status == 0:
                resultado = segunda
                break
    sol = np.maximum(np.asarray(resultado.x, dtype=np.float64), 0.0)  # restos de −1e-12
    if fijo is None:
        silo, turnos = sol[prog.i_bolsas] * red.silo_bolsa_t, sol[prog.i_turnos]
    else:  # lo fijado, sin los restos del solver
        silo = np.asarray(fijo[0], dtype=np.float64)
        turnos = np.asarray(fijo[1], dtype=np.float64)
    planes = [
        Plan(
            nombre=nombre,
            cosecha=np.asarray(cosecha, dtype=np.float64),
            envio=sol[x],
            silo=sol[s],
            cola=sol[w],
            sin_atender=sol[u],
            silo_contratado=silo.copy(),
            turnos=turnos.copy(),
        )
        for (x, s, w, u), cosecha in zip(prog.bloques, cosechas, strict=True)
    ]
    return Solucion(planes, float(prog.c @ sol), silo.copy(), turnos.copy())


def _resolver_lp(
    c: Vector, a_ub: Any, b_ub: Vector | None, a_eq: Any, b_eq: Vector | None, limites: Vector
) -> Any:
    """``linprog`` con HiGHS; falla con el mensaje del solver si no hay solución."""
    resultado = linprog(
        c, A_ub=a_ub, b_ub=b_ub, A_eq=a_eq, b_eq=b_eq, bounds=limites, method="highs"
    )
    if resultado.status != 0:
        raise RuntimeError(f"el programa lineal no se resolvió: {resultado.message}")
    return resultado


def plan_perfecto(red: Red, cosecha: npt.NDArray[np.float64]) -> Plan:
    """Una campaña conocida: bolsas y turnos enteros elegidos sabiendo el año."""
    return resolver(red, [cosecha], [1.0], "perfecto", enteros=True).planes[0]


def redondear(red: Red, silo: Vector, turnos: Vector) -> tuple[Vector, Vector]:
    """Silo en bolsas enteras y turnos enteros, siempre hacia arriba.

    No decide nada: es la regla de antes (redondear la solución continua), que se informa para
    compararla con la decisión entera.
    """
    bolsas = np.ceil(silo / red.silo_bolsa_t - HOLGURA_REDONDEO)
    silo_r = np.minimum(np.maximum(bolsas, 0) * red.silo_bolsa_t, red.silo_tope_t)
    turnos_r = np.minimum(np.maximum(np.ceil(turnos - HOLGURA_REDONDEO), 0), red.turnos_tope)
    return np.asarray(silo_r, dtype=np.float64), np.asarray(turnos_r, dtype=np.float64)


def operar(red: Red, cosecha: npt.NDArray[np.float64], silo: Vector, turnos: Vector) -> Plan:
    """La mejor operación de una campaña con el silo y los turnos ya contratados."""
    return resolver(red, [cosecha], [1.0], "robusto", fijo=(silo, turnos)).planes[0]


def costo_medio(
    red: Red, cosechas: Sequence[npt.NDArray[np.float64]], silo: Vector, turnos: Vector
) -> float:
    """Costo promedio de las campañas (peso igual) con el silo y los turnos dados."""
    peso = 1 / len(cosechas)
    sol = resolver(
        red, cosechas, [peso] * len(cosechas), "robusto", (silo, turnos), desempatar=False
    )
    return sol.costo_esperado


@dataclass(frozen=True)
class Robusto:
    """La decisión antes de la cosecha y cómo opera en cada escenario."""

    continuo: Solucion  # el programa lineal en dos etapas, con fracciones de bolsa y de turno
    silo: Vector  # lo que se contrata: bolsas enteras, por zona (t)
    turnos: Vector  # turnos enteros por semana
    planes: dict[str, Plan]  # la operación de cada escenario con lo contratado
    costo_esperado: float  # Σ peso × costo del escenario, con lo contratado


def plan_robusto(
    red: Red,
    cosechas: Mapping[str, npt.NDArray[np.float64]],
    pesos: Mapping[str, float],
) -> Robusto:
    """Bolsas por zona y turnos por semana, enteros, que minimizan el costo esperado.

    En el caso, los escenarios son las 23 campañas con el mismo peso (``decidir``). La solución
    continua (``continuo``) se guarda para mostrar qué pedía el programa lineal.
    """
    nombres = list(cosechas)
    lista, w = [cosechas[n] for n in nombres], [pesos[n] for n in nombres]
    continuo = resolver(red, lista, w, "robusto")
    entero = resolver(red, lista, w, "robusto", enteros=True)
    planes = dict(zip(nombres, entero.planes, strict=True))
    esperado = sum(pesos[n] * costo(planes[n], red).total for n in nombres)
    return Robusto(continuo, entero.silo, entero.turnos, planes, float(esperado))


def tercil_de(lluvia_total: Mapping[int, float]) -> dict[int, str]:
    """A qué tercil de lluvia total (seco, normal, lluvioso) pertenece cada campaña."""
    valores = np.array([lluvia_total[c] for c in lluvia_total], dtype=np.float64)
    q1, q2 = (float(q) for q in np.quantile(valores, [1 / 3, 2 / 3]))
    return {
        c: "seco" if mm <= q1 else "normal" if mm <= q2 else "lluvioso"
        for c, mm in lluvia_total.items()
    }


def pesos_terciles(
    lluvia_total: Mapping[int, float], campanas_escenario: Mapping[str, int]
) -> dict[str, float]:
    """Frecuencia de cada tercil de lluvia entre las campañas.

    No pondera la decisión (que usa las campañas con peso igual): explica por qué no se usa. Las
    campañas que representan al seco y al lluvioso tienen poca soya, así que estos pesos dirían que
    la planta se aprieta mucho menos seguido que en la historia.
    """
    terciles = tercil_de(lluvia_total)
    for nombre, campana in campanas_escenario.items():
        if terciles[campana] != nombre:
            raise ValueError(f"la campaña {campana} no está en el tercil {nombre}")
    total = len(terciles)
    return {
        nombre: sum(1 for t in terciles.values() if t == nombre) / total
        for nombre in campanas_escenario
    }


def matriz_cosecha(llegadas_zona: Mapping[str, Vector], zonas: Sequence[str]) -> Vector:
    """Zona × semana a partir de las llegadas de un escenario."""
    return np.array([llegadas_zona[z] for z in zonas], dtype=np.float64)


@dataclass(frozen=True)
class FilaCampana:
    """Los tres planes en una campaña real."""

    campana: int
    tercil: str
    acopio_t: float
    costo: dict[str, float]  # plan -> Bs
    sin_atender: dict[str, float]  # plan -> t


@dataclass(frozen=True)
class Variante:
    """La decisión con un supuesto cambiado (sensibilidad de la red)."""

    campo: str  # supuesto que cambia (campo de SupuestosRed, o "cupo_terceros_t_dia")
    valor: float  # su valor en la variante
    base: float  # su valor en el caso
    silo_t: float  # silo bolsa que contrata el robusto
    turnos: float  # turnos que reserva el robusto
    costo_esperado: dict[str, float]  # plan -> Bs, promedio en las campañas
    sin_atender: dict[str, float]  # plan -> t, promedio en las campañas
    campanas_cortas: dict[str, int]  # plan -> campañas con soya sin atender


@dataclass(frozen=True)
class Explicacion:
    """Por qué esa cantidad de turnos: el mejor plan con uno menos y con uno más, y el redondeo.

    Costos medios por campaña sobre las mismas campañas de la decisión (Bs).
    """

    costo_menos: float | None  # el mejor plan entero con un turno menos (None si no hay turnos)
    costo_mas: float | None  # con un turno más (None si ya están todos los posibles)
    campanas_que_usan: int  # campañas en que la planta recibe algo con los turnos reservados
    arriba_silo: Vector = field(repr=False)  # la solución continua redondeada hacia arriba
    arriba_turnos: Vector = field(repr=False)
    costo_arriba: float = 0.0  # su costo medio


@dataclass(frozen=True)
class Alternativa:
    """Otra forma de decidir una campaña dejada fuera, operada con lo que de verdad cosechó."""

    costo: float  # Bs, la operación semanal
    sin_atender: float  # t, la operación semanal
    silo_t: float
    turnos: Vector = field(repr=False)  # por semana
    llegada_planta: Vector = field(repr=False)  # t por semana que el plan manda a la planta


@dataclass(frozen=True)
class FilaFuera:
    """Una campaña decidida sin ella y operada con lo que de verdad cosechó."""

    campana: int
    acopio_t: float  # lo que llegó: la cosecha simulada de la campaña (con su ruido)
    pronosticado_t: float  # lo que daba el modelo ajustado sin la campaña
    silo_t: float  # lo que se habría contratado decidiendo con las demás campañas
    turnos: float
    costo: dict[str, float]  # plan -> Bs, con la cosecha de la campaña
    sin_atender: dict[str, float]  # plan -> t
    #: Lo que hace falta para pasar la campaña por la simulación hora por hora: t por semana que
    #: llegan a la planta (habitual: toda la cosecha) y los turnos por semana del robusto.
    llegada_planta: dict[str, Vector] = field(default_factory=dict, repr=False)
    turnos_semana: Vector | None = field(default=None, repr=False)
    #: Otras decisiones de la misma campaña: «enero» (con noviembre y diciembre conocidos) y
    #: «revisado» (la regla elegida hora por hora), si se pidieron.
    alternativas: dict[str, Alternativa] = field(default_factory=dict, repr=False)


@dataclass(frozen=True)
class PruebaFuera:
    """La decisión probada fuera de muestra: una fila por campaña dejada fuera."""

    filas: list[FilaFuera]

    def promedio(self, plan: str) -> float:
        return float(np.mean([f.costo[plan] for f in self.filas]))

    def sin_atender_promedio(self, plan: str) -> float:
        return float(np.mean([f.sin_atender[plan] for f in self.filas]))

    def cortas(self, plan: str) -> list[int]:
        """Campañas en que el plan deja soya sin atender."""
        return [f.campana for f in self.filas if f.sin_atender[plan] > TOLERANCIA_T]


@dataclass(frozen=True)
class ResultadoRed:
    """La decisión (sobre todas las campañas), sus planes y los tres escenarios que se muestran."""

    red: Red
    supuestos: SupuestosRed
    terceros: AcopioTerceros
    campanas_escenario: dict[str, int]  # seco, normal y lluvioso: los que se muestran
    terciles: dict[int, str]
    #: Frecuencia de cada tercil: no decide nada, explica por qué no se usa como peso.
    pesos_tercil: dict[str, float]
    planes: dict[str, dict[str, Plan]]  # plan -> escenario mostrado -> Plan
    robusto: Robusto = field(repr=False)  # decidido sobre todas las campañas, peso igual
    historia: list[FilaCampana] = field(default_factory=list, repr=False)
    variantes: list[Variante] = field(default_factory=list, repr=False)
    explicacion: Explicacion | None = field(default=None, repr=False)
    #: La decisión rehecha sin cada campaña (``prueba_fuera.py``); la agrega ``pipeline``.
    fuera: PruebaFuera | None = field(default=None, repr=False)

    def costo(self, plan: str, escenario: str) -> Costo:
        return costo(self.planes[plan][escenario], self.red)

    def esperado(self, plan: str) -> float:
        """Costo promedio del plan en todas las campañas (cada una pesa lo mismo)."""
        return float(np.mean([f.costo[plan] for f in self.historia]))

    def sin_atender_esperado(self, plan: str) -> float:
        """Soya sin atender promedio del plan en todas las campañas."""
        return float(np.mean([f.sin_atender[plan] for f in self.historia]))

    def campanas_cortas(self, plan: str) -> list[int]:
        """Campañas en que el plan deja soya sin atender."""
        return [f.campana for f in self.historia if f.sin_atender[plan] > TOLERANCIA_T]


#: Sensibilidad de la red: (supuesto, factor sobre su valor en el caso). El cupo del acopio de
#: terceros se lleva a cero aparte (``cupo_terceros_t_dia``).
VARIANTES: tuple[tuple[str, float], ...] = (
    ("margen_bs_t", 0.5),
    ("margen_bs_t", 2.0),
    ("silo_bs_t", 0.5),
    ("turno_bs", 2.0),
    ("cupo_terceros_t_dia", 0.0),
    ("cupo_terceros_t_dia", 2.0),
    ("dias_cola", 0.0),
    ("dias_cola", 2.0),
)


def decidir(red: Red, cosechas: Mapping[str, Vector]) -> tuple[Robusto, dict[str, dict[str, Plan]]]:
    """La decisión robusta sobre todas las campañas (peso igual) y los tres planes de cada una.

    Es la aproximación por promedio muestral: el costo esperado es el promedio de las campañas
    que ocurrieron. El robusto de cada campaña es la segunda etapa de la decisión.
    """
    peso = 1 / len(cosechas)
    robusto = plan_robusto(red, cosechas, dict.fromkeys(cosechas, peso))
    return robusto, {
        "habitual": {n: plan_habitual(red, h) for n, h in cosechas.items()},
        "robusto": robusto.planes,
        "perfecto": {n: plan_perfecto(red, h) for n, h in cosechas.items()},
    }


def variante(
    campo: str,
    factor: float,
    *,
    zonas: Sequence[Zona],
    planta: Planta,
    terceros: AcopioTerceros,
    supuestos: SupuestosRed,
    cosechas: Mapping[str, Vector],
) -> Variante:
    """Vuelve a decidir, sobre las mismas campañas, con un supuesto multiplicado por ``factor``."""
    if campo == "cupo_terceros_t_dia":
        base = terceros.recepcion_t_dia
        terceros = replace(terceros, recepcion_t_dia=base * factor)
    else:
        base = float(getattr(supuestos, campo))
        cambio: dict[str, Any] = {campo: base * factor}
        supuestos = replace(supuestos, **cambio)
    red = armar_red(zonas, planta, terceros, supuestos)
    robusto, planes = decidir(red, cosechas)
    return Variante(
        campo=campo,
        valor=base * factor,
        base=base,
        silo_t=float(robusto.silo.sum()),
        turnos=float(robusto.turnos.sum()),
        costo_esperado={
            p: float(np.mean([costo(planes[p][n], red).total for n in cosechas]))
            for p in NOMBRES_PLAN
        },
        sin_atender={
            p: float(np.mean([planes[p][n].total_sin_atender for n in cosechas]))
            for p in NOMBRES_PLAN
        },
        campanas_cortas={
            p: sum(1 for n in cosechas if planes[p][n].total_sin_atender > TOLERANCIA_T)
            for p in NOMBRES_PLAN
        },
    )


def explicar(red: Red, cosechas: Mapping[str, Vector], robusto: Robusto) -> Explicacion:
    """El mejor plan con un turno menos y con uno más, y el costo de redondear hacia arriba."""
    lista = list(cosechas.values())
    pesos = [1 / len(lista)] * len(lista)
    total = round(float(robusto.turnos.sum()))
    maximo = round(red.turnos_tope * robusto.turnos.shape[0])
    menos = (
        contratar(red, lista, pesos, total_turnos=total - 1).costo_esperado if total > 0 else None
    )
    mas = (
        contratar(red, lista, pesos, total_turnos=total + 1).costo_esperado
        if total < maximo
        else None
    )
    planta = red.capacidad_semana[red.turnos_en]
    usan = sum(
        1
        for p in robusto.planes.values()
        if (p.recibido[red.turnos_en] > planta + TOLERANCIA_T).any()
    )
    silo_r, turnos_r = redondear(red, robusto.continuo.silo, robusto.continuo.turnos)
    return Explicacion(
        costo_menos=menos,
        costo_mas=mas,
        campanas_que_usan=usan,
        arriba_silo=silo_r,
        arriba_turnos=turnos_r,
        costo_arriba=costo_medio(red, lista, silo_r, turnos_r),
    )


def costo_con_turnos(
    red: Red, cosechas: Sequence[npt.NDArray[np.float64]], total_turnos: int
) -> float:
    """El menor costo medio con exactamente ``total_turnos`` turnos (bolsas libres, enteras).

    Solo el costo: un programa entero sin desempate (el óptimo es único aunque el contrato que lo
    logra no lo sea).
    """
    prog = _armar(red, cosechas, [1 / len(cosechas)] * len(cosechas), None)
    suma = np.zeros((1, prog.c.shape[0]))
    suma[0, prog.i_turnos] = 1.0
    fija = LinearConstraint(csr_matrix(suma), total_turnos, total_turnos)
    resultado = _milp(prog, prog.c, [fija])
    if resultado.status != 0:
        raise RuntimeError(f"el programa entero no se resolvió: {resultado.message}")
    return float(resultado.fun)


def curva_turnos(
    red: Red, cosechas: Sequence[npt.NDArray[np.float64]], hasta: int
) -> dict[int, float]:
    """Costo medio por campaña según cuántos turnos se reservan, de 0 a ``hasta``.

    Cada punto es la mejor decisión entera con esa cantidad de turnos (el reparto entre semanas y
    las bolsas de silo se eligen solos). El mínimo de la curva es la decisión del caso.
    """
    return {k: costo_con_turnos(red, cosechas, k) for k in range(hasta + 1)}


def calcular_red(
    *,
    zonas: Sequence[Zona],
    planta: Planta,
    terceros: AcopioTerceros,
    supuestos: SupuestosRed,
    escenarios: Mapping[str, Escenario],
    campanas: Sequence[int],
    lluvia: Mapping[str, Mapping[int, float]],
    modelo: Modelo,
    curvas: Mapping[str, Vector],
    con_variantes: bool = True,
) -> ResultadoRed:
    """La decisión sobre todas las campañas y los tres planes en cada una y en cada escenario.

    La cosecha de cada campaña sale del pronóstico con el modelo elegido. Los escenarios seco,
    normal y lluvioso son tres de esas campañas: sus planes son los de su campaña.
    """
    red = armar_red(zonas, planta, terceros, supuestos)
    nombres_zona = [z.nombre for z in zonas]
    campanas_escenario = {n: e.campana for n, e in escenarios.items()}
    lluvia_total = {c: float(sum(lluvia[z][c] for z in nombres_zona)) for c in campanas}
    terciles = tercil_de(lluvia_total)
    pesos_tercil = pesos_terciles(lluvia_total, campanas_escenario)

    cosechas: dict[str, Vector] = {}
    acopio: dict[str, float] = {}
    for campana in campanas:
        e = pronosticar(
            nombre=terciles[campana],
            campana=campana,
            lluvia_campana={z: lluvia[z][campana] for z in nombres_zona},
            modelo=modelo,
            zonas=zonas,
            planta=planta,
            curvas=curvas,
        )
        cosechas[str(campana)] = matriz_cosecha(e.llegadas_zona, nombres_zona)
        acopio[str(campana)] = e.acopio_total
    for nombre, e in escenarios.items():  # el escenario es su campaña, la misma cosecha
        propia = matriz_cosecha(e.llegadas_zona, nombres_zona)
        if not np.allclose(propia, cosechas[str(e.campana)], rtol=0, atol=1e-9):
            raise ValueError(f"el escenario {nombre} no coincide con la campaña {e.campana}")

    robusto, por_campana = decidir(red, cosechas)
    historia = [
        FilaCampana(
            campana=int(c),
            tercil=terciles[int(c)],
            acopio_t=acopio[c],
            costo={p: costo(por_campana[p][c], red).total for p in NOMBRES_PLAN},
            sin_atender={p: por_campana[p][c].total_sin_atender for p in NOMBRES_PLAN},
        )
        for c in cosechas
    ]
    planes = {
        p: {n: por_campana[p][str(c)] for n, c in campanas_escenario.items()} for p in NOMBRES_PLAN
    }
    variantes = [
        variante(
            campo,
            factor,
            zonas=zonas,
            planta=planta,
            terceros=terceros,
            supuestos=supuestos,
            cosechas=cosechas,
        )
        for campo, factor in (VARIANTES if con_variantes else ())
    ]
    explicacion = explicar(red, cosechas, robusto) if con_variantes else None
    return ResultadoRed(
        red=red,
        supuestos=supuestos,
        terceros=terceros,
        campanas_escenario=campanas_escenario,
        terciles=terciles,
        pesos_tercil=pesos_tercil,
        planes=planes,
        robusto=robusto,
        historia=historia,
        variantes=variantes,
        explicacion=explicacion,
    )


def uso(plan: Plan, red: Red) -> dict[str, Vector]:
    """Semana a semana: cosecha, lo recibido en cada destino, capacidad de la planta, silo, cola."""
    recibido = plan.recibido
    columnas: dict[str, Vector] = {"cosecha_t": plan.cosecha.sum(axis=0)}
    for d, destino in enumerate(red.destinos):
        columnas[f"{destino.clave}_t"] = recibido[d]
    columnas["capacidad_planta_t"] = capacidad(plan, red)[red.turnos_en]
    columnas["turnos"] = plan.turnos
    columnas["silo_t"] = plan.silo.sum(axis=0)
    columnas["cola_t"] = plan.cola.sum(axis=0)
    columnas["sin_atender_t"] = plan.sin_atender.sum(axis=0)
    return {k: np.asarray(v, dtype=np.float64) for k, v in columnas.items()}


def _entero(valor: float) -> int:
    """Toneladas y bolivianos se informan enteros (y sin «−0» por restos del solver)."""
    return round(valor) if abs(valor) >= 0.5 else 0


def _plan_dict(plan: Plan, red: Red, *, semanal: bool) -> dict[str, Any]:
    c = costo(plan, red)
    recibido = plan.recibido.sum(axis=1)
    datos: dict[str, Any] = {
        "costo_bs": {k: _entero(v) for k, v in c.como_dict().items()},
        "sin_atender_t": _entero(plan.total_sin_atender),
        "recibido_t": {d.clave: _entero(float(recibido[i])) for i, d in enumerate(red.destinos)},
        "silo_t": {
            z: _entero(float(t)) for z, t in zip(red.zonas, plan.silo_contratado, strict=True)
        },
        "turnos": [round(float(t), 2) for t in plan.turnos],
        "cola_max_t": _entero(float(plan.cola.sum(axis=0).max())),
    }
    if semanal:
        datos["uso"] = {
            k: [_entero(float(v)) for v in serie] for k, serie in uso(plan, red).items()
        }
        datos["uso"]["turnos"] = [round(float(t), 2) for t in plan.turnos]
    return datos


def resumen_red(r: ResultadoRed, inicio: date, *, detalle: bool) -> dict[str, Any]:
    """Las cifras de la red, redondeadas: Bs y t enteros. ``detalle`` agrega semanas y campañas."""
    red = r.red
    nombres = list(r.campanas_escenario)
    esperado = {p: r.esperado(p) for p in NOMBRES_PLAN}
    sin_esperado = {p: r.sin_atender_esperado(p) for p in NOMBRES_PLAN}
    fallas = {p: r.campanas_cortas(p) for p in NOMBRES_PLAN}
    n_hist = len(r.historia)
    campanas = [f.campana for f in r.historia]
    semanas_turnos = [
        {"semana": (inicio + timedelta(weeks=s)).isoformat(), "turnos": int(t)}
        for s, t in enumerate(r.robusto.turnos)
        if t > 0
    ]
    datos: dict[str, Any] = {
        "aviso": AVISO_RED,
        "moneda": "Bs",
        "unidad": "t",
        "horizonte": "una campaña: 12 semanas de llegada desde el lunes "
        f"{inicio.isoformat()} (calendario nominal)",
        "primera_semana": inicio.isoformat(),
        "supuestos": {k: _numero(v) for k, v in asdict(r.supuestos).items()},
        "destinos": [
            {
                "clave": d.clave,
                "nombre": d.nombre,
                "lat": d.lat,
                "lon": d.lon,
                "recepcion_t_dia": _numero(d.capacidad_dia),
                "dias_semana": d.dias_semana,
                "tarifa_bs_t": _numero(d.tarifa_bs_t),
                "propio": d.propio,
            }
            for d in red.destinos
        ],
        "zonas": [
            {
                "zona": z,
                "destino_habitual": red.destinos[red.habitual[i]].clave,
                "km": {d.clave: round(float(red.km[i, j]), 1) for j, d in enumerate(red.destinos)},
                "flete_bs_t": {
                    d.clave: round(float(red.flete_bs_t[i, j]), 2)
                    for j, d in enumerate(red.destinos)
                },
                "penalidad_bs_t": round(float(red.penalidad_bs_t[i]), 2),
            }
            for i, z in enumerate(red.zonas)
        ],
        "pesos": {
            "criterio": "promedio muestral: las campañas históricas, cada una con el mismo peso",
            "campanas": campanas,
            "peso": round(1 / n_hist, 4),
        },
        "pesos_tercil": {n: round(p, 4) for n, p in r.pesos_tercil.items()},
        "campanas_por_tercil": {n: sum(1 for t in r.terciles.values() if t == n) for n in nombres},
        "decision": {
            "silo_t": {
                z: _entero(float(t)) for z, t in zip(red.zonas, r.robusto.silo, strict=True)
            },
            "silo_total_t": _entero(float(r.robusto.silo.sum())),
            "turnos": [int(t) for t in r.robusto.turnos],
            "turnos_total": int(r.robusto.turnos.sum()),
            "semanas_con_turnos": semanas_turnos,
            "costo_contratado_bs": _entero(
                red.silo_bs_t * float(r.robusto.silo.sum())
                + red.turno_bs * float(r.robusto.turnos.sum())
            ),
            "sin_redondear": {
                "silo_t": round(float(r.robusto.continuo.silo.sum()), 1),
                "turnos": [round(float(t), 2) for t in r.robusto.continuo.turnos],
            },
            "no_alcanza": {
                str(f.campana): _entero(f.sin_atender["robusto"])
                for f in r.historia
                if f.campana in fallas["robusto"]
            },
            "n_campanas": n_hist,
            "campanas_con_sin_atender": {p: len(c) for p, c in fallas.items()},
            "explicacion": _explicacion_dict(r),
        },
        "planes": {
            n: {
                "campana": r.campanas_escenario[n],
                **{p: _plan_dict(r.planes[p][n], red, semanal=detalle) for p in NOMBRES_PLAN},
            }
            for n in nombres
        },
        "esperado_bs": {p: _entero(v) for p, v in esperado.items()},
        "sin_atender_esperado_t": {p: _entero(v) for p, v in sin_esperado.items()},
        "valor_informacion_bs": _entero(esperado["robusto"] - esperado["perfecto"]),
        "ahorro_robusto_bs": _entero(esperado["habitual"] - esperado["robusto"]),
        "por_escenario": {
            n: {
                "ahorro_robusto_bs": _entero(
                    r.costo("habitual", n).total - r.costo("robusto", n).total
                ),
                "valor_informacion_bs": _entero(
                    r.costo("robusto", n).total - r.costo("perfecto", n).total
                ),
            }
            for n in nombres
        },
        "historia": {
            "campanas": n_hist,
            "promedio_bs": {
                p: _entero(sum(f.costo[p] for f in r.historia) / n_hist) for p in fallas
            },
            "sin_atender_promedio_t": {
                p: _entero(sum(f.sin_atender[p] for f in r.historia) / n_hist) for p in fallas
            },
            "campanas_con_sin_atender": fallas,
        },
        "sensibilidad": [
            {
                "supuesto": v.campo,
                "valor": _numero(round(v.valor, 4)),
                "valor_caso": _numero(round(v.base, 4)),
                "silo_t": _entero(v.silo_t),
                "turnos": round(v.turnos),
                "esperado_bs": {p: _entero(c) for p, c in v.costo_esperado.items()},
                "sin_atender_esperado_t": {p: _entero(t) for p, t in v.sin_atender.items()},
                "campanas_con_sin_atender": dict(v.campanas_cortas),
            }
            for v in r.variantes
        ],
    }
    if r.fuera is not None:
        datos["fuera_de_muestra"] = _fuera_dict(r.fuera, detalle=detalle)
    if detalle:
        datos["historia"]["filas"] = [
            {
                "campana": f.campana,
                "tercil": f.tercil,
                "acopio_t": _entero(f.acopio_t),
                "costo_bs": {p: _entero(c) for p, c in f.costo.items()},
                "sin_atender_t": {p: _entero(t) for p, t in f.sin_atender.items()},
            }
            for f in r.historia
        ]
    return datos


def _explicacion_dict(r: ResultadoRed) -> dict[str, Any] | None:
    """Uno menos, uno más y el redondeo hacia arriba, en Bs por campaña."""
    e = r.explicacion
    if e is None:
        return None
    base = r.robusto.costo_esperado
    return {
        "costo_bs": _entero(base),
        "costo_un_turno_menos_bs": None if e.costo_menos is None else _entero(e.costo_menos),
        "costo_un_turno_mas_bs": None if e.costo_mas is None else _entero(e.costo_mas),
        "campanas_que_usan_turnos": e.campanas_que_usan,
        "redondeo_hacia_arriba": {
            "turnos": [int(t) for t in e.arriba_turnos],
            "turnos_total": int(e.arriba_turnos.sum()),
            "silo_total_t": _entero(float(e.arriba_silo.sum())),
            "costo_bs": _entero(e.costo_arriba),
            "costo_extra_bs": _entero(e.costo_arriba - base),
        },
    }


def _fuera_dict(fuera: PruebaFuera, *, detalle: bool) -> dict[str, Any]:
    """La decisión rehecha sin cada campaña: promedios, campañas cortas y lo contratado."""
    esperado = {p: fuera.promedio(p) for p in NOMBRES_PLAN}
    cortas = {p: fuera.cortas(p) for p in NOMBRES_PLAN}
    turnos = [f.turnos for f in fuera.filas]
    silo = [f.silo_t for f in fuera.filas]
    datos: dict[str, Any] = {
        "criterio": "cada campaña decidida sin ella (modelo de rendimiento y decisión rehechos "
        "con las demás) y operada con su cosecha simulada, no con la pronosticada",
        "n_campanas": len(fuera.filas),
        "esperado_bs": {p: _entero(v) for p, v in esperado.items()},
        "sin_atender_esperado_t": {p: _entero(fuera.sin_atender_promedio(p)) for p in NOMBRES_PLAN},
        "campanas_con_sin_atender": cortas,
        "no_alcanza": {
            str(f.campana): _entero(f.sin_atender["robusto"])
            for f in fuera.filas
            if f.campana in cortas["robusto"]
        },
        "ahorro_robusto_bs": _entero(esperado["habitual"] - esperado["robusto"]),
        "valor_informacion_bs": _entero(esperado["robusto"] - esperado["perfecto"]),
        "turnos": {"min": round(min(turnos)), "max": round(max(turnos))},
        "silo_t": {"min": _entero(min(silo)), "max": _entero(max(silo))},
    }
    if detalle:
        datos["filas"] = [
            {
                "campana": f.campana,
                "acopio_t": _entero(f.acopio_t),
                "pronosticado_t": _entero(f.pronosticado_t),
                "silo_t": _entero(f.silo_t),
                "turnos": round(f.turnos),
                "costo_bs": {p: _entero(c) for p, c in f.costo.items()},
                "sin_atender_t": {p: _entero(s) for p, s in f.sin_atender.items()},
            }
            for f in fuera.filas
        ]
    return datos


def _numero(valor: float | int | bool | str) -> float | int | bool | str:
    """6500.0 → 6500 en el JSON; 0.6 → 0.6."""
    if isinstance(valor, float) and valor.is_integer():
        return int(valor)
    return valor


AVISO_RED = (
    "Red de acopio simulada: la ubicación de la planta y del acopio de terceros, el flete, las "
    "tarifas, el silo bolsa, los turnos y la penalidad son supuestos. Las cosechas salen del "
    "pronóstico con lluvia real; el ahorro es de escenario, no medido."
)
