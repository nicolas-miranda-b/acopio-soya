"""Modelos de rendimiento: recuperan parámetros conocidos y se validan sin mirar la campaña."""

from __future__ import annotations

import numpy as np
import numpy.typing as npt
import pytest

from acopio.modelos import (
    Cuadratico,
    Lineal,
    PorTramos,
    Validacion,
    ajustar_cuadratico,
    ajustar_lineal,
    ajustar_tramos,
    elegir,
    particiones,
    validar,
)
from acopio.pipeline import Resultado

Vector = npt.NDArray[np.float64]


def sintetico(
    modelo: Lineal | Cuadratico | PorTramos, ruido: float, n: int = 400, semilla: int = 3
) -> tuple[Vector, Vector]:
    rng = np.random.default_rng(semilla)
    x = rng.uniform(0.35, 1.25, n)
    return x, modelo.predecir(x) + rng.normal(0, ruido, n)


def test_recupera_una_recta() -> None:
    verdad = Lineal(a=0.8, b=2.1)
    x, y = sintetico(verdad, ruido=0.0)
    ajuste = ajustar_lineal(x, y)
    assert ajuste.a == pytest.approx(0.8)
    assert ajuste.b == pytest.approx(2.1)


def test_recupera_una_parabola() -> None:
    verdad = Cuadratico(a=-2.2, b=12.4, c=-7.5)
    x, y = sintetico(verdad, ruido=0.02)
    ajuste = ajustar_cuadratico(x, y)
    assert ajuste.a == pytest.approx(-2.2, abs=0.05)
    assert ajuste.b == pytest.approx(12.4, abs=0.15)
    assert ajuste.c == pytest.approx(-7.5, abs=0.1)
    assert ajuste.optimo_mm == pytest.approx(12.4 / 15 * 1000, rel=0.01)


def test_recupera_los_quiebres_de_una_meseta() -> None:
    verdad = PorTramos(
        nivel=2.75, pendiente_seca=5.3, pendiente_humeda=-2.0, quiebre_seco=0.65, quiebre_humedo=0.9
    )
    x, y = sintetico(verdad, ruido=0.02)
    ajuste = ajustar_tramos(x, y)
    assert ajuste.quiebre_seco == pytest.approx(0.65, abs=0.02)
    assert ajuste.quiebre_humedo == pytest.approx(0.9, abs=0.02)
    assert ajuste.nivel == pytest.approx(2.75, abs=0.02)
    assert ajuste.pendiente_seca == pytest.approx(5.3, rel=0.05)
    assert ajuste.pendiente_humeda == pytest.approx(-2.0, rel=0.1)


def test_los_quiebres_quedan_donde_hay_datos() -> None:
    x, y = sintetico(Lineal(1.0, 1.0), ruido=0.05, n=60)
    ajuste = ajustar_tramos(x, y, minimo_por_lado=5)
    ordenados = np.sort(x)
    assert ordenados[4] - 0.01 <= ajuste.quiebre_seco <= ajuste.quiebre_humedo
    assert ajuste.quiebre_humedo <= ordenados[-5] + 1e-9


def test_cada_campana_queda_fuera_una_vez() -> None:
    grupos = np.repeat(np.arange(2002, 2025), 5)
    vistas: list[int] = []
    probadas: list[int] = []
    for campana, ajuste, prueba in particiones(grupos):
        vistas.append(campana)
        probadas.extend(prueba.tolist())
        assert set(grupos[prueba]) == {campana}
        assert campana not in set(grupos[ajuste])
        assert len(ajuste) + len(prueba) == len(grupos)
    assert vistas == list(range(2002, 2025))
    assert sorted(probadas) == list(range(len(grupos)))  # cada fila se prueba una sola vez


def test_validacion_de_un_modelo_exacto() -> None:
    x, y = sintetico(Cuadratico(0.5, 4.0, -2.0), ruido=0.0, n=60)
    grupos = np.repeat(np.arange(12), 5)
    v = validar(ajustar_cuadratico, x, y, grupos)
    assert v.mae_fuera == pytest.approx(0, abs=1e-9)
    assert v.r2_fuera == pytest.approx(1)
    assert len(v.mae_por_campana) == 12
    assert np.isfinite(v.predicciones_fuera).all()


def test_fuera_de_muestra_no_es_mejor_que_dentro(resultado: Resultado) -> None:
    for v in resultado.validaciones.values():
        assert v.mae_fuera >= v.mae_dentro
        assert v.r2_fuera <= v.r2_dentro


def _validacion(modelo: Lineal | Cuadratico | PorTramos, mae: float, ee: float) -> Validacion:
    return Validacion(
        modelo=modelo,
        mae_dentro=mae,
        r2_dentro=0.9,
        mae_fuera=mae,
        r2_fuera=0.8,
        error_estandar=ee,
        predicciones_fuera=np.zeros(1),
        mae_por_campana={2002: mae},
    )


def test_elige_el_complejo_si_paga() -> None:
    tramos = _validacion(PorTramos(1, 1, 1, 0.6, 0.9), mae=0.10, ee=0.01)
    elegido, motivo = elegir(
        [
            _validacion(Lineal(1, 1), mae=0.30, ee=0.03),
            _validacion(Cuadratico(1, 1, 1), mae=0.15, ee=0.01),
            tramos,
        ]
    )
    assert elegido is tramos
    assert "complejidad extra se paga" in motivo


def test_prefiere_el_simple_dentro_de_un_error_estandar() -> None:
    cuadratico = _validacion(Cuadratico(1, 1, 1), mae=0.105, ee=0.01)
    elegido, motivo = elegir(
        [
            _validacion(Lineal(1, 1), mae=0.30, ee=0.03),
            cuadratico,
            _validacion(PorTramos(1, 1, 1, 0.6, 0.9), mae=0.10, ee=0.01),
        ]
    )
    assert elegido is cuadratico
    assert "más simple" in motivo


def test_en_los_datos_del_caso(resultado: Resultado) -> None:
    """El cuadrático es el de la demo; los rendimientos se simularon con una meseta."""
    cuadratico = resultado.validaciones["cuadratico"]
    assert cuadratico.modelo.parametros() == pytest.approx(
        {"a": -2.2581, "b": 12.3739, "c": -7.5491}, abs=5e-5
    )
    assert round(cuadratico.r2_dentro, 2) == 0.85
    assert resultado.elegido.nombre in resultado.validaciones
    mejor = min(resultado.validaciones.values(), key=lambda v: v.mae_fuera)
    assert resultado.elegido.mae_fuera <= mejor.mae_fuera + mejor.error_estandar


def test_la_validacion_elige_el_modelo_por_tramos(resultado: Resultado) -> None:
    """Lo que dice el README: el por tramos gana fuera de muestra y ningún simple queda cerca."""
    tramos = resultado.validaciones["tramos"]
    assert resultado.elegido is tramos
    umbral = tramos.mae_fuera + tramos.error_estandar
    for nombre in ("lineal", "cuadratico"):
        assert resultado.validaciones[nombre].mae_fuera > umbral, nombre
    # La simulación usa una meseta con quiebres en 650 y 900 mm: el seco se recupera bien.
    modelo = tramos.modelo.parametros()
    assert modelo["quiebre_seco"] * 1000 == pytest.approx(650, abs=30)
