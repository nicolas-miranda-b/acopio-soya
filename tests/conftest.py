"""Datos compartidos por las pruebas. Ninguna prueba sale a la red."""

from __future__ import annotations

import urllib.request
from pathlib import Path
from typing import Any, NoReturn

import pytest

from acopio.pipeline import Resultado, calcular

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "data" / "lluvia_scz.json"
CRUDOS = RAIZ / "data" / "nasa_power"
REFERENCIA_WEB = RAIZ / "data" / "referencia" / "agro.json"
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def sin_red(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cualquier intento de abrir una URL hace fallar la prueba."""

    def prohibido(*_args: Any, **_kwargs: Any) -> NoReturn:
        raise RuntimeError("las pruebas no salen a la red")

    monkeypatch.setattr(urllib.request, "urlopen", prohibido)


@pytest.fixture(scope="session")
def resultado() -> Resultado:
    return calcular(DATOS)


@pytest.fixture(scope="session")
def otra_corrida() -> Resultado:
    """Una segunda corrida completa, para comprobar que dos corridas dan lo mismo."""
    return calcular(DATOS)


@pytest.fixture
def cli_sin_recalcular(monkeypatch: pytest.MonkeyPatch, resultado: Resultado) -> None:
    """La línea de comandos usa el cálculo de la sesión en vez de rehacerlo (tarda un minuto).

    Lo que se prueba es lo que escribe cada comando; que el cálculo sea determinista lo prueban
    ``test_es_determinista`` y ``test_la_red_es_determinista`` con ``otra_corrida``.
    """

    def calcular_ya_hecho(datos: Path, **_: Any) -> Resultado:
        assert Path(datos) == DATOS
        return resultado

    monkeypatch.setattr("acopio.cli.calcular", calcular_ya_hecho)
