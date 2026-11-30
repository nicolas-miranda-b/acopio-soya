"""Cliente de NASA POWER: lluvia mensual por punto, con caché en disco.

API: ``https://power.larc.nasa.gov/api/temporal/monthly/point``, parámetro ``PRECTOTCORR``
(precipitación corregida), comunidad ``AG``. La API mensual devuelve el **promedio diario del
mes en mm/día**; aquí se multiplica por los días del mes para tener milímetros del mes. La clave
``AAAA13`` es el promedio anual y se descarta, igual que los valores de relleno (``-999``).

Cada respuesta cruda se guarda en la carpeta de caché (``data/nasa_power/`` en el repo). Si el
archivo ya está, no se sale a la red: así ``bajar-lluvia`` rearma ``data/lluvia_scz.json`` sin
internet, y las pruebas nunca salen a la red.
"""

from __future__ import annotations

import calendar
import json
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from acopio.config import ZONAS, Zona

API = "https://power.larc.nasa.gov/api/temporal/monthly/point"
PARAMETRO = "PRECTOTCORR"
COMUNIDAD = "AG"
FUENTE = "NASA POWER (PRECTOTCORR)"
INICIO, FIN = 2001, 2024
#: Cómo se presenta el cliente ante la API: el nombre del repo y dónde está.
AGENTE = "acopio-soya/1.1 (+https://github.com/nicolas-miranda-b/acopio-soya)"

#: Recibe una URL y devuelve el cuerpo de la respuesta.
Descargador = Callable[[str], bytes]

LluviaMensual = dict[str, dict[str, float]]  # zona -> "AAAA-MM" -> mm del mes


def url_mensual(lat: float, lon: float, inicio: int = INICIO, fin: int = FIN) -> str:
    """URL de la API mensual de POWER para un punto."""
    consulta = urllib.parse.urlencode(
        {
            "parameters": PARAMETRO,
            "community": COMUNIDAD,
            "longitude": f"{lon:.2f}",
            "latitude": f"{lat:.2f}",
            "start": inicio,
            "end": fin,
            "format": "JSON",
        }
    )
    return f"{API}?{consulta}"


def ruta_cache(carpeta: Path, lat: float, lon: float, inicio: int = INICIO, fin: int = FIN) -> Path:
    """Archivo de la respuesta cruda de un punto en la caché."""
    return carpeta / f"{PARAMETRO}_{lat:.2f}_{lon:.2f}_{inicio}_{fin}.json"


def descargar_http(url: str) -> bytes:
    """Pide la URL con ``urllib`` (biblioteca estándar)."""
    if not url.startswith(f"{API}?"):
        raise ValueError(f"solo se pide a la API de POWER: {url}")
    pedido = urllib.request.Request(  # noqa: S310 - URL validada arriba
        url, headers={"User-Agent": AGENTE}
    )
    with urllib.request.urlopen(pedido, timeout=90) as respuesta:  # noqa: S310 - API fija
        cuerpo: bytes = respuesta.read()
    return cuerpo


def obtener(
    lat: float,
    lon: float,
    carpeta: Path,
    *,
    inicio: int = INICIO,
    fin: int = FIN,
    refrescar: bool = False,
    descargar: Descargador = descargar_http,
) -> dict[str, Any]:
    """Respuesta cruda de POWER para un punto: de la caché si está, si no de la API."""
    archivo = ruta_cache(carpeta, lat, lon, inicio, fin)
    if archivo.exists() and not refrescar:
        datos: dict[str, Any] = json.loads(archivo.read_text(encoding="utf-8"))
        return datos
    cuerpo = descargar(url_mensual(lat, lon, inicio, fin))
    datos = json.loads(cuerpo)
    parsear_mensual(datos)  # valida antes de guardar
    carpeta.mkdir(parents=True, exist_ok=True)
    temporal = archivo.with_suffix(".tmp")
    temporal.write_bytes(cuerpo)
    temporal.replace(archivo)
    return datos


def parsear_mensual(respuesta: dict[str, Any]) -> dict[str, float]:
    """Milímetros de cada mes (``"AAAA-MM"``) a partir de una respuesta mensual de POWER."""
    try:
        serie = respuesta["properties"]["parameter"][PARAMETRO]
    except KeyError as error:
        raise ValueError(f"la respuesta no trae {PARAMETRO}: {error}") from error
    unidades = respuesta.get("parameters", {}).get(PARAMETRO, {}).get("units")
    if unidades != "mm/day":  # sin unidad no se sabe si multiplicar por los días del mes
        raise ValueError(f"unidad inesperada para {PARAMETRO}: {unidades!r} (se espera mm/day)")
    relleno = float(respuesta.get("header", {}).get("fill_value", -999.0))
    meses: dict[str, float] = {}
    for clave, valor in serie.items():
        anio, mes = int(clave[:4]), int(clave[4:])
        if mes > 12 or valor is None or float(valor) == relleno or float(valor) < 0:
            continue  # mes 13 = promedio anual; -999 = sin dato
        dias = calendar.monthrange(anio, mes)[1]
        meses[f"{anio}-{mes:02d}"] = round(float(valor) * dias, 1)
    return dict(sorted(meses.items()))


def bajar_lluvia(
    carpeta: Path,
    zonas: Iterable[Zona] = ZONAS,
    *,
    refrescar: bool = False,
    descargar: Descargador = descargar_http,
) -> dict[str, Any]:
    """Lluvia mensual de todas las zonas, en el formato de ``data/lluvia_scz.json``."""
    salida: LluviaMensual = {}
    for zona in zonas:
        cruda = obtener(zona.lat, zona.lon, carpeta, refrescar=refrescar, descargar=descargar)
        salida[zona.nombre] = parsear_mensual(cruda)
    return {"fuente": FUENTE, "zonas": salida}


def cargar_lluvia(archivo: Path) -> LluviaMensual:
    """Lee ``lluvia_scz.json`` (zona -> mes -> mm)."""
    datos = json.loads(archivo.read_text(encoding="utf-8"))
    zonas: LluviaMensual = {
        zona: {mes: float(mm) for mes, mm in meses.items()}
        for zona, meses in datos["zonas"].items()
    }
    return zonas
