"""Escenarios, sensibilidad y capacidad mínima sobre los datos del caso."""

from __future__ import annotations

from itertools import pairwise

import numpy as np
import pytest

from acopio.cola import simular_cola
from acopio.config import DIAS_COLA_OBJETIVO, LLUVIA_PCT
from acopio.pipeline import Resultado, calcular
from acopio.pronostico import capacidad_minima, pronosticar
from acopio.salidas import resumen
from acopio.web import cifras_pagina, exportar_web, extremos_pagina
from conftest import DATOS


def test_es_determinista(resultado: Resultado) -> None:
    assert resumen(calcular(DATOS)) == resumen(resultado)


def test_escenarios_por_lluvia_total(resultado: Resultado) -> None:
    totales = sorted(resultado.lluvia_total(c) for c in resultado.campanas)
    esc = resultado.campanas_escenario
    assert resultado.lluvia_total(esc["seco"]) == totales[0]
    assert resultado.lluvia_total(esc["normal"]) == totales[len(totales) // 2]
    assert resultado.lluvia_total(esc["lluvioso"]) == totales[-1]


def test_la_pagina_elige_las_mismas_campanas(resultado: Resultado) -> None:
    assert extremos_pagina(exportar_web(resultado)) == resultado.campanas_escenario


def test_mas_lluvia_en_el_tramo_seco_da_mas_produccion(resultado: Resultado) -> None:
    """En la campaña seca todas las zonas están bajo el quiebre seco: más agua, más soya."""
    campana = resultado.campanas_escenario["seco"]
    base = {z.nombre: resultado.lluvia[z.nombre][campana] for z in resultado.zonas}
    for v in resultado.validaciones.values():
        acopios = [
            pronosticar(
                nombre="seco",
                campana=campana,
                lluvia_campana=base,
                modelo=v.modelo,
                zonas=resultado.zonas,
                planta=resultado.planta,
                curvas=resultado.curvas,
                lluvia_pct=p,
            ).acopio_total
            for p in LLUVIA_PCT
            if p <= 0
        ]
        assert all(b > a for a, b in pairwise(acopios)), v.nombre


def test_mas_capacidad_menos_cola_en_toda_la_grilla(resultado: Resultado) -> None:
    for nombre in resultado.escenarios:
        for pct in LLUVIA_PCT:
            filas = sorted(
                (
                    f
                    for f in resultado.sensibilidad
                    if f.escenario == nombre and f.lluvia_pct == pct
                ),
                key=lambda f: f.capacidad_t_dia,
            )
            assert len(filas) > 1
            for a, b in pairwise(filas):
                assert b.cola_max_t <= a.cola_max_t + 1e-6
                assert b.semanas_sobre <= a.semanas_sobre
                assert b.dias_cola <= a.dias_cola + 1e-9


def test_conservacion_en_cada_escenario(resultado: Resultado) -> None:
    for e in resultado.escenarios.values():
        cola = e.cola
        assert np.allclose(np.cumsum(cola.llegadas), np.cumsum(cola.recibido) + cola.cola)
        # Lo que llega en las 12 semanas es todo el acopio: las curvas suman 1.
        assert cola.llegadas.sum() == pytest.approx(e.acopio_total)


def test_acopio_es_ha_por_rendimiento_por_participacion(resultado: Resultado) -> None:
    e = resultado.escenarios["normal"]
    for z in resultado.zonas:
        esperado = z.ha * e.rendimiento_t_ha[z.nombre] * resultado.planta.participacion
        assert e.acopio_t[z.nombre] == pytest.approx(esperado)


def test_capacidad_minima_es_la_menor_que_cumple(resultado: Resultado) -> None:
    dias_semana = resultado.planta.dias_semana
    for nombre, e in resultado.escenarios.items():
        for dias in DIAS_COLA_OBJETIVO:
            capacidad = resultado.capacidad_minima[nombre][dias]
            assert simular_cola(e.cola.llegadas, capacidad, dias_semana).dias_cola <= dias + 1e-9
            assert simular_cola(e.cola.llegadas, capacidad - 1, dias_semana).dias_cola > dias
        caps = [resultado.capacidad_minima[nombre][d] for d in DIAS_COLA_OBJETIVO]
        assert all(b <= a for a, b in pairwise(caps))


def test_capacidad_minima_sin_cola_es_el_pico_diario() -> None:
    llegadas = np.array([1_000.0, 48_000.0, 12_000.0])
    assert capacidad_minima(llegadas, 6, 0) == 8_000


def test_la_pagina_y_el_repo_hacen_la_misma_cuenta(resultado: Resultado) -> None:
    """Con el modelo cuadrático, la cuenta del navegador y la del repo coinciden.

    Solo difieren por redondeos del JSON (lluvia en mm enteros, curvas con 4 decimales).
    """
    web = exportar_web(resultado)
    cuadratico = resultado.validaciones["cuadratico"].modelo
    for nombre, campana in resultado.campanas_escenario.items():
        pagina = cifras_pagina(web, campana)
        repo = pronosticar(
            nombre=nombre,
            campana=campana,
            lluvia_campana={z.nombre: resultado.lluvia[z.nombre][campana] for z in resultado.zonas},
            modelo=cuadratico,
            zonas=resultado.zonas,
            planta=resultado.planta,
            curvas=resultado.curvas,
        )
        assert pagina["acopio_t"] == pytest.approx(repo.acopio_total, rel=0.002)
        assert pagina["semanas_sobre_capacidad"] == repo.cola.semanas_sobre
        assert pagina["dias_cola"] == pytest.approx(repo.cola.dias_cola, abs=0.05)
