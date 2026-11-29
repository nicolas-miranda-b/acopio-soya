"""Lluvia de campaña y rendimientos simulados."""

from __future__ import annotations

from itertools import pairwise

import numpy as np
import pytest

from acopio.config import ZONAS
from acopio.formato import miles_t, num, pct
from acopio.lluvia import campanas_completas, lluvia_campana, meses_campana, tabla_campanas
from acopio.nasa_power import cargar_lluvia
from acopio.simulacion import respuesta, simular_historia
from conftest import DATOS


def test_meses_de_la_campana() -> None:
    assert meses_campana(2024) == ["2023-11", "2023-12", "2024-01", "2024-02", "2024-03"]


def test_lluvia_de_campana_suma_noviembre_a_marzo() -> None:
    mensual = {mes: 100.0 + i for i, mes in enumerate(meses_campana(2010))}
    mensual["2010-04"] = 999.0  # abril no cuenta
    assert lluvia_campana(mensual, 2010) == pytest.approx(100 + 101 + 102 + 103 + 104)


def test_falta_un_mes() -> None:
    with pytest.raises(KeyError, match="2009-12"):
        lluvia_campana({"2009-11": 1.0, "2010-01": 1.0, "2010-02": 1.0, "2010-03": 1.0}, 2010)


def test_campanas_completas_en_los_datos() -> None:
    lluvia = cargar_lluvia(DATOS)
    assert set(lluvia) == {z.nombre for z in ZONAS}
    assert campanas_completas(lluvia) == list(range(2002, 2025))
    tabla = tabla_campanas(lluvia, [z.nombre for z in ZONAS], range(2002, 2025))
    assert tabla.shape == (5, 23)
    assert (tabla > 200).all()


def test_respuesta_a_la_lluvia() -> None:
    assert respuesta(650) == respuesta(780) == respuesta(900) == 1.0
    assert respuesta(400) == pytest.approx(1 - 250 / 520)
    assert respuesta(1100) == pytest.approx(1 - 200 / 1400)
    assert respuesta(50) == 0.25  # piso por sequía
    assert respuesta(3000) == 0.7  # piso por exceso de agua
    secos = [respuesta(mm) for mm in range(260, 651, 10)]
    assert all(b > a for a, b in pairwise(secos))


def test_historia_simulada_es_reproducible() -> None:
    lluvia = cargar_lluvia(DATOS)
    campanas = list(range(2002, 2025))
    por_zona = {z.nombre: {c: lluvia_campana(lluvia[z.nombre], c) for c in campanas} for z in ZONAS}
    a = simular_historia(ZONAS, campanas, por_zona, np.random.default_rng(7))
    b = simular_historia(ZONAS, campanas, por_zona, np.random.default_rng(7))
    assert a == b
    assert len(a) == 115
    assert min(r.t_ha for r in a) >= 0.4


def test_formato_en_castellano() -> None:
    assert num(1234567.891, 1) == "1.234.567,9"
    assert num(0.1194, 3) == "0,119"
    assert num(-0.196, 2) == "−0,20"  # signo menos, no guion
    assert num(-0.001, 1) == "0,0"
    assert miles_t(246_070) == "246 mil t"
    assert pct(-40) == "−40 %"
    assert pct(20) == "+20 %"
    assert pct(0) == "0 %"
