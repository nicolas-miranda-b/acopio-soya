"""Curva de llegada a planta."""

from __future__ import annotations

from itertools import pairwise

import numpy as np
import pytest

from acopio.config import SEMANAS, ZONAS
from acopio.llegada import curva_base, curva_zona


@pytest.mark.parametrize("atraso", [0, 1, 1.5, 2, 3])
def test_la_curva_suma_uno_y_no_es_negativa(atraso: float) -> None:
    curva = curva_zona(atraso)
    assert curva.shape == (SEMANAS,)
    assert curva.sum() == pytest.approx(1.0, abs=1e-12)
    assert (curva >= 0).all()
    assert np.isfinite(curva).all()


def test_cada_zona_del_caso() -> None:
    for zona in ZONAS:
        assert curva_zona(zona.atraso).sum() == pytest.approx(1.0)


def test_mas_atraso_llega_mas_tarde() -> None:
    semanas = np.arange(SEMANAS)
    medias = [float((curva_zona(a) * semanas).sum()) for a in (0, 1, 2, 3)]
    assert all(b > a for a, b in pairwise(medias))


def test_sin_atraso_es_la_campana_base_normalizada() -> None:
    base = curva_base()
    assert np.allclose(curva_zona(0), base / base.sum())
    assert int(np.argmax(base)) == 4  # pico en la semana 4,2


def test_un_atraso_imposible_falla() -> None:
    with pytest.raises(ValueError, match="atraso"):
        curva_zona(40)
