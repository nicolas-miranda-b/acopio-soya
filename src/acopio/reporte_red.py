"""Tablas y textos de la red de acopio para el README y el reporte, desde ``resumen.json``.

Todo sale de la clave ``red`` del resumen (``red.resumen_red``): ninguna cifra se escribe a mano.
Las frases que interpretan un resultado (por qué no conviene el silo, por qué tan pocos turnos)
solo se escriben cuando el resultado las sostiene.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from acopio.formato import millones, monto_bs, num

TITULOS = {"seco": "Seco", "normal": "Normal", "lluvioso": "Lluvioso"}
PLANES = ("habitual", "robusto", "perfecto")
TITULO_PLAN = {
    "habitual": "Habitual",
    "robusto": "Robusto (dos etapas)",
    "perfecto": "Perfecto (sabiendo el año)",
}
MESES = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)  # fmt: skip
SUPUESTO = {
    "margen_bs_t": ("Margen de acopio", "Bs/t"),
    "silo_bs_t": ("Silo bolsa", "Bs/t"),
    "turno_bs": ("Turno extra", "Bs"),
    "cupo_terceros_t_dia": ("Cupo del acopio de terceros", "t/día"),
    "dias_cola": ("Cola tolerada", "días"),
}


def _fecha(iso: str) -> str:
    dia = date.fromisoformat(iso)
    return f"{dia.day} de {MESES[dia.month - 1]}"


def _tabla(encabezado: list[str], filas: list[list[str]], alinear: str = "l" + "r" * 20) -> str:
    marcas = [":--" if a == "l" else "--:" for a in alinear[: len(encabezado)]]
    lineas = ["| " + " | ".join(encabezado) + " |", "| " + " | ".join(marcas) + " |"]
    lineas += ["| " + " | ".join(fila) + " |" for fila in filas]
    return "\n".join(lineas)


def _lista(partes: list[str]) -> str:
    """``["a", "b", "c"]`` → ``"a, b y c"``."""
    if len(partes) <= 1:
        return "".join(partes)
    return ", ".join(partes[:-1]) + " y " + partes[-1]


def _escenario(r: dict[str, Any], n: str) -> str:
    return f"{TITULOS[n]} ({r['red']['planes'][n]['campana']})"


def _pct(peso: float) -> str:
    return f"{num(peso * 100)} %"


def _semanas_turnos(red: dict[str, Any], turnos: list[int]) -> str:
    """``[0, 0, 3, 6, 1]`` → ``"3 en la semana del 31 de marzo, 6 en la del 7 de abril y 1 …"``."""
    inicio = date.fromisoformat(red["primera_semana"])
    partes: list[str] = []
    mes_anterior = 0
    for s, t in enumerate(turnos):
        if t <= 0:
            continue
        dia = inicio + timedelta(weeks=s)
        mes = "" if dia.month == mes_anterior else f" de {MESES[dia.month - 1]}"
        semana = "la semana" if not partes else "la"
        partes.append(f"{t} en {semana} del {dia.day}{mes}")
        mes_anterior = dia.month
    return _lista(partes)


def _silo_texto(red: dict[str, Any], silo_t: dict[str, int]) -> str:
    total = sum(silo_t.values())
    if total == 0:
        return "no contratar silo bolsa"
    bolsa = red["supuestos"]["silo_bolsa_t"]
    zonas = _lista([f"{num(t)} t en {z}" for z, t in silo_t.items() if t > 0])
    bolsas = num(total / bolsa)
    return f"contratar {num(total)} t de silo bolsa ({bolsas} bolsas de {bolsa} t: {zonas})"


ORDINALES = (
    "primero", "segundo", "tercero", "cuarto", "quinto", "sexto", "séptimo", "octavo", "noveno",
    "décimo", "undécimo", "duodécimo",
)  # fmt: skip


def _ordinal(n: int) -> str:
    """``9`` → ``"noveno"``; pasado el duodécimo, ``"número 13"``."""
    return ORDINALES[n - 1] if 1 <= n <= len(ORDINALES) else f"número {n}"


def _frase_turnos(red: dict[str, Any], *, semanal: bool = False) -> str | None:
    """Por qué esa cantidad de turnos: lo que ahorra el último y lo que ahorraría uno más."""
    dec = red["decision"]
    e = dec.get("explicacion")
    total = dec["turnos_total"]
    if not e or not total or e["costo_un_turno_menos_bs"] is None:
        return None
    turno = red["supuestos"]["turno_bs"]
    n = dec["n_campanas"]
    sube_menos = e["costo_un_turno_menos_bs"] - e["costo_bs"]
    partes = [
        f"- **Por qué {total} turnos{' en la cuenta semanal' if semanal else ''}:** un turno "
        f"cuesta Bs {num(turno)} en todas las campañas y "
        "recibe soya solo en las que aprietan (con los "
        f"{total}, en {e['campanas_que_usan_turnos']} de {n}). El {_ordinal(total)} ahorra en "
        f"promedio Bs {num(turno + sube_menos)} por campaña en flete, tarifa del tercero y soya "
        f"perdida, más de lo que cuesta (con {total - 1}, el costo medio sube "
        f"Bs {num(sube_menos)})"
    ]
    if e["costo_un_turno_mas_bs"] is not None:
        sube_mas = e["costo_un_turno_mas_bs"] - e["costo_bs"]
        partes.append(
            f"; un {_ordinal(total + 1)} ahorraría Bs {num(turno - sube_mas)}, menos (con "
            f"{total + 1}, sube Bs {num(sube_mas)})"
        )
    partes.append(
        ". El programa entero hace esa cuenta para todas las semanas a la vez y, si dos repartos "
        "entre semanas cuestan lo mismo, elige el que menos grano deja esperando."
    )
    arriba = e["redondeo_hacia_arriba"]
    fracciones = [t for t in dec["sin_redondear"]["turnos"] if t > 0]
    if arriba["costo_extra_bs"] > 0 and any(not float(t).is_integer() for t in fracciones):
        pedia = _lista([num(t, 0 if float(t).is_integer() else 2) for t in fracciones])
        partes.append(
            f" Redondear hacia arriba lo que pedía el programa lineal ({pedia} turnos) daría "
            f"{arriba['turnos_total']} turnos y costaría Bs {num(arriba['costo_extra_bs'])} más "
            "por campaña."
        )
    return "".join(partes)


def _frase_fuera(red: dict[str, Any], *, semanal: bool = False) -> str | None:
    """La decisión rehecha sin cada campaña: en cuántas no alcanza y cuánto ahorra."""
    fuera = red.get("fuera_de_muestra")
    if not fuera:
        return None
    n = fuera["n_campanas"]
    cortas = fuera["campanas_con_sin_atender"]
    no_alcanza = fuera["no_alcanza"]
    rango = fuera["turnos"]
    if rango["min"] == rango["max"]:
        turnos_texto = f"se habrían reservado {rango['min']} turnos en todas"
    else:
        turnos_texto = f"los turnos que se habrían reservado van de {rango['min']} a {rango['max']}"
    cuenta = " en la cuenta semanal" if semanal else ""
    if no_alcanza:
        detalle = _lista([f"{c}: {num(t)} t sin atender" for c, t in no_alcanza.items()])
        titulo = (
            f"**Probada fuera de muestra{cuenta}, queda corta en {len(cortas['robusto'])} de las "
            f"{n} campañas** ({detalle})"
        )
    else:
        titulo = f"**Probada fuera de muestra{cuenta}, alcanza en las {n} campañas**"
    dentro = red["decision"]["campanas_con_sin_atender"]["robusto"]
    dentro_texto = (
        "no deja soya sin atender en ninguna"
        if dentro == 0
        else f"deja soya sin atender en {dentro} de {n}"
    )
    return (
        f"- {titulo}. Cada campaña se decide con el modelo y las otras {n - 1}, y se opera con lo "
        "que de verdad cosechó (la cosecha simulada, no la pronosticada): el robusto ahorra en "
        f"promedio {monto_bs(fuera['ahorro_robusto_bs'])} por campaña, contra "
        f"{monto_bs(red['ahorro_robusto_bs'])} dentro de muestra; {turnos_texto}; el habitual "
        f"deja soya sin atender en {len(cortas['habitual'])} de {n}. Dentro de muestra, con la "
        f"cosecha pronosticada que usa la decisión, el robusto {dentro_texto} (Validación)."
    )


def frase_contrato(red: dict[str, Any], turnos: list[int], silo_t: dict[str, int]) -> str:
    """«reservar 12 turnos extra de recepción en la planta (…) y no contratar silo bolsa»."""
    total = sum(turnos)
    semanas = [s for s, n in enumerate(turnos) if n > 0]
    if len(semanas) == 1:
        inicio = date.fromisoformat(red["primera_semana"]) + timedelta(weeks=semanas[0])
        texto = (
            f"reservar {total} turnos extra de recepción en la planta para la semana del "
            f"{_fecha(inicio.isoformat())}"
        )
    elif semanas:
        texto = (
            f"reservar {total} turnos extra de recepción en la planta "
            f"({_semanas_turnos(red, turnos)})"
        )
    else:
        texto = "no reservar turnos extra"
    return f"{texto} y {_silo_texto(red, silo_t)}"


def frase_terceros(red: dict[str, Any]) -> str:
    """Adónde va lo que no entra en el pico."""
    terceros = next(d for d in red["destinos"] if not d["propio"])
    return (
        f"Lo que en el pico no entre se manda al {terceros['nombre'][0].lower()}"
        f"{terceros['nombre'][1:]}, con su cupo de {num(terceros['recepcion_t_dia'])} t/día a "
        f"Bs {num(terceros['tarifa_bs_t'])}/t, que se paga solo si se usa."
    )


def frase_decision(r: dict[str, Any], *, semanal: bool = False) -> str:
    """La decisión del programa semanal en una frase.

    Con ``semanal`` se presenta como lo que pide el programa (el paso intermedio de una
    recomendación que la revisión hora por hora cambió), no como la recomendación.
    """
    red = r["red"]
    dec = red["decision"]
    contrato = frase_contrato(red, dec["turnos"], dec["silo_t"])
    if semanal:
        dias = red["supuestos"]["dias_cola"]
        cola = f"{num(dias, 0 if float(dias).is_integer() else 1)} día" + ("" if dias == 1 else "s")
        return (
            f"**El programa semanal, con {cola} de cola tolerada al cierre de cada semana, pide "
            f"{contrato}.** {frase_terceros(red)}"
        )
    return f"**Antes de la cosecha: {contrato}.** {frase_terceros(red)}"


def puntos_recomendacion(r: dict[str, Any], *, semanal: bool = False) -> list[str]:
    """Cuánto ahorra, dónde no alcanza, por qué y cuánto vale saber el año.

    Con ``semanal`` los puntos dicen que son de la cuenta semanal (ver ``frase_decision``).
    """
    red = r["red"]
    dec = red["decision"]
    sup = red["supuestos"]
    esperado = red["esperado_bs"]
    planes = red["planes"]
    normal = planes["normal"]
    n_campanas = dec["n_campanas"]
    cortas = dec["campanas_con_sin_atender"]
    puntos = []

    otros = [n for n in planes if n != "normal"]
    caros = [n for n in otros if red["por_escenario"][n]["ahorro_robusto_bs"] < 0]
    extra = ""
    if caros:
        costo_extra = max(-red["por_escenario"][n]["ahorro_robusto_bs"] for n in caros)
        nombres = _lista([f"el {TITULOS[n].lower()}" for n in caros])
        extra = (
            f"; en {nombres} cuesta {monto_bs(costo_extra)} más: es lo que se paga por tener "
            "la capacidad reservada sin usarla"
        )
    puntos.append(
        f"- **{'En la cuenta semanal ahorra' if semanal else 'Ahorra'} "
        f"{monto_bs(red['ahorro_robusto_bs'])} por campaña** frente al plan habitual, "
        f"en promedio sobre las {n_campanas} campañas, cada una con su cosecha pronosticada "
        f"(Bs {millones(esperado['habitual'])} millones contra {millones(esperado['robusto'])}). "
        f"En un año como el normal ({normal['campana']}) ahorra "
        f"{monto_bs(red['por_escenario']['normal']['ahorro_robusto_bs'])} y "
        + (
            "no deja soya sin atender"
            if normal["robusto"]["sin_atender_t"] == 0
            else f"deja {num(normal['robusto']['sin_atender_t'])} t sin atender"
        )
        + f", contra {num(normal['habitual']['sin_atender_t'])} t del habitual{extra}."
    )

    fuera = _frase_fuera(red, semanal=semanal)
    if fuera:
        puntos.append(fuera)
    else:
        no_alcanza = dec["no_alcanza"]
        habitual = f"con el habitual, {cortas['habitual']} de {n_campanas}"
        if no_alcanza:
            anios = _lista(list(no_alcanza))
            toneladas = _lista([f"{num(t)} t" for t in no_alcanza.values()])
            puntos.append(
                f"- **No alcanza en {cortas['robusto']} de las {n_campanas} campañas** "
                f"({anios}): quedan {toneladas} sin atender; {habitual} (dentro de muestra)."
            )
        else:
            puntos.append(
                f"- **Dentro de muestra alcanza en las {n_campanas} campañas:** con lo "
                f"contratado, ninguna queda con soya sin atender; {habitual} (cada campaña con "
                "su cosecha pronosticada)."
            )

    por_t = sup["turno_bs"] / sup["turno_t"]
    turnos = _frase_turnos(red, semanal=semanal)
    if turnos:
        puntos.append(turnos)
    silo_turno = next(
        (v for v in red["sensibilidad"] if v["supuesto"] == "turno_bs" and v["silo_t"] > 0), None
    )
    if dec["silo_total_t"] == 0 and sup["silo_bs_t"] > por_t:
        cola = (
            f" Con el turno a Bs {num(silo_turno['valor'])}, el robusto contrataría "
            f"{num(silo_turno['silo_t'])} t de silo (Sensibilidad)."
            if silo_turno
            else ""
        )
        con_silo = {
            n: sum(planes[n]["perfecto"]["silo_t"].values())
            for n in planes
            if sum(planes[n]["perfecto"]["silo_t"].values()) > 0
        }
        if con_silo:
            bolsa = sup["silo_bolsa_t"]
            casos = _lista(
                [
                    f"{num(t)} t en el {TITULOS[n].lower()} ({num(t / bolsa)} "
                    f"bolsa{'s' if t / bolsa != 1 else ''})"
                    for n, t in con_silo.items()
                ]
            )
            perfecto = (
                f"el robusto no lo contrata, y sabiendo el año el perfecto solo contrata {casos}, "
                "para lo poco que no cubre un turno entero"
            )
        else:
            perfecto = "con turnos que alcanzan, el silo no se usa ni sabiendo el año"
        puntos.append(
            f"- **Por qué sin silo bolsa:** el silo cuesta Bs {num(sup['silo_bs_t'])} por tonelada "
            f"de capacidad y un turno extra recibe la tonelada por Bs {num(por_t)}: {perfecto}."
            f"{cola}"
        )
    fuera_vi = red.get("fuera_de_muestra", {}).get("valor_informacion_bs")
    cierre = (
        f"; fuera de muestra, con la cosecha que de verdad llegó, vale {monto_bs(fuera_vi)}."
        if fuera_vi is not None
        else "."
    )
    puntos.append(
        f"- **Saber cómo viene el año vale {monto_bs(red['valor_informacion_bs'])} por campaña** "
        f"(valor de la información, promedio sobre las {n_campanas} campañas): el plan perfecto, "
        "que también contrata bolsas y turnos enteros pero sabiendo el año, cuesta "
        f"Bs {millones(esperado['perfecto'])} millones contra {millones(esperado['robusto'])} "
        "del robusto. Es lo máximo que convendría pagar por un pronóstico perfecto de la lluvia, "
        f"solo para esta decisión{cierre}"
    )
    return puntos


def frase_pesos(r: dict[str, Any]) -> str:
    """Por qué la decisión usa las campañas con peso igual y no pesos por tercil."""
    red = r["red"]
    dec = red["decision"]
    return (
        "No se usan pesos por tercil: las campañas que representan al seco y al lluvioso son las "
        "de menos soya de su tercil, así que esos pesos suponían que la planta se aprieta en el "
        f"{_pct(red['pesos_tercil']['normal'])} de las campañas, contra "
        f"{dec['campanas_con_sin_atender']['habitual']} de {dec['n_campanas']} en la historia."
    )


def red_historia(r: dict[str, Any]) -> dict[str, Any]:
    historia: dict[str, Any] = r["red"]["historia"]
    return historia


def tabla_planes(r: dict[str, Any]) -> str:
    """Plan × escenario: costo total (millones de Bs) y soya sin atender (t)."""
    red = r["red"]
    nombres = list(red["planes"])
    filas = []
    for p in PLANES:
        filas.append(
            [
                TITULO_PLAN[p],
                *(
                    f"{millones(red['planes'][n][p]['costo_bs']['total'])} · "
                    f"{num(red['planes'][n][p]['sin_atender_t'])} t"
                    for n in nombres
                ),
                f"{millones(red['esperado_bs'][p])} · {num(red['sin_atender_esperado_t'][p])} t",
            ]
        )
    n_campanas = red["decision"]["n_campanas"]
    return _tabla(
        ["Plan", *(_escenario(r, n) for n in nombres), f"Promedio en las {n_campanas} campañas"],
        filas,
    )


def tabla_contratos(r: dict[str, Any]) -> str:
    """Lo que contrata cada plan en cada escenario."""
    red = r["red"]
    nombres = list(red["planes"])

    def contrato(plan: dict[str, Any]) -> str:
        turnos = sum(plan["turnos"])
        silo = sum(plan["silo_t"].values())
        partes = []
        if turnos > 0:
            partes.append(f"{num(turnos, 0 if float(turnos).is_integer() else 1)} turnos")
        if silo > 0:
            partes.append(f"{num(silo)} t de silo")
        terceros = plan["recibido_t"]["terceros"]
        if terceros > 0:
            partes.append(f"{num(terceros)} t a terceros")
        return " · ".join(partes) if partes else "nada"

    filas = [[TITULO_PLAN[p], *(contrato(red["planes"][n][p]) for n in nombres)] for p in PLANES]
    return _tabla(["Plan", *(_escenario(r, n) for n in nombres)], filas)


def tabla_desglose(r: dict[str, Any], escenario: str = "normal") -> str:
    """De dónde sale el costo de cada plan en un escenario (millones de Bs)."""
    red = r["red"]
    partes = [
        ("flete", "Flete"),
        ("tarifas", "Tarifa del tercero"),
        ("silo", "Silo bolsa"),
        ("turnos", "Turnos extra"),
        ("penalidad", "Penalidad (soya sin atender)"),
        ("total", "**Total**"),
    ]
    filas = [
        [
            texto,
            *(millones(red["planes"][escenario][p]["costo_bs"][clave], 3) for p in PLANES),
        ]
        for clave, texto in partes
    ]
    return _tabla(["Millones de Bs", *(TITULO_PLAN[p] for p in PLANES)], filas)


def tabla_supuestos(r: dict[str, Any]) -> str:
    """Los supuestos de la red, con su valor y de dónde sale."""
    red = r["red"]
    sup = red["supuestos"]
    planta = next(d for d in red["destinos"] if d["propio"])
    terceros = next(d for d in red["destinos"] if not d["propio"])
    filas = [
        [
            planta["nombre"],
            f"{num(planta['recepcion_t_dia'])} t/día, {planta['dias_semana']} días por semana",
            "La planta del pronóstico. Ubicada en el corredor agroindustrial del Norte Integrado "
            f"({num(planta['lat'], 2)}; {num(planta['lon'], 2)}).",
        ],
        [
            terceros["nombre"],
            f"cupo de {num(terceros['recepcion_t_dia'])} t/día, {terceros['dias_semana']} días; "
            f"Bs {num(terceros['tarifa_bs_t'])}/t recibida",
            "El otro polo de silos de la región. En plena cosecha recibe a sus propios clientes y "
            "le da a la empresa un cupo chico; la tarifa cubre recepción, secado y almacenaje.",
        ],
        [
            "Flete",
            f"Bs {num(sup['flete_bs_t_km'], 2)} por t·km; ruta = línea recta × "
            f"{num(sup['rodeo'], 1)}",
            "Camión de 28 t que vuelve vacío. El factor 1,3 cubre caminos, puentes y rodeos.",
        ],
        [
            "Silo bolsa",
            f"Bs {num(sup['silo_bs_t'])}/t de capacidad por campaña; hasta "
            f"{num(sup['silo_tope_t'])} t por zona; bolsas de {num(sup['silo_bolsa_t'])} t",
            "Bolsa, embolsado y extracción. El tope son las bolsas y embolsadoras libres en la "
            "zona en plena cosecha.",
        ],
        [
            "Turno extra",
            f"Bs {num(sup['turno_bs'])} por turno; agrega {num(sup['turno_t'])} t ese día; hasta "
            f"{sup['turnos_tope_semana']} por semana",
            "Un turno nocturno en un día de recepción: personal con recargo, laboratorio y "
            "energía. Agrega menos que un turno normal porque la secadora limita.",
        ],
        [
            "Penalidad",
            f"margen de Bs {num(sup['margen_bs_t'])}/t + el flete a la planta",
            "Lo que se pierde si la soya se va a la competencia: el margen de acopio (lo que se "
            "gana entre comprar en la zona y vender, antes del flete). Se suma el flete porque la "
            "tonelada que no llega no lo paga: así perder soya cuesta el margen en todas las "
            "zonas.",
        ],
        [
            "Cola tolerada",
            f"{num(sup['dias_cola'])} día de recepción "
            f"({num(sup['dias_cola'] * planta['recepcion_t_dia'])} t en la planta)",
            "Un camión con soya recién cosechada espera hasta un día; más que eso, el grano húmedo "
            "se calienta y el productor entrega en otra planta.",
        ],
        [
            "Escenarios de la decisión",
            f"las {red['decision']['n_campanas']} campañas "
            f"{red['pesos']['campanas'][0]}-{red['pesos']['campanas'][-1]}, peso "
            f"1/{red['decision']['n_campanas']} cada una",
            "Promedio muestral: el costo esperado es el promedio de lo que habría costado cada "
            "campaña que ocurrió. Seco, normal y lluvioso son tres de ellas y solo se muestran.",
        ],
    ]
    return _tabla(["Supuesto", "Valor", "De dónde sale"], filas, alinear="lll")


def tabla_zonas(r: dict[str, Any]) -> str:
    """Distancia, flete y penalidad de cada zona a cada destino."""
    red = r["red"]
    filas = [
        [
            z["zona"],
            num(z["km"]["planta"]),
            num(z["km"]["terceros"]),
            num(z["flete_bs_t"]["planta"]),
            num(z["flete_bs_t"]["terceros"]),
            num(z["penalidad_bs_t"]),
        ]
        for z in red["zonas"]
    ]
    return _tabla(
        [
            "Zona",
            "Ruta a la planta (km)",
            "Ruta al tercero (km)",
            "Flete a la planta (Bs/t)",
            "Flete al tercero (Bs/t)",
            "Penalidad (Bs/t)",
        ],
        filas,
    )


def tabla_historia(r: dict[str, Any]) -> str:
    """Cada plan en las 23 campañas: costo medio, soya sin atender y campañas cortas."""
    red = r["red"]
    hist = red["historia"]
    dec = red["decision"]
    partes = [f"{dec['turnos_total']} turnos"] if dec["turnos_total"] else []
    if dec["silo_total_t"]:
        partes.append(f"{num(dec['silo_total_t'])} t de silo")
    contratos = {
        "habitual": "nada",
        "robusto": " y ".join(partes) if partes else "nada",
        "perfecto": "lo justo para cada campaña",
    }
    filas = []
    for p in PLANES:
        cortas = hist["campanas_con_sin_atender"][p]
        detalle = f" ({_lista([str(c) for c in cortas])})" if 0 < len(cortas) <= 3 else ""
        filas.append(
            [
                TITULO_PLAN[p],
                contratos[p],
                millones(hist["promedio_bs"][p]),
                num(hist["sin_atender_promedio_t"][p]),
                f"{len(cortas)} de {hist['campanas']}{detalle}",
            ]
        )
    return _tabla(
        [
            "Plan",
            "Contrata",
            "Costo medio (millones de Bs)",
            "Sin atender medio (t)",
            "Campañas con soya sin atender",
        ],
        filas,
        alinear="llrrr",
    )


def tabla_fuera(r: dict[str, Any]) -> str:
    """Cada plan en las campañas dejadas fuera: costo medio, soya sin atender y campañas cortas."""
    fuera = r["red"]["fuera_de_muestra"]
    rango = fuera["turnos"]
    silo = fuera["silo_t"]
    turnos = (
        f"{rango['min']} turnos"
        if rango["min"] == rango["max"]
        else f"{rango['min']} a {rango['max']} turnos"
    )
    if silo["max"]:
        turnos += f" y hasta {num(silo['max'])} t de silo"
    contratos = {
        "habitual": "nada",
        "robusto": f"{turnos}, decididos sin la campaña",
        "perfecto": "lo justo para cada campaña",
    }
    filas = []
    for p in PLANES:
        cortas = fuera["campanas_con_sin_atender"][p]
        detalle = f" ({_lista([str(c) for c in cortas])})" if 0 < len(cortas) <= 3 else ""
        filas.append(
            [
                TITULO_PLAN[p],
                contratos[p],
                millones(fuera["esperado_bs"][p]),
                num(fuera["sin_atender_esperado_t"][p]),
                f"{len(cortas)} de {fuera['n_campanas']}{detalle}",
            ]
        )
    return _tabla(
        [
            "Plan",
            "Contrata",
            "Costo medio (millones de Bs)",
            "Sin atender medio (t)",
            "Campañas con soya sin atender",
        ],
        filas,
        alinear="llrrr",
    )


def tabla_sensibilidad(r: dict[str, Any]) -> str:
    """La decisión con un supuesto cambiado."""
    red = r["red"]
    dec = red["decision"]
    filas = [
        [
            "Caso",
            "",
            num(dec["silo_total_t"]),
            str(dec["turnos_total"]),
            monto_bs(red["ahorro_robusto_bs"]),
            monto_bs(red["valor_informacion_bs"]),
            str(dec["campanas_con_sin_atender"]["robusto"]),
        ]
    ]

    def valor(x: float) -> str:
        return num(x, 0 if float(x).is_integer() else 1)

    for v in red["sensibilidad"]:
        nombre, unidad = SUPUESTO[v["supuesto"]]
        esperado = v["esperado_bs"]
        filas.append(
            [
                nombre,
                f"{valor(v['valor_caso'])} → {valor(v['valor'])} {unidad}",
                num(v["silo_t"]),
                str(v["turnos"]),
                monto_bs(esperado["habitual"] - esperado["robusto"]),
                monto_bs(esperado["robusto"] - esperado["perfecto"]),
                str(v["campanas_con_sin_atender"]["robusto"]),
            ]
        )
    return _tabla(
        [
            "Supuesto",
            "Cambio",
            "Silo bolsa (t)",
            "Turnos",
            "Ahorro frente al habitual",
            "Valor de la información",
            f"Campañas cortas con el robusto (de {dec['n_campanas']})",
        ],
        filas,
        alinear="llrrrrr",
    )


def frase_sensibilidad(r: dict[str, Any]) -> str:
    """Qué supuestos mueven la decisión (dicho según lo que salió)."""
    red = r["red"]
    dec = red["decision"]
    cambian = [
        v
        for v in red["sensibilidad"]
        if v["turnos"] != dec["turnos_total"] or v["silo_t"] != dec["silo_total_t"]
    ]
    if not cambian:
        return "Ningún supuesto de la tabla cambia lo que conviene contratar."
    nombres = _lista(sorted({SUPUESTO[v["supuesto"]][0].lower() for v in cambian}))
    quietos = sorted(
        {SUPUESTO[v["supuesto"]][0].lower() for v in red["sensibilidad"]}
        - {SUPUESTO[v["supuesto"]][0].lower() for v in cambian}
    )
    texto = f"Lo que conviene contratar se mueve con {nombres}"
    if quietos:
        texto += f"; no con {_lista(quietos)}"

    def ahorro(v: dict[str, Any]) -> float:
        e = v["esperado_bs"]
        return float(e["habitual"] - e["robusto"])

    mayor = max(red["sensibilidad"], key=lambda v: abs(ahorro(v) - red["ahorro_robusto_bs"]))
    nombre = SUPUESTO[mayor["supuesto"]][0].lower()
    return (
        f"{texto}. El ahorro frente al habitual es lo que más cambia con {nombre} "
        f"({monto_bs(red['ahorro_robusto_bs'])} en el caso, {monto_bs(ahorro(mayor))} con "
        f"{num(mayor['valor'], 0 if float(mayor['valor']).is_integer() else 1)} "
        f"{SUPUESTO[mayor['supuesto']][1]}): mide sobre todo la soya que el habitual deja ir."
    )
