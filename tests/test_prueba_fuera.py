"""La decisión probada fuera de muestra: cada campaña se decide sin ella."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from acopio.config import PLANTA
from acopio.modelos import AJUSTADORES
from acopio.pipeline import Resultado, datos_modelo
from acopio.prueba_fuera import cosecha_simulada, decidir_sin
from acopio.red import NOMBRES_PLAN, PruebaFuera, resumen_red


def _fuera(resultado: Resultado) -> PruebaFuera:
    fuera = resultado.red_calculada.fuera
    assert fuera is not None
    return fuera


def test_una_fila_por_campana(resultado: Resultado) -> None:
    fuera = _fuera(resultado)
    assert [f.campana for f in fuera.filas] == resultado.campanas


def test_la_campana_no_entra_en_su_decision(resultado: Resultado) -> None:
    # Cambiar los rendimientos de la campaña dejada fuera no cambia lo que se habría contratado
    # sin ella: ni el modelo ni las cosechas de la decisión la usan.
    fuera = _fuera(resultado)
    campana = max(fuera.filas, key=lambda f: f.sin_atender["robusto"]).campana
    otra = [
        replace(r, t_ha=round(r.t_ha * 1.5, 2)) if r.campana == campana else r
        for r in resultado.historia
    ]
    x, y, grupos = datos_modelo(otra)
    silo, turnos, _ = decidir_sin(
        campana,
        ajustador=AJUSTADORES[resultado.elegido.nombre],
        x=x,
        y=y,
        grupos=grupos,
        red=resultado.red_calculada.red,
        zonas=resultado.zonas,
        planta=resultado.planta,
        curvas=resultado.curvas,
        lluvia=resultado.lluvia,
        campanas=resultado.campanas,
    )
    fila = next(f for f in fuera.filas if f.campana == campana)
    assert float(turnos.sum()) == fila.turnos
    assert float(silo.sum()) == fila.silo_t
    # Lo que sí cambia es lo que llegó.
    real = cosecha_simulada(otra, campana, resultado.zonas, resultado.planta, resultado.curvas)
    assert real.sum() == pytest.approx(1.5 * fila.acopio_t, rel=0.01)


def test_la_cosecha_simulada_es_la_de_campanas_csv(resultado: Resultado) -> None:
    for campana in resultado.campanas[:3]:
        real = cosecha_simulada(
            resultado.historia, campana, resultado.zonas, resultado.planta, resultado.curvas
        )
        esperado = sum(
            z.ha * r.t_ha * PLANTA.participacion
            for z in resultado.zonas
            for r in resultado.historia
            if r.zona == z.nombre and r.campana == campana
        )
        assert real.sum() == pytest.approx(esperado)
        assert real.shape == (len(resultado.zonas), len(next(iter(resultado.curvas.values()))))


def test_el_orden_de_los_planes_se_mantiene(resultado: Resultado) -> None:
    # Sabiendo el año nunca se paga más que con lo decidido sin él ni que con el habitual.
    for f in _fuera(resultado).filas:
        assert f.costo["perfecto"] <= f.costo["robusto"] + 1, f.campana
        assert f.costo["perfecto"] <= f.costo["habitual"] + 1, f.campana
        assert f.sin_atender["perfecto"] <= f.sin_atender["habitual"] + 1e-3, f.campana


def test_fuera_de_muestra_no_es_mejor_que_dentro(resultado: Resultado) -> None:
    # La decisión vista con las cosechas con que se decidió es optimista: fuera ahorra menos.
    r = resultado.red_calculada
    fuera = _fuera(resultado)
    dentro = r.esperado("habitual") - r.esperado("robusto")
    assert fuera.promedio("habitual") - fuera.promedio("robusto") <= dentro


def test_resumen_fuera_de_muestra(resultado: Resultado) -> None:
    r = resultado.red_calculada
    fuera = _fuera(resultado)
    datos = resumen_red(r, resultado.planta.primera_semana, detalle=True)["fuera_de_muestra"]
    assert datos["n_campanas"] == len(resultado.campanas)
    assert datos["campanas_con_sin_atender"] == {p: fuera.cortas(p) for p in NOMBRES_PLAN}
    assert set(map(int, datos["no_alcanza"])) == set(fuera.cortas("robusto"))
    assert datos["ahorro_robusto_bs"] == round(
        fuera.promedio("habitual") - fuera.promedio("robusto")
    )
    assert datos["valor_informacion_bs"] == round(
        fuera.promedio("robusto") - fuera.promedio("perfecto")
    )
    turnos = [f.turnos for f in fuera.filas]
    assert datos["turnos"] == {"min": min(turnos), "max": max(turnos)}
    assert len(datos["filas"]) == len(resultado.campanas)
    assert np.isclose(
        sum(f["acopio_t"] for f in datos["filas"]), sum(f.acopio_t for f in fuera.filas), atol=12
    )
