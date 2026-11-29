"""Cliente de NASA POWER: parseo de una respuesta grabada, caché y datos del repo, sin red."""

from __future__ import annotations

import copy
import json
import shutil
import urllib.parse
from pathlib import Path
from typing import Any

import pytest

from acopio.cli import main
from acopio.nasa_power import (
    bajar_lluvia,
    cargar_lluvia,
    descargar_http,
    obtener,
    parsear_mensual,
    ruta_cache,
    url_mensual,
)
from conftest import CRUDOS, DATOS, FIXTURES

GRABADA = FIXTURES / "power_cuatro_canadas_2023_2024.json"
LAT, LON = -17.27, -62.38


def respuesta_grabada() -> dict[str, Any]:
    datos: dict[str, Any] = json.loads(GRABADA.read_text(encoding="utf-8"))
    return datos


def no_descargar(url: str) -> bytes:
    raise AssertionError(f"no debía pedir {url}")


def test_parsea_la_respuesta_grabada() -> None:
    meses = parsear_mensual(respuesta_grabada())
    assert len(meses) == 24  # 2023 y 2024, sin el mes 13 (promedio anual)
    assert list(meses) == sorted(meses)
    assert meses["2023-01"] == round(7.44 * 31, 1)  # mm/día × días del mes
    assert meses["2024-02"] == round(4.63 * 29, 1)  # 2024 es bisiesto
    assert meses["2023-02"] == round(6.6 * 28, 1)
    assert not any(mes.endswith("-13") for mes in meses)


def test_descarta_valores_de_relleno() -> None:
    respuesta = respuesta_grabada()
    respuesta["properties"]["parameter"]["PRECTOTCORR"]["202305"] = -999.0
    meses = parsear_mensual(respuesta)
    assert "2023-05" not in meses
    assert len(meses) == 23


def test_rechaza_otra_unidad() -> None:
    respuesta = copy.deepcopy(respuesta_grabada())
    respuesta["parameters"]["PRECTOTCORR"]["units"] = "mm"
    with pytest.raises(ValueError, match="unidad"):
        parsear_mensual(respuesta)


def test_rechaza_respuesta_sin_unidad() -> None:
    # Sin «mm/day» no se sabe si el valor es diario o mensual: multiplicar a ciegas daría 30 veces
    # la lluvia, o no multiplicar daría la treintava parte.
    respuesta = copy.deepcopy(respuesta_grabada())
    del respuesta["parameters"]["PRECTOTCORR"]["units"]
    with pytest.raises(ValueError, match="unidad"):
        parsear_mensual(respuesta)
    sin_bloque = copy.deepcopy(respuesta_grabada())
    del sin_bloque["parameters"]
    with pytest.raises(ValueError, match="unidad"):
        parsear_mensual(sin_bloque)


def test_rechaza_respuesta_sin_el_parametro() -> None:
    with pytest.raises(ValueError, match="PRECTOTCORR"):
        parsear_mensual({"properties": {"parameter": {}}})


def test_url_de_la_api_mensual() -> None:
    url = url_mensual(LAT, LON, 2001, 2024)
    partes = urllib.parse.urlsplit(url)
    consulta = dict(urllib.parse.parse_qsl(partes.query))
    assert partes.netloc == "power.larc.nasa.gov"
    assert partes.path == "/api/temporal/monthly/point"
    assert consulta == {
        "parameters": "PRECTOTCORR",
        "community": "AG",
        "longitude": "-62.38",
        "latitude": "-17.27",
        "start": "2001",
        "end": "2024",
        "format": "JSON",
    }


def test_usa_la_cache_sin_salir_a_la_red(tmp_path: Path) -> None:
    shutil.copy(GRABADA, ruta_cache(tmp_path, LAT, LON, 2023, 2024))
    datos = obtener(LAT, LON, tmp_path, inicio=2023, fin=2024, descargar=no_descargar)
    assert parsear_mensual(datos)["2024-01"] == round(11.08 * 31, 1)


def test_descarga_una_vez_y_guarda_en_cache(tmp_path: Path) -> None:
    pedidas: list[str] = []

    def falsa(url: str) -> bytes:
        pedidas.append(url)
        return GRABADA.read_bytes()

    obtener(LAT, LON, tmp_path, inicio=2023, fin=2024, descargar=falsa)
    obtener(LAT, LON, tmp_path, inicio=2023, fin=2024, descargar=falsa)
    assert len(pedidas) == 1
    assert ruta_cache(tmp_path, LAT, LON, 2023, 2024).read_bytes() == GRABADA.read_bytes()
    obtener(LAT, LON, tmp_path, inicio=2023, fin=2024, refrescar=True, descargar=falsa)
    assert len(pedidas) == 2


def test_no_guarda_una_respuesta_invalida(tmp_path: Path) -> None:
    def rota(_url: str) -> bytes:
        return b'{"messages": ["error"]}'

    with pytest.raises(ValueError, match="PRECTOTCORR"):
        obtener(LAT, LON, tmp_path, descargar=rota)
    assert not any(tmp_path.iterdir())


def test_las_respuestas_crudas_del_repo_rearman_la_lluvia() -> None:
    rearmada = bajar_lluvia(CRUDOS, descargar=no_descargar)
    assert rearmada["fuente"] == "NASA POWER (PRECTOTCORR)"
    assert rearmada["zonas"] == cargar_lluvia(DATOS)


def test_el_descargador_real_no_se_usa_en_las_pruebas() -> None:
    with pytest.raises(RuntimeError, match="red"):
        descargar_http(url_mensual(LAT, LON))


def test_cli_bajar_lluvia_sin_red(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    destino = tmp_path / "lluvia.json"
    argumentos = ["bajar-lluvia", "--cache", str(CRUDOS), "--destino", str(destino)]
    assert main(argumentos) == 0
    assert cargar_lluvia(destino) == cargar_lluvia(DATOS)
    assert main(argumentos) == 0
    assert "sin cambios" in capsys.readouterr().out
