"""``build`` y ``report``: qué archivos escriben y cómo se actualiza el README."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from acopio.cli import main
from acopio.pipeline import Resultado
from acopio.reporte import FIN, INICIO, actualizar_readme
from acopio.salidas import resumen
from conftest import DATOS


@pytest.mark.usefixtures("cli_sin_recalcular")
def test_build_escribe_las_tablas(tmp_path: Path) -> None:
    assert main(["build", "--datos", str(DATOS), "--salida", str(tmp_path)]) == 0
    nombres = {p.name for p in tmp_path.iterdir()}
    assert {
        "campanas.csv",
        "validacion.csv",
        "validacion_por_campana.csv",
        "semanas_seco.csv",
        "semanas_normal.csv",
        "semanas_lluvioso.csv",
        "sensibilidad.csv",
        "resumen.json",
        "red_planes.csv",
        "red_semanas.csv",
        "red_zonas.csv",
        "red_campanas.csv",
        "red_sensibilidad.csv",
        "red.json",
        "pronostico_probabilistico.csv",
        "calibracion.csv",
        "red_turnos.csv",
        "red_enero.csv",
        "camiones.csv",
        "camiones_fila.csv",
        "camiones_sensibilidad.csv",
    } <= nombres
    with (tmp_path / "semanas_normal.csv").open(encoding="utf-8") as archivo:
        filas = list(csv.DictReader(archivo))
    assert len(filas) == 12
    assert filas[0]["inicio"] == "2025-03-17"
    with (tmp_path / "validacion_por_campana.csv").open(encoding="utf-8") as archivo:
        assert len(list(csv.DictReader(archivo))) == 3 * 23
    cifras = json.loads((tmp_path / "resumen.json").read_text(encoding="utf-8"))
    assert "simulados" in cifras["aviso"]
    assert "supuestos" in cifras["red"]["aviso"]
    with (tmp_path / "red_planes.csv").open(encoding="utf-8") as archivo:
        planes = list(csv.DictReader(archivo))
    assert len(planes) == 3 * 3  # plan × escenario
    assert {f["plan"] for f in planes} == {"habitual", "robusto", "perfecto"}
    with (tmp_path / "red_semanas.csv").open(encoding="utf-8") as archivo:
        assert len(list(csv.DictReader(archivo))) == 3 * 3 * 12
    with (tmp_path / "red_campanas.csv").open(encoding="utf-8") as archivo:
        assert len(list(csv.DictReader(archivo))) == 23
    red = json.loads((tmp_path / "red.json").read_text(encoding="utf-8"))
    assert red["moneda"] == "Bs"
    assert red["unidad"] == "t"


@pytest.mark.usefixtures("cli_sin_recalcular")
def test_report_dibuja_y_escribe(tmp_path: Path) -> None:
    img, salida = tmp_path / "img", tmp_path / "out"
    readme = tmp_path / "README.md"
    readme.write_text(f"# Título\n\n{INICIO}\nviejo\n{FIN}\n\nResto.\n", encoding="utf-8")
    argumentos = ["report", "--datos", str(DATOS), "--salida", str(salida), "--img", str(img)]
    assert main([*argumentos, "--readme", str(readme)]) == 0
    assert {p.name for p in img.iterdir()} == {
        "lluvia_campanas.png",
        "modelos.png",
        "llegadas.png",
        "sensibilidad.png",
        "produccion_lluvia.png",
        "planes.png",
        "uso_capacidad.png",
        "abanico.png",
        "calibracion.png",
        "costo_turnos.png",
        "cola_horaria.png",
        "sensibilidad_horaria.png",
        "decidir_cuando.png",
    }
    assert all(p.read_bytes().startswith(b"\x89PNG") for p in img.iterdir())
    reporte = (salida / "reporte.md").read_text(encoding="utf-8")
    assert "../docs/img/modelos.png" in reporte
    assert "../docs/img/planes.png" in reporte
    texto = readme.read_text(encoding="utf-8")
    assert "viejo" not in texto
    assert texto.startswith("# Título")
    assert texto.endswith("Resto.\n")
    for seccion in (
        "## Recomendación",
        "## Datos y licencias",
        "## Método",
        "## Línea base: el plan habitual",
        "## Validación",
        "## Sensibilidad",
    ):
        assert seccion in texto
    orden = [texto.index(s) for s in ("## Recomendación", "## Datos y licencias", "## Método")]
    assert orden == sorted(orden)


def test_actualizar_readme_exige_el_bloque(tmp_path: Path, resultado: Resultado) -> None:
    readme = tmp_path / "README.md"
    readme.write_text("sin marcas\n", encoding="utf-8")
    with pytest.raises(ValueError, match="cifras:inicio"):
        actualizar_readme(readme, resumen(resultado))


def test_actualizar_readme_es_idempotente(tmp_path: Path, resultado: Resultado) -> None:
    readme = tmp_path / "README.md"
    readme.write_text(f"{INICIO}\n{FIN}\n", encoding="utf-8")
    cifras = resumen(resultado)
    assert actualizar_readme(readme, cifras) is True
    assert actualizar_readme(readme, cifras) is False


def test_actualizar_readme_llena_la_portada_y_lo_nuevo(
    tmp_path: Path, resultado: Resultado
) -> None:
    from acopio.reporte_nuevo import NUEVO, PORTADA

    readme = tmp_path / "README.md"
    readme.write_text(
        f"# T\n\n{PORTADA[0]}\nviejo\n{PORTADA[1]}\n\n{INICIO}\n{FIN}\n\n{NUEVO[0]}\n{NUEVO[1]}\n",
        encoding="utf-8",
    )
    assert actualizar_readme(readme, resumen(resultado)) is True
    texto = readme.read_text(encoding="utf-8")
    assert "viejo" not in texto
    assert "**La decisión: antes de la cosecha, reservar" in texto
    for seccion in ("## Pronóstico probabilístico", "## La fila hora por hora", "### Galería"):
        assert seccion in texto
    assert texto.index(PORTADA[1]) < texto.index(INICIO) < texto.index(NUEVO[0])
    assert "\r\n" not in readme.read_bytes().decode("utf-8")
