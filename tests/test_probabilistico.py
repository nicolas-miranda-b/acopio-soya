"""Pronóstico probabilístico: cuantiles, CRPS, ensambles y validación anidada sin fugas."""

from __future__ import annotations

import itertools
from pathlib import Path

import numpy as np
import pytest

from acopio.config import PLANTA, ZONAS
from acopio.modelos import TramosAnidados, ajustar_tramos
from acopio.oni import TEMPORADAS, leer, obtener, por_campana
from acopio.pipeline import Resultado, datos_modelo
from acopio.probabilistico import (
    MOMENTOS,
    Probabilistico,
    crps,
    cuantiles,
    dentro,
    ensamble,
    pesos_oni,
    pit,
    resumen_probabilistico,
)
from acopio.pronostico import pronosticar
from conftest import RAIZ

ONI = RAIZ / "data" / "noaa" / "oni.ascii.txt"


def _prob(resultado: Resultado) -> Probabilistico:
    assert resultado.probabilistico is not None
    return resultado.probabilistico


# --- Puntajes ------------------------------------------------------------------------------------


def test_cuantiles_son_miembros_del_ensamble() -> None:
    valores = np.array([4.0, 1.0, 3.0, 2.0])
    pesos = np.full(4, 0.25)
    assert cuantiles(valores, pesos, [0.25, 0.5, 0.75, 1.0]).tolist() == [1, 2, 3, 4]
    assert cuantiles(valores, pesos, [0.26]).tolist() == [2]
    # Con pesos distintos manda el peso, no la cantidad de miembros.
    assert cuantiles(valores, np.array([0.1, 0.1, 0.7, 0.1]), [0.5]).tolist() == [3]


def test_crps_de_un_miembro_es_el_error_absoluto() -> None:
    assert crps(np.array([10.0]), np.array([1.0]), 13.0) == pytest.approx(3.0)


def test_crps_coincide_con_la_cuenta_de_pares() -> None:
    rng = np.random.default_rng(1)
    valores = rng.normal(100, 20, 37)
    pesos = rng.random(37)
    pesos /= pesos.sum()
    y = 107.0
    directo = float(np.sum(pesos * np.abs(valores - y))) - 0.5 * float(
        np.sum(pesos[:, None] * pesos[None, :] * np.abs(valores[:, None] - valores[None, :]))
    )
    assert crps(valores, pesos, y) == pytest.approx(directo, rel=1e-12)


def test_pit_y_dentro() -> None:
    valores = np.arange(1.0, 11.0)
    pesos = np.full(10, 0.1)
    assert pit(valores, pesos, 0.5) == 0
    assert pit(valores, pesos, 20) == 1
    assert pit(valores, pesos, 5.0) == pytest.approx(0.45)  # mitad del empate
    assert dentro(valores, pesos, 5.0, 0.8)
    assert not dentro(valores, pesos, 10.5, 0.8)


# --- Ensamble ------------------------------------------------------------------------------------


def test_ensamble_sin_error_es_el_pronostico_puntual(resultado: Resultado) -> None:
    campana = resultado.campanas_escenario["normal"]
    modelo = resultado.elegido.modelo
    mm = np.array([[resultado.lluvia[z.nombre][campana] for z in ZONAS]])
    e = ensamble(
        predecir=np.asarray(modelo.predecir(mm / 1000)),
        residuos=np.zeros((1, len(ZONAS))),
        zonas=ZONAS,
        planta=PLANTA,
        curvas=resultado.curvas,
    )
    puntual = pronosticar(
        nombre="normal",
        campana=campana,
        lluvia_campana={z.nombre: resultado.lluvia[z.nombre][campana] for z in ZONAS},
        modelo=modelo,
        zonas=ZONAS,
        planta=PLANTA,
        curvas=resultado.curvas,
    )
    assert e.total[0] == pytest.approx(puntual.acopio_total, rel=1e-12)
    assert np.allclose(e.semanal[0], puntual.cola.llegadas, rtol=1e-12)


def test_pesos_del_ensamble_suman_uno(resultado: Resultado) -> None:
    for f in _prob(resultado).filas[:3]:
        for m, e in f.ensambles.items():
            assert e.pesos.sum() == pytest.approx(1.0), m
        assert f.ensambles["antes"].pesos.size == 22 * 22
        assert f.ensambles["enero"].pesos.size == 22 * 22
        assert f.ensambles["cosecha"].pesos.size == 22
        assert f.ensambles["clima"].pesos.size == 22


def test_una_fila_por_campana_y_lo_llegado_es_la_cosecha_simulada(resultado: Resultado) -> None:
    p = _prob(resultado)
    assert [f.campana for f in p.filas] == resultado.campanas
    fuera = resultado.red_calculada.fuera
    assert fuera is not None
    for f, g in zip(p.filas, fuera.filas, strict=True):
        assert f.llegado == pytest.approx(g.acopio_t, rel=1e-12)


def test_saber_mas_lluvia_mejora_el_pronostico(resultado: Resultado) -> None:
    # Con la lluvia entera el CRPS baja mucho; en enero, algo; al sembrar, nada sobre el clima.
    p = _prob(resultado)
    assert p.crps_medio("cosecha") < p.crps_medio("enero") < p.crps_medio("antes")
    assert p.habilidad("cosecha") > 0.5
    assert abs(p.habilidad("antes")) < 0.1


# --- Validación anidada --------------------------------------------------------------------------


def test_tramos_anidados_da_lo_mismo_que_el_ajuste_completo(resultado: Resultado) -> None:
    x, y, grupos = datos_modelo(resultado.historia)
    rapido = TramosAnidados(x, y, grupos)
    for fuera in [(2002,), (2016, 2021), (2008, 2024), ()]:
        quedan = ~np.isin(grupos, list(fuera))
        lento = ajustar_tramos(x[quedan], y[quedan])
        nuevo = rapido.ajustar_sin(fuera)
        assert (nuevo.quiebre_seco, nuevo.quiebre_humedo) == (
            lento.quiebre_seco,
            lento.quiebre_humedo,
        )
        assert nuevo.nivel == pytest.approx(lento.nivel, abs=1e-12)


def test_la_campana_pronosticada_no_entra_en_su_ensamble(resultado: Resultado) -> None:
    # Cambiar los rendimientos de una campaña no cambia su ensamble: ni el modelo, ni los
    # errores, ni la climatología la usan.
    from dataclasses import replace

    from acopio.modelos import AJUSTADORES
    from acopio.probabilistico import pronosticar_probabilistico

    campana = 2021
    otra = [
        replace(r, t_ha=round(r.t_ha * 1.4, 2)) if r.campana == campana else r
        for r in resultado.historia
    ]
    x, y, grupos = datos_modelo(otra)
    nuevo = pronosticar_probabilistico(
        ajustador=AJUSTADORES[resultado.elegido.nombre],
        x=x,
        y=y,
        grupos=grupos,
        historia=otra,
        zonas=resultado.zonas,
        planta=resultado.planta,
        curvas=resultado.curvas,
        lluvia=resultado.lluvia,
        mensual=resultado.mensual,
        campanas=resultado.campanas,
    )
    antes, despues = _prob(resultado).fila(campana), nuevo.fila(campana)
    for m in (*MOMENTOS, "clima"):
        assert np.array_equal(antes.ensambles[m].semanal, despues.ensambles[m].semanal), m
    assert despues.llegado == pytest.approx(antes.llegado * 1.4, rel=0.01)


def test_resumen_cuadra_con_las_filas(resultado: Resultado) -> None:
    p = _prob(resultado)
    datos = resumen_probabilistico(p, oni=resultado.oni, detalle=True)
    assert datos["momentos"] == list(p.momentos)
    assert len(datos["campanas"]) == len(resultado.campanas)
    fila = datos["campanas"][0]
    assert len(fila["llegado_semanal_t"]) == 12
    for m in (*MOMENTOS, "clima"):
        q = fila["momentos"][m]["semanal_t"]
        assert len(q) == 12
        assert all(a <= b for semana in q for a, b in itertools.pairwise(semana))
    cal = datos["calibracion"]["cosecha"]
    assert cal["crps_t"] == round(p.crps_medio("cosecha"))
    assert 0 <= cal["cobertura"]["0.8"] <= len(resultado.campanas)


# --- El Niño -------------------------------------------------------------------------------------


def test_leer_el_oni_guardado() -> None:
    oni = leer(ONI.read_text(encoding="ascii"))
    assert oni[("ASO", 2015)] == 2.02  # El Niño de 2015
    assert oni[("ASO", 2010)] == -1.43  # La Niña de 2010
    assert {t for t, _ in oni} == set(TEMPORADAS)
    assert por_campana(oni, [2016, 2011]) == {2016: 2.02, 2011: -1.43}


def test_leer_rechaza_otro_archivo() -> None:
    with pytest.raises(ValueError, match="encabezado"):
        leer("YEAR DJF JFM\n2001 0.1 0.2\n")
    with pytest.raises(ValueError, match="fila inesperada"):
        leer(" SEAS  YR   TOTAL   ANOM\n  XYZ 2001  25.0  0.1\n")


def test_obtener_no_sale_a_la_red_si_esta_guardado(tmp_path: Path) -> None:
    copia = tmp_path / "oni.ascii.txt"
    copia.write_text(ONI.read_text(encoding="ascii"), encoding="ascii")

    def descargar(_url: str) -> bytes:
        raise AssertionError("no tenía que pedirlo")

    assert obtener(copia, descargar=descargar)[("ASO", 2015)] == 2.02
    # Con --refrescar sí lo pide, lo valida y lo guarda.
    nuevo = tmp_path / "nuevo.txt"
    texto = " SEAS  YR   TOTAL   ANOM\n  ASO 2001  26.0  -0.30\n"
    assert obtener(nuevo, refrescar=True, descargar=lambda _u: texto.encode())[
        ("ASO", 2001)
    ] == pytest.approx(-0.3)
    assert nuevo.read_text(encoding="ascii") == texto


def test_pesos_oni_favorecen_los_anos_parecidos() -> None:
    oni = {2001: 0.0, 2002: 0.1, 2003: 2.0}
    w = pesos_oni(oni, 2001, [2002, 2003], 0.5)
    assert w[0] > 0.9 > 0.01 > w[1]


def test_el_oni_del_caso_esta_cargado(resultado: Resultado) -> None:
    assert set(resultado.oni) == set(resultado.campanas)
    p = _prob(resultado)
    assert "antes_oni" in p.momentos
    assert "enero_oni" in p.momentos
    assert resultado.oni[2016] == 2.02  # ASO 2015, la campaña que se cosechó en 2016
