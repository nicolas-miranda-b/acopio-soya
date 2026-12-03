"""Índice Oceánico de El Niño (ONI) de la NOAA, con caché en disco.

El ONI es la anomalía de la temperatura del mar en la región Niño 3.4, en medias móviles de tres
meses (``DJF``, ``JFM``, …, ``NDJ``), en °C. Lo publica el Climate Prediction Center de la NOAA:
``https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt`` (columnas ``SEAS YR TOTAL ANOM``).
Es un dato del gobierno de los Estados Unidos, de dominio público.

Aquí se usa una sola temporada por campaña: **ASO** (agosto a octubre) del año anterior a la
cosecha, la que ya está publicada a comienzos de noviembre, cuando se siembra. La respuesta cruda
se guarda en ``data/noaa/oni.ascii.txt``; sin ``--refrescar`` no se sale a la red, y las pruebas
nunca salen. La NOAA revisa los valores recientes cuando actualiza la serie de temperatura del
mar, así que la copia guardada es la que se usó (``data/LEEME.md`` dice cuándo se bajó).
"""

from __future__ import annotations

import urllib.request
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

URL = "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt"
FUENTE = "NOAA CPC, Oceanic Niño Index (ONI), ERSST.v5"
ARCHIVO = Path("data/noaa/oni.ascii.txt")
#: La temporada que ya se conoce al sembrar: agosto a octubre del año anterior a la cosecha.
TEMPORADA = "ASO"
TEMPORADAS = ("DJF", "JFM", "FMA", "MAM", "AMJ", "MJJ", "JJA", "JAS", "ASO", "SON", "OND", "NDJ")
AGENTE = "acopio-soya/1.1 (+https://github.com/nicolas-miranda-b/acopio-soya)"

Descargador = Callable[[str], bytes]
Oni = dict[tuple[str, int], float]  # (temporada, año) -> anomalía en °C


def descargar_http(url: str) -> bytes:
    """Pide el archivo a la NOAA con ``urllib`` (solo esa URL)."""
    if url != URL:
        raise ValueError(f"solo se pide el ONI a la NOAA: {url}")
    pedido = urllib.request.Request(url, headers={"User-Agent": AGENTE})  # noqa: S310 - URL fija
    with urllib.request.urlopen(pedido, timeout=60) as respuesta:  # noqa: S310 - URL fija
        cuerpo: bytes = respuesta.read()
    return cuerpo


def leer(texto: str) -> Oni:
    """Parsea el archivo de la NOAA; falla si el encabezado o una fila no son los esperados."""
    lineas = [linea.split() for linea in texto.splitlines() if linea.strip()]
    if not lineas or lineas[0] != ["SEAS", "YR", "TOTAL", "ANOM"]:
        raise ValueError("el archivo no tiene el encabezado del ONI (SEAS YR TOTAL ANOM)")
    datos: Oni = {}
    for partes in lineas[1:]:
        if len(partes) != 4 or partes[0] not in TEMPORADAS:
            raise ValueError(f"fila inesperada en el ONI: {' '.join(partes)}")
        datos[(partes[0], int(partes[1]))] = float(partes[3])
    return datos


def obtener(
    archivo: Path = ARCHIVO, *, refrescar: bool = False, descargar: Descargador = descargar_http
) -> Oni:
    """El ONI desde la copia guardada; con ``refrescar`` lo vuelve a pedir y lo guarda."""
    if refrescar or not archivo.exists():
        cuerpo = descargar(URL).decode("ascii")
        datos = leer(cuerpo)  # valida antes de guardar
        archivo.parent.mkdir(parents=True, exist_ok=True)
        archivo.write_text(cuerpo, encoding="ascii", newline="")
        return datos
    return leer(archivo.read_text(encoding="ascii"))


def por_campana(
    oni: Mapping[tuple[str, int], float], campanas: Sequence[int], temporada: str = TEMPORADA
) -> dict[int, float]:
    """El ONI de ``temporada`` del año anterior a cada campaña (ASO 2015 para la campaña 2016)."""
    return {c: oni[(temporada, c - 1)] for c in campanas}
