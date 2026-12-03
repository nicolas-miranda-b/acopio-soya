"""La decisión revisada: una sola recomendación, su sensibilidad y cómo se cuenta."""

from __future__ import annotations

import itertools
import json
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from acopio.config import SUPUESTOS_CAMIONES
from acopio.formato import monto_bs, num
from acopio.hora_a_hora import (
    DIAS_COLA_REGLAS,
    REPLICAS_SENSIBILIDAD,
    Lote,
    evaluar_lotes,
    supuestos_alternativos,
)
from acopio.pipeline import Resultado
from acopio.reporte import FIN, INICIO, actualizar_readme, reporte_md
from acopio.reporte_nuevo import NUEVO, PORTADA
from acopio.salidas import escribir_nuevo, resumen
from acopio.web import CLAVES_NUEVAS, exportar_web
from conftest import RAIZ

# --- Lotes y supuestos ----------------------------------------------------------------------------


def _lote(campanas: list[int], pico: float, turnos: float, *, habitual: bool = False) -> Lote:
    llegada = np.zeros(12)
    llegada[4:7] = pico
    reservados = np.zeros(12)
    reservados[5] = turnos
    return Lote(
        margen_bs_t=150.0,
        campanas=campanas,
        llegadas=[llegada * (1 + 0.1 * i) for i in range(len(campanas))],
        turnos=[reservados for _ in campanas],
        costo_semanal=[1_000_000.0 + i for i in range(len(campanas))],
        sin_atender_semanal=[100.0 * i for i in range(len(campanas))],
        habitual=habitual,
    )


def test_evaluar_en_lote_da_lo_mismo_que_de_a_uno() -> None:
    s = replace(SUPUESTOS_CAMIONES, replicas=3)
    lotes = {
        "habitual": _lote([2003, 2004], 45_500.0, 0.0, habitual=True),
        "con_turnos": _lote([2003, 2004], 45_500.0, 4.0),
        "otra": _lote([2010], 42_000.0, 2.0),
    }
    juntos = evaluar_lotes(lotes, s)
    assert list(juntos) == list(lotes)
    for nombre, lote in lotes.items():
        solo = evaluar_lotes({nombre: lote}, s)[nombre]
        assert solo.campanas == juntos[nombre].campanas
        assert np.array_equal(solo.costo_revisado, juntos[nombre].costo_revisado)
        assert np.array_equal(solo.sin_atender_horario, juntos[nombre].sin_atender_horario)
        assert np.array_equal(solo.espera_media_h, juntos[nombre].espera_media_h)
    # Con los mismos sorteos por campaña, reservar turnos no pierde más soya en la fila.
    perdido_habitual = juntos["habitual"].sin_atender_horario
    perdido_turnos = juntos["con_turnos"].sin_atender_horario - np.array([0.0, 100.0])
    assert perdido_habitual.sum() > 0
    assert (perdido_turnos <= perdido_habitual + 1e-9).all()
    # El habitual no cobra dos veces lo que la cuenta semanal ya dio por perdido.
    h = juntos["habitual"]
    cobrado = h.costo_revisado - h.costo_semanal
    assert cobrado == pytest.approx(150.0 * (h.sin_atender_horario - h.sin_atender_semanal))
    assert evaluar_lotes({}, s) == {}
    assert evaluar_lotes({"vacío": _lote([], 0.0, 0.0)}, s) == {}


def test_supuestos_alternativos_cambian_una_cosa_por_vez() -> None:
    s = SUPUESTOS_CAMIONES
    lista = supuestos_alternativos(s)
    claves = [x.clave for x in lista]
    assert claves[0] == "caso"
    assert claves[-1] == "parejo"
    assert len(set(claves)) == len(claves)
    assert lista[0].supuestos == s
    assert lista[0].cambio == ""
    campos = ("perfil_llegada", "variacion_diaria", "paciencia_h")
    for x in lista[1:]:
        distintos = [c for c in campos if getattr(x.supuestos, c) != getattr(s, c)]
        esperados = {
            "Perfil del día": ["perfil_llegada"],
            "Variación entre días": ["variacion_diaria"],
            "Paciencia en la fila": ["paciencia_h"],
            "Perfil y variación": ["perfil_llegada", "variacion_diaria"],
        }[x.grupo]
        assert distintos == esperados
        # Lo demás (planta, camión, semillas) no se toca.
        assert replace(x.supuestos, **{c: getattr(s, c) for c in campos}) == s
        assert x.cambio
        assert x.frase.startswith("si ")
        assert len(x.supuestos.perfil_llegada) == 24
        assert sum(x.supuestos.perfil_llegada) > 0
    abre, cierra = s.horas_recepcion
    de_dia = next(x for x in lista if x.clave == "perfil_recepcion").supuestos.perfil_llegada
    assert [h for h, peso in enumerate(de_dia) if peso > 0] == list(range(abre, cierra))


# --- La sensibilidad con los datos del caso -------------------------------------------------------


def test_los_lotes_guardados_repiten_la_revision(resultado: Resultado) -> None:
    """Volver a simular los planes guardados con los supuestos del caso da la revisión misma."""
    h = resultado.horaria
    assert h is not None
    assert set(h.lotes) == set(DIAS_COLA_REGLAS)
    s = replace(h.supuestos, replicas=h.supuestos.replicas_evaluacion)
    otra_vez = evaluar_lotes({"caso": h.lotes[h.caso], "elegida": h.lotes[h.elegida]}, s)
    assert np.array_equal(
        otra_vez["caso"].costo_revisado, h.regla(h.caso).evaluacion.costo_revisado
    )
    assert np.array_equal(
        otra_vez["elegida"].costo_revisado, h.regla(h.elegida).evaluacion.costo_revisado
    )
    assert np.array_equal(h.regla(h.elegida).turnos, _turnos_elegidos(resultado))


def _turnos_elegidos(resultado: Resultado) -> Any:
    h = resultado.horaria
    assert h is not None
    return next(iter(h.planes_elegida.values())).turnos


def test_sensibilidad_horaria(resultado: Resultado, otra_corrida: Resultado) -> None:
    h = resultado.horaria
    assert h is not None
    filas = resultado.sensibilidad_horaria
    assert [f.supuesto.clave for f in filas] == [
        x.clave for x in supuestos_alternativos(h.supuestos)
    ]
    caso = filas[0]
    assert caso.supuesto.clave == "caso"
    assert caso.replicas == REPLICAS_SENSIBILIDAD
    # Con menos sorteos, el caso elige la misma regla y da un ahorro parecido al publicado.
    assert caso.elegida == h.elegida
    fuera = resultado.fuera_horaria
    publicado = fuera["robusto"].costo_medio - fuera["revisado"].costo_medio
    assert caso.ahorro_fuera == pytest.approx(publicado, rel=0.1)
    for f in filas:
        assert set(f.reglas) == set(DIAS_COLA_REGLAS)
        assert f.caso == h.caso
        assert f.revisada_dias == h.elegida
        assert f.gana == (round(f.ahorro_fuera) > 0)
        costos = {dias: e.costo_medio for dias, e in f.reglas.items()}
        assert costos[f.elegida] == min(costos.values())
        # El costo semanal de cada plan no depende de cómo llegan los camiones.
        assert f.semanal.costo_semanal_medio == pytest.approx(fuera["robusto"].costo_semanal_medio)
        assert f.revisada.costo_semanal_medio == pytest.approx(
            fuera["revisado"].costo_semanal_medio
        )
    por_clave = {f.supuesto.clave: f for f in filas}
    # Más paciencia, menos soya que se va (con cualquiera de los dos planes).
    paciencias = sorted(
        (f for f in filas if f.supuesto.grupo in ("Caso", "Paciencia en la fila")),
        key=lambda f: f.supuesto.supuestos.paciencia_h,
    )
    assert len(paciencias) == 4
    for antes, despues in itertools.pairwise(paciencias):
        assert despues.semanal.sin_atender_medio <= antes.semanal.sin_atender_medio
        assert despues.revisada.sin_atender_medio <= antes.revisada.sin_atender_medio
    # Días iguales pierden menos que días que cambian mucho.
    assert (
        por_clave["variacion_0"].semanal.sin_atender_medio
        < caso.semanal.sin_atender_medio
        < por_clave["variacion_50"].semanal.sin_atender_medio
    )
    # Dos corridas dan lo mismo.
    assert [f.ahorro_fuera for f in filas] == [
        f.ahorro_fuera for f in otra_corrida.sensibilidad_horaria
    ]
    assert [f.elegida for f in filas] == [f.elegida for f in otra_corrida.sensibilidad_horaria]


def test_csv_de_la_sensibilidad(tmp_path: Path, resultado: Resultado) -> None:
    import csv

    escritos = escribir_nuevo(resultado, tmp_path)
    archivo = tmp_path / "camiones_sensibilidad.csv"
    assert archivo in escritos
    with archivo.open(encoding="utf-8") as entrada:
        filas = list(csv.DictReader(entrada))
    assert [f["clave"] for f in filas] == [f.supuesto.clave for f in resultado.sensibilidad_horaria]
    for fila, f in zip(filas, resultado.sensibilidad_horaria, strict=True):
        assert int(fila["ahorro_frente_a_semanal_fuera_bs"]) == round(f.ahorro_fuera)
        assert fila["gana_la_revisada"] == ("si" if f.gana else "no")
        assert int(fila["replicas"]) == REPLICAS_SENSIBILIDAD
    assert b"\r\n" not in archivo.read_bytes()


# --- La clave `decision_revisada` -----------------------------------------------------------------

CLAVES_EVALUACION = [
    "costo_semanal_bs",
    "costo_revisado_bs",
    "sin_atender_semanal_t",
    "sin_atender_t",
    "espera_media_h",
    "parte_espera_12h_o_mas",
    "campanas_mas_de_500_t",
]


def test_decision_revisada_en_el_json(resultado: Resultado) -> None:
    web = exportar_web(resultado)
    assert list(web)[-1] == "decision_revisada"
    assert CLAVES_NUEVAS[-1] == "decision_revisada"
    d = web["decision_revisada"]
    assert list(d) == [
        "aviso",
        "criterio",
        "dias_cola",
        "silo_t",
        "silo_total_t",
        "turnos",
        "turnos_total",
        "semanas_con_turnos",
        "costo_contratado_bs",
        "programa_semanal",
        "reglas_comparadas",
        "dentro_de_muestra",
        "fuera_de_muestra",
        "sensibilidad_horaria",
    ]
    assert "no medidos" in d["aviso"]
    json.dumps(d)  # solo tipos de JSON
    cola, red = web["cola_horaria"], web["red"]
    regla = {g["dias_cola"]: g for g in cola["reglas"]}
    elegida, caso = regla[cola["dias_cola_elegida"]], regla[cola["dias_cola_caso"]]

    # Lo que se recomienda es la regla elegida por la revisión.
    assert d["dias_cola"] == cola["dias_cola_elegida"]
    assert d["turnos"] == elegida["turnos"]
    assert len(d["turnos"]) == 12
    assert all(isinstance(t, int) for t in d["turnos"])
    assert d["turnos_total"] == sum(d["turnos"]) == elegida["turnos_total"]
    assert d["silo_total_t"] == elegida["silo_t"] == sum(d["silo_t"].values())
    assert list(d["silo_t"]) == [z["zona"] for z in web["zonas"]]
    assert [s["turnos"] for s in d["semanas_con_turnos"]] == [t for t in d["turnos"] if t]
    assert sum(s["turnos"] for s in d["semanas_con_turnos"]) == d["turnos_total"]
    s = red["supuestos"]
    assert d["costo_contratado_bs"] == (
        s["turno_bs"] * d["turnos_total"] + s["silo_bs_t"] * d["silo_total_t"]
    )
    assert d["reglas_comparadas"] == [g["dias_cola"] for g in cola["reglas"]]

    # El programa semanal al lado: es `red.decision`, que no cambia.
    semanal = d["programa_semanal"]
    assert semanal["dias_cola"] == cola["dias_cola_caso"] == s["dias_cola"]
    assert semanal["turnos"] == red["decision"]["turnos"] == caso["turnos"]
    assert semanal["turnos_total"] == red["decision"]["turnos_total"]
    assert semanal["silo_total_t"] == red["decision"]["silo_total_t"]
    assert d["turnos_total"] != semanal["turnos_total"]
    assert list(red["decision"]) == [
        "silo_t",
        "silo_total_t",
        "turnos",
        "turnos_total",
        "semanas_con_turnos",
        "costo_contratado_bs",
        "sin_redondear",
        "no_alcanza",
        "n_campanas",
        "campanas_con_sin_atender",
        "explicacion",
    ]
    assert (
        d["semanas_con_turnos"][0]["semana"][:4]
        == (red["decision"]["semanas_con_turnos"][0]["semana"][:4])
    )

    # Dentro y fuera de muestra: las mismas cifras que `cola_horaria`, con el ahorro ya hecho.
    dentro, fuera = d["dentro_de_muestra"], d["fuera_de_muestra"]
    for bloque in (dentro, fuera):
        assert bloque["n_campanas"] == 23
        assert bloque["replicas"] == cola["supuestos"]["replicas_evaluacion"]
        for plan in ("revisada", "semanal", "habitual"):
            assert list(bloque[plan]) == CLAVES_EVALUACION
        assert bloque["ahorro_frente_a_semanal_bs"] == pytest.approx(
            bloque["semanal"]["costo_revisado_bs"] - bloque["revisada"]["costo_revisado_bs"], abs=1
        )
        assert bloque["ahorro_frente_a_habitual_bs"] == pytest.approx(
            bloque["habitual"]["costo_revisado_bs"] - bloque["revisada"]["costo_revisado_bs"], abs=1
        )
    assert dentro["ahorro_frente_a_semanal_bs"] == cola["ahorro_revisado_bs"]
    assert fuera["ahorro_frente_a_semanal_bs"] == cola["fuera_de_muestra"]["ahorro_revisado_bs"]
    for plan, nombre in (
        ("revisada", "revisado"),
        ("semanal", "robusto"),
        ("habitual", "habitual"),
    ):
        afuera = cola["fuera_de_muestra"][nombre]
        assert fuera[plan] == {c: afuera[c] for c in CLAVES_EVALUACION}
    assert dentro["revisada"] == {c: elegida[c] for c in CLAVES_EVALUACION}
    assert dentro["semanal"] == {c: caso[c] for c in CLAVES_EVALUACION}
    assert dentro["habitual"] == {c: cola["habitual"][c] for c in CLAVES_EVALUACION}
    assert fuera["costo_semanal_extra_bs"] == pytest.approx(
        fuera["revisada"]["costo_semanal_bs"] - fuera["semanal"]["costo_semanal_bs"], abs=1
    )
    # La regla gana fuera de muestra, pero no lo arregla todo: se dice cuánto queda.
    assert fuera["ahorro_frente_a_semanal_bs"] > 0
    assert 0 < fuera["revisada"]["sin_atender_t"] < fuera["semanal"]["sin_atender_t"]
    assert fuera["revisada"]["espera_media_h"] < fuera["semanal"]["espera_media_h"]
    assert fuera["revisada"]["campanas_mas_de_500_t"] > 0
    assert fuera["turnos"]["min"] <= d["turnos_total"] <= fuera["turnos"]["max"]
    # Con el margen de indiferencia, el ahorro de los planes fijos se anula.
    m = fuera["margen_indiferencia_bs_t"]
    toneladas = fuera["semanal"]["sin_atender_t"] - fuera["revisada"]["sin_atender_t"]
    assert 0 < m < cola["margen_bs_t"]
    assert (cola["margen_bs_t"] - m) * toneladas == pytest.approx(
        fuera["ahorro_frente_a_semanal_bs"], rel=0.01
    )

    sens = d["sensibilidad_horaria"]
    assert sens["replicas"] == REPLICAS_SENSIBILIDAD
    assert sens["filas"][0]["clave"] == "caso"
    otras = sens["filas"][1:]
    assert sens["no_gana"] == [f["clave"] for f in otras if not f["gana"]]
    assert sens["se_sostiene"] is (not sens["no_gana"])
    for f in sens["filas"]:
        assert f["gana"] is (f["ahorro_frente_a_semanal_bs"]["fuera"] > 0)
        assert f["dias_cola_elegida"] in d["reglas_comparadas"]
        assert f["turnos_elegidos"] == regla[f["dias_cola_elegida"]]["turnos_total"]
        assert f["perfil"] in ("tarde", "parejo_recepcion", "parejo_24h")
    assert sens["filas"][0]["dias_cola_elegida"] == d["dias_cola"]


def test_el_json_publicado_trae_la_decision_revisada() -> None:
    """El `agro.json` versionado: la clave nueva al final y la decisión semanal donde estaba."""
    web = json.loads((RAIZ / "outputs" / "web" / "agro.json").read_text(encoding="utf-8"))
    assert list(web)[-1] == "decision_revisada"
    d = web["decision_revisada"]
    assert d["programa_semanal"]["turnos"] == web["red"]["decision"]["turnos"]
    assert d["turnos_total"] == sum(d["turnos"])
    resumen_json = json.loads((RAIZ / "outputs" / "resumen.json").read_text(encoding="utf-8"))
    assert resumen_json["decision_revisada"]["turnos"] == d["turnos"]


# --- Lo que dicen el README y el reporte ----------------------------------------------------------


@pytest.fixture(scope="module")
def textos(resultado: Resultado, tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    cifras = resumen(resultado)
    readme = tmp_path_factory.mktemp("readme") / "README.md"
    readme.write_text(
        f"{PORTADA[0]}\n{PORTADA[1]}\n\n{INICIO}\n{FIN}\n\n{NUEVO[0]}\n{NUEVO[1]}\n",
        encoding="utf-8",
    )
    actualizar_readme(readme, cifras)
    return {
        "cifras": cifras,
        "readme": readme.read_text(encoding="utf-8"),
        "reporte": reporte_md(cifras),
    }


def _entre(texto: str, desde: str, hasta: str) -> str:
    inicio = texto.index(desde)
    return texto[inicio : texto.index(hasta, inicio + len(desde))]


def test_una_sola_decision_en_el_readme_y_el_reporte(textos: dict[str, Any]) -> None:
    d = textos["cifras"]["decision_revisada"]
    nuevos, viejos = d["turnos_total"], d["programa_semanal"]["turnos_total"]
    assert nuevos != viejos
    secciones = {"readme": "## Recomendación", "reporte": "## Red de acopio: qué contratar"}
    for nombre, titulo in secciones.items():
        texto = textos[nombre]
        # La recomendación dice los turnos revisados, en la primera oración en negrita.
        recomendacion = _entre(texto, titulo, "### El paso intermedio")
        primera = next(p for p in recomendacion.split("\n\n") if p.startswith("**"))
        assert primera.startswith(f"**Antes de la cosecha: reservar {nuevos} turnos extra")
        assert "De dónde salen" in recomendacion
        assert "no calcula cuántos turnos reservar" in recomendacion
        assert "Lo que no arregla" in recomendacion
        assert "En qué descansa" in recomendacion
        assert "se supone y no se midió" in recomendacion
        # El programa semanal queda como paso intermedio, dicho como tal.
        assert (
            f"### El paso intermedio: lo que pedía el programa semanal ({viejos} turnos)" in texto
        )
        assert "No es otra recomendación" in texto
        # «Reservar N turnos» con los del programa semanal: solo como lo que pide el programa.
        for hallazgo in re.finditer(rf"reservar {viejos} turnos", texto):
            antes = texto[max(0, hallazgo.start() - 200) : hallazgo.start()]
            assert antes.endswith("pide "), antes[-80:]
            assert "El programa semanal" in antes
        assert not re.search(rf"[Aa]ntes de la cosecha[:,] reservar {viejos} turnos", texto)
        assert not re.search(r"\blos cubre\b", texto)
    portada = _entre(textos["readme"], PORTADA[0], PORTADA[1])
    assert f"**La decisión: antes de la cosecha, reservar {nuevos} turnos extra" in portada
    assert f"pedía {viejos} turnos" in portada
    assert "simulados, no medidos**" in portada


def test_las_cifras_de_la_portada_son_las_de_fuera_de_muestra(textos: dict[str, Any]) -> None:
    d = textos["cifras"]["decision_revisada"]
    fuera, dentro = d["fuera_de_muestra"], d["dentro_de_muestra"]
    nuevos, viejos = d["turnos_total"], d["programa_semanal"]["turnos_total"]
    portada = _entre(textos["readme"], PORTADA[0], PORTADA[1])
    ahorro = monto_bs(fuera["ahorro_frente_a_semanal_bs"])
    assert f"**{ahorro}** por campaña fuera de muestra" in portada
    assert f"({monto_bs(dentro['ahorro_frente_a_semanal_bs'])} dentro de muestra)" in portada
    assert f"**{monto_bs(fuera['ahorro_frente_a_habitual_bs'])}** por campaña" in portada
    # Lo que no arregla: la soya que igual se va y las campañas con más de 500 t.
    quedan = num(fuera["revisada"]["sin_atender_t"])
    assert (
        f"se siguen yendo {quedan} t por campaña "
        f"({num(fuera['semanal']['sin_atender_t'])} t con {viejos} turnos)" in portada
    )
    assert (
        f"en {fuera['revisada']['campanas_mas_de_500_t']} de las {fuera['n_campanas']} campañas, "
        "más de 500 t" in portada
    )
    assert f"cuestan {monto_bs(fuera['costo_semanal_extra_bs'])} más" in portada
    # La espera se dice con los tres planes, sin saltarse el programa semanal.
    mostrado = textos["cifras"]["cola_horaria"]["mostrados"]
    espera = (
        f"la espera media es de {num(mostrado['habitual']['espera_media_h'], 1)} h con lo de "
        f"siempre, {num(mostrado['robusto']['espera_media_h'], 1)} h con {viejos} turnos y "
        f"{num(mostrado['revisado']['espera_media_h'], 1)} h con {nuevos}."
    )
    assert espera in textos["readme"]
    assert espera in textos["reporte"]


def test_la_sensibilidad_se_dice_arriba(textos: dict[str, Any]) -> None:
    d = textos["cifras"]["decision_revisada"]
    sens = d["sensibilidad_horaria"]
    nuevos, viejos = d["turnos_total"], d["programa_semanal"]["turnos_total"]
    portada = _entre(textos["readme"], PORTADA[0], PORTADA[1])
    por_clave = {f["clave"]: f for f in sens["filas"]}
    for clave in sens["no_gana"]:
        fila = por_clave[clave]
        frase = fila["frase"][0].upper() + fila["frase"][1:]
        cuesta = monto_bs(-fila["ahorro_frente_a_semanal_bs"]["fuera"])
        for texto in (portada, textos["reporte"]):
            assert f"{frase}, los {nuevos} turnos dejan de ganarle a los {viejos}" in texto
            assert f"cuestan {cuesta} más por campaña" in texto
    if sens["se_sostiene"]:
        assert "dejan de ganarle" not in portada
    # La tabla: una fila por supuesto, con lo que la simulación elige.
    seccion = _entre(textos["readme"], "**¿Y si los camiones no llegan como se supuso?**", "\n## ")
    filas = [linea for linea in seccion.splitlines() if linea.startswith("| ")]
    assert len(filas) == 2 + len(sens["filas"])  # encabezado y alineación
    assert f"{sens['replicas']} sorteos por campaña" in seccion
    assert "camiones_sensibilidad.csv" in seccion
    assert "sensibilidad_horaria.png" in seccion


def test_el_readme_del_repo_documenta_la_clave() -> None:
    texto = (RAIZ / "README.md").read_text(encoding="utf-8")
    pagina = _entre(texto, "## Para la página", "## Estructura")
    assert "decision_revisada: {" in pagina
    assert "`red.decision` no cambia" in pagina
    assert not re.search(r"\blos cubre\b", texto)
    assert "camiones_sensibilidad.csv" in _entre(texto, "## Cómo reproducir", "## Para la página")
