"""Red de acopio: conservación, capacidades, orden de los planes, casos a mano y determinismo."""

from __future__ import annotations

from dataclasses import replace
from itertools import pairwise, product

import numpy as np
import numpy.typing as npt
import pytest

from acopio.cola import simular_cola
from acopio.config import ACOPIO_TERCEROS, PLANTA, SUPUESTOS_RED, ZONAS
from acopio.pipeline import Resultado, calcular
from acopio.red import (
    NOMBRES_PLAN,
    Destino,
    Plan,
    Red,
    armar_red,
    contratar,
    costo,
    costo_medio,
    distancia_km,
    matriz_cosecha,
    pesos_terciles,
    plan_habitual,
    plan_perfecto,
    plan_robusto,
    redondear,
    resolver,
    resumen_red,
    verificar,
)
from conftest import DATOS

Matriz = npt.NDArray[np.float64]


def _cosechas(resultado: Resultado) -> dict[str, Matriz]:
    zonas = [z.nombre for z in resultado.zonas]
    return {n: matriz_cosecha(e.llegadas_zona, zonas) for n, e in resultado.escenarios.items()}


def _todos(resultado: Resultado) -> list[tuple[str, str, Plan]]:
    r = resultado.red_calculada
    return [(p, n, r.planes[p][n]) for p in NOMBRES_PLAN for n in r.campanas_escenario]


def red_chica(
    *,
    capacidad_dia: float = 20.0,
    dias_semana: int = 1,
    dias_cola: float = 0.0,
    silo_bs_t: float = 2.0,
    silo_tope_t: float = 100.0,
    turno_bs: float = 5.0,
    turno_t: float = 10.0,
    turnos_tope: float = 0.0,
    terceros: tuple[float, float] | None = None,
) -> Red:
    """Una zona, una planta (flete 1 Bs/t, penalidad 100 Bs/t) y, si se pide, un tercero.

    ``terceros`` = (cupo t/semana, tarifa Bs/t), con flete 1 Bs/t.
    """
    destinos = [Destino("planta", "Planta", 0.0, 0.0, capacidad_dia, dias_semana, 0.0, True)]
    if terceros is not None:
        destinos.append(
            Destino("terceros", "Tercero", 0.0, 0.0, terceros[0], 1, terceros[1], False)
        )
    nd = len(destinos)
    return Red(
        zonas=("A",),
        destinos=tuple(destinos),
        km=np.ones((1, nd)),
        flete_bs_t=np.ones((1, nd)),
        penalidad_bs_t=np.array([100.0]),
        habitual=(0,),
        turnos_en=0,
        silo_bs_t=silo_bs_t,
        silo_tope_t=silo_tope_t,
        silo_bolsa_t=1.0,
        turno_bs=turno_bs,
        turno_t=turno_t,
        turnos_tope=turnos_tope,
        dias_cola=dias_cola,
    )


# --- La red del caso ----------------------------------------------------------------------------


def test_distancia_de_un_grado_de_latitud() -> None:
    assert distancia_km(-17.0, -63.0, -18.0, -63.0) == pytest.approx(111.19, abs=0.01)
    assert distancia_km(-17.3, -63.2, -17.3, -63.2) == 0


def test_flete_y_penalidad_del_caso(resultado: Resultado) -> None:
    red = resultado.red_calculada.red
    s = SUPUESTOS_RED
    planta = red.destinos[red.turnos_en]
    for i, zona in enumerate(ZONAS):
        recta = distancia_km(zona.lat, zona.lon, planta.lat, planta.lon)
        assert red.km[i, red.turnos_en] == pytest.approx(recta * s.rodeo)
        assert red.flete_bs_t[i, red.turnos_en] == pytest.approx(recta * s.rodeo * s.flete_bs_t_km)
        # Perder una tonelada cuesta el margen más el flete que habría pagado hasta la planta.
        assert red.penalidad_bs_t[i] == pytest.approx(s.margen_bs_t + red.flete_bs_t[i, 0])
    assert red.habitual == (0,) * len(ZONAS)  # la única planta propia
    assert [d.clave for d in red.destinos] == ["planta", "terceros"]


def test_pesos_de_los_terciles(resultado: Resultado) -> None:
    r = resultado.red_calculada
    assert sum(r.pesos_tercil.values()) == pytest.approx(1)
    assert r.pesos_tercil == pytest.approx({"seco": 8 / 23, "normal": 7 / 23, "lluvioso": 8 / 23})
    for nombre, campana in r.campanas_escenario.items():
        assert r.terciles[campana] == nombre
    totales = {c: resultado.lluvia_total(c) for c in resultado.campanas}
    with pytest.raises(ValueError, match="tercil"):
        pesos_terciles(totales, {"seco": resultado.campanas_escenario["lluvioso"]})


def test_la_cola_no_puede_durar_una_semana() -> None:
    with pytest.raises(ValueError, match="menor que una semana"):
        armar_red(ZONAS, PLANTA, ACOPIO_TERCEROS, replace(SUPUESTOS_RED, dias_cola=6.0))


# --- Conservación y capacidades -----------------------------------------------------------------


def test_todos_los_planes_cumplen_las_restricciones(resultado: Resultado) -> None:
    red = resultado.red_calculada.red
    for plan, escenario, p in _todos(resultado):
        assert verificar(p, red) == [], (plan, escenario)


def test_conservacion_por_zona_y_en_total(resultado: Resultado) -> None:
    for plan, escenario, p in _todos(resultado):
        # Por zona, en la campaña: lo cosechado se envía o queda sin atender (el silo se vacía).
        por_zona = p.envio.sum(axis=(1, 2)) + p.sin_atender.sum(axis=1)
        assert np.allclose(p.cosecha.sum(axis=1), por_zona, atol=1e-3), (plan, escenario)
        # Por zona, semana a semana, con el silo.
        silo_antes = np.concatenate([np.zeros((p.silo.shape[0], 1)), p.silo[:, :-1]], axis=1)
        entra = p.cosecha + silo_antes
        sale = p.envio.sum(axis=1) + p.silo + p.sin_atender
        assert np.allclose(entra, sale, atol=1e-3), (plan, escenario)
        # En total: lo cosechado es lo recibido en los destinos más lo sin atender.
        total = p.recibido.sum() + p.sin_atender.sum()
        assert p.cosecha.sum() == pytest.approx(total, abs=1e-2), (plan, escenario)


def test_la_cosecha_es_el_acopio_de_cada_escenario(resultado: Resultado) -> None:
    for nombre, e in resultado.escenarios.items():
        for plan in NOMBRES_PLAN:
            p = resultado.red_calculada.planes[plan][nombre]
            assert p.cosecha.sum() == pytest.approx(e.acopio_total)


def test_ninguna_capacidad_se_excede(resultado: Resultado) -> None:
    r = resultado.red_calculada
    red = r.red
    for plan, escenario, p in _todos(resultado):
        tope = red.capacidad_semana[:, None] + np.zeros_like(p.recibido)
        tope[red.turnos_en] += red.turno_t * p.turnos
        assert (p.recibido <= tope + 1e-3).all(), (plan, escenario)
        assert (p.cola <= red.tope_cola[:, None] + 1e-3).all(), (plan, escenario)
        assert (p.silo <= p.silo_contratado[:, None] + 1e-3).all(), (plan, escenario)
        assert (p.silo_contratado <= red.silo_tope_t + 1e-6).all(), (plan, escenario)
        assert (p.turnos <= red.turnos_tope + 1e-6).all(), (plan, escenario)
    # El habitual no contrata nada ni usa el tercero.
    for p in r.planes["habitual"].values():
        assert p.silo_contratado.sum() == 0
        assert p.turnos.sum() == 0
        assert p.envio[:, 1, :].sum() == 0


def test_el_habitual_es_la_cola_de_siempre_con_tope(resultado: Resultado) -> None:
    r = resultado.red_calculada
    for nombre, e in resultado.escenarios.items():
        p = r.planes["habitual"][nombre]
        tope = simular_cola(
            e.cola.llegadas,
            resultado.planta.recepcion_t_dia,
            resultado.planta.dias_semana,
            max_dias_cola=r.supuestos.dias_cola,
        )
        assert np.allclose(p.recibido[0], tope.recibido)
        assert p.total_sin_atender == pytest.approx(tope.sin_atender.sum() + tope.cola[-1])
        if e.cola.cola_max <= r.red.tope_cola[0]:  # sin pasar del tope es la cola de siempre
            assert np.allclose(p.recibido[0], e.cola.recibido)
            assert p.total_sin_atender == 0


# --- Orden de los planes ------------------------------------------------------------------------


def test_el_optimizado_no_cuesta_mas_que_el_habitual(resultado: Resultado) -> None:
    r = resultado.red_calculada
    for nombre in r.campanas_escenario:
        habitual = r.costo("habitual", nombre).total
        assert r.costo("perfecto", nombre).total <= habitual + 1
    for fila in r.historia:
        assert fila.costo["perfecto"] <= fila.costo["habitual"] + 1, fila.campana


def test_el_perfecto_no_cuesta_mas_que_el_robusto_en_cada_campana(resultado: Resultado) -> None:
    r = resultado.red_calculada
    assert len(r.historia) == len(resultado.campanas)
    for fila in r.historia:
        assert fila.costo["perfecto"] <= fila.costo["robusto"] + 1, fila.campana
    for nombre in r.campanas_escenario:
        assert r.costo("perfecto", nombre).total <= r.costo("robusto", nombre).total + 1


def test_el_robusto_se_decide_sobre_todas_las_campanas(resultado: Resultado) -> None:
    r = resultado.red_calculada
    # Una segunda etapa por campaña, todas con lo mismo contratado.
    assert list(r.robusto.planes) == [str(c) for c in resultado.campanas]
    for p in r.robusto.planes.values():
        assert np.array_equal(p.turnos, r.robusto.turnos)
        assert np.array_equal(p.silo_contratado, r.robusto.silo)
    # Peso igual: el objetivo del programa es el promedio de las campañas.
    cosechas = [p.cosecha for p in r.robusto.planes.values()]
    peso = 1 / len(cosechas)
    sol = resolver(r.red, cosechas, [peso] * len(cosechas), "robusto")
    assert np.allclose(sol.turnos, r.robusto.continuo.turnos, atol=1e-6)
    assert np.allclose(sol.silo, r.robusto.continuo.silo, atol=1e-6)
    # Lo contratado son bolsas y turnos enteros.
    bolsas = r.robusto.silo / r.red.silo_bolsa_t
    assert np.array_equal(bolsas, np.round(bolsas))
    assert np.array_equal(r.robusto.turnos, np.round(r.robusto.turnos))
    # El entero cuesta lo mismo o más que el continuo (que admite fracciones), y lo mismo o menos
    # que redondear el continuo hacia arriba, con un turno menos y con uno más.
    e = r.explicacion
    assert e is not None
    assert sol.costo_esperado <= r.robusto.costo_esperado + 1
    assert r.robusto.costo_esperado <= e.costo_arriba + 1
    for vecino in (e.costo_menos, e.costo_mas):
        assert vecino is not None
        assert r.robusto.costo_esperado <= vecino + 1
    # Cada escenario que se muestra es su campaña.
    for nombre, campana in r.campanas_escenario.items():
        assert r.planes["robusto"][nombre] is r.robusto.planes[str(campana)]


def test_la_decision_no_depende_del_orden_de_las_campanas(resultado: Resultado) -> None:
    # Hay contratos con el mismo costo; el desempate (menos grano esperando) elige uno solo,
    # aunque las campañas lleguen al solver en otro orden.
    r = resultado.red_calculada
    cosechas = [p.cosecha for p in r.robusto.planes.values()][::-1]
    otro = contratar(r.red, cosechas, [1 / len(cosechas)] * len(cosechas))
    assert np.array_equal(otro.turnos, r.robusto.turnos)
    assert np.array_equal(otro.silo, r.robusto.silo)


def test_el_robusto_ahorra_en_promedio_sobre_las_campanas(resultado: Resultado) -> None:
    r = resultado.red_calculada
    promedio = {p: np.mean([f.costo[p] for f in r.historia]) for p in NOMBRES_PLAN}
    assert r.esperado("robusto") == pytest.approx(promedio["robusto"])
    assert promedio["perfecto"] <= promedio["robusto"] <= promedio["habitual"]
    # Lo contratado se paga entero en cada campaña: el promedio del robusto lo incluye.
    contratado = r.red.turno_bs * r.robusto.turnos.sum() + r.red.silo_bs_t * r.robusto.silo.sum()
    assert all(f.costo["robusto"] >= contratado for f in r.historia)


@pytest.mark.parametrize(
    ("campo", "valores"),
    [
        ("planta", (3_000.0, 4_500.0, 6_000.0, 6_500.0, 7_500.0, 9_000.0)),
        ("terceros", (0.0, 250.0, 500.0, 1_000.0)),
        ("turnos", (0, 2, 4, 6)),
    ],
)
def test_mas_capacidad_no_sube_lo_sin_atender(
    resultado: Resultado, campo: str, valores: tuple[float, ...]
) -> None:
    cosechas = _cosechas(resultado)
    for nombre, cosecha in cosechas.items():
        perdido: dict[str, list[float]] = {"habitual": [], "perfecto": []}
        for valor in valores:
            planta, terceros, supuestos = PLANTA, ACOPIO_TERCEROS, SUPUESTOS_RED
            if campo == "planta":
                planta = replace(PLANTA, recepcion_t_dia=valor)
            elif campo == "terceros":
                terceros = replace(ACOPIO_TERCEROS, recepcion_t_dia=valor)
            else:
                supuestos = replace(SUPUESTOS_RED, turnos_tope_semana=int(valor))
            red = armar_red(ZONAS, planta, terceros, supuestos)
            perdido["habitual"].append(plan_habitual(red, cosecha).total_sin_atender)
            perdido["perfecto"].append(plan_perfecto(red, cosecha).total_sin_atender)
        for plan, serie in perdido.items():
            assert all(b <= a + 1e-3 for a, b in pairwise(serie)), (campo, nombre, plan, serie)


# --- Casos chicos resueltos a mano --------------------------------------------------------------


def test_el_silo_guarda_lo_que_no_entra() -> None:
    # Planta de 20 t/semana, sin cola: la semana 2 sobran 10 t. Guardarlas en silo una semana
    # cuesta 10 × 2 = 20 Bs; perderlas, 10 × 100. Flete: 40 t × 1 Bs.
    red = red_chica()
    cosecha = np.array([[10.0, 30.0, 0.0]])
    p = plan_perfecto(red, cosecha)
    assert verificar(p, red) == []
    assert p.silo[0].tolist() == pytest.approx([0, 10, 0], abs=1e-6)
    assert p.envio[0, 0].tolist() == pytest.approx([10, 20, 10], abs=1e-6)
    assert p.silo_contratado[0] == pytest.approx(10, abs=1e-6)
    assert p.total_sin_atender == pytest.approx(0, abs=1e-6)
    assert costo(p, red).total == pytest.approx(40 + 20)
    habitual = plan_habitual(red, cosecha)
    assert habitual.total_sin_atender == pytest.approx(10, abs=1e-6)
    assert costo(habitual, red).total == pytest.approx(30 + 10 * 100)


def test_un_turno_mas_barato_que_el_silo() -> None:
    # Un turno (5 Bs) recibe 10 t: 0,5 Bs/t contra 2 Bs/t del silo.
    red = red_chica(turnos_tope=1)
    p = plan_perfecto(red, np.array([[10.0, 30.0, 0.0]]))
    assert p.turnos.tolist() == pytest.approx([0, 1, 0], abs=1e-6)
    assert p.silo_contratado[0] == pytest.approx(0, abs=1e-6)
    assert costo(p, red).total == pytest.approx(40 + 5)


def test_el_tercero_antes_que_perder_la_soya() -> None:
    # Sobran 10 t; el tercero recibe 5 (flete 1 + tarifa 3); las otras 5 se pierden (100 Bs/t).
    red = red_chica(silo_tope_t=0, terceros=(5.0, 3.0))
    p = plan_perfecto(red, np.array([[0.0, 30.0, 0.0]]))
    assert p.recibido.sum(axis=1).tolist() == pytest.approx([20, 5], abs=1e-6)
    assert p.total_sin_atender == pytest.approx(5, abs=1e-6)
    assert costo(p, red).total == pytest.approx(20 * 1 + 5 * 4 + 5 * 100)


def test_la_cola_tolerada_es_igual_en_los_dos_planes() -> None:
    # Planta de 10 t/día × 2 días; cola tolerada de medio día (5 t). Sobran 10 t: 5 esperan y
    # entran la semana siguiente, 5 se pierden. Sin nada que contratar, habitual = perfecto.
    red = red_chica(capacidad_dia=10, dias_semana=2, dias_cola=0.5, silo_tope_t=0)
    cosecha = np.array([[0.0, 30.0, 0.0]])
    perfecto, habitual = plan_perfecto(red, cosecha), plan_habitual(red, cosecha)
    for p in (perfecto, habitual):
        assert verificar(p, red) == []
        assert p.cola[0].tolist() == pytest.approx([0, 5, 0], abs=1e-6)
        assert p.total_sin_atender == pytest.approx(5, abs=1e-6)
        assert costo(p, red).total == pytest.approx(25 + 5 * 100)


@pytest.mark.parametrize(("peso", "silo"), [(0.01, 0.0), (0.5, 10.0)])
def test_dos_etapas_reserva_si_la_probabilidad_lo_paga(peso: float, silo: float) -> None:
    # El año grande sobra 10 t; reservar silo cuesta 2 Bs/t siempre y evita perder 100 Bs/t solo
    # ese año: conviene si peso × 100 > 2.
    red = red_chica()
    grande, chico = np.array([[10.0, 30.0, 0.0]]), np.array([[10.0, 10.0, 0.0]])
    sol = resolver(red, [grande, chico], [peso, 1 - peso], "robusto")
    assert sol.silo[0] == pytest.approx(silo)
    robusto = plan_robusto(
        red, {"grande": grande, "chico": chico}, {"grande": peso, "chico": 1 - peso}
    )
    perdido = robusto.planes["grande"].total_sin_atender
    assert perdido == pytest.approx(10 - silo, abs=1e-6)


def test_la_decision_entera_es_la_mejor_de_todas() -> None:
    # Planta de 20 t/semana sin cola ni silo; un turno (4 Bs) recibe 10 t más; el tercero, 1 Bs/t
    # más que la planta. Dos años con el mismo peso: sobran 10 t o 13 t en la semana 2.
    # Continuo: 1,3 turnos (5,2 Bs). Enteros: 1 turno cuesta 4 + 0,5 × 3 × 1 = 5,5 Bs; 2 turnos,
    # 8 Bs. Redondear hacia arriba (2) no es lo mejor; el programa entero tiene que dar 1.
    red = red_chica(silo_tope_t=0, turno_bs=4, turnos_tope=2, terceros=(20.0, 1.0))
    cosechas = [np.array([[0.0, 30.0, 0.0]]), np.array([[0.0, 33.0, 0.0]])]
    pesos = [0.5, 0.5]
    continuo = resolver(red, cosechas, pesos, "robusto")
    assert continuo.turnos.tolist() == pytest.approx([0, 1.3, 0], abs=1e-6)
    contrato = contratar(red, cosechas, pesos)
    assert contrato.turnos.tolist() == [0, 1, 0]
    flete = 0.5 * 30 + 0.5 * 33
    assert contrato.costo_esperado == pytest.approx(flete + 5.5)
    # Contra todas las primeras etapas enteras posibles (3 semanas × 0 a 2 turnos).
    sin_silo = np.zeros(1)
    costos = {
        t: costo_medio(red, cosechas, sin_silo, np.array(t, dtype=np.float64))
        for t in product(range(3), repeat=3)
    }
    assert min(costos, key=lambda t: costos[t]) == (0, 1, 0)
    assert contrato.costo_esperado == pytest.approx(min(costos.values()))
    arriba = redondear(red, continuo.silo, continuo.turnos)[1]
    assert arriba.tolist() == [0, 2, 0]
    assert costo_medio(red, cosechas, sin_silo, arriba) == pytest.approx(flete + 8)
    # El robusto y el perfecto usan esa primera etapa entera.
    robusto = plan_robusto(red, {"a": cosechas[0], "b": cosechas[1]}, {"a": 0.5, "b": 0.5})
    assert robusto.turnos.tolist() == [0, 1, 0]
    assert plan_perfecto(red, cosechas[1]).turnos.tolist() == [0, 1, 0]  # 3 t al tercero: 3 Bs


def test_a_igual_costo_elige_el_que_menos_hace_esperar() -> None:
    # Planta de 20 t/semana con un día de cola (10 t). Llegan 30 t dos semanas seguidas: sin
    # turnos, la segunda semana la cola pasaría de 10 t y se perderían 10. Un turno (10 t más) en
    # cualquiera de las dos lo evita al mismo costo; con el turno en la primera, la cola de esa
    # semana es 0 en vez de 10 t. El desempate tiene que elegir la primera.
    red = red_chica(capacidad_dia=10, dias_semana=2, dias_cola=1, silo_tope_t=0, turnos_tope=1)
    cosecha = np.array([[0.0, 30.0, 30.0, 0.0]])
    contrato = contratar(red, [cosecha], [1.0])
    assert contrato.turnos.tolist() == [0, 1, 0, 0]
    costos = [
        costo_medio(red, [cosecha], np.zeros(1), np.array(t, dtype=np.float64))
        for t in ([0, 1, 0, 0], [0, 0, 1, 0])
    ]
    assert costos[0] == pytest.approx(costos[1])


def test_si_aun_empatan_gana_el_orden_de_la_lista() -> None:
    # Dos zonas iguales (flete 1, penalidad 100) y una planta de 20 t/semana sin cola. La
    # semana 2 llegan 30 t: 10 no entran y conviene guardarlas una semana en silo (2 Bs/t),
    # en una bolsa de 10 t. En la zona A o en la B cuesta lo mismo y hace esperar lo mismo:
    # el desempate por orden pone la bolsa en la primera zona de la lista.
    planta = Destino("planta", "Planta", 0.0, 0.0, 20.0, 1, 0.0, True)
    red = Red(
        zonas=("A", "B"),
        destinos=(planta,),
        km=np.ones((2, 1)),
        flete_bs_t=np.ones((2, 1)),
        penalidad_bs_t=np.array([100.0, 100.0]),
        habitual=(0, 0),
        turnos_en=0,
        silo_bs_t=2.0,
        silo_tope_t=100.0,
        silo_bolsa_t=10.0,
        turno_bs=5.0,
        turno_t=10.0,
        turnos_tope=0.0,
        dias_cola=0.0,
    )
    cosecha = np.array([[5.0, 15.0, 0.0], [5.0, 15.0, 0.0]])
    contrato = contratar(red, [cosecha], [1.0])
    assert contrato.silo.tolist() == [10, 0]
    costos = [
        costo_medio(red, [cosecha], np.array(silo), np.zeros(3)) for silo in ([10.0, 0], [0, 10.0])
    ]
    assert costos[0] == pytest.approx(costos[1])
    assert plan_perfecto(red, cosecha).silo_contratado.tolist() == [10, 0]


def test_redondea_hacia_arriba_a_bolsas_y_turnos_enteros() -> None:
    red = replace(red_chica(), silo_bolsa_t=200.0, silo_tope_t=6_000.0, turnos_tope=6.0)
    silo, turnos = redondear(
        red, np.array([0.0, 1.0, 200.0000001, 201.0, 9_999.0]), np.array([0.0, 1.2, 2.0000001, 7.5])
    )
    assert silo.tolist() == [0, 200, 200, 400, 6_000]
    assert turnos.tolist() == [0, 2, 2, 6]
    # Los restos del solver no se vuelven un turno ni una bolsa.
    silo, turnos = redondear(red, np.array([3e-6, 0.05]), np.array([5.6e-8, 1.0005]))
    assert silo.tolist() == [0, 0]
    assert turnos.tolist() == [0, 1]


def test_la_cola_con_tope_a_mano() -> None:
    # 20 t/semana y cola tolerada de 1 día (2 t): la semana 2 sobran 10, esperan 2, se van 8.
    cola = simular_cola(np.array([10.0, 30.0, 5.0]), 2, 10, max_dias_cola=1)
    assert cola.recibido.tolist() == [10, 20, 7]
    assert cola.cola.tolist() == [0, 2, 0]
    assert cola.sin_atender.tolist() == [0, 8, 0]
    llegado = np.cumsum(cola.llegadas)
    assert np.allclose(llegado, np.cumsum(cola.recibido) + cola.cola + np.cumsum(cola.sin_atender))
    sin_tope = simular_cola(np.array([10.0, 30.0, 5.0]), 2, 10)
    assert sin_tope.sin_atender.tolist() == [0, 0, 0]


# --- Salidas y determinismo ---------------------------------------------------------------------


def test_la_red_es_determinista(resultado: Resultado) -> None:
    otra = calcular(DATOS)
    inicio = resultado.planta.primera_semana
    a = resumen_red(resultado.red_calculada, inicio, detalle=True)
    b = resumen_red(otra.red_calculada, inicio, detalle=True)
    assert a == b
    for plan, escenario, p in _todos(resultado):
        q = otra.red_calculada.planes[plan][escenario]
        assert np.array_equal(p.envio, q.envio), (plan, escenario)


def test_resumen_de_la_red(resultado: Resultado) -> None:
    r = resultado.red_calculada
    datos = resumen_red(r, resultado.planta.primera_semana, detalle=True)
    esperado = datos["esperado_bs"]
    assert datos["valor_informacion_bs"] == round(r.esperado("robusto") - r.esperado("perfecto"))
    assert datos["ahorro_robusto_bs"] == round(r.esperado("habitual") - r.esperado("robusto"))
    assert esperado["perfecto"] <= esperado["robusto"] <= esperado["habitual"]
    for escenario in r.campanas_escenario:
        for plan in NOMBRES_PLAN:
            bloque = datos["planes"][escenario][plan]
            assert set(bloque["uso"]) >= {"planta_t", "terceros_t", "silo_t", "cola_t"}
            assert all(len(serie) == 12 for serie in bloque["uso"].values())
            partes = bloque["costo_bs"]
            suma = sum(v for k, v in partes.items() if k != "total")
            assert abs(suma - partes["total"]) <= 3  # cada parte se redondea por separado
    assert datos["decision"]["turnos_total"] == sum(datos["decision"]["turnos"])
    no_alcanza = {f.campana for f in r.historia if f.sin_atender["robusto"] > 1e-3}
    assert set(map(int, datos["decision"]["no_alcanza"])) == no_alcanza
    cortas = datos["decision"]["campanas_con_sin_atender"]
    assert cortas["robusto"] == len(no_alcanza)
    assert cortas["habitual"] == sum(1 for f in r.historia if f.sin_atender["habitual"] > 1e-3)
    assert datos["decision"]["n_campanas"] == len(resultado.campanas)
    assert datos["pesos"]["campanas"] == resultado.campanas
    assert datos["pesos"]["peso"] * len(resultado.campanas) == pytest.approx(1, abs=1e-3)
    assert len(datos["historia"]["filas"]) == len(resultado.campanas)
    assert "peso" not in datos["planes"]["normal"]
