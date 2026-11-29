"""Simulación semanal de la cola: conservación, límites y monotonía."""

from __future__ import annotations

from itertools import pairwise

import numpy as np
import pytest

from acopio.cola import simular_cola


def test_caso_a_mano() -> None:
    # capacidad 20 t/semana: la semana 2 llegan 30, se reciben 20 y quedan 10 para la 3.
    cola = simular_cola(np.array([10.0, 30.0, 5.0]), capacidad_dia=2, dias_semana=10)
    assert cola.recibido.tolist() == [10, 20, 15]
    assert cola.cola.tolist() == [0, 10, 0]
    assert cola.semanas_sobre == 1
    assert cola.semanas_con_cola == 1
    assert cola.cola_max == 10
    assert cola.dias_cola == 5  # 10 t a 2 t/día
    assert cola.cola_final == 0
    assert cola.semana_pico == 1


@pytest.mark.parametrize("semilla", range(40))
def test_conservacion_semana_a_semana(semilla: int) -> None:
    rng = np.random.default_rng(semilla)
    llegadas = rng.gamma(2.0, 15_000, size=int(rng.integers(5, 20)))
    capacidad = float(rng.uniform(1_000, 12_000))
    cola = simular_cola(llegadas, capacidad, int(rng.integers(5, 8)))
    # Lo que llegó hasta cada semana = lo recibido hasta esa semana + la cola de esa semana.
    assert np.allclose(np.cumsum(cola.llegadas), np.cumsum(cola.recibido) + cola.cola)
    assert (cola.recibido <= cola.capacidad_semana + 1e-9).all()
    assert (cola.cola >= 0).all()
    assert (cola.recibido >= 0).all()


def test_sin_cola_si_la_capacidad_alcanza() -> None:
    llegadas = np.array([5.0, 40.0, 25.0, 3.0])
    cola = simular_cola(llegadas, capacidad_dia=40 / 6, dias_semana=6)
    assert cola.cola_max == 0
    assert cola.semanas_sobre == 0
    assert np.allclose(cola.recibido, llegadas)


@pytest.mark.parametrize("semilla", range(10))
def test_mas_capacidad_menos_cola(semilla: int) -> None:
    llegadas = np.random.default_rng(semilla).gamma(2.0, 15_000, size=12)
    resultados = [simular_cola(llegadas, c, 6) for c in np.linspace(2_000, 14_000, 25)]
    maximos = [r.cola_max for r in resultados]
    sobre = [r.semanas_sobre for r in resultados]
    dias = [r.dias_cola for r in resultados]
    assert all(b <= a + 1e-9 for a, b in pairwise(maximos))
    assert all(b <= a for a, b in pairwise(sobre))
    assert all(b <= a + 1e-12 for a, b in pairwise(dias))


def test_camiones_por_dia() -> None:
    cola = simular_cola(np.array([16_800.0]), capacidad_dia=6_500, dias_semana=6)
    assert cola.camiones_dia(28)[0] == pytest.approx(100)  # 16.800 t / 6 días / 28 t


def test_rechaza_entradas_invalidas() -> None:
    with pytest.raises(ValueError, match="positivos"):
        simular_cola(np.array([1.0]), 0, 6)
    with pytest.raises(ValueError, match="negativa"):
        simular_cola(np.array([1.0, -2.0]), 10, 6)
