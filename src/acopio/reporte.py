"""``outputs/reporte.md`` y el bloque de resultados del README, a partir de ``resumen.json``.

El README tiene un bloque entre ``<!-- cifras:inicio -->`` y ``<!-- cifras:fin -->`` que
escribe este módulo: así cada cifra del README sale de ``make reproducir`` y no de una copia a mano.
El bloque va de la recomendación a la sensibilidad (recomendación, datos y licencias, método,
línea base, validación y sensibilidad); lo que no tiene cifras (la pregunta, los límites, cómo
reproducir) queda fuera, escrito a mano. Las tablas de la red están en ``reporte_red.py``.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any

from acopio import reporte_red as rr
from acopio.formato import miles_t, millones, num, pct

INICIO = "<!-- cifras:inicio -->"
FIN = "<!-- cifras:fin -->"
TITULOS = {"seco": "Seco", "normal": "Normal", "lluvioso": "Lluvioso"}
MESES = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)  # fmt: skip


def fecha(iso: str) -> str:
    """``"2025-04-21"`` → ``"21 de abril"`` (el calendario de llegada es nominal: sin año)."""
    dia = date.fromisoformat(iso)
    return f"{dia.day} de {MESES[dia.month - 1]}"


NOMBRES_MODELO = {"lineal": "Lineal", "cuadratico": "Cuadrático", "tramos": "Por tramos"}


def _tabla(encabezado: list[str], filas: list[list[str]], alinear: str = "l" + "r" * 20) -> str:
    marcas = [":--" if a == "l" else "--:" for a in alinear[: len(encabezado)]]
    lineas = ["| " + " | ".join(encabezado) + " |", "| " + " | ".join(marcas) + " |"]
    lineas += ["| " + " | ".join(fila) + " |" for fila in filas]
    return "\n".join(lineas)


def _cola(e: dict[str, Any]) -> str:
    if not e["cola_max_t"]:
        return "sin cola"
    return f"{num(e['cola_max_t'])} t ({num(e['dias_cola'], 1)} días)"


def tabla_modelos(r: dict[str, Any]) -> str:
    elegido = r["modelo_elegido"]["modelo"]
    filas = []
    for nombre, m in r["modelos"].items():
        marca = " **(elegido)**" if nombre == elegido else ""
        filas.append(
            [
                f"{NOMBRES_MODELO[nombre]}{marca}",
                str(m["n_parametros"]),
                num(m["mae_dentro_t_ha"], 3),
                num(m["r2_dentro"], 2),
                num(m["mae_fuera_t_ha"], 3),
                f"± {num(m['error_estandar_t_ha'], 3)}",
                num(m["r2_fuera"], 2),
            ]
        )
    return _tabla(
        [
            "Modelo",
            "Parámetros",
            "MAE dentro (t/ha)",
            "R² dentro",
            "MAE fuera (t/ha)",
            "Error estándar",
            "R² fuera",
        ],
        filas,
    )


def tabla_escenarios(r: dict[str, Any]) -> str:
    esc = r["escenarios"]
    nombres = list(esc)
    filas = [
        [
            "Lluvia nov-mar (suma de las 5 zonas)",
            *(f"{num(esc[n]['lluvia_total_mm'])} mm" for n in nombres),
        ],
        ["Soya que llega a la planta", *(miles_t(esc[n]["acopio_total_t"]) for n in nombres)],
        ["Semana pico (desde el lunes)", *(fecha(esc[n]["semana_pico"]) for n in nombres)],
        ["Llegada en la semana pico", *(f"{num(esc[n]['llegada_pico_t'])} t" for n in nombres)],
        [
            "Camiones por día en la semana pico",
            *(num(esc[n]["camiones_dia_pico"]) for n in nombres),
        ],
        ["Semanas sobre la capacidad", *(str(esc[n]["semanas_sobre_capacidad"]) for n in nombres)],
        ["Peor cola si todos esperaran", *(_cola(esc[n]) for n in nombres)],
        ["Cola al cierre de la semana 12", *(f"{num(esc[n]['cola_final_t'])} t" for n in nombres)],
    ]
    if "red" in r:
        planes = r["red"]["planes"]
        dias = num(r["red"]["supuestos"]["dias_cola"])
        filas += [
            [
                f"Se va a la competencia (cola de más de {dias} día)",
                *(f"{num(planes[n]['habitual']['sin_atender_t'])} t" for n in nombres),
            ],
            [
                "Costo del plan habitual (flete y penalidad)",
                *(
                    f"Bs {millones(planes[n]['habitual']['costo_bs']['total'])} millones"
                    for n in nombres
                ),
            ],
        ]
    encabezado = ["", *(f"{TITULOS[n]} ({esc[n]['campana']})" for n in nombres)]
    return _tabla(encabezado, filas)


def tabla_capacidad(r: dict[str, Any]) -> str:
    caps = r["capacidad_minima_t_dia"]
    todos = r["capacidad_minima_todos_t_dia"]
    nombres = list(caps)
    filas = []
    for dias in todos:
        etiqueta = (
            "Sin cola"
            if float(dias) == 0
            else f"Cola de hasta {dias} día{'s' if float(dias) > 1 else ''}"
        )
        filas.append([etiqueta, *(num(caps[n][dias]) for n in nombres), num(todos[dias])])
    return _tabla(
        [
            "Cola tolerada",
            *(f"{TITULOS[n]} ({r['escenarios'][n]['campana']})" for n in nombres),
            "Los tres",
        ],
        filas,
    )


def tabla_lluvia(
    r: dict[str, Any], pasos: tuple[str, ...] = ("-40", "-20", "0", "20", "40")
) -> str:
    sens = r["sensibilidad"]["acopio_t_segun_lluvia_pct"]
    filas = [
        [f"{TITULOS[n]} ({r['escenarios'][n]['campana']})", *(miles_t(sens[n][p]) for p in pasos)]
        for n in sens
    ]
    return _tabla(["Escenario", *(pct(float(p)) for p in pasos)], filas)


def tabla_capacidades(
    r: dict[str, Any],
    pasos: tuple[str, ...] = ("3000", "4500", "6000", "6500", "7500", "9000", "12000"),
) -> str:
    sens = r["sensibilidad"]["dias_cola_segun_capacidad_t_dia"]
    filas = [
        [f"{TITULOS[n]} ({r['escenarios'][n]['campana']})", *(num(sens[n][p], 1) for p in pasos)]
        for n in sens
    ]
    return _tabla(["Días de cola con…", *(f"{num(float(p))} t/día" for p in pasos)], filas)


def tabla_pagina(r: dict[str, Any]) -> str:
    pag = r["pagina"]["escenarios"]
    tramos = r["pagina"].get("escenarios_tramos", {})
    esc = r["escenarios"]
    filas = []
    for n in pag:
        fila = [
            f"{TITULOS[n]} ({pag[n]['campana']})",
            f"{miles_t(pag[n]['acopio_t'])} / {miles_t(esc[n]['acopio_total_t'])}",
            f"{pag[n]['semanas_sobre_capacidad']} / {esc[n]['semanas_sobre_capacidad']}",
            f"{num(pag[n]['dias_cola'], 1)} / {num(esc[n]['dias_cola'], 1)}",
        ]
        if tramos:
            fila.append(f"{miles_t(tramos[n]['acopio_t'])} · {num(tramos[n]['dias_cola'], 1)} días")
        filas.append(fila)
    encabezado = [
        "Escenario",
        "Acopio (página / repo)",
        "Semanas sobre (página / repo)",
        "Días de cola (página / repo)",
    ]
    if tramos:
        encabezado.append("Página con `modelo_tramos` (acopio · cola)")
    return _tabla(encabezado, filas)


def tabla_respuesta(r: dict[str, Any]) -> str:
    rs = r["respuesta_simulada_contra_estimada"]
    filas = [
        ["Quiebre seco (mm)", num(rs["quiebre_seco_mm"][0]), num(rs["quiebre_seco_mm"][1])],
        ["Quiebre húmedo (mm)", num(rs["quiebre_humedo_mm"][0]), num(rs["quiebre_humedo_mm"][1])],
        ["Meseta (t/ha)", num(rs["meseta_t_ha"][0], 2), num(rs["meseta_t_ha"][1], 2)],
        [
            "Pendiente bajo el quiebre seco (t/ha cada 100 mm)",
            num(rs["pendiente_seca_t_ha_cada_100_mm"][0], 2),
            num(rs["pendiente_seca_t_ha_cada_100_mm"][1], 2),
        ],
        [
            "Pendiente sobre el quiebre húmedo (t/ha cada 100 mm)",
            num(rs["pendiente_humeda_t_ha_cada_100_mm"][0], 2),
            num(rs["pendiente_humeda_t_ha_cada_100_mm"][1], 2),
        ],
    ]
    return _tabla(["", "Con que se simuló", "Estimado por tramos"], filas)


def frase_peor(r: dict[str, Any], peor: str) -> str:
    """Qué escenario le pone más cola a la planta, dicho según lo que salió."""
    if peor == "normal":
        return (
            "- **El año que más aprieta a la planta es el normal**, no el seco ni el lluvioso: la "
            "sequía y el exceso de agua bajan la cosecha, y con menos grano la recepción alcanza."
        )
    return f"- **El año que más aprieta a la planta es el {TITULOS[peor].lower()}.**"


def frase_respuesta(r: dict[str, Any]) -> str:
    """Qué tan bien recupera el modelo por tramos la regla con que se simuló."""
    rs = r["respuesta_simulada_contra_estimada"]
    error_seco = abs(rs["quiebre_seco_mm"][1] - rs["quiebre_seco_mm"][0])
    error_humedo = abs(rs["quiebre_humedo_mm"][1] - rs["quiebre_humedo_mm"][0])
    inicio = (
        "Como los rendimientos son simulados, se puede comparar lo estimado con la regla que los "
        "generó."
    )
    if error_seco <= 30 < error_humedo:
        return (
            f"{inicio} El método encuentra el quiebre seco (a {num(error_seco)} mm); el húmedo, "
            f"con una caída suave y pocas campañas muy lluviosas, queda a {num(error_humedo)} mm:"
        )
    return (
        f"{inicio} Los quiebres quedan a {num(error_seco)} mm (seco) y {num(error_humedo)} mm "
        "(húmedo) de los verdaderos:"
    )


def _datos_y_licencias(r: dict[str, Any]) -> list[str]:
    datos = r["datos"]
    planta = r["planta"]
    zonas = r["zonas"]
    ha = [z["ha"] for z in zonas]
    return [
        "## Datos y licencias",
        "",
        "Tres clases de cifras, que no valen lo mismo:",
        "",
        _tabla(
            ["", "Qué es", "Origen y licencia"],
            [
                [
                    "**Clima observado**",
                    f"Lluvia mensual de cada zona, {datos['campanas'][0] - 1} a "
                    f"{datos['campanas'][1]}; coordenadas de las cinco zonas (centro urbano).",
                    f"**Real.** {datos['fuente']}, comunidad {datos['comunidad']}, reanálisis "
                    "MERRA-2 corregido ([`data/LEEME.md`](data/LEEME.md)). Uso libre citando la "
                    "fuente.",
                ],
                [
                    "**Volúmenes simulados**",
                    f"Superficie por zona ({num(min(ha))} a {num(max(ha))} ha), rendimientos "
                    "(una regla que responde a la lluvia real), participación de la planta "
                    f"({num(planta['participacion'] * 100)} %), curva de llegada y capacidad "
                    f"({num(planta['recepcion_t_dia'])} t/día).",
                    "**Simulado** en el orden de magnitud de la región "
                    "([`simulacion.py`](src/acopio/simulacion.py), "
                    "[`config.py`](src/acopio/config.py)).",
                ],
                [
                    "**Ahorro de escenario**",
                    "Costos y ahorros de la red de acopio: ubicaciones, flete, tarifa del "
                    "tercero, silo bolsa, turnos y penalidad.",
                    "**Supuestos** con nombre (tabla de Método). El ahorro es lo que da el "
                    "modelo con esos supuestos en campañas que ocurrieron, no un ahorro medido.",
                ],
            ],
            alinear="lll",
        ),
        "",
        "Ninguna cifra sale de un cliente ni de una empresa real. El calendario es nominal: "
        f"semanas de 2025 desde el lunes {fecha(planta['primera_semana'])}.",
        "",
        "Lluvia: *These data were obtained from the NASA Langley Research Center (LaRC) POWER "
        "Project funded through the NASA Earth Science/Applied Science Program.* Código bajo "
        "licencia MIT ([`LICENSE`](LICENSE)).",
        "",
        "![Lluvia de noviembre a marzo por zona y campaña, con los escenarios marcados]"
        "(docs/img/lluvia_campanas.png)",
    ]


def _metodo(r: dict[str, Any]) -> list[str]:
    red = r["red"]
    n_campanas = r["datos"]["n_campanas"]
    sup = red["supuestos"]
    elegido = NOMBRES_MODELO[r["modelo_elegido"]["modelo"]].lower()
    return [
        "## Método",
        "",
        "```",
        "lluvia nov-mar ──► rendimiento ──► acopio por zona ──► llegada semanal ──► red: dónde se "
        "recibe cada semana",
        " (NASA POWER)     (modelo validado)  (ha simuladas)     (curva por zona)    (programa "
        "lineal, HiGHS)",
        "```",
        "",
        f"1. **Lluvia de campaña**: noviembre a marzo, {r['datos']['n_campanas']} campañas "
        f"({r['datos']['campanas'][0]} a {r['datos']['campanas'][1]}) en cinco zonas.",
        "2. **Rendimiento**: lineal, cuadrático y por tramos, comparados dejando una campaña "
        f"fuera; se elige el más simple a menos de un error estándar del mejor ({elegido}).",
        "3. **Llegada**: hectáreas × rendimiento × participación, repartido en una curva de 12 "
        "semanas por zona.",
        "4. **Escenarios para mostrar**: la campaña más seca, la mediana y la más lluviosa por "
        "lluvia total. Las tablas y figuras los usan; la decisión no.",
        f"5. **Plan habitual**: todo a la planta propia; lo que pasa de {num(sup['dias_cola'])} "
        "día de cola se va a la competencia. Es una simulación, no se optimiza.",
        "6. **Plan perfecto**: un programa lineal semanal (`scipy.optimize.linprog`, HiGHS) que "
        "decide cuánto manda cada zona a cada destino, cuánto guarda en silo bolsa, cuántos turnos "
        "extra se trabajan y cuánto queda sin atender, sabiendo el año.",
        f"7. **Plan robusto**: el mismo programa en dos etapas sobre las {n_campanas} campañas, "
        f"cada una con peso 1/{n_campanas} (promedio muestral). Primero, el silo por zona y los "
        "turnos por semana, sin saber el año; después, la mejor operación de cada campaña con "
        "eso. La primera etapa se redondea a bolsas y turnos enteros. " + rr.frase_pesos(r),
        "",
        "El costo esperado, el valor de la información y el ahorro del robusto son promedios "
        f"sobre las {n_campanas} campañas, así que no dependen de qué campaña "
        "representa cada tercil.",
        "",
        "La formulación completa está en [`docs/metodo.md`](docs/metodo.md). "
        "**Supuestos de la red** (Bs y t, por campaña):",
        "",
        rr.tabla_supuestos(r),
        "",
        f"Las rutas, con el rodeo de {num(sup['rodeo'], 1)}:",
        "",
        rr.tabla_zonas(r),
    ]


def _linea_base(r: dict[str, Any]) -> list[str]:
    esc = r["escenarios"]
    normal = esc["normal"]
    red = r["red"]
    sup = red["supuestos"]
    habitual = red["planes"]["normal"]["habitual"]
    planta = r["planta"]
    caps = r["capacidad_minima_t_dia"]
    dias = f"{sup['dias_cola']:g}"
    tolerada = dias if dias in caps["normal"] else "2"
    peor = max(esc, key=lambda n: esc[n]["dias_cola"])
    plural = "s" if float(tolerada) != 1 else ""
    return [
        "## Línea base: el plan habitual",
        "",
        "Cada zona entrega todo en la planta propia más cercana (la empresa tiene una: "
        f"{planta['lugar']}), sin silo bolsa ni turnos extra. Lo que no se recibe en la semana "
        f"hace cola, y lo que pasa de {num(sup['dias_cola'])} día de cola "
        f"({num(sup['dias_cola'] * planta['recepcion_t_dia'])} t) se va a otra planta. La planta "
        f"recibe {num(planta['recepcion_t_dia'])} t/día, {planta['dias_semana']} días por semana: "
        f"{num(planta['capacidad_semana_t'])} t por semana.",
        "",
        f"- **Año normal ({normal['campana']}): llegan {miles_t(normal['acopio_total_t'])}**, con "
        f"el pico la semana del {fecha(normal['semana_pico'])} "
        f"({num(normal['camiones_dia_pico'])} camiones por día). Durante "
        f"{normal['semanas_sobre_capacidad']} semanas llega más de lo que la planta recibe: si "
        f"todos esperaran, la cola llegaría a {_cola(normal)}; con el tope de "
        f"{num(sup['dias_cola'])} día, **{num(habitual['sin_atender_t'])} t se van a la "
        f"competencia** y la campaña cuesta Bs {millones(habitual['costo_bs']['total'])} millones "
        f"(flete {millones(habitual['costo_bs']['flete'])} y penalidad "
        f"{millones(habitual['costo_bs']['penalidad'])}).",
        frase_peor(r, peor),
        f"- **Para que la cola no pase de {tolerada} día{plural} en un año normal hacen falta "
        f"{num(caps['normal'][tolerada])} t/día** de recepción; para que no haya cola, "
        f"{num(caps['normal']['0'])} t/día.",
        "",
        "**Escenarios** (campañas reales elegidas por la lluvia total de las cinco zonas):",
        "",
        tabla_escenarios(r),
        "",
        "![Llegada semanal de soya a la planta contra su capacidad, en un año seco, uno normal y "
        "uno lluvioso](docs/img/llegadas.png)",
        "",
        "**Capacidad mínima de recepción** (t/día) para que la peor cola no pase de N días:",
        "",
        tabla_capacidad(r),
    ]


def _validacion(r: dict[str, Any]) -> list[str]:
    red = r["red"]
    hist = red["historia"]
    elegido = NOMBRES_MODELO[r["modelo_elegido"]["modelo"]].lower()
    return [
        "## Validación",
        "",
        "**Modelos de rendimiento** (validación dejando cada campaña fuera, "
        f"{r['datos']['n_campanas']} campañas × 5 zonas). Elegido: {elegido}. "
        f"{r['modelo_elegido']['motivo']}",
        "",
        tabla_modelos(r),
        "",
        frase_respuesta(r),
        "",
        tabla_respuesta(r),
        "",
        "![Rendimiento según la lluvia con los tres modelos y su error dejando cada campaña "
        "fuera](docs/img/modelos.png)",
        "",
        f"**La decisión en las {hist['campanas']} campañas.** Cada campaña con su cosecha "
        "pronosticada, operada con lo que contrata cada plan (Bs y t por campaña):",
        "",
        rr.tabla_historia(r),
        "",
        f"El robusto se decide con las mismas {hist['campanas']} campañas con que se evalúa: "
        "es su desempeño dentro de muestra, no un pronóstico de una campaña nueva. Una campaña "
        "con más soya que todas las de la historia podría quedar corta.",
        "",
        "**El programa lineal.** Los tres planes pasan por la misma cuenta de costo y las mismas "
        "restricciones (`red.verificar`): el grano se conserva por zona y en total, ningún destino "
        "recibe más que su capacidad, el silo no pasa de lo contratado ni del tope, la cola no "
        "pasa de lo tolerado. Las pruebas comprueban además que el perfecto nunca cuesta más que "
        "el habitual ni que el robusto, que con más capacidad no sube lo sin atender, un caso "
        "chico resuelto a mano y que dos corridas dan lo mismo "
        "([`tests/test_red.py`](tests/test_red.py)).",
        "",
        "**La demo web** usa hoy el modelo cuadrático (tres coeficientes, clave `modelo`). Con "
        "las mismas campañas, esto muestra la página, esto da el repo con el modelo elegido y esto "
        "daría la página con la clave nueva `modelo_tramos`:",
        "",
        tabla_pagina(r),
    ]


def _sensibilidad(r: dict[str, Any]) -> list[str]:
    return [
        "## Sensibilidad",
        "",
        "**La decisión con otros supuestos** (el robusto se vuelve a decidir sobre las "
        f"{r['datos']['n_campanas']} campañas con cada cambio; ahorro y valor de la información "
        "promedio por campaña):",
        "",
        rr.tabla_sensibilidad(r),
        "",
        rr.frase_sensibilidad(r),
        "",
        "**Lluvia**: soya que llega a la planta si la lluvia de la campaña cambia:",
        "",
        tabla_lluvia(r),
        "",
        "![Soya que llega a la planta según cuánto cambia la lluvia de cada escenario]"
        "(docs/img/produccion_lluvia.png)",
        "",
        "**Capacidad**: días de cola en el peor momento, sin tope de cola:",
        "",
        tabla_capacidades(r),
        "",
        "![Semanas sobre la capacidad según la lluvia y la capacidad de recepción, en los tres "
        "escenarios](docs/img/sensibilidad.png)",
    ]


def _recomendacion(r: dict[str, Any]) -> list[str]:
    red = r["red"]
    return [
        "## Recomendación",
        "",
        rr.frase_decision(r),
        "",
        *rr.puntos_recomendacion(r),
        "",
        "Los tres planes en los tres escenarios que se muestran y en promedio sobre las "
        f"{r['datos']['n_campanas']} campañas, en Bs y t de la campaña (12 semanas de llegada): "
        "**costo total en millones de Bs · soya sin atender**.",
        "",
        rr.tabla_planes(r),
        "",
        "Lo que contrata y usa cada plan:",
        "",
        rr.tabla_contratos(r),
        "",
        f"De dónde sale el costo en el año normal ({red['planes']['normal']['campana']}):",
        "",
        rr.tabla_desglose(r, "normal"),
        "",
        "![Costo y soya sin atender de los planes habitual, robusto y perfecto en los tres "
        "escenarios](docs/img/planes.png)",
        "",
        "![Uso de la capacidad semana a semana con el plan robusto: planta, turnos extra, acopio "
        "de terceros y cola](docs/img/uso_capacidad.png)",
    ]


def bloque_readme(r: dict[str, Any]) -> str:
    """Del README, todo lo que lleva cifras: de la recomendación a la sensibilidad."""
    lineas = [
        INICIO,
        "<!-- Este bloque lo escribe `make reproducir` (python -m acopio report) desde "
        "outputs/resumen.json. No lo edites a mano. -->",
        "",
        *_recomendacion(r),
        "",
        *_datos_y_licencias(r),
        "",
        *_metodo(r),
        "",
        *_linea_base(r),
        "",
        *_validacion(r),
        "",
        *_sensibilidad(r),
        FIN,
    ]
    return "\n".join(lineas)


def actualizar_readme(readme: Path, r: dict[str, Any]) -> bool:
    """Reemplaza el bloque de resultados. Devuelve si el archivo cambió."""
    texto = readme.read_text(encoding="utf-8")
    patron = re.compile(re.escape(INICIO) + ".*?" + re.escape(FIN), re.DOTALL)
    if not patron.search(texto):
        raise ValueError(f"{readme} no tiene el bloque {INICIO} … {FIN}")
    nuevo = patron.sub(lambda _m: bloque_readme(r), texto)
    if nuevo != texto:
        readme.write_text(nuevo, encoding="utf-8")
    return nuevo != texto


def reporte_md(r: dict[str, Any], img: str = "../docs/img") -> str:
    """El reporte completo, con figuras y tablas."""
    planta = r["planta"]
    datos = r["datos"]
    zonas = _tabla(
        ["Zona", "Latitud", "Longitud", "Superficie (ha)", "Factor", "Atraso (semanas)"],
        [
            [
                z["zona"],
                num(z["lat"], 2),
                num(z["lon"], 2),
                num(z["ha"]),
                num(z["factor"], 2),
                str(z["atraso_semanas"]),
            ]
            for z in r["zonas"]
        ],
    )
    pagina = r["pagina"]
    return "\n".join(
        [
            "# Reporte: pronóstico de acopio de soya",
            "",
            "> Generado por `python -m acopio report` desde `outputs/resumen.json`. " + r["aviso"],
            "",
            "## Datos",
            "",
            f"- Lluvia: {datos['fuente']}, comunidad {datos['comunidad']}; la API da "
            f"{datos['unidad']}.",
            f"- Campañas {datos['campanas'][0]} a {datos['campanas'][1]} "
            f"({datos['n_campanas']}), {datos['n_filas']} filas zona × campaña. Semilla "
            f"{r['semilla']}.",
            "- Zonas (coordenadas reales; superficie, factor y atraso simulados):",
            "",
            zonas,
            "",
            f"![Lluvia de campaña por zona]({img}/lluvia_campanas.png)",
            "",
            "## Modelos de rendimiento",
            "",
            tabla_modelos(r),
            "",
            f"**Elegido: {NOMBRES_MODELO[r['modelo_elegido']['modelo']].lower()}.** "
            f"{r['modelo_elegido']['motivo']} El por tramos se equivoca menos que el "
            f"cuadrático en {r['modelo_elegido']['campanas_tramos_mejor_que_cuadratico']} de las "
            f"{datos['n_campanas']} campañas dejadas fuera.",
            "",
            tabla_respuesta(r),
            "",
            f"![Ajuste de los modelos]({img}/modelos.png)",
            "",
            f"## Escenarios (planta de {num(planta['recepcion_t_dia'])} t/día, "
            f"{planta['dias_semana']} días)",
            "",
            tabla_escenarios(r),
            "",
            f"![Llegadas semanales contra la capacidad]({img}/llegadas.png)",
            "",
            "## Capacidad mínima de recepción (t/día)",
            "",
            tabla_capacidad(r),
            "",
            "## Sensibilidad",
            "",
            tabla_lluvia(r),
            "",
            tabla_capacidades(r),
            "",
            f"![Sensibilidad lluvia × capacidad]({img}/sensibilidad.png)",
            "",
            f"![Acopio según la lluvia]({img}/produccion_lluvia.png)",
            "",
            "## Red de acopio: qué contratar antes de la cosecha",
            "",
            "> " + r["red"]["aviso"],
            "",
            rr.frase_decision(r),
            "",
            *rr.puntos_recomendacion(r),
            "",
            "### Supuestos",
            "",
            rr.tabla_supuestos(r),
            "",
            rr.tabla_zonas(r),
            "",
            "### Los tres planes (millones de Bs · t sin atender)",
            "",
            rr.tabla_planes(r),
            "",
            rr.tabla_contratos(r),
            "",
            rr.tabla_desglose(r, "normal"),
            "",
            f"![Costo y soya sin atender por plan]({img}/planes.png)",
            "",
            f"![Uso de la capacidad con el plan robusto]({img}/uso_capacidad.png)",
            "",
            "### La decisión en todas las campañas",
            "",
            rr.tabla_historia(r),
            "",
            "### Sensibilidad de la decisión",
            "",
            rr.tabla_sensibilidad(r),
            "",
            rr.frase_sensibilidad(r),
            "",
            "## Lo que muestra la demo web",
            "",
            f"{pagina['nota']} La página elige las campañas igual que el repo; la diferencia en "
            "las cifras sale del modelo (cuadrático en la página, el elegido por validación aquí). "
            "La última columna es la cuenta de la página con la clave nueva `modelo_tramos`.",
            "",
            tabla_pagina(r),
            "",
        ]
    )
