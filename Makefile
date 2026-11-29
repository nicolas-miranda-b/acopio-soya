# Usa el entorno de la carpeta si existe (python3.12 -m venv .venv); si no, el python activo (CI).
PY := $(shell test -x .venv/bin/python && echo .venv/bin/python || echo python)

.PHONY: help instalar check lint formato-check tipos pruebas formatear reproducir build report export-web lluvia limpiar

help:
	@echo "make instalar    entorno de desarrollo (pip install -e '.[dev]')"
	@echo "make check       ruff check, ruff format --check, mypy estricto y pytest"
	@echo "make reproducir  build + report + export-web: las cifras y figuras del README"
	@echo "make lluvia      rearma data/lluvia_scz.json desde las respuestas de NASA POWER"
	@echo "make formatear   aplica ruff format y las correcciones automáticas de ruff"

instalar:
	$(PY) -m pip install -e ".[dev]"

check: lint formato-check tipos pruebas

lint:
	$(PY) -m ruff check src tests

formato-check:
	$(PY) -m ruff format --check src tests

tipos:
	$(PY) -m mypy

pruebas:
	$(PY) -m pytest

formatear:
	$(PY) -m ruff format src tests
	$(PY) -m ruff check --fix src tests

reproducir: build report export-web

build:
	$(PY) -m acopio build

report:
	$(PY) -m acopio report

export-web:
	$(PY) -m acopio export-web

# Sin red: usa las respuestas guardadas en data/nasa_power/. Para pedirlas de nuevo a la API:
# $(PY) -m acopio bajar-lluvia --refrescar
lluvia:
	$(PY) -m acopio bajar-lluvia

limpiar:
	rm -rf .pytest_cache .mypy_cache .ruff_cache
	find . -name __pycache__ -type d -prune -not -path "./.venv/*" -exec rm -rf {} +
