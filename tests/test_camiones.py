"""La simulación hora por hora de la fila en la balanza y la revisión de la decisión."""

from __future__ import annotations

import itertools
from dataclasses import replace

import numpy as np
import pytest

from acopio.camiones import llegadas_por_hora, simular, simular_lote
from acopio.config import SUPUESTOS_CAMIONES, SupuestosCamiones
from acopio.hora_a_hora import DIAS_COLA_REGLAS, margen, resumen_horario
from acopio.pipeline import Resultado
from acopio.prueba_fuera import lluvia_en_enero, resumen_curva, resumen_enero

CHICO = replace(SUPUESTOS_CAMIONES, replicas=20)
#: Solo llegan camiones en horario de recepción (de 8 a 19 h).
DE_DIA = replace(CHICO, perfil_llegada=tuple(1.0 if 8 <= h < 20 else 0.0 for h in range(24)))


def test_se_conserva_el_grano() -> None:
    envio = np.array([0, 20_000, 45_000, 50_000, 30_000, 5_000], dtype=np.float64)
    sim = simular(envio, np.array([0, 0, 2, 6, 1, 0.0]), CHICO, semilla=1)
    assert np.allclose(sim.llegado_t, sim.descargado_t + sim.sin_atender_t)
    camiones = np.round(envio / 28)
    assert np.allclose(sim.llegado_t, camiones.sum() * 28)
    # Toneladas en múltiplos de 0,25: las sumas son exactas.
    assert np.array_equal(sim.descargado_t * 4, np.round(sim.descargado_t * 4))


def test_sin_llegadas_no_pasa_nada() -> None:
    sim = simular(np.zeros(12), np.zeros(12), CHICO, semilla=1)
    assert sim.llegado_t.sum() == 0
    assert sim.sin_atender_t.sum() == 0
    assert sim.fila_max_t.sum() == 0


def test_poca_soya_de_dia_no_espera() -> None:
    sim = simular(np.full(12, 6_000.0), np.zeros(12), DE_DIA, semilla=3)
    assert sim.sin_atender_t.sum() == 0
    assert sim.espera_media_h == 0


def test_sin_recepcion_todo_se_va_al_dia() -> None:
    cerrada = replace(CHICO, recepcion_t_dia=0.0)
    sim = simular(np.full(2, 2_800.0), np.zeros(2), cerrada, semilla=1)
    assert np.allclose(sim.sin_atender_t, sim.llegado_t)


def test_mas_turnos_no_pierden_mas() -> None:
    envio = np.array([10_000, 30_000, 46_000, 50_000, 44_000, 20_000], dtype=np.float64)
    perdido = [
        simular(envio, np.array([0, 0, t, 6, t, 0.0]), CHICO, semilla=5).sin_atender_t
        for t in range(4)
    ]
    for menos, mas in itertools.pairwise(perdido):
        assert (mas <= menos + 1e-9).all()


def test_los_turnos_solo_se_usan_si_hay_fila() -> None:
    sim = simular(np.full(4, 3_000.0), np.full(4, 6.0), DE_DIA, semilla=2)
    assert sim.turnos_usados.sum() == 0


def test_determinista_y_lo_mismo_en_lote_o_solo() -> None:
    envio = np.array([5_000, 40_000, 48_000, 20_000], dtype=np.float64)
    turnos = np.array([0, 2, 3, 0], dtype=np.float64)
    a = simular(envio, turnos, CHICO, semilla=(7, 2021))
    b = simular(envio, turnos, CHICO, semilla=(7, 2021))
    assert np.array_equal(a.sin_atender_t, b.sin_atender_t)
    lote = simular_lote(
        np.array([envio * 0.5, envio]), np.array([turnos, turnos]), CHICO, [(7, 1), (7, 2021)]
    )
    assert np.array_equal(lote[1].sin_atender_t, a.sin_atender_t)
    assert np.array_equal(lote[1].espera_th, a.espera_th)


def test_las_llegadas_siguen_el_perfil() -> None:
    rng = np.random.default_rng(0)
    llegan = llegadas_por_hora(np.array([2_000]), replace(CHICO, replicas=200), rng)
    por_hora = llegan.reshape(200, 6, 24).sum(axis=(0, 1))
    perfil = np.asarray(SUPUESTOS_CAMIONES.perfil_llegada)
    esperado = por_hora.sum() * perfil / perfil.sum()
    assert np.allclose(por_hora, esperado, rtol=0.1)


def test_rechaza_supuestos_raros() -> None:
    with pytest.raises(ValueError, match="perfil"):
        simular(np.ones(2), np.zeros(2), replace(CHICO, perfil_llegada=(1.0,)), semilla=1)
    with pytest.raises(ValueError, match="turnos"):
        simular(np.ones(2), np.zeros(3), CHICO, semilla=1)
    assert isinstance(SUPUESTOS_CAMIONES, SupuestosCamiones)


# --- La revisión con los datos del caso -----------------------------------------------------------


def test_las_reglas_y_la_elegida(resultado: Resultado) -> None:
    h = resultado.horaria
    assert h is not None
    assert [r.dias_cola for r in h.reglas] == list(DIAS_COLA_REGLAS)
    caso = h.regla(h.caso)
    robusto = resultado.red_calculada.robusto
    assert np.array_equal(caso.turnos, robusto.turnos)
    assert caso.evaluacion.costo_semanal_medio == pytest.approx(robusto.costo_esperado)
    costos = {r.dias_cola: r.evaluacion.costo_medio for r in h.reglas}
    assert costos[h.elegida] == min(costos.values())
    # Menos cola tolerada, más turnos (o silo) y menos soya perdida en la fila.
    turnos = [float(r.turnos.sum()) for r in h.reglas]
    assert turnos == sorted(turnos, reverse=True)
    assert margen(resultado.red_calculada.red) == pytest.approx(150.0)


def test_la_cuenta_semanal_y_la_horaria_coinciden_en_el_habitual(resultado: Resultado) -> None:
    # Validación del modelo semanal: lo que el habitual pierde en la fila hora por hora es del
    # mismo orden que lo que pierde la cuenta semanal (con un tope de cola distinto).
    h = resultado.horaria
    assert h is not None
    semanal = float(h.habitual.sin_atender_semanal.mean())
    assert h.habitual.sin_atender_medio == pytest.approx(semanal, rel=0.35)


def test_resumen_horario(resultado: Resultado) -> None:
    h = resultado.horaria
    assert h is not None
    datos = resumen_horario(h, resultado.fuera_horaria, detalle=True)
    assert datos["dias_cola_elegida"] == h.elegida
    assert set(datos["mostrados"]) == {"habitual", "robusto", "revisado"}
    mostrado = datos["mostrados"]["robusto"]
    horas = 12 * h.supuestos.dias_semana * 24 + h.supuestos.horas_vaciado
    assert len(mostrado["fila_camiones"]["p50"]) == horas
    assert sum(mostrado["espera_hist"]) == pytest.approx(1, abs=1e-3)
    assert set(datos["fuera_de_muestra"]) >= {"habitual", "robusto", "revisado"}
    assert len(datos["fuera_de_muestra"]["robusto"]["filas"]) == len(resultado.campanas)


# --- Curva de turnos y decidir en enero -----------------------------------------------------------


def test_la_curva_tiene_el_minimo_en_la_decision(resultado: Resultado) -> None:
    r = resultado.red_calculada
    curva = resultado.curva_turnos
    decididos = round(float(r.robusto.turnos.sum()))
    assert min(curva, key=lambda k: curva[k]) == decididos
    assert curva[decididos] == pytest.approx(r.robusto.costo_esperado, rel=1e-6)
    e = r.explicacion
    assert e is not None
    assert e.costo_menos == pytest.approx(curva[decididos - 1], rel=1e-9)
    assert e.costo_mas == pytest.approx(curva[decididos + 1], rel=1e-9)
    datos = resumen_curva(curva, decididos, r.red.turno_bs)
    assert datos["minimo"] == decididos
    assert len(datos["turnos"]) == len(datos["costo_bs"])


def test_lluvia_en_enero(resultado: Resultado) -> None:
    lluvia = lluvia_en_enero(resultado.mensual, 2021, resultado.campanas)
    zona = resultado.zonas[0].nombre
    assert 2021 not in lluvia[zona]
    m = resultado.mensual[zona]
    esperado = m["2020-11"] + m["2020-12"] + m["2017-01"] + m["2017-02"] + m["2017-03"]
    assert lluvia[zona][2017] == pytest.approx(esperado)


def test_decidir_en_enero(resultado: Resultado) -> None:
    fuera = resultado.red_calculada.fuera
    assert fuera is not None
    datos = resumen_enero(fuera, detalle=True)
    assert datos is not None
    costo = datos["esperado_bs"]
    assert costo["perfecto"] <= costo["enero"]
    assert (
        datos["valor_esperar_bs"] == costo["octubre"] - costo["enero"]
        or abs(datos["valor_esperar_bs"] - (costo["octubre"] - costo["enero"])) <= 1
    )
    assert len(datos["filas"]) == len(resultado.campanas)
