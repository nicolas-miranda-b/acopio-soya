"""Modelos de rendimiento según la lluvia y su validación dejando una campaña fuera.

Variable explicativa ``x``: lluvia de noviembre a marzo en miles de mm (0,65 = 650 mm), la misma
escala de los coeficientes que usa la página. Respuesta ``y``: rendimiento relativo a la región
(t/ha dividido por el factor de la zona).

Modelos, del más simple al más complejo:

* **lineal**: ``y = a + b·x`` (2 parámetros);
* **cuadrático**: ``y = a + b·x + c·x²`` (3 parámetros);
* **por tramos**: meseta entre dos quiebres, con una recta a cada lado
  ``y = nivel + p_seca·min(x − k₁, 0) + p_húmeda·max(x − k₂, 0)`` (5 parámetros: los quiebres se
  buscan en una grilla de 10 mm y el resto por mínimos cuadrados).

Validación: cada campaña se deja fuera una vez, se ajusta con las demás y se predicen sus cinco
zonas. Se deja fuera la campaña entera y no una fila porque las zonas de un mismo verano
comparten el clima: dejar fuera una fila filtraría información del año a probar.

Elección: regla de un error estándar. Se toma el modelo con menor error medio absoluto fuera de
muestra y, si uno más simple queda a menos de un error estándar de él, se prefiere el más simple.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from typing import ClassVar, Protocol

import numpy as np
import numpy.typing as npt

from acopio.formato import num

Vector = npt.NDArray[np.float64]
Indices = npt.NDArray[np.intp]


class Modelo(Protocol):
    """Un modelo ajustado: predice el rendimiento relativo a partir de ``x``."""

    nombre: ClassVar[str]
    titulo: ClassVar[str]
    n_parametros: ClassVar[int]

    def predecir(self, x: Vector) -> Vector: ...

    def parametros(self) -> dict[str, float]: ...


@dataclass(frozen=True)
class Lineal:
    a: float
    b: float
    nombre: ClassVar[str] = "lineal"
    titulo: ClassVar[str] = "Lineal"
    n_parametros: ClassVar[int] = 2

    def predecir(self, x: Vector) -> Vector:
        return self.a + self.b * np.asarray(x, dtype=np.float64)

    def parametros(self) -> dict[str, float]:
        return {"a": self.a, "b": self.b}


@dataclass(frozen=True)
class Cuadratico:
    a: float
    b: float
    c: float
    nombre: ClassVar[str] = "cuadratico"
    titulo: ClassVar[str] = "Cuadrático"
    n_parametros: ClassVar[int] = 3

    def predecir(self, x: Vector) -> Vector:
        x = np.asarray(x, dtype=np.float64)
        return self.a + self.b * x + self.c * x**2

    def parametros(self) -> dict[str, float]:
        return {"a": self.a, "b": self.b, "c": self.c}

    @property
    def optimo_mm(self) -> float:
        """Lluvia del máximo de la parábola (si ``c < 0``), en mm."""
        return -self.b / (2 * self.c) * 1000


@dataclass(frozen=True)
class PorTramos:
    nivel: float  # rendimiento de la meseta
    pendiente_seca: float  # por unidad de x (miles de mm) bajo el quiebre seco
    pendiente_humeda: float  # por unidad de x sobre el quiebre húmedo
    quiebre_seco: float  # k₁, en miles de mm
    quiebre_humedo: float  # k₂, en miles de mm
    nombre: ClassVar[str] = "tramos"
    titulo: ClassVar[str] = "Por tramos"
    n_parametros: ClassVar[int] = 5

    def predecir(self, x: Vector) -> Vector:
        x = np.asarray(x, dtype=np.float64)
        return (
            self.nivel
            + self.pendiente_seca * np.minimum(x - self.quiebre_seco, 0)
            + self.pendiente_humeda * np.maximum(x - self.quiebre_humedo, 0)
        )

    def parametros(self) -> dict[str, float]:
        return {
            "nivel": self.nivel,
            "pendiente_seca": self.pendiente_seca,
            "pendiente_humeda": self.pendiente_humeda,
            "quiebre_seco": self.quiebre_seco,
            "quiebre_humedo": self.quiebre_humedo,
        }


def ajustar_lineal(x: Vector, y: Vector) -> Lineal:
    """Mínimos cuadrados ordinarios."""
    diseno = np.column_stack([np.ones_like(x), x])
    coef, *_ = np.linalg.lstsq(diseno, y, rcond=None)
    return Lineal(float(coef[0]), float(coef[1]))


def ajustar_cuadratico(x: Vector, y: Vector) -> Cuadratico:
    """Mínimos cuadrados ordinarios sobre ``[1, x, x²]`` (lo mismo que hace la demo)."""
    diseno = np.column_stack([np.ones_like(x), x, x**2])
    coef, *_ = np.linalg.lstsq(diseno, y, rcond=None)
    return Cuadratico(float(coef[0]), float(coef[1]), float(coef[2]))


def ajustar_tramos(x: Vector, y: Vector, paso: float = 0.01, minimo_por_lado: int = 5) -> PorTramos:
    """Meseta con dos quiebres: grilla para ``k₁ ≤ k₂`` y mínimos cuadrados para el resto.

    Los quiebres se buscan entre el ``minimo_por_lado``-ésimo valor más chico de ``x`` y el
    ``minimo_por_lado``-ésimo más grande, para que cada recta tenga datos. Ante un empate gana el
    primer par de la grilla.
    """
    ordenados = np.sort(x)
    desde, hasta = ordenados[minimo_por_lado - 1], ordenados[-minimo_por_lado]
    grilla = np.round(np.arange(np.ceil(desde / paso) * paso, hasta + 1e-9, paso), 6)
    k1, k2 = np.meshgrid(grilla, grilla, indexing="ij")
    validos = k1 <= k2
    k1, k2 = k1[validos], k2[validos]
    seca = np.minimum(x[None, :] - k1[:, None], 0)
    humeda = np.maximum(x[None, :] - k2[:, None], 0)
    diseno = np.stack([np.ones_like(seca), seca, humeda], axis=2)
    xtx = np.einsum("pni,pnj->pij", diseno, diseno)
    xty = np.einsum("pni,n->pi", diseno, y)
    coef = np.einsum("pij,pj->pi", np.linalg.pinv(xtx), xty)
    residuos = y[None, :] - np.einsum("pni,pi->pn", diseno, coef)
    mejor = int(np.argmin((residuos**2).sum(axis=1)))
    final = np.column_stack([np.ones_like(x), seca[mejor], humeda[mejor]])
    c, *_ = np.linalg.lstsq(final, y, rcond=None)
    return PorTramos(float(c[0]), float(c[1]), float(c[2]), float(k1[mejor]), float(k2[mejor]))


class TramosAnidados:
    """El mismo ajuste por tramos, rehecho rápido dejando fuera campañas enteras.

    La validación anidada del pronóstico probabilístico ajusta el modelo cientos de veces, cada
    vez sin una o dos campañas. Armar el diseño de todos los pares de quiebres es lo que cuesta, así
    que se arma una vez con todos los datos y se guardan, por campaña y par, las sumas
    ``XᵀX``, ``Xᵀy`` e ``yᵀy``. Sin unas campañas, cada suma es la de las que quedan; la grilla es
    la que usaría ``ajustar_tramos`` con esos datos (el quinto valor de cada lado), y el par elegido
    se vuelve a ajustar con ``lstsq`` como allí.
    """

    def __init__(
        self,
        x: Vector,
        y: Vector,
        grupos: npt.NDArray[np.int_],
        paso: float = 0.01,
        minimo_por_lado: int = 5,
    ) -> None:
        self.x, self.y, self.grupos = x, y, grupos
        self.paso, self.minimo = paso, minimo_por_lado
        ordenados = np.sort(x)
        desde, hasta = ordenados[minimo_por_lado - 1], ordenados[-minimo_por_lado]
        grilla = np.round(np.arange(np.ceil(desde / paso) * paso, hasta + 1e-9, paso), 6)
        k1, k2 = np.meshgrid(grilla, grilla, indexing="ij")
        validos = k1 <= k2
        self.k1, self.k2 = k1[validos], k2[validos]
        seca = np.minimum(x[None, :] - self.k1[:, None], 0)
        humeda = np.maximum(x[None, :] - self.k2[:, None], 0)
        diseno = np.stack([np.ones_like(seca), seca, humeda], axis=2)
        self.campanas = [int(g) for g in np.unique(grupos)]
        filas = [np.flatnonzero(grupos == g) for g in self.campanas]
        self.xtx = np.array([np.einsum("pni,pnj->pij", diseno[:, f], diseno[:, f]) for f in filas])
        self.xty = np.array([np.einsum("pni,n->pi", diseno[:, f], y[f]) for f in filas])
        self.yty = np.array([float(y[f] @ y[f]) for f in filas])

    def ajustar_sin(self, fuera: Iterable[int]) -> PorTramos:
        """El modelo por tramos ajustado sin las campañas ``fuera``."""
        excluidas = set(fuera)
        quedan = np.array([c not in excluidas for c in self.campanas])
        filas = ~np.isin(self.grupos, list(excluidas))
        x, y = self.x[filas], self.y[filas]
        ordenados = np.sort(x)
        desde, hasta = ordenados[self.minimo - 1], ordenados[-self.minimo]
        inicio = round(float(np.ceil(desde / self.paso) * self.paso), 6)
        pares = (self.k1 >= inicio - 1e-9) & (self.k2 <= hasta + 1e-9)
        a = self.xtx[quedan].sum(axis=0)[pares]
        b = self.xty[quedan].sum(axis=0)[pares]
        coef = np.linalg.solve(a, b[:, :, None])[:, :, 0]  # 3 × 3 con datos a cada lado
        sce = self.yty[quedan].sum() - 2 * np.einsum("pi,pi->p", coef, b)
        sce = sce + np.einsum("pi,pij,pj->p", coef, a, coef)
        mejor = int(np.argmin(sce))
        k1, k2 = float(self.k1[pares][mejor]), float(self.k2[pares][mejor])
        final = np.column_stack([np.ones_like(x), np.minimum(x - k1, 0), np.maximum(x - k2, 0)])
        c, *_ = np.linalg.lstsq(final, y, rcond=None)
        return PorTramos(float(c[0]), float(c[1]), float(c[2]), k1, k2)


Ajustador = Callable[[Vector, Vector], Modelo]

#: Del más simple al más complejo.
AJUSTADORES: dict[str, Ajustador] = {
    "lineal": ajustar_lineal,
    "cuadratico": ajustar_cuadratico,
    "tramos": ajustar_tramos,
}


def ajustador_sin(
    ajustador: Ajustador, x: Vector, y: Vector, grupos: npt.NDArray[np.int_]
) -> Callable[[Iterable[int]], Modelo]:
    """Ajusta ``ajustador`` sin unas campañas; para el por tramos, con ``TramosAnidados``."""
    if ajustador is ajustar_tramos:
        return TramosAnidados(x, y, grupos).ajustar_sin

    def ajustar(fuera: Iterable[int]) -> Modelo:
        quedan = ~np.isin(grupos, list(fuera))
        return ajustador(x[quedan], y[quedan])

    return ajustar


def mae(y: Vector, pred: Vector) -> float:
    return float(np.abs(y - pred).mean())


def r2(y: Vector, pred: Vector) -> float:
    """1 − SCE/SCT, con la suma de cuadrados total alrededor de la media de ``y``."""
    return 1 - float(((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum())


def particiones(grupos: npt.NDArray[np.int_]) -> Iterator[tuple[int, Indices, Indices]]:
    """Por cada campaña, en orden: (campaña, índices para ajustar, índices para probar)."""
    for grupo in np.unique(grupos):
        yield int(grupo), np.flatnonzero(grupos != grupo), np.flatnonzero(grupos == grupo)


@dataclass(frozen=True)
class Validacion:
    """Resultado de un modelo: ajuste con todo y error dejando cada campaña fuera."""

    modelo: Modelo
    mae_dentro: float
    r2_dentro: float
    mae_fuera: float
    r2_fuera: float
    error_estandar: float  # del MAE fuera de muestra, entre campañas
    predicciones_fuera: Vector = field(repr=False)
    mae_por_campana: dict[int, float] = field(repr=False)

    @property
    def nombre(self) -> str:
        return self.modelo.nombre


def validar(ajustador: Ajustador, x: Vector, y: Vector, grupos: npt.NDArray[np.int_]) -> Validacion:
    """Ajuste con todos los datos y validación dejando una campaña fuera."""
    completo = ajustador(x, y)
    dentro = completo.predecir(x)
    fuera = np.full_like(y, np.nan)
    por_campana: dict[int, float] = {}
    for grupo, ajuste, prueba in particiones(grupos):
        modelo = ajustador(x[ajuste], y[ajuste])
        fuera[prueba] = modelo.predecir(x[prueba])
        por_campana[grupo] = mae(y[prueba], fuera[prueba])
    errores = np.array(list(por_campana.values()))
    return Validacion(
        modelo=completo,
        mae_dentro=mae(y, dentro),
        r2_dentro=r2(y, dentro),
        mae_fuera=mae(y, fuera),
        r2_fuera=r2(y, fuera),
        error_estandar=float(errores.std(ddof=1) / np.sqrt(len(errores))),
        predicciones_fuera=fuera,
        mae_por_campana=por_campana,
    )


def elegir(validaciones: list[Validacion]) -> tuple[Validacion, str]:
    """Regla de un error estándar; devuelve el elegido y el porqué en una frase."""
    mejor = min(validaciones, key=lambda v: v.mae_fuera)
    umbral = mejor.mae_fuera + mejor.error_estandar
    elegido = min(
        (v for v in validaciones if v.mae_fuera <= umbral), key=lambda v: v.modelo.n_parametros
    )
    otros = [v for v in validaciones if v is not elegido]
    detalle = " y ".join(f"el {v.modelo.titulo.lower()} {num(v.mae_fuera, 3)}" for v in otros)
    if elegido is mejor:
        simples = [v for v in otros if v.modelo.n_parametros < elegido.modelo.n_parametros]
        cierre = (
            "ningún modelo más simple queda dentro de un error estándar "
            f"({num(mejor.error_estandar, 3)} t/ha), así que la complejidad extra se paga"
            if simples
            else "además es el más simple"
        )
        motivo = (
            "Tiene el menor error fuera de muestra "
            f"({num(elegido.mae_fuera, 3)} t/ha; {detalle}) y {cierre}."
        )
    else:
        motivo = (
            "Queda a menos de un error estándar "
            f"({num(mejor.error_estandar, 3)} t/ha) del mejor, el {mejor.modelo.titulo.lower()} "
            f"({num(mejor.mae_fuera, 3)} t/ha), y es más simple."
        )
    return elegido, motivo
