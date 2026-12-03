"""Los bloques del README de los métodos nuevos, a partir de ``resumen.json``.

* ``<!-- cifras-portada:inicio -->``: la decisión y las cifras principales arriba de todo, y la
  galería de figuras;
* ``<!-- cifras-nuevo:inicio -->``: pronóstico probabilístico, la fila hora por hora y cuándo
  decidir, con sus tablas;
* la parte de la sección «Recomendación» que dice la decisión revisada (``recomendacion_revisada``):
  la recomendación es una sola, la de la regla que eligió la revisión hora por hora, y lo que
  pedía el programa semanal queda como el paso intermedio que la explica.

Como el bloque ``cifras`` (``reporte.py``), los escribe ``make reproducir``: ninguna cifra se copia
a mano. Las frases que interpretan un resultado solo se escriben cuando el resultado las sostiene.
"""

from __future__ import annotations

from typing import Any

from acopio.formato import millones, monto_bs, num
from acopio.reporte_red import _lista, _semanas_turnos, _tabla, frase_contrato, frase_terceros

PORTADA = ("<!-- cifras-portada:inicio -->", "<!-- cifras-portada:fin -->")
NUEVO = ("<!-- cifras-nuevo:inicio -->", "<!-- cifras-nuevo:fin -->")
AVISO = (
    "<!-- Este bloque lo escribe `make reproducir` (python -m acopio report) desde "
    "outputs/resumen.json. No lo edites a mano. -->"
)
TITULO_MOMENTO = {
    "antes": "Al sembrar (octubre)",
    "enero": "En enero (nov. y dic. conocidos)",
    "cosecha": "Al cosechar (lluvia conocida)",
    "antes_oni": "Al sembrar, pesando por El Niño",
    "enero_oni": "En enero, pesando por El Niño",
    "clima": "Climatología: lo que llegó otros años (línea base)",
}


def _dias(dias: float) -> str:
    if dias == 0.5:
        return "medio día"
    return f"{num(dias, 1) if dias % 1 else num(dias)} día" + ("" if dias == 1 else "s")


def _colas(dias: list[float]) -> str:
    """``[0, 0.5, 1, 2]`` → «0, medio, 1 y 2 días»."""
    return _lista(["medio" if d == 0.5 else num(d, 1 if d % 1 else 0) for d in dias]) + " días"


def _mayuscula(texto: str) -> str:
    return texto[:1].upper() + texto[1:]


def hay_revision(r: dict[str, Any]) -> bool:
    """La revisión hora por hora cambió la cantidad y está probada fuera de muestra."""
    d = r.get("decision_revisada")
    return (
        d is not None
        and d["dias_cola"] != d["programa_semanal"]["dias_cola"]
        and "fuera_de_muestra" in d
    )


def _contrato(g: dict[str, Any]) -> str:
    """Lo que contrata una regla: «13 turnos + 1.000 t de silo»."""
    return f"{g['turnos_total']} turnos" + (
        f" + {num(g['silo_t'])} t de silo" if g["silo_t"] else ""
    )


def frase_supuestos_caso(r: dict[str, Any]) -> str:
    """Los supuestos de llegada del caso, para leer."""
    s = r["cola_horaria"]["supuestos"]
    return (
        f"más camiones de tarde, días que cambian ±{num(s['variacion_diaria'] * 100)} % y "
        f"{s['paciencia_h']} h de paciencia en la fila"
    )


def frase_sensibilidad_horaria(r: dict[str, Any], *, negrita: bool = True) -> str:
    """Si la regla revisada le sigue ganando al programa semanal con otros supuestos de llegada.

    Primero lo que no se sostiene, si lo hay: es el resultado que más importa.
    """
    d = r["decision_revisada"]
    sens = d.get("sensibilidad_horaria")
    if not sens:
        return ""
    nuevos, viejos = d["turnos_total"], d["programa_semanal"]["turnos_total"]
    filas = [f for f in sens["filas"] if f["clave"] != "caso"]
    ganan = sorted(
        (f for f in filas if f["gana"]), key=lambda f: f["ahorro_frente_a_semanal_bs"]["fuera"]
    )
    pierden = [f for f in filas if not f["gana"]]

    def rango(lista: list[dict[str, Any]], signo: int) -> str:
        montos = sorted(signo * f["ahorro_frente_a_semanal_bs"]["fuera"] for f in lista)
        if len(montos) == 1 or montos[0] == montos[-1]:
            return monto_bs(montos[0])
        return f"entre {monto_bs(montos[0])} y {monto_bs(montos[-1])}"

    partes = []
    if pierden:
        condiciones = _lista([f["frase"] for f in pierden]).replace(" y si ", " o si ")
        texto = (
            f"{_mayuscula(condiciones)}, los {nuevos} turnos dejan de ganarle a los {viejos}: "
            f"cuestan {rango(pierden, -1)} más por campaña."
        )
        partes.append(f"**{texto}**" if negrita else texto)
        if ganan:
            cuantos = (
                "el otro supuesto probado"
                if len(ganan) == 1
                else (f"los otros {len(ganan)} supuestos probados")
            )
            extremos = (
                f"{monto_bs(ganan[0]['ahorro_frente_a_semanal_bs']['fuera'])} por campaña "
                f"({ganan[0]['frase']})"
                if len(ganan) == 1
                else f"entre {monto_bs(ganan[0]['ahorro_frente_a_semanal_bs']['fuera'])} por "
                f"campaña ({ganan[0]['frase']}) y "
                f"{monto_bs(ganan[-1]['ahorro_frente_a_semanal_bs']['fuera'])} "
                f"({ganan[-1]['frase']})"
            )
            partes.append(f"Con {cuantos} siguen ganando: {extremos}.")
    elif ganan:
        partes.append(
            f"Con los {len(ganan)} supuestos alternativos probados, los {nuevos} turnos le "
            f"siguen ganando a los {viejos}: entre "
            f"{monto_bs(ganan[0]['ahorro_frente_a_semanal_bs']['fuera'])} por campaña "
            f"({ganan[0]['frase']}) y {monto_bs(ganan[-1]['ahorro_frente_a_semanal_bs']['fuera'])} "
            f"({ganan[-1]['frase']})."
        )
    return " ".join(partes)


def _horaria(r: dict[str, Any]) -> dict[str, Any]:
    datos: dict[str, Any] = r["cola_horaria"]
    return datos


def _regla(h: dict[str, Any], dias: float) -> dict[str, Any]:
    return next(g for g in h["reglas"] if g["dias_cola"] == dias)


def _decision_portada(r: dict[str, Any]) -> list[str]:
    """La decisión en dos párrafos: qué se reserva y de dónde sale, y en qué descansa."""
    red = r["red"]
    h = _horaria(r)
    caso, elegida = _regla(h, h["dias_cola_caso"]), _regla(h, h["dias_cola_elegida"])
    silo = (
        f" y {num(elegida['silo_t'])} t de silo bolsa"
        if elegida["silo_t"]
        else " y no contratar silo bolsa"
    )
    decision = (
        f"**La decisión: antes de la cosecha, reservar {elegida['turnos_total']} turnos extra de "
        f"recepción ({_semanas_turnos(red, elegida['turnos'])}){silo}.**"
    )
    if not hay_revision(r):
        return [
            f"{decision} Es lo que pide el programa entero semanal; pasado por una simulación de "
            "los camiones hora por hora, ninguna de las otras colas toleradas que se probaron "
            "cuesta menos."
        ]
    d = r["decision_revisada"]
    fuera = d["fuera_de_muestra"]
    n = fuera["n_campanas"]
    viejos, nuevos = caso["turnos_total"], elegida["turnos_total"]
    return [
        f"{decision} Sale del mismo programa entero que, tolerando {_dias(caso['dias_cola'])} de "
        f"cola al cierre de cada semana, pedía {viejos} turnos: una simulación de los camiones "
        "hora por hora mostró que con esos se va soya de la fila y, entre "
        f"{len(d['reglas_comparadas'])} colas toleradas ({_colas(d['reglas_comparadas'])}), "
        f"eligió {_dias(elegida['dias_cola'])}, que son {nuevos} turnos. No lo arregla todo: "
        f"fuera de muestra se siguen yendo {num(fuera['revisada']['sin_atender_t'])} t por "
        f"campaña ({num(fuera['semanal']['sin_atender_t'])} t con {viejos} turnos) y, en "
        f"{fuera['revisada']['campanas_mas_de_500_t']} de las {n} campañas, más de 500 t (con "
        f"{viejos} turnos, en {fuera['semanal']['campanas_mas_de_500_t']}).",
        "",
        f"**El paso de {viejos} a {nuevos} turnos descansa en supuestos de llegada horaria "
        f"simulados, no medidos** ({frase_supuestos_caso(r)}). {frase_sensibilidad_horaria(r)} "
        "El detalle está en «La fila hora por hora».",
    ]


def bloque_portada(r: dict[str, Any]) -> str:
    """La decisión, las cifras que la sostienen y la galería."""
    h = _horaria(r)
    caso, elegida = _regla(h, h["dias_cola_caso"]), _regla(h, h["dias_cola_elegida"])
    fuera = h["fuera_de_muestra"]
    prob = r["pronostico_probabilistico"]["calibracion"]
    enero = r["decidir_en_enero"]
    n = r["red"]["decision"]["n_campanas"]
    ahorro = fuera["habitual"]["costo_revisado_bs"] - fuera["revisado"]["costo_revisado_bs"]
    habilidad = num(prob["cosecha"]["habilidad"] * 100)
    viejos, nuevos = caso["turnos_total"], elegida["turnos_total"]
    revision = hay_revision(r)
    extra = r["decision_revisada"]["fuera_de_muestra"]["costo_semanal_extra_bs"] if revision else 0
    filas_revision = (
        [
            f"| Ahorro frente a los {viejos} turnos del programa semanal "
            f"| **{monto_bs(fuera['ahorro_revisado_bs'])}** por campaña fuera de muestra "
            f"({monto_bs(h['ahorro_revisado_bs'])} dentro de muestra) "
            f"| fuera de muestra: ídem; dentro de muestra: las {n} campañas con su cosecha "
            "pronosticada, las mismas con que se eligió la regla. En la cuenta semanal sola, que "
            f"no ve la fila, los {nuevos} turnos cuestan {monto_bs(extra)} más |",
            f"| Soya que se va de la fila | **{num(fuera['revisado']['sin_atender_t'])} t** por "
            f"campaña, contra {num(fuera['robusto']['sin_atender_t'])} t con {viejos} turnos y "
            f"{num(fuera['habitual']['sin_atender_t'])} t con lo de siempre | fuera de muestra |",
            f"| Espera media de un camión | **{num(fuera['revisado']['espera_media_h'], 1)} h**, "
            f"contra {num(fuera['robusto']['espera_media_h'], 1)} h con {viejos} turnos y "
            f"{num(fuera['habitual']['espera_media_h'], 1)} h con lo de siempre "
            "| fuera de muestra |",
        ]
        if revision
        else [
            f"| Soya que se va de la fila | **{num(fuera['revisado']['sin_atender_t'])} t** por "
            f"campaña, contra {num(fuera['habitual']['sin_atender_t'])} t con lo de siempre "
            "| fuera de muestra |",
            f"| Espera media de un camión | **{num(fuera['revisado']['espera_media_h'], 1)} h**, "
            f"contra {num(fuera['habitual']['espera_media_h'], 1)} h con lo de siempre "
            "| fuera de muestra |",
        ]
    )
    pie_turnos = (
        f"La cuenta semanal tiene el mínimo en {r['costo_por_turnos']['minimo']}; revisada hora "
        f"por hora, la regla con {_dias(elegida['dias_cola'])} de cola ({nuevos} turnos) cuesta "
        f"{monto_bs(fuera['ahorro_revisado_bs'])} menos por campaña fuera de muestra (la figura "
        f"dibuja la cuenta dentro de muestra: {monto_bs(h['ahorro_revisado_bs'])})."
        if revision
        else f"La cuenta semanal tiene el mínimo en {r['costo_por_turnos']['minimo']} y la "
        "revisión hora por hora lo confirma."
    )
    hay_sensibilidad = revision and "sensibilidad_horaria" in r["decision_revisada"]
    lineas = [
        PORTADA[0],
        AVISO,
        "",
        *_decision_portada(r),
        "",
        "| Cifra | Valor | Cómo se mide |",
        "| :-- | --: | :-- |",
        f"| Ahorro frente a lo de siempre | **{monto_bs(ahorro)}** por campaña "
        f"| fuera de muestra: cada una de las {n} campañas decidida sin ella, operada con su "
        "cosecha simulada y revisada hora por hora |",
        *filas_revision,
        f"| Pronóstico del acopio al cosechar | habilidad **{habilidad} %** "
        f"sobre la climatología; el intervalo del 80 % cubre {prob['cosecha']['cobertura']['0.8']} "
        f"de {n} campañas | CRPS dejando cada campaña fuera |",
        f"| Esperar a enero para contratar | vale **{monto_bs(enero['valor_esperar_bs'])}** por "
        f"campaña, de {monto_bs(enero['valor_informacion_bs'])} que valdría saber el año "
        "| fuera de muestra, en la cuenta semanal y con el programa de "
        f"{_dias(caso['dias_cola'])} de cola"
        + (f" (no se rehízo con la regla de los {nuevos} turnos)" if revision else "")
        + " |",
        "",
        "Lluvia real (NASA POWER, 2001-2024) y El Niño real (NOAA); superficies, rendimientos, "
        "planta, camiones y costos **simulados**: las cifras son de escenario, no medidas.",
        "",
        "### Galería",
        "",
        "| | |",
        "| :-- | :-- |",
        "| ![Costo según los turnos reservados](docs/img/costo_turnos.png) "
        "| ![La fila en la balanza hora por hora](docs/img/cola_horaria.png) |",
        f"| **Cuántos turnos.** {pie_turnos} "
        "| **La fila hora por hora** en el año normal: con "
        f"{viejos} turnos los camiones de la tarde esperan hasta irse. |",
        *(
            [
                "| ![Los turnos recomendados con otros supuestos de llegada]"
                "(docs/img/sensibilidad_horaria.png) "
                "| ![Uso de la capacidad con los turnos recomendados]"
                "(docs/img/uso_capacidad.png) |",
                f"| **En qué descansa.** {frase_sensibilidad_horaria(r, negrita=False)} "
                f"| **Semana a semana**, de dónde sale la capacidad con los {nuevos} turnos "
                "recomendados (cuenta semanal: no muestra la fila dentro de la semana). |",
            ]
            if hay_sensibilidad
            else []
        ),
        "| ![El acopio semanal en abanico](docs/img/abanico.png) "
        "| ![Calibración del pronóstico](docs/img/calibracion.png) |",
        "| **El abanico del acopio** de la campaña normal pronosticada sin ella, al sembrar, en "
        "enero y al cosechar. "
        "| **Calibración**: los intervalos cubren lo nominal; El Niño no mejora el pronóstico de "
        "forma que se sostenga. |",
        "| ![Cuándo decidir](docs/img/decidir_cuando.png) "
        + (
            "| ![Lluvia de noviembre a marzo por zona y campaña](docs/img/lluvia_campanas.png) |"
            if hay_sensibilidad
            else "| ![Uso de la capacidad con el plan robusto](docs/img/uso_capacidad.png) |"
        ),
        f"| **Cuándo decidir**: esperar a enero recupera {monto_bs(enero['valor_esperar_bs'])} "
        "por campaña (cuenta semanal). "
        + (
            f"| **El dato real**: la lluvia de noviembre a marzo de {n} campañas en las cinco "
            "zonas (NASA POWER). |"
            if hay_sensibilidad
            else "| **Semana a semana**, de dónde sale la capacidad con el plan del programa "
            "semanal. |"
        ),
        PORTADA[1],
    ]
    return "\n".join(lineas)


def _tabla_calibracion(r: dict[str, Any]) -> str:
    cal = r["pronostico_probabilistico"]["calibracion"]
    orden = ["clima", "antes", "antes_oni", "enero", "enero_oni", "cosecha"]
    n = cal["cosecha"]["n_campanas"]
    filas = [
        [
            TITULO_MOMENTO[m],
            num(cal[m]["crps_t"]),
            "—" if m == "clima" else f"{num(cal[m]['habilidad'] * 100)} %",
            " · ".join(str(cal[m]["cobertura"][k]) for k in ("0.5", "0.8", "0.9")),
            num(cal[m]["ancho_80_t"]),
        ]
        for m in orden
        if m in cal
    ]
    return _tabla(
        [
            "Momento",
            "CRPS medio (t)",
            "Habilidad",
            f"Cubre 50 · 80 · 90 % (de {n})",
            "Ancho del 80 % (t)",
        ],
        filas,
    )


def _tabla_reglas(r: dict[str, Any]) -> str:
    h = _horaria(r)
    filas = [
        [
            "Habitual (nada contratado)",
            "—",
            millones(h["habitual"]["costo_semanal_bs"]),
            millones(h["habitual"]["costo_revisado_bs"]),
            num(h["habitual"]["sin_atender_t"]),
            num(h["habitual"]["espera_media_h"], 1),
        ]
    ]
    for g in h["reglas"]:
        nombre = f"Cola tolerada de {_dias(g['dias_cola'])}"
        if g["dias_cola"] == h["dias_cola_caso"]:
            nombre += " (el programa semanal)"
        if g["dias_cola"] == h["dias_cola_elegida"]:
            nombre = f"**{nombre} (elegida: la recomendación)**"
        filas.append(
            [
                nombre,
                _contrato(g),
                millones(g["costo_semanal_bs"]),
                millones(g["costo_revisado_bs"]),
                num(g["sin_atender_t"]),
                num(g["espera_media_h"], 1),
            ]
        )
    return _tabla(
        [
            "Regla",
            "Contrata",
            "Costo semanal (millones de Bs)",
            "Costo revisado hora por hora",
            "Soya que se va (t)",
            "Espera media (h)",
        ],
        filas,
    )


def _tabla_fuera_horaria(r: dict[str, Any]) -> str:
    h = _horaria(r)

    def turnos(rango: dict[str, int] | None) -> str:
        if not rango:
            return ""
        if rango["min"] == rango["max"]:
            return f": {rango['min']} turnos"
        return f": {rango['min']} a {rango['max']} turnos"

    semanal = r["red"].get("fuera_de_muestra", {}).get("turnos")
    revisado = r.get("decision_revisada", {}).get("fuera_de_muestra", {}).get("turnos")
    nombres = {
        "habitual": "Habitual (nada contratado)",
        "robusto": f"Programa semanal (cola de {_dias(h['dias_cola_caso'])}{turnos(semanal)})",
        "revisado": f"**Recomendado (cola de {_dias(h['dias_cola_elegida'])}{turnos(revisado)})**",
    }
    filas = [
        [
            nombres[n],
            millones(e["costo_semanal_bs"]),
            millones(e["costo_revisado_bs"]),
            num(e["sin_atender_semanal_t"]),
            num(e["sin_atender_t"]),
            num(e["espera_media_h"], 1),
            f"{num(e['parte_espera_12h_o_mas'] * 100)} %",
        ]
        for n, e in h["fuera_de_muestra"].items()
        if n in nombres
    ]
    return _tabla(
        [
            "Plan",
            "Costo semanal (millones de Bs)",
            "Costo revisado",
            "Sin atender, cuenta semanal (t)",
            "Sin atender hora por hora (t)",
            "Espera media (h)",
            "Espera 12 h o más",
        ],
        filas,
    )


def bloque_nuevo(r: dict[str, Any]) -> str:
    """Pronóstico probabilístico, la fila hora por hora y cuándo decidir."""
    p = r["pronostico_probabilistico"]
    cal = p["calibracion"]
    h = _horaria(r)
    s = h["supuestos"]
    enero = r["decidir_en_enero"]
    curva = r["costo_por_turnos"]
    caso, elegida = _regla(h, h["dias_cola_caso"]), _regla(h, h["dias_cola_elegida"])
    n = cal["cosecha"]["n_campanas"]
    oni = "antes_oni" in cal
    frase_oni = (
        f"Pesar las campañas análogas por su parecido en El Niño (ONI de agosto a octubre, "
        f"núcleo gaussiano de {num(p['oni']['ancho_nucleo_c'], 1)} °C fijado de antemano) mueve "
        f"la habilidad de {num(cal['antes']['habilidad'] * 100)} a "
        f"{num(cal['antes_oni']['habilidad'] * 100)} % al sembrar y de "
        f"{num(cal['enero']['habilidad'] * 100)} a {num(cal['enero_oni']['habilidad'] * 100)} % "
        f"en enero: con {n} campañas y una correlación débil entre El Niño y la lluvia de estas "
        "zonas, **no mejora el pronóstico de forma que se sostenga**, así que la decisión no lo "
        "usa."
        if oni
        else ""
    )
    semanas_elegida = _semanas_turnos(r["red"], elegida["turnos"])
    revision = hay_revision(r)
    viejos, nuevos = caso["turnos_total"], elegida["turnos_total"]
    costos = curva["costo_bs"]
    k_min = curva["minimo"]
    plano = [k for k, c in zip(curva["turnos"], costos, strict=True) if c - costos[k_min] <= 20_000]
    lineas = [
        NUEVO[0],
        AVISO,
        "",
        "## Pronóstico probabilístico del acopio",
        "",
        "El pronóstico de la planta es un número por campaña; para contratar antes de la cosecha "
        "hace falta saber **qué tan seguro** es en el momento de decidir. Para cada campaña "
        "dejada fuera se arma un ensamble: el modelo por tramos ajustado sin ella, cada lluvia "
        "posible (la de las otras campañas, zona por zona) y cada error del modelo en las otras "
        "campañas (validación anidada: el error de cada una, con un modelo que tampoco la vio). "
        "Al sembrar no se sabe nada de la lluvia; en enero ya llovieron noviembre y diciembre; al "
        "cosechar se sabe toda. La línea base es la climatología: lo que llegó en las otras "
        f"campañas, sin modelo. Acopio de la campaña, {n} campañas dejadas fuera:",
        "",
        _tabla_calibracion(r),
        "",
        f"- **Calibrado:** el intervalo del 80 % cubre lo que llegó en "
        f"{cal['antes']['cobertura']['0.8']}, {cal['enero']['cobertura']['0.8']} y "
        f"{cal['cosecha']['cobertura']['0.8']} de {n} campañas (al sembrar, en enero, al "
        f"cosechar); con {n} campañas, un pronóstico bien calibrado cubriría entre "
        f"{p['azar_90']['0.8'][0]} y {p['azar_90']['0.8'][1]} (90 % de las veces).",
        f"- **Al sembrar no le gana a la climatología** (habilidad "
        f"{num(cal['antes']['habilidad'] * 100)} %): sin saber la lluvia, el modelo no agrega "
        f"nada. **En enero gana {num(cal['enero']['habilidad'] * 100)} %** y **al cosechar "
        f"{num(cal['cosecha']['habilidad'] * 100)} %**: la banda del 80 % pasa de "
        f"{num(cal['antes']['ancho_80_t'])} t a {num(cal['cosecha']['ancho_80_t'])} t.",
        *([f"- {frase_oni}"] if frase_oni else []),
        "",
        "![El acopio semanal de la campaña normal en abanico, en tres momentos]"
        "(docs/img/abanico.png)",
        "",
        "![Cobertura de los intervalos y CRPS de cada momento, con y sin El Niño]"
        "(docs/img/calibracion.png)",
        "",
        "## La fila hora por hora",
        "",
        "La red se planifica por semana y tolera hasta un día de cola al cierre de cada semana. "
        "Dentro de la semana, los camiones llegan amontonados: más de tarde, unos días más que "
        f"otros (±{num(s['variacion_diaria'] * 100)} %). Una simulación de eventos discretos "
        f"recorre la campaña hora por hora con {s['replicas_evaluacion']} sorteos por campaña: "
        f"camiones de {num(s['camion_t'])} t, la planta descarga {num(s['recepcion_t_dia'])} t "
        f"de {s['horas_recepcion'][0]} a {s['horas_recepcion'][1]} h y {num(s['turno_t'])} t de "
        "noche si hay fila y quedan turnos reservados esa semana, y el camión que espera "
        f"{s['paciencia_h']} h sin descargar se va. Lo que se va cuesta el margen "
        f"(Bs {num(h['margen_bs_t'])}/t) de más. La simulación no calcula cuántos turnos "
        "reservar: evalúa el mismo programa semanal resuelto con distinta cola tolerada y se "
        f"queda con la regla de menor costo. Las {len(h['reglas'])} reglas, en las {n} campañas "
        "con su cosecha pronosticada (dentro de muestra):",
        "",
        _tabla_reglas(r),
        "",
        "- **Validación de la cuenta semanal:** con el plan habitual, la simulación pierde "
        f"{num(h['habitual']['sin_atender_t'])} t por campaña y la cuenta semanal "
        f"{num(h['habitual']['sin_atender_semanal_t'])} t: el mismo orden con reglas de cola "
        "distintas (un día de recepción al cierre de la semana contra un día de reloj por "
        "camión).",
        f"- **Lo que no ve:** con los {viejos} turnos del programa semanal, la cuenta semanal "
        f"no pierde nada y la simulación pierde {num(caso['sin_atender_t'])} t por campaña: el "
        "programa deja la planta justa al cierre de cada semana, y los camiones de la tarde de "
        f"los días fuertes esperan más de {s['paciencia_h']} h. "
        + (
            f"Con {_dias(elegida['dias_cola'])} de cola el mismo programa reserva {nuevos} turnos "
            f"({semanas_elegida}) y cuesta {monto_bs(h['ahorro_revisado_bs'])} menos por campaña "
            "una vez cobrado lo que se va de la fila, aunque en la cuenta semanal sola cuesta "
            f"{monto_bs(elegida['costo_semanal_bs'] - caso['costo_semanal_bs'])} más."
            if revision
            else "Aun así, ninguna de las otras reglas cuesta menos una vez cobrado lo que se va."
        ),
        "- **Elegida dentro de muestra, probada fuera:** la regla se eligió entre "
        f"{len(h['reglas'])} con las mismas campañas. Por eso se repite la prueba dejando cada "
        "campaña fuera (decidida sin ella, operada con su cosecha simulada y revisada hora por "
        "hora):",
        "",
        _tabla_fuera_horaria(r),
        "",
        *_despues_de_fuera(r),
        "",
        "![La fila en la balanza hora por hora en el año normal y cuánto espera un camión]"
        "(docs/img/cola_horaria.png)",
        "",
        *_seccion_sensibilidad_horaria(r),
        "## Cuántos turnos y cuándo decidir",
        "",
        f"**Costo según los turnos** (cuenta semanal, la mejor decisión entera con cada cantidad): "
        f"el mínimo está en {k_min} turnos, pero la curva es plana: de {plano[0]} a {plano[-1]} "
        "turnos el costo medio no se aparta más de Bs 20 mil por campaña del mínimo. Por eso la "
        "revisión hora por hora, que la cuenta semanal no ve, decide la cantidad."
        + (
            f" En esta cuenta los {nuevos} turnos recomendados cuestan "
            f"{monto_bs(elegida['costo_semanal_bs'] - caso['costo_semanal_bs'])} más por campaña "
            "que el mínimo (dentro de muestra): lo recuperan en la fila."
            if revision
            else ""
        ),
        "",
        "![Costo medio según los turnos reservados, semanal y revisado hora por hora]"
        "(docs/img/costo_turnos.png)",
        "",
        "**Decidir en enero.** La decisión del programa semanal (cola de "
        f"{_dias(caso['dias_cola'])}), dejando cada campaña fuera, pero tomada en enero con la "
        "lluvia de noviembre y diciembre ya caída (las otras campañas aportan su enero a marzo):",
        "",
        _tabla(
            ["Cuándo se decide", "Costo medio (millones de Bs)", "Sin atender medio (t)"],
            [
                [
                    "En octubre (el programa semanal)",
                    millones(enero["esperado_bs"]["octubre"]),
                    num(enero["sin_atender_esperado_t"]["octubre"]),
                ],
                [
                    "En enero",
                    millones(enero["esperado_bs"]["enero"]),
                    num(enero["sin_atender_esperado_t"]["enero"]),
                ],
                [
                    "Sabiendo el año (perfecto)",
                    millones(enero["esperado_bs"]["perfecto"]),
                    num(enero["sin_atender_esperado_t"]["perfecto"]),
                ],
            ],
        ),
        "",
        f"Esperar a enero vale **{monto_bs(enero['valor_esperar_bs'])} por campaña**, de los "
        f"{monto_bs(enero['valor_informacion_bs'])} que valdría saber el año: si reservar en "
        "enero encareciera los turnos en más que eso por campaña, conviene reservarlos antes. "
        "Los turnos que se "
        f"habrían reservado en enero van de {enero['turnos_enero']['min']} a "
        f"{enero['turnos_enero']['max']} según la campaña."
        + (
            " Es una cuenta semanal hecha con el programa de "
            f"{_dias(caso['dias_cola'])} de cola: no se repitió con la regla de "
            f"{_dias(elegida['dias_cola'])} ni se pasó por la simulación de la fila, así que "
            f"mide cuánto vale decidir más tarde, no si en enero convendrían {viejos} o {nuevos} "
            "turnos."
            if revision
            else ""
        ),
        "",
        "![Costo de más contra saber el año: decidir en octubre o en enero]"
        "(docs/img/decidir_cuando.png)",
        NUEVO[1],
    ]
    return "\n".join(lineas)


def _despues_de_fuera(r: dict[str, Any]) -> list[str]:
    """Lo que dice la prueba fuera de muestra y cómo se ve en el año normal."""
    h = _horaria(r)
    s = h["supuestos"]
    caso, elegida = _regla(h, h["dias_cola_caso"]), _regla(h, h["dias_cola_elegida"])
    viejos, nuevos = caso["turnos_total"], elegida["turnos_total"]
    fuera = h["fuera_de_muestra"]
    mostrado = h["mostrados"]
    if not hay_revision(r):
        return [
            f"En el año normal ({h['campana_mostrada']}), con {s['replicas']} sorteos: lo de "
            f"siempre pierde {num(mostrado['habitual']['sin_atender_t'])} t y los {viejos} turnos, "
            f"{num(mostrado['robusto']['sin_atender_t'])} t; la espera media es de "
            f"{num(mostrado['habitual']['espera_media_h'], 1)} h con lo de siempre y "
            f"{num(mostrado['robusto']['espera_media_h'], 1)} h con {viejos} turnos."
        ]
    d = r["decision_revisada"]["fuera_de_muestra"]
    n = d["n_campanas"]
    return [
        f"Fuera de muestra, la regla recomendada ahorra **{monto_bs(fuera['ahorro_revisado_bs'])} "
        f"por campaña** frente al programa semanal (dentro de muestra, "
        f"{monto_bs(h['ahorro_revisado_bs'])}); en la cuenta semanal sola cuesta "
        f"{monto_bs(d['costo_semanal_extra_bs'])} más. No lo arregla todo: todavía se van más de "
        f"500 t en {d['revisada']['campanas_mas_de_500_t']} de las {n} campañas (con el programa "
        f"semanal, en {d['semanal']['campanas_mas_de_500_t']}; con lo de siempre, en "
        f"{d['habitual']['campanas_mas_de_500_t']}). En el año normal ({h['campana_mostrada']}), "
        f"con {s['replicas']} sorteos: lo de siempre pierde "
        f"{num(mostrado['habitual']['sin_atender_t'])} t, los {viejos} turnos "
        f"{num(mostrado['robusto']['sin_atender_t'])} t y los {nuevos} turnos, "
        f"{num(mostrado['revisado']['sin_atender_t'])} t; la espera media es de "
        f"{num(mostrado['habitual']['espera_media_h'], 1)} h con lo de siempre, "
        f"{num(mostrado['robusto']['espera_media_h'], 1)} h con {viejos} turnos y "
        f"{num(mostrado['revisado']['espera_media_h'], 1)} h con {nuevos}."
    ]


def tabla_sensibilidad_horaria(r: dict[str, Any]) -> str:
    """La revisión repetida con otros supuestos de llegada de los camiones."""
    d = r["decision_revisada"]
    sens = d["sensibilidad_horaria"]
    h = _horaria(r)
    nuevos, viejos = d["turnos_total"], d["programa_semanal"]["turnos_total"]

    def frente(bs: int) -> str:
        if bs > 0:
            return f"ahorran {monto_bs(bs)}"
        if bs < 0:
            return f"**cuestan {monto_bs(-bs)} más**"
        return "cuestan lo mismo"

    filas = []
    for f in sens["filas"]:
        elegida = _regla(h, f["dias_cola_elegida"])
        ahorro = f["ahorro_frente_a_semanal_bs"]
        filas.append(
            [
                f["supuesto"],
                f["cambio"] or f["valor"],
                f"{_dias(f['dias_cola_elegida'])} de cola: {_contrato(elegida)}",
                frente(ahorro["fuera"]),
                frente(ahorro["dentro"]).replace("**", ""),
                f"{num(f['sin_atender_t']['semanal'])} · {num(f['sin_atender_t']['revisada'])}",
            ]
        )
    return _tabla(
        [
            "Supuesto",
            "Cambio",
            "La simulación elige",
            f"Los {nuevos} turnos frente a los {viejos}, fuera de muestra",
            "Ídem dentro de muestra",
            f"Soya que se va con {viejos} · con {nuevos} turnos (t)",
        ],
        filas,
        alinear="lllrrr",
    )


def _seccion_sensibilidad_horaria(r: dict[str, Any]) -> list[str]:
    """«¿Y si los camiones no llegan así?»: tabla, lo que dice y la figura (vacío si no hay)."""
    if not hay_revision(r) or "sensibilidad_horaria" not in r["decision_revisada"]:
        return []
    h = _horaria(r)
    s = h["supuestos"]
    d = r["decision_revisada"]
    sens = d["sensibilidad_horaria"]
    nuevos, viejos = d["turnos_total"], d["programa_semanal"]["turnos_total"]
    caso = next(f for f in sens["filas"] if f["clave"] == "caso")
    otras = [f for f in sens["filas"] if f["clave"] != "caso"]
    cambian = [f for f in otras if f["dias_cola_elegida"] != d["dias_cola"]]
    por_regla: dict[float, list[str]] = {}
    for f in cambian:
        por_regla.setdefault(f["dias_cola_elegida"], []).append(f["frase"])
    elige = (
        f"La simulación elegiría otra regla con {len(cambian)} de los {len(otras)}: "
        + "; ".join(
            f"{_contrato(_regla(h, dias))} {_lista(frases)}" for dias, frases in por_regla.items()
        )
        + "."
        if cambian
        else f"Con los {len(otras)} la simulación elige la misma regla."
    )
    pierden = [f for f in otras if not f["gana"]]
    grupos = {f["supuesto"] for f in pierden}
    lectura = ""
    if pierden and grupos == {"Paciencia en la fila"}:
        lectura = (
            f" Lo único que da vuelta la comparación entre {nuevos} y {viejos} turnos es la "
            f"paciencia: con otro perfil del día u otra variación entre días los {nuevos} siguen "
            "ganando. Es el supuesto que habría que medir primero, con la hora de llegada y de "
            "salida de las boletas de balanza."
        )
    juntos = " (y, en la última fila, dos a la vez)" if otras[-1]["clave"] == "parejo" else ""
    indiferencia = d["fuera_de_muestra"].get("margen_indiferencia_bs_t")
    margen = (
        f" Y con los dos planes fijos, los {nuevos} turnos le ganan a los {viejos} mientras "
        f"perder una tonelada cueste más de Bs {num(indiferencia)} (el margen del caso es "
        f"Bs {num(h['margen_bs_t'])})."
        if indiferencia is not None and indiferencia > 0
        else ""
    )
    return [
        "**¿Y si los camiones no llegan como se supuso?** El perfil del día, la variación entre "
        "días y la paciencia son supuestos, no mediciones, y en ellos descansa el paso de "
        f"{viejos} a {nuevos} turnos. Los mismos planes (no se vuelve a resolver ningún programa) "
        f"se pasaron otra vez por la simulación cambiando un supuesto por vez{juntos}, con las "
        "mismas "
        f"semillas y {sens['replicas']} sorteos por campaña en vez de {s['replicas_evaluacion']}, "
        "para no alargar el cálculo:",
        "",
        tabla_sensibilidad_horaria(r),
        "",
        f"{frase_sensibilidad_horaria(r)} {elige}{lectura}{margen} Con "
        f"{sens['replicas']} sorteos el caso da "
        f"{monto_bs(caso['ahorro_frente_a_semanal_bs']['fuera'])} y no los "
        f"{monto_bs(d['fuera_de_muestra']['ahorro_frente_a_semanal_bs'])} de arriba: esa "
        "diferencia es el ruido del sorteo. «La simulación elige» es la regla de menor costo "
        "dentro de muestra, entre las mismas "
        f"{len(d['reglas_comparadas'])}; el detalle está en `outputs/camiones_sensibilidad.csv`.",
        "",
        f"![Lo que los {nuevos} turnos cuestan de menos que los {viejos} con otros supuestos de "
        "llegada de los camiones](docs/img/sensibilidad_horaria.png)",
        "",
    ]


def recomendacion_revisada(r: dict[str, Any]) -> list[str]:
    """La recomendación: los turnos de la regla revisada, de dónde salen y en qué descansan.

    Termina con el título del paso intermedio (lo que pedía el programa semanal), que es lo que
    sigue en la sección.
    """
    red = r["red"]
    h = _horaria(r)
    s = h["supuestos"]
    d = r["decision_revisada"]
    fuera = d["fuera_de_muestra"]
    semanal = d["programa_semanal"]
    n = fuera["n_campanas"]
    nuevos, viejos = d["turnos_total"], semanal["turnos_total"]
    reglas = "; ".join(f"{_dias(g['dias_cola'])}: {_contrato(g)}" for g in h["reglas"])
    rango = fuera.get("turnos")
    decidida = ""
    if rango:
        decidida = (
            f" Decidida sin cada campaña, la regla reserva {rango['min']} turnos."
            if rango["min"] == rango["max"]
            else f" Decidida sin cada campaña, la regla reserva de {rango['min']} a "
            f"{rango['max']} turnos."
        )
    indiferencia = fuera.get("margen_indiferencia_bs_t")
    margen = (
        f" Con los dos planes fijos, los {nuevos} turnos dejan de convenir si perder una "
        f"tonelada cuesta menos de Bs {num(indiferencia)} (el caso: Bs {num(h['margen_bs_t'])})."
        if indiferencia is not None and indiferencia > 0
        else ""
    )
    return [
        f"**Antes de la cosecha: {frase_contrato(red, d['turnos'], d['silo_t'])}.** "
        f"{frase_terceros(red)}",
        "",
        f"- **De dónde salen los {nuevos}: del mismo programa que da {viejos}, con otra cola "
        "tolerada.** El programa entero en dos etapas decide por semana y admite que al cierre "
        f"de cada semana quede en cola hasta {_dias(semanal['dias_cola'])} de recepción; así "
        f"pide {viejos} turnos ({_semanas_turnos(red, semanal['turnos'])}). Pero dentro de la "
        "semana los camiones llegan amontonados y el que espera más de "
        f"{s['paciencia_h']} h se va. Por eso el mismo programa se resolvió con "
        f"{len(h['reglas'])} colas toleradas ({reglas}) y cada plan se pasó por una simulación de "
        "la fila hora por hora, que le cobra la soya que se va. La simulación no calcula cuántos "
        f"turnos reservar: elige, entre esas {len(h['reglas'])} reglas, la más barata. Ganó "
        f"{_dias(d['dias_cola'])} de cola, y de ahí los {nuevos} turnos.",
        f"- **Cuánto vale, fuera de muestra** (cada una de las {n} campañas decidida sin ella, "
        "operada con su cosecha simulada y revisada hora por hora): cuesta "
        f"{monto_bs(fuera['ahorro_frente_a_habitual_bs'])} menos por campaña que lo de siempre y "
        f"**{monto_bs(fuera['ahorro_frente_a_semanal_bs'])} menos que los {viejos} turnos** "
        "(dentro de muestra, con las mismas campañas con que se eligió la regla, "
        f"{monto_bs(d['dentro_de_muestra']['ahorro_frente_a_semanal_bs'])}). Se van de la fila "
        f"{num(fuera['revisada']['sin_atender_t'])} t por campaña, contra "
        f"{num(fuera['semanal']['sin_atender_t'])} t con {viejos} turnos y "
        f"{num(fuera['habitual']['sin_atender_t'])} t con lo de siempre, y un camión espera en "
        f"promedio {num(fuera['revisada']['espera_media_h'], 1)} h, contra "
        f"{num(fuera['semanal']['espera_media_h'], 1)} h y "
        f"{num(fuera['habitual']['espera_media_h'], 1)} h.{decidida}",
        f"- **Lo que no arregla:** con {nuevos} turnos todavía se van más de 500 t en "
        f"{fuera['revisada']['campanas_mas_de_500_t']} de las {n} campañas (con {viejos} turnos, "
        f"en {fuera['semanal']['campanas_mas_de_500_t']}; con lo de siempre, en "
        f"{fuera['habitual']['campanas_mas_de_500_t']}). Y en la cuenta semanal sola, que no ve "
        f"la fila, los {nuevos} turnos cuestan {monto_bs(fuera['costo_semanal_extra_bs'])} más "
        f"por campaña que los {viejos}: todo lo que ganan lo ganan en la simulación.",
        "- **En qué descansa:** en cómo llegan los camiones dentro de la semana, que aquí se "
        f"supone y no se midió ({frase_supuestos_caso(r)}). {frase_sensibilidad_horaria(r)}"
        f"{margen} La tabla está en «La fila hora por hora».",
        "",
        f"![Uso de la capacidad semana a semana con los {nuevos} turnos recomendados: planta, "
        "turnos extra, acopio de terceros y cola](docs/img/uso_capacidad.png)",
        "",
        f"### El paso intermedio: lo que pedía el programa semanal ({viejos} turnos)",
        "",
        f"Lo que sigue es el programa semanal con {_dias(semanal['dias_cola'])} de cola tolerada, "
        "antes de la revisión hora por hora: explica de dónde sale la cantidad de turnos y por "
        "qué hubo que revisarla. No es otra recomendación. Sus costos son los de la cuenta "
        "semanal, que no ve la fila dentro de la semana, y es lo que guarda `red.decision` en el "
        "JSON de la página (la recomendación está en `decision_revisada`).",
        "",
    ]


def nota_sensibilidad_costos(r: dict[str, Any]) -> str:
    """Qué dice (y qué no) la sensibilidad a los costos sobre los turnos recomendados."""
    h = _horaria(r)
    d = r["decision_revisada"]
    nuevos, viejos = d["turnos_total"], d["programa_semanal"]["turnos_total"]
    otras = [
        g
        for g in h["reglas"]
        if g["dias_cola"] not in (h["dias_cola_caso"], h["dias_cola_elegida"])
    ]
    reglas = "; ".join(f"{_dias(g['dias_cola'])}: {_contrato(g)}" for g in otras)
    indiferencia = d["fuera_de_muestra"].get("margen_indiferencia_bs_t")
    margen = (
        f" Con los dos planes fijos, los {nuevos} turnos le ganan a los {viejos} mientras perder "
        f"una tonelada cueste más de Bs {num(indiferencia)} (el margen del caso es "
        f"Bs {num(h['margen_bs_t'])})."
        if indiferencia is not None and indiferencia > 0
        else ""
    )
    return (
        "Esta tabla es del programa semanal: no repite la revisión hora por hora con cada cambio "
        f"de costo, así que no dice si los {nuevos} turnos recomendados le seguirían ganando a "
        f"los {viejos} con otra tarifa, otro silo u otro precio del turno. Lo que sí dice de "
        "ellos: las filas de la cola tolerada son las otras reglas que comparó la simulación "
        f"({reglas}).{margen} La sensibilidad a cómo llegan los camiones, que es en lo que "
        f"descansa el paso de {viejos} a {nuevos}, está en «La fila hora por hora»."
    )


def secciones_nuevas(r: dict[str, Any], img: str) -> str:
    """Las secciones nuevas para ``outputs/reporte.md``: sin marcas y con la ruta de las figuras."""
    lineas = bloque_nuevo(r).splitlines()[3:-1]  # sin las marcas ni el aviso
    return "\n".join(lineas).replace("(docs/img/", f"({img}/")
