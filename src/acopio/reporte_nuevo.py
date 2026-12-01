"""Los bloques del README de los métodos nuevos, a partir de ``resumen.json``.

* ``<!-- cifras-portada:inicio -->``: la decisión y las cifras principales arriba de todo, y la
  galería de figuras;
* ``<!-- cifras-nuevo:inicio -->``: pronóstico probabilístico, la fila hora por hora y cuándo
  decidir, con sus tablas.

Como el bloque ``cifras`` (``reporte.py``), los escribe ``make reproducir``: ninguna cifra se copia
a mano.
"""

from __future__ import annotations

from typing import Any

from acopio.formato import millones, monto_bs, num
from acopio.reporte_red import _fecha, _lista, _tabla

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


def _semanas(primera: str, turnos: list[int]) -> str:
    """«3 en la semana del 14 de abril, 6 en la del 21 y 3 en la del 28»."""
    from datetime import date, timedelta

    inicio = date.fromisoformat(primera)
    partes: list[str] = []
    for s, t in enumerate(turnos):
        if t:
            dia = (inicio + timedelta(weeks=s)).isoformat()
            prefijo = "la semana del" if not partes else "la del"
            partes.append(f"{t} en {prefijo} {_fecha(dia)}")
    return _lista(partes)


def _horaria(r: dict[str, Any]) -> dict[str, Any]:
    datos: dict[str, Any] = r["cola_horaria"]
    return datos


def _regla(h: dict[str, Any], dias: float) -> dict[str, Any]:
    return next(g for g in h["reglas"] if g["dias_cola"] == dias)


def bloque_portada(r: dict[str, Any]) -> str:
    """La decisión, las cifras que la sostienen y la galería."""
    red = r["red"]
    h = _horaria(r)
    caso, elegida = _regla(h, h["dias_cola_caso"]), _regla(h, h["dias_cola_elegida"])
    fuera = h["fuera_de_muestra"]
    prob = r["pronostico_probabilistico"]["calibracion"]
    enero = r["decidir_en_enero"]
    n = red["decision"]["n_campanas"]
    ahorro = fuera["habitual"]["costo_revisado_bs"] - fuera["revisado"]["costo_revisado_bs"]
    habilidad = num(prob["cosecha"]["habilidad"] * 100)
    silo = (
        f" y {num(elegida['silo_t'])} t de silo bolsa"
        if elegida["silo_t"]
        else " y no contratar silo bolsa"
    )
    lineas = [
        PORTADA[0],
        AVISO,
        "",
        f"**La decisión: antes de la cosecha, reservar {elegida['turnos_total']} turnos extra de "
        f"recepción ({_semanas(red['primera_semana'], elegida['turnos'])}){silo}.** "
        f"El programa entero semanal pedía {caso['turnos_total']}; pasado por una simulación de "
        "los camiones hora por hora, esos turnos dejan irse soya de la fila, y planificar con "
        f"{_dias(elegida['dias_cola'])} de cola tolerada en vez de {_dias(caso['dias_cola'])} "
        "los cubre.",
        "",
        "| Cifra | Valor | Cómo se mide |",
        "| :-- | --: | :-- |",
        f"| Ahorro frente a lo de siempre | **{monto_bs(ahorro)}** por campaña "
        f"| fuera de muestra: cada una de las {n} campañas decidida sin ella, operada con su "
        "cosecha simulada y revisada hora por hora |",
        f"| Ahorro frente a los {caso['turnos_total']} turnos del programa semanal "
        f"| **{monto_bs(fuera['ahorro_revisado_bs'])}** por campaña | ídem |",
        f"| Soya que se va de la fila | **{num(fuera['revisado']['sin_atender_t'])} t** por "
        f"campaña, contra {num(fuera['robusto']['sin_atender_t'])} t con "
        f"{caso['turnos_total']} turnos y {num(fuera['habitual']['sin_atender_t'])} t con lo de "
        "siempre | ídem |",
        f"| Espera media de un camión | **{num(fuera['revisado']['espera_media_h'], 1)} h**, "
        f"contra {num(fuera['robusto']['espera_media_h'], 1)} h con {caso['turnos_total']} "
        f"turnos y {num(fuera['habitual']['espera_media_h'], 1)} h con lo de siempre | ídem |",
        f"| Pronóstico del acopio al cosechar | habilidad **{habilidad} %** "
        f"sobre la climatología; el intervalo del 80 % cubre {prob['cosecha']['cobertura']['0.8']} "
        f"de {n} campañas | CRPS dejando cada campaña fuera |",
        f"| Esperar a enero para contratar | vale **{monto_bs(enero['valor_esperar_bs'])}** por "
        f"campaña, de {monto_bs(enero['valor_informacion_bs'])} que valdría saber el año "
        "| fuera de muestra, cuenta semanal |",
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
        "| **Cuántos turnos.** La cuenta semanal tiene el mínimo en "
        f"{r['costo_por_turnos']['minimo']}; revisada hora por hora, la regla con "
        f"{_dias(elegida['dias_cola'])} de cola ({elegida['turnos_total']} turnos) cuesta "
        f"{monto_bs(h['ahorro_revisado_bs'])} menos por campaña. "
        "| **La fila hora por hora** en el año normal: con "
        f"{caso['turnos_total']} turnos los camiones de la tarde esperan hasta irse. |",
        "| ![El acopio semanal en abanico](docs/img/abanico.png) "
        "| ![Calibración del pronóstico](docs/img/calibracion.png) |",
        "| **El abanico del acopio** de la campaña normal pronosticada sin ella, al sembrar, en "
        "enero y al cosechar. "
        "| **Calibración**: los intervalos cubren lo nominal; El Niño no mejora el pronóstico de "
        "forma que se sostenga. |",
        "| ![Cuándo decidir](docs/img/decidir_cuando.png) "
        "| ![Uso de la capacidad con el plan robusto](docs/img/uso_capacidad.png) |",
        f"| **Cuándo decidir**: esperar a enero recupera {monto_bs(enero['valor_esperar_bs'])} "
        "por campaña. "
        "| **Semana a semana**, de dónde sale la capacidad con el plan del programa semanal. |",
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
            nombre += " (el caso)"
        if g["dias_cola"] == h["dias_cola_elegida"]:
            nombre = f"**{nombre} (elegida)**"
        contrato = f"{g['turnos_total']} turnos" + (
            f" + {num(g['silo_t'])} t de silo" if g["silo_t"] else ""
        )
        filas.append(
            [
                nombre,
                contrato,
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
    nombres = {
        "habitual": "Habitual",
        "robusto": f"Programa semanal (cola de {_dias(h['dias_cola_caso'])})",
        "revisado": f"Revisado (cola de {_dias(h['dias_cola_elegida'])})",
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
    mostrado = h["mostrados"]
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
    semanas_elegida = _semanas(r["red"]["primera_semana"], elegida["turnos"])
    ahorro_fuera = monto_bs(h["fuera_de_muestra"]["ahorro_revisado_bs"])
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
        f"(Bs {num(h['margen_bs_t'])}/t) de más. Reglas del programa con distinta cola tolerada, "
        f"en las {n} campañas con su cosecha pronosticada:",
        "",
        _tabla_reglas(r),
        "",
        "- **Validación de la cuenta semanal:** con el plan habitual, la simulación pierde "
        f"{num(h['habitual']['sin_atender_t'])} t por campaña y la cuenta semanal "
        f"{num(h['habitual']['sin_atender_semanal_t'])} t: el mismo orden con reglas de cola "
        "distintas (un día de recepción al cierre de la semana contra un día de reloj por "
        "camión).",
        f"- **Lo que no ve:** con los {caso['turnos_total']} turnos del caso, la cuenta semanal "
        f"no pierde nada y la simulación pierde {num(caso['sin_atender_t'])} t por campaña: el "
        "programa deja la planta justa al cierre de cada semana, y los camiones de la tarde de "
        f"los días fuertes esperan más de {s['paciencia_h']} h. Con "
        f"{_dias(elegida['dias_cola'])} de cola el programa reserva "
        f"{elegida['turnos_total']} turnos ({semanas_elegida}) "
        f"y cuesta {monto_bs(h['ahorro_revisado_bs'])} menos por campaña una vez cobrado lo que "
        "se va de la fila.",
        "- **Elegida dentro de muestra, probada fuera:** la regla se eligió entre cuatro con las "
        "mismas campañas. Por eso se repite la prueba dejando cada campaña fuera (decidida sin "
        "ella, operada con su cosecha simulada y revisada hora por hora):",
        "",
        _tabla_fuera_horaria(r),
        "",
        f"Fuera de muestra, la regla revisada ahorra **{ahorro_fuera} "
        "por campaña** frente al programa semanal del caso. En el año normal "
        f"({h['campana_mostrada']}), con {s['replicas']} sorteos: lo de siempre pierde "
        f"{num(mostrado['habitual']['sin_atender_t'])} t, los {caso['turnos_total']} turnos "
        f"{num(mostrado['robusto']['sin_atender_t'])} t y los {elegida['turnos_total']} turnos, "
        f"{num(mostrado['revisado']['sin_atender_t'])} t; la espera media baja de "
        f"{num(mostrado['habitual']['espera_media_h'], 1)} h a "
        f"{num(mostrado['revisado']['espera_media_h'], 1)} h.",
        "",
        "![La fila en la balanza hora por hora en el año normal y cuánto espera un camión]"
        "(docs/img/cola_horaria.png)",
        "",
        "## Cuántos turnos y cuándo decidir",
        "",
        f"**Costo según los turnos** (cuenta semanal, la mejor decisión entera con cada cantidad): "
        f"el mínimo está en {k_min} turnos, pero la curva es plana: de {plano[0]} a {plano[-1]} "
        "turnos el costo medio no se aparta más de Bs 20 mil por campaña del mínimo. Por eso la "
        "revisión hora por hora, que la cuenta semanal no ve, decide la cantidad.",
        "",
        "![Costo medio según los turnos reservados, semanal y revisado hora por hora]"
        "(docs/img/costo_turnos.png)",
        "",
        "**Decidir en enero.** La misma decisión, dejando cada campaña fuera, pero tomada en enero "
        "con la lluvia de noviembre y diciembre ya caída (las otras campañas aportan su enero a "
        "marzo):",
        "",
        _tabla(
            ["Cuándo se decide", "Costo medio (millones de Bs)", "Sin atender medio (t)"],
            [
                [
                    "En octubre (el caso)",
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
        f"{enero['turnos_enero']['max']} según la campaña.",
        "",
        "![Costo de más contra saber el año: decidir en octubre o en enero]"
        "(docs/img/decidir_cuando.png)",
        NUEVO[1],
    ]
    return "\n".join(lineas)


def secciones_nuevas(r: dict[str, Any], img: str) -> str:
    """Las secciones nuevas para ``outputs/reporte.md``: sin marcas y con la ruta de las figuras."""
    lineas = bloque_nuevo(r).splitlines()[3:-1]  # sin las marcas ni el aviso
    return "\n".join(lineas).replace("(docs/img/", f"({img}/")


def aviso_revision(r: dict[str, Any]) -> str:
    """Una línea al comienzo de la recomendación: la revisión hora por hora cambia la cantidad."""
    h = _horaria(r)
    caso, elegida = _regla(h, h["dias_cola_caso"]), _regla(h, h["dias_cola_elegida"])
    if caso["dias_cola"] == elegida["dias_cola"]:
        return (
            "> La revisión hora por hora (La fila hora por hora) confirma la cantidad de turnos "
            "del programa semanal."
        )
    return (
        f"> **Revisada camión por camión, la recomendación sube a {elegida['turnos_total']} "
        f"turnos** (arriba y en La fila hora por hora). Lo que sigue es la decisión del programa "
        f"semanal, con {caso['turnos_total']} turnos: la base de la revisión y la que lee la "
        "página (`red.decision`)."
    )
