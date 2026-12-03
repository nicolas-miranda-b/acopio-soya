"""``export-web``: mismas claves y estructura que el JSON que consume la página."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from acopio.cli import main
from acopio.pipeline import Resultado
from acopio.web import (
    CLAVES_NUEVAS,
    cifras_pagina,
    comparar_claves,
    diferencias_valores,
    es_nueva,
    estructura,
    exportar_web,
    extremos_pagina,
    relativo_tramos,
)
from conftest import DATOS, REFERENCIA_WEB


def referencia() -> dict[str, Any]:
    datos: dict[str, Any] = json.loads(REFERENCIA_WEB.read_text(encoding="utf-8"))
    return datos


def test_mismas_claves_que_la_pagina(resultado: Resultado) -> None:
    """Las claves de hoy no cambian; solo se agregan las de ``CLAVES_NUEVAS`` al final."""
    nuevo = exportar_web(resultado)
    faltan, sobran = comparar_claves(nuevo, referencia())
    assert faltan == []
    assert sobran
    assert all(es_nueva(ruta) for ruta in sobran)
    assert list(nuevo) == ["zonas", "campanas", "historia", "modelo", "planta", *CLAVES_NUEVAS]
    sin_nuevas = {k: v for k, v in nuevo.items() if k not in CLAVES_NUEVAS}
    assert comparar_claves(sin_nuevas, referencia()) == ([], [])
    assert list(nuevo["modelo"]) == ["a", "b", "c", "r2", "mae"]
    assert list(nuevo["planta"]) == [
        "participacion",
        "recepcion_t_dia",
        "dias_semana",
        "camion_t",
        "primera_semana",
    ]
    assert list(nuevo["zonas"][0]) == ["zona", "ha", "factor", "normal_mm", "curva"]
    assert all(len(z["curva"]) == 12 for z in nuevo["zonas"])


def test_reproduce_la_demo_actual(resultado: Resultado) -> None:
    """El repo es la fuente de la demo: con el mismo método da el mismo JSON."""
    assert list(diferencias_valores(exportar_web(resultado), referencia())) == []


def test_detecta_una_clave_que_falta(resultado: Resultado) -> None:
    roto = copy.deepcopy(exportar_web(resultado))
    del roto["planta"]["camion_t"]
    for zona in roto["zonas"]:
        del zona["normal_mm"]
    faltan, sobran = comparar_claves(roto, referencia())
    assert faltan == [
        "$.planta.camion_t",
        "$.planta.camion_t:number",
        "$.zonas[].normal_mm",
        "$.zonas[].normal_mm:number",
    ]
    assert all(es_nueva(ruta) for ruta in sobran)  # lo único que sobra son las claves nuevas


def test_es_nueva() -> None:
    assert es_nueva("$.red")
    assert es_nueva("$.red.planes.normal.robusto.uso.planta_t[]:number")
    assert es_nueva("$.modelo_tramos.nivel:number")
    assert not es_nueva("$.modelo.a:number")
    assert not es_nueva("$.redondeo")
    assert not es_nueva("$.planta.silos_t")


def test_claves_nuevas(resultado: Resultado) -> None:
    web = exportar_web(resultado)
    tramos = web["modelo_tramos"]
    assert list(tramos)[:5] == [
        "nivel",
        "pendiente_seca",
        "pendiente_humeda",
        "quiebre_seco",
        "quiebre_humedo",
    ]
    assert tramos["elegido"] is True
    assert tramos["quiebre_seco"] <= tramos["quiebre_humedo"]
    red = web["red"]
    assert red["moneda"] == "Bs"
    assert red["unidad"] == "t"
    assert [d["clave"] for d in red["destinos"]] == ["planta", "terceros"]
    assert set(red["planes"]) == {"seco", "normal", "lluvioso"}
    for escenario in red["planes"].values():
        for plan in ("habitual", "robusto", "perfecto"):
            bloque = escenario[plan]
            assert set(bloque) >= {"costo_bs", "sin_atender_t", "silo_t", "turnos", "uso"}
            assert len(bloque["turnos"]) == 12
            assert all(len(serie) == 12 for serie in bloque["uso"].values())
    assert red["valor_informacion_bs"] >= 0
    assert len(red["decision"]["turnos"]) == 12
    # La decisión: las 23 campañas con el mismo peso.
    assert len(red["pesos"]["campanas"]) == 23
    assert red["pesos"]["peso"] == pytest.approx(1 / 23, abs=1e-4)
    assert red["decision"]["n_campanas"] == 23


def test_la_pagina_con_tramos_da_lo_del_repo(resultado: Resultado) -> None:
    """Con ``modelo_tramos`` la cuenta de la página da el acopio y la cola del repo."""
    web = exportar_web(resultado)
    for nombre, campana in extremos_pagina(web).items():
        pagina = cifras_pagina(web, campana, modelo="tramos")
        repo = resultado.escenarios[nombre]
        assert pagina["acopio_t"] == pytest.approx(repo.acopio_total, rel=0.002)
        assert pagina["semanas_sobre_capacidad"] == repo.cola.semanas_sobre
        assert pagina["dias_cola"] == pytest.approx(repo.cola.dias_cola, abs=0.05)


def test_formula_por_tramos(resultado: Resultado) -> None:
    """La fórmula del README da lo mismo que ``PorTramos.predecir`` recortado."""
    web = exportar_web(resultado)
    modelo = resultado.validaciones["tramos"].modelo
    for mm in (300.0, 650.0, 700.0, 900.0, 1_300.0, 4_000.0):
        repo = min(3.4, max(0.3, float(modelo.predecir(np.array([mm / 1000]))[0])))
        assert relativo_tramos(web["modelo_tramos"], mm) == pytest.approx(repo, abs=2e-3)


def test_estructura_por_tipo() -> None:
    assert set(estructura({"a": [1, 2], "b": {"c": "x"}})) == {
        "$.a",
        "$.a[]:number",
        "$.b",
        "$.b.c",
        "$.b.c:string",
    }


@pytest.mark.usefixtures("cli_sin_recalcular")
def test_cli_export_web(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    destino = tmp_path / "agro.json"
    codigo = main(
        [
            "export-web",
            "--datos",
            str(DATOS),
            "--destino",
            str(destino),
            "--comparar",
            str(REFERENCIA_WEB),
        ]
    )
    assert codigo == 0
    texto = destino.read_text(encoding="utf-8")
    assert "Cuatro Cañadas" in texto  # sin escapar los acentos, como la demo
    # Formato compacto, como la demo: sin espacios entre claves ni saltos de línea.
    assert texto == json.dumps(json.loads(texto), ensure_ascii=False, separators=(",", ":"))
    assert "\n" not in texto
    salida = capsys.readouterr().out
    assert "Mismas claves" in salida
    nuevas = ", ".join(sorted(CLAVES_NUEVAS))
    assert f"Claves nuevas (solo se agregan): {nuevas}." in salida


@pytest.mark.usefixtures("cli_sin_recalcular")
def test_cli_export_web_falla_si_cambian_las_claves(tmp_path: Path) -> None:
    otra = referencia()
    otra["planta"]["silos_t"] = 10_000
    archivo = tmp_path / "actual.json"
    archivo.write_text(json.dumps(otra), encoding="utf-8")
    codigo = main(
        [
            "export-web",
            "--datos",
            str(DATOS),
            "--destino",
            str(tmp_path / "a.json"),
            "--comparar",
            str(archivo),
        ]
    )
    assert codigo == 1


def test_lo_nuevo_de_red_va_al_final(resultado: Resultado) -> None:
    from acopio.web import CLAVES_RED_NUEVAS, CLAVES_RED_WEB

    red = exportar_web(resultado)["red"]
    assert list(red) == [*[c for c in CLAVES_RED_WEB if c in red], *CLAVES_RED_NUEVAS]
    curva = red["costo_por_turnos"]
    assert len(curva["turnos"]) == len(curva["costo_bs"])
    assert curva["minimo"] == red["decision"]["turnos_total"]
