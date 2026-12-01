# Datos

Lo único real de este proyecto es el clima: la lluvia y el índice de El Niño. Todo lo demás (superficies, rendimientos,
participación de la planta y su capacidad, y los costos y topes de la red de acopio) es simulado
y vive en `src/acopio/config.py`.

| Archivo | Qué es |
|---|---|
| `lluvia_scz.json` | Lluvia mensual (mm) de cinco zonas productoras de soya de Santa Cruz, enero de 2001 a diciembre de 2024. Es la que usa el cálculo. |
| `nasa_power/PRECTOTCORR_<lat>_<lon>_2001_2024.json` | Respuesta cruda de NASA POWER para cada zona, tal como la devuelve la API. De aquí sale `lluvia_scz.json`. |
| `referencia/agro.json` | Copia del JSON que hoy consume la demo web (`public/demos/agro.json`). `export-web` compara contra él que las claves y la estructura sean las mismas. |

## Fuente

- **NASA POWER** (Prediction Of Worldwide Energy Resources), NASA Langley Research Center.
  API mensual por punto: `https://power.larc.nasa.gov/api/temporal/monthly/point`
  (versión v2.10.1 según el encabezado de las respuestas).
- **Parámetro:** `PRECTOTCORR`, precipitación total corregida (MERRA-2 la ajusta con productos de
  precipitación observada).
  La API mensual da el **promedio diario del mes en mm/día**; aquí se multiplica por los días del
  mes para tener milímetros del mes. Se descartan la clave `AAAA13` (promedio anual) y los valores
  de relleno (`-999`).
- **Comunidad:** `AG` (agroclimatología).
- **Origen del dato:** reanálisis MERRA-2, en su grilla de 0,5° de latitud por 0,625° de longitud
  (unos 55 × 65 km en esta latitud). Es una estimación de la celda, no una estación en el campo.
- **Período:** 2001 a 2024. La campaña 2002 (noviembre de 2001 a marzo de 2002) es la primera
  completa y la 2024 la última.

### Coordenadas consultadas

Centro urbano aproximado de cada zona:

| Zona | Latitud | Longitud |
|---|---:|---:|
| Cuatro Cañadas | −17,27 | −62,38 |
| San Julián | −16,91 | −62,62 |
| San Pedro | −16,82 | −63,48 |
| Mineros | −17,12 | −63,23 |
| Charagua | −19,79 | −63,20 |

### Cita

> These data were obtained from the NASA Langley Research Center (LaRC) POWER Project funded
> through the NASA Earth Science/Applied Science Program.

Los datos de POWER son de uso libre; el proyecto pide citar la fuente como arriba.

## Cómo volver a bajarlos

Sin red, desde las respuestas guardadas en `nasa_power/` (comprueba que rearman exactamente
`lluvia_scz.json`; si no cambió nada, no lo reescribe):

```bash
make lluvia            # = python -m acopio bajar-lluvia
```

Pidiéndolos de nuevo a la API (necesita internet; reemplaza las respuestas guardadas):

```bash
python -m acopio bajar-lluvia --refrescar
```

El cliente (`src/acopio/nasa_power.py`) usa solo `urllib` de la biblioteca estándar, valida cada
respuesta antes de guardarla y no vuelve a pedir lo que ya está en `nasa_power/`. Para otro período
o más zonas, cambiar `INICIO`, `FIN` en ese módulo o `ZONAS` en `src/acopio/config.py`.

Las respuestas de `nasa_power/` se bajaron el 29 de noviembre de 2026 y coinciden mes a mes con
`lluvia_scz.json`, que es la misma lluvia que usa la demo web.

## El Niño: índice ONI de la NOAA

| Archivo | Qué es |
|---|---|
| `noaa/oni.ascii.txt` | El Índice Oceánico de El Niño (ONI) tal como lo publica la NOAA: temporada de tres meses (`DJF` … `NDJ`), año, temperatura del mar en Niño 3.4 y su anomalía (°C), desde 1950. |

- **Fuente:** NOAA Climate Prediction Center, <https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt>
  (anomalías respecto de períodos base de 30 años que se mueven cada 5, sobre ERSST.v5).
- **Licencia:** dato del gobierno de los Estados Unidos, de dominio público. Se cita como
  *NOAA Climate Prediction Center, Oceanic Niño Index (ONI), ERSST.v5.*
- **Qué se usa:** la temporada `ASO` (agosto a octubre) del año anterior a cada cosecha, la que
  ya está publicada cuando se siembra (`src/acopio/oni.py`).
- **Cuándo se bajó:** el 1 de diciembre de 2026. La NOAA revisa los valores recientes cuando
  actualiza la serie de temperatura del mar: la copia guardada es la que usa el cálculo, y las
  pruebas no salen a la red.

```bash
make oni                                  # lee la copia guardada (o la baja si no está)
python -m acopio bajar-oni --refrescar    # la vuelve a pedir a la NOAA
```
