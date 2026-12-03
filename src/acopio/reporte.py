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

from acopio import reporte_nuevo as rn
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
            "Lluvia nov-mar (media de las 5 zonas)",
            *(f"{num(esc[n]['lluvia_media_mm'])} mm" for n in nombres),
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
    cuadratico = r["pagina"].get("escenarios_cuadratico", {})
    esc = r["escenarios"]
    filas = []
    for n in pag:
        fila = [
            f"{TITULOS[n]} ({pag[n]['campana']})",
            f"{miles_t(pag[n]['acopio_t'])} / {miles_t(esc[n]['acopio_total_t'])}",
            f"{pag[n]['semanas_sobre_capacidad']} / {esc[n]['semanas_sobre_capacidad']}",
            f"{num(pag[n]['dias_cola'], 1)} / {num(esc[n]['dias_cola'], 1)}",
        ]
        if cuadratico:
            fila.append(
                f"{miles_t(cuadratico[n]['acopio_t'])} · {num(cuadratico[n]['dias_cola'], 1)} días"
            )
        filas.append(fila)
    encabezado = [
        "Escenario",
        "Acopio (página / repo)",
        "Semanas sobre (página / repo)",
        "Días de cola (página / repo)",
    ]
    if cuadratico:
        encabezado.append("Sin `modelo_tramos`, con el cuadrático (acopio · cola)")
    return _tabla(encabezado, filas)


def frase_pagina(r: dict[str, Any]) -> str:
    """Con qué calcula la demo web y cuánto se aparta del repo."""
    pag = r["pagina"]["escenarios"]
    esc = r["escenarios"]
    diferencia = max(
        abs(pag[n]["acopio_t"] - esc[n]["acopio_total_t"]) / esc[n]["acopio_total_t"] for n in pag
    )
    igual = (
        "da las mismas cifras que el repo, salvo redondeo: la página toma la lluvia en mm enteros "
        f"y el acopio se aparta en menos de {num(0.1, 1)} %"
        if diferencia < 0.001
        else f"da un acopio hasta {num(diferencia * 100, 1)} % distinto del repo"
    )
    return (
        f"**La demo web** calcula con la clave `modelo_tramos`, el modelo elegido, y {igual}. La "
        "clave `modelo` (cuadrático) sigue en el JSON para una página que no traiga la nueva:"
    )


def frase_lluvia(r: dict[str, Any]) -> str:
    """Si más lluvia baja el acopio solo por el modelo estimado, decirlo junto a la tabla."""
    sens = r["sensibilidad"]["acopio_t_segun_lluvia_pct"]
    regla = r["sensibilidad"].get("acopio_t_segun_lluvia_pct_regla", {})
    rs = r["respuesta_simulada_contra_estimada"]
    for n in sens:
        for paso in ("20", "40"):
            if n in regla and sens[n][paso] < sens[n]["0"] and regla[n][paso] >= regla[n]["0"]:
                return (
                    f"En el {TITULOS[n].lower()}, {pct(float(paso))} de lluvia baja el acopio de "
                    f"{miles_t(sens[n]['0'])} a {miles_t(sens[n][paso])}; con la regla con que se "
                    f"simuló, sube de {miles_t(regla[n]['0'])} a {miles_t(regla[n][paso])}. La "
                    "baja la pone el modelo, no la lluvia: el quiebre húmedo estimado queda en "
                    f"{num(rs['quiebre_humedo_mm'][1])} mm, contra "
                    f"{num(rs['quiebre_humedo_mm'][0])} de la regla, porque con pocas campañas "
                    "muy lluviosas el exceso de agua queda mal medido (Validación)."
                )
    return ""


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
    return _tabla(["", "Con qué se simuló", "Estimado por tramos"], filas)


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
            f"{inicio} El método encuentra el quiebre seco a {num(error_seco)} mm del verdadero; "
            "el húmedo, con una caída suave y pocas campañas muy lluviosas, queda a "
            f"{num(error_humedo)} mm:"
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
        "Las cifras no valen todas lo mismo: el clima es real, el resto es simulado o supuesto.",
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
                    "**El Niño observado**",
                    "Índice Oceánico de El Niño (ONI), anomalía de la temperatura del mar en "
                    "Niño 3.4, de agosto a octubre de cada año.",
                    "**Real.** NOAA Climate Prediction Center, ERSST.v5 "
                    "([`data/noaa/oni.ascii.txt`](data/noaa/oni.ascii.txt)). Dominio público "
                    "(gobierno de los Estados Unidos).",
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
                [
                    "**Camiones simulados**",
                    "Hora de llegada en el día, variación entre días, paciencia en la fila y "
                    "ritmo de descarga de día y de noche.",
                    "**Supuestos** ([`config.SupuestosCamiones`](src/acopio/config.py)); las "
                    "llegadas se sortean con semilla fija.",
                ],
            ],
            alinear="lll",
        ),
        "",
        "Ninguna cifra sale de un cliente ni de una empresa real. El calendario es nominal: "
        f"semanas de 2025 desde el lunes {fecha(planta['primera_semana'])}.",
        "",
        "Lluvia: *These data were obtained from the NASA Langley Research Center (LaRC) POWER "
        "Project funded through the NASA Earth Science/Applied Science Program.* El Niño: "
        "*NOAA Climate Prediction Center, Oceanic Niño Index (ONI), ERSST.v5.* Código bajo "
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
        "entero mixto, HiGHS)",
        "```",
        "",
        f"1. **Lluvia de campaña**: noviembre a marzo, {r['datos']['n_campanas']} campañas "
        f"({r['datos']['campanas'][0]} a {r['datos']['campanas'][1]}) en cinco zonas.",
        "2. **Rendimiento**: lineal, cuadrático y por tramos, comparados dejando una campaña "
        f"fuera; se elige el más simple a menos de un error estándar del mejor ({elegido}).",
        "3. **Llegada**: hectáreas × rendimiento × participación, repartido en una curva de 12 "
        "semanas por zona.",
        "4. **Escenarios para mostrar**: la campaña más seca, la mediana y la más lluviosa por la "
        "lluvia media de las cinco zonas. Las tablas y figuras los usan; la decisión no.",
        f"5. **Plan habitual**: todo a la planta propia; lo que pasa de {num(sup['dias_cola'])} "
        "día de cola se va a la competencia. Es una simulación, no se optimiza.",
        "6. **Plan perfecto**: un programa semanal que decide cuánto manda cada zona a cada "
        "destino, cuánto guarda en silo bolsa, cuántas bolsas y turnos extra contrata (enteros) y "
        "cuánto queda sin atender, sabiendo el año. Lo que se contrata se resuelve como programa "
        "entero mixto (`scipy.optimize.milp`, HiGHS) y la operación, con eso fijo, como programa "
        "lineal (`scipy.optimize.linprog`).",
        f"7. **Plan robusto**: el mismo programa en dos etapas sobre las {n_campanas} campañas, "
        f"cada una con peso 1/{n_campanas} (promedio muestral). Primero, el silo por zona y los "
        "turnos por semana, sin saber el año; después, la mejor operación de cada campaña con "
        "eso. Bolsas y turnos son enteros y el programa se resuelve hasta probar el óptimo; "
        "si dos contratos cuestan lo mismo, se elige el que menos grano deja esperando y, si aún "
        "empatan, el que pone bolsas y turnos en las primeras zonas y semanas de la lista. "
        + rr.frase_pesos(r),
        *(
            [
                "8. **Revisión hora por hora**: el programa de 7 se resuelve con "
                f"{len(r['decision_revisada']['reglas_comparadas'])} colas toleradas y cada plan "
                "se pasa por una simulación de la fila en la balanza, camión por camión; se "
                "recomienda la regla de menor costo una vez cobrada la soya que se va de la fila "
                "(La fila hora por hora)."
            ]
            if rn.hay_revision(r)
            else []
        ),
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
        "**Escenarios** (campañas reales elegidas por la lluvia media de las cinco zonas):",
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
        f"**{'El programa semanal' if rn.hay_revision(r) else 'La decisión'} en las "
        f"{hist['campanas']} campañas.** Cada campaña con su cosecha "
        "pronosticada, operada con lo que contrata cada plan"
        + (", en la cuenta semanal" if rn.hay_revision(r) else "")
        + " (Bs y t por campaña):",
        "",
        rr.tabla_historia(r),
        "",
        f"El robusto se decide con las mismas {hist['campanas']} campañas con que se evalúa: "
        "es su desempeño dentro de muestra, no un pronóstico de una campaña nueva.",
        "",
        *_fuera(r),
        "**Los programas.** Los tres planes pasan por la misma cuenta de costo y las mismas "
        "restricciones (`red.verificar`): el grano se conserva por zona y en total, ningún destino "
        "recibe más que su capacidad, el silo no pasa de lo contratado ni del tope, la cola no "
        "pasa de lo tolerado. Las pruebas comprueban además que el perfecto nunca cuesta más que "
        "el habitual ni que el robusto, que con más capacidad no sube lo sin atender, casos chicos "
        "resueltos a mano, que la decisión entera es la mejor de todas las posibles en un caso "
        "chico (y redondear hacia arriba no), que no depende del orden de las campañas y que dos "
        "corridas dan lo mismo ([`tests/test_red.py`](tests/test_red.py)).",
        "",
        frase_pagina(r),
        "",
        tabla_pagina(r),
    ]


def _fuera(r: dict[str, Any]) -> list[str]:
    """La decisión probada fuera de muestra (vacío si el resumen no la trae)."""
    fuera = r["red"].get("fuera_de_muestra")
    if not fuera:
        return []
    n = fuera["n_campanas"]
    elegido = NOMBRES_MODELO[r["modelo_elegido"]["modelo"]].lower()
    revision = rn.hay_revision(r)
    return [
        f"**{'El programa semanal' if revision else 'La decisión'} fuera de muestra.** Para cada "
        f"una de las {n} campañas, el modelo "
        f"({elegido}) se ajusta sin ella, se pronostican las otras {n - 1} y se decide con ellas "
        "el silo y los turnos; después la campaña se opera con lo que de verdad cosechó (el "
        "rendimiento simulado, con su ruido, no el pronosticado). Bs y t por campaña"
        + (", en la cuenta semanal:" if revision else ":"),
        "",
        rr.tabla_fuera(r),
        "",
        "No es una prueba en el tiempo: para decidir una campaña se usan también las que vinieron "
        "después. El detalle por campaña está en `outputs/red_fuera.csv`."
        + (
            " La misma prueba para los turnos recomendados, con la fila hora por hora cobrada, "
            "está en «La fila hora por hora»."
            if revision
            else ""
        ),
        "",
    ]


def _sensibilidad(r: dict[str, Any]) -> list[str]:
    return [
        "## Sensibilidad",
        "",
        f"**{'El programa semanal' if rn.hay_revision(r) else 'La decisión'} con otros "
        "supuestos** (el robusto se vuelve a decidir sobre las "
        f"{r['datos']['n_campanas']} campañas con cada cambio; ahorro y valor de la información "
        "promedio por campaña" + (", en la cuenta semanal):" if rn.hay_revision(r) else "):"),
        "",
        rr.tabla_sensibilidad(r),
        "",
        rr.frase_sensibilidad(r),
        "",
        *([rn.nota_sensibilidad_costos(r), ""] if rn.hay_revision(r) else []),
        "**Lluvia**: soya que llega a la planta si la lluvia de la campaña cambia:",
        "",
        tabla_lluvia(r),
        "",
        *([frase_lluvia(r), ""] if frase_lluvia(r) else []),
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


def _decision(r: dict[str, Any]) -> list[str]:
    """La recomendación y, si la revisión hora por hora la cambió, el paso intermedio.

    Con revisión: primero los turnos recomendados (``rn.recomendacion_revisada``) y después lo
    que pedía el programa semanal, presentado como el paso que los explica. Sin revisión, el
    programa semanal es la recomendación.
    """
    revision = rn.hay_revision(r)
    return [
        *(rn.recomendacion_revisada(r) if revision else []),
        rr.frase_decision(r, semanal=revision),
        "",
        *rr.puntos_recomendacion(r, semanal=revision),
    ]


def _recomendacion(r: dict[str, Any]) -> list[str]:
    red = r["red"]
    revision = rn.hay_revision(r)
    return [
        "## Recomendación",
        "",
        *_decision(r),
        "",
        "Los tres planes "
        + ("de la cuenta semanal " if revision else "")
        + "en los tres escenarios que se muestran y en promedio sobre las "
        f"{r['datos']['n_campanas']} campañas, en Bs y t de la campaña (12 semanas de llegada): "
        "**costo total en millones de Bs · soya sin atender**."
        + (
            f" El robusto es el programa semanal de {red['decision']['turnos_total']} turnos."
            if revision
            else ""
        ),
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
        "escenarios" + (", en la cuenta semanal" if revision else "") + "](docs/img/planes.png)",
        *(
            []
            if revision
            else [
                "",
                "![Uso de la capacidad semana a semana con el plan robusto: planta, turnos "
                "extra, acopio de terceros y cola](docs/img/uso_capacidad.png)",
            ]
        ),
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
    """Reemplaza los bloques de resultados. Devuelve si el archivo cambió.

    El bloque ``cifras`` es obligatorio; los de la portada y de los métodos nuevos
    (``reporte_nuevo``) se reemplazan si están.
    """
    texto = readme.read_text(encoding="utf-8")
    patron = re.compile(re.escape(INICIO) + ".*?" + re.escape(FIN), re.DOTALL)
    if not patron.search(texto):
        raise ValueError(f"{readme} no tiene el bloque {INICIO} … {FIN}")
    nuevo = patron.sub(lambda _m: bloque_readme(r), texto)
    if "cola_horaria" in r:
        for (inicio, fin), texto_bloque in (
            (rn.PORTADA, rn.bloque_portada(r)),
            (rn.NUEVO, rn.bloque_nuevo(r)),
        ):
            hallado = re.search(re.escape(inicio) + ".*?" + re.escape(fin), nuevo, re.DOTALL)
            if hallado:
                nuevo = nuevo[: hallado.start()] + texto_bloque + nuevo[hallado.end() :]
    if nuevo != texto:
        readme.write_text(nuevo, encoding="utf-8", newline="\n")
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
    semanal = "El programa semanal" if rn.hay_revision(r) else "La decisión"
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
            *([frase_lluvia(r), ""] if frase_lluvia(r) else []),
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
            *(linea.replace("(docs/img/", f"({img}/") for linea in _decision(r)),
            "",
            "### Supuestos",
            "",
            rr.tabla_supuestos(r),
            "",
            rr.tabla_zonas(r),
            "",
            "### Los tres planes"
            + (" de la cuenta semanal" if rn.hay_revision(r) else "")
            + " (millones de Bs · t sin atender)",
            "",
            rr.tabla_planes(r),
            "",
            rr.tabla_contratos(r),
            "",
            rr.tabla_desglose(r, "normal"),
            "",
            f"![Costo y soya sin atender por plan]({img}/planes.png)",
            "",
            *(
                []
                if rn.hay_revision(r)
                else [f"![Uso de la capacidad con el plan robusto]({img}/uso_capacidad.png)", ""]
            ),
            f"### {semanal} en todas las campañas",
            "",
            rr.tabla_historia(r),
            "",
            *(
                [f"### {semanal} fuera de muestra", "", rr.tabla_fuera(r), ""]
                if r["red"].get("fuera_de_muestra")
                else []
            ),
            "### Sensibilidad "
            + ("del programa semanal" if rn.hay_revision(r) else "de la decisión"),
            "",
            rr.tabla_sensibilidad(r),
            "",
            rr.frase_sensibilidad(r),
            "",
            *([rn.nota_sensibilidad_costos(r), ""] if rn.hay_revision(r) else []),
            "## Lo que muestra la demo web",
            "",
            f"{pagina['nota']} La página elige las campañas igual que el repo. La última columna "
            "es lo que mostraría una página sin la clave `modelo_tramos`, con el cuadrático.",
            "",
            tabla_pagina(r),
            "",
            *([rn.secciones_nuevas(r, img), ""] if "cola_horaria" in r else []),
        ]
    )
