"""JSON para la demo web, con la misma estructura y claves que ``public/demos/agro.json``.

La página calcula el rendimiento con ``modelo_tramos`` cuando el JSON lo trae (el modelo que
eligió la validación) y, si no, con los tres coeficientes de ``modelo`` (``a + b·x + c·x²``). Por
eso la clave ``modelo`` lleva siempre el **cuadrático**, aunque la validación elija otro; sus
``r2`` y ``mae`` son los de dentro de muestra, que es lo que decía la página con «explica el … %
de la variación».

Claves nuevas (solo se agregan: las de antes no cambian, ``CLAVES_NUEVAS``):

* ``modelo_tramos``: los parámetros del modelo por tramos, para que la página calcule con el
  mismo modelo que el repo;
* ``red``: la red de acopio, con los tres planes por escenario, los supuestos y la decisión
  probada fuera de muestra (``red.resumen_red``).
* ``pronostico`` y ``cola_horaria``: el pronóstico probabilístico y la fila hora por hora;
* ``decision_revisada``: lo que se recomienda contratar después de la revisión hora por hora, con
  el programa semanal de ``red.decision`` al lado (``hora_a_hora.resumen_decision``).

``cifras_pagina`` repite en Python la cuenta que hace el navegador (``agro.tsx``) con ese JSON,
para saber qué muestra la página en cada escenario, con cualquiera de los dos modelos.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from acopio.config import LIMITES_RENDIMIENTO
from acopio.hora_a_hora import resumen_decision, resumen_horario
from acopio.modelos import PorTramos
from acopio.pipeline import Resultado
from acopio.probabilistico import resumen_probabilistico
from acopio.prueba_fuera import resumen_curva, resumen_enero
from acopio.red import resumen_red

#: Claves de primer nivel que agrega este repo al JSON de la página. Todo lo demás es lo de hoy.
CLAVES_NUEVAS = ("modelo_tramos", "red", "pronostico", "cola_horaria", "decision_revisada")
#: Claves de ``red.resumen_red`` que van a la página (las demás quedan en ``outputs/red.json``).
CLAVES_RED_WEB = (
    "aviso",
    "moneda",
    "unidad",
    "horizonte",
    "primera_semana",
    "supuestos",
    "destinos",
    "zonas",
    "pesos",
    "decision",
    "planes",
    "esperado_bs",
    "sin_atender_esperado_t",
    "valor_informacion_bs",
    "ahorro_robusto_bs",
    "fuera_de_muestra",
)
#: Claves que la página puede usar para las gráficas nuevas (todas agregadas, ninguna cambia).
CLAVES_RED_NUEVAS = ("costo_por_turnos", "decidir_en_enero")


def _numero(valor: float) -> int | float:
    """6500.0 → 6500 (como en el JSON de la página); 0.12 → 0.12."""
    return int(valor) if float(valor).is_integer() else valor


def modelo_tramos(resultado: Resultado) -> dict[str, Any]:
    """Parámetros del modelo por tramos para la página (ver la fórmula en el README)."""
    tramos = resultado.validaciones["tramos"]
    m = tramos.modelo
    if not isinstance(m, PorTramos):
        raise TypeError("el modelo 'tramos' tiene que ser PorTramos")
    return {
        "nivel": round(m.nivel, 4),
        "pendiente_seca": round(m.pendiente_seca, 4),
        "pendiente_humeda": round(m.pendiente_humeda, 4),
        "quiebre_seco": round(m.quiebre_seco, 4),
        "quiebre_humedo": round(m.quiebre_humedo, 4),
        "limites": list(LIMITES_RENDIMIENTO),
        "elegido": tramos is resultado.elegido,
        "r2": round(tramos.r2_dentro, 2),
        "mae": round(tramos.mae_dentro, 2),
        "r2_fuera": round(tramos.r2_fuera, 2),
        "mae_fuera": round(tramos.mae_fuera, 3),
    }


def resumen_nuevo(resultado: Resultado, *, detalle: bool) -> dict[str, Any]:
    """Pronóstico probabilístico, curva de turnos, decidir en enero, revisión hora por hora y la
    decisión revisada."""
    r = resultado.red_calculada
    datos: dict[str, Any] = {}
    if resultado.probabilistico is not None:
        datos["pronostico_probabilistico"] = resumen_probabilistico(
            resultado.probabilistico, oni=resultado.oni, detalle=detalle
        )
    if resultado.curva_turnos:
        datos["costo_por_turnos"] = resumen_curva(
            resultado.curva_turnos, float(r.robusto.turnos.sum()), r.red.turno_bs
        )
    enero = None if r.fuera is None else resumen_enero(r.fuera, detalle=detalle)
    if enero is not None:
        datos["decidir_en_enero"] = enero
    if resultado.horaria is not None:
        datos["cola_horaria"] = resumen_horario(
            resultado.horaria, resultado.fuera_horaria, detalle=detalle
        )
        revisados = (
            []
            if r.fuera is None
            else [
                round(float(f.alternativas["revisado"].turnos.sum()))
                for f in r.fuera.filas
                if "revisado" in f.alternativas
            ]
        )
        datos["decision_revisada"] = resumen_decision(
            resultado.horaria,
            resultado.fuera_horaria,
            resultado.sensibilidad_horaria,
            r.red,
            resultado.planta.primera_semana,
            (min(revisados), max(revisados)) if revisados else None,
        )
    return datos


def red_web(resultado: Resultado, nuevo: dict[str, Any] | None = None) -> dict[str, Any]:
    """La red para la página: planes por escenario con su uso semanal, decisión y supuestos.

    Al final, sin cambiar nada de lo anterior, la curva de costo según los turnos y la decisión
    en enero (``CLAVES_RED_NUEVAS``).
    """
    completa = resumen_red(resultado.red_calculada, resultado.planta.primera_semana, detalle=True)
    datos = {clave: completa[clave] for clave in CLAVES_RED_WEB if clave in completa}
    if nuevo is None:
        nuevo = resumen_nuevo(resultado, detalle=True)
    datos.update({clave: nuevo[clave] for clave in CLAVES_RED_NUEVAS if clave in nuevo})
    return datos


def exportar_web(resultado: Resultado) -> dict[str, Any]:
    """Datos de la demo: las claves de hoy en el mismo orden y, al final, las nuevas."""
    cuadratico = resultado.validaciones["cuadratico"]
    coef = cuadratico.modelo.parametros()
    planta = resultado.planta
    nuevo = resumen_nuevo(resultado, detalle=True)
    return {
        "zonas": [
            {
                "zona": z.nombre,
                "ha": z.ha,
                "factor": z.factor,
                "normal_mm": round(
                    float(np.median([resultado.lluvia[z.nombre][c] for c in resultado.campanas]))
                ),
                "curva": [round(float(v), 4) for v in resultado.curvas[z.nombre]],
            }
            for z in resultado.zonas
        ],
        "campanas": [
            {
                "campana": c,
                "mm": {z.nombre: round(resultado.lluvia[z.nombre][c]) for z in resultado.zonas},
            }
            for c in resultado.campanas
        ],
        "historia": [
            {"zona": r.zona, "campana": r.campana, "mm": r.mm, "t_ha": r.t_ha}
            for r in resultado.historia
        ],
        "modelo": {
            "a": round(coef["a"], 4),
            "b": round(coef["b"], 4),
            "c": round(coef["c"], 4),
            "r2": round(cuadratico.r2_dentro, 2),
            "mae": round(cuadratico.mae_dentro, 2),
        },
        "planta": {
            "participacion": _numero(planta.participacion),
            "recepcion_t_dia": _numero(planta.recepcion_t_dia),
            "dias_semana": planta.dias_semana,
            "camion_t": _numero(planta.camion_t),
            "primera_semana": planta.primera_semana.isoformat(),
        },
        "modelo_tramos": modelo_tramos(resultado),
        "red": red_web(resultado, nuevo),
        **{
            clave: valor
            for clave, valor in (
                ("pronostico", nuevo.get("pronostico_probabilistico")),
                ("cola_horaria", nuevo.get("cola_horaria")),
                ("decision_revisada", nuevo.get("decision_revisada")),
            )
            if valor is not None
        },
    }


def escribir_web(datos: dict[str, Any], destino: Path) -> None:
    """Mismo formato compacto que escribe la demo."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(datos, ensure_ascii=False, separators=(",", ":"))
    destino.write_text(texto, encoding="utf-8", newline="\n")


def estructura(valor: Any, ruta: str = "$") -> Iterator[str]:
    """Rutas de claves y tipos (``$.zonas[].curva[]:number``); une los elementos de las listas."""
    if isinstance(valor, dict):
        for clave, sub in valor.items():
            yield f"{ruta}.{clave}"
            yield from estructura(sub, f"{ruta}.{clave}")
    elif isinstance(valor, list):
        for elemento in valor:
            yield from estructura(elemento, f"{ruta}[]")
    elif isinstance(valor, bool):
        yield f"{ruta}:boolean"
    elif isinstance(valor, int | float):
        yield f"{ruta}:number"
    elif isinstance(valor, str):
        yield f"{ruta}:string"
    else:
        yield f"{ruta}:null"


def comparar_claves(nuevo: Any, actual: Any) -> tuple[list[str], list[str]]:
    """(rutas que faltan en el nuevo, rutas que sobran en el nuevo)."""
    a, b = set(estructura(nuevo)), set(estructura(actual))
    return sorted(b - a), sorted(a - b)


def es_nueva(ruta: str) -> bool:
    """La ruta está debajo de una de las claves que agrega este repo (``$.red…``)."""
    return any(ruta == f"$.{c}" or ruta.startswith((f"$.{c}.", f"$.{c}:")) for c in CLAVES_NUEVAS)


def diferencias_valores(nuevo: Any, actual: Any, ruta: str = "$") -> Iterator[str]:
    """Rutas donde cambian los valores (no solo las claves)."""
    if isinstance(nuevo, dict) and isinstance(actual, dict):
        for clave in nuevo.keys() & actual.keys():
            yield from diferencias_valores(nuevo[clave], actual[clave], f"{ruta}.{clave}")
    elif isinstance(nuevo, list) and isinstance(actual, list):
        if len(nuevo) != len(actual):
            yield f"{ruta} (largo {len(nuevo)} contra {len(actual)})"
        for i, (x, y) in enumerate(zip(nuevo, actual, strict=False)):
            yield from diferencias_valores(x, y, f"{ruta}[{i}]")
    elif nuevo != actual:
        yield f"{ruta}: {nuevo!r} contra {actual!r}"


def extremos_pagina(web: dict[str, Any]) -> dict[str, int]:
    """Campañas seca, normal y lluviosa como las elige la página (lluvia total redondeada)."""
    orden = sorted(web["campanas"], key=lambda c: sum(c["mm"].values()))
    return {
        "seco": orden[0]["campana"],
        "normal": orden[len(orden) // 2]["campana"],
        "lluvioso": orden[-1]["campana"],
    }


def relativo_tramos(m: dict[str, Any], mm: float) -> float:
    """t/ha relativas con ``modelo_tramos``: la fórmula que tiene que repetir la página."""
    x = mm / 1000
    y = (
        m["nivel"]
        + m["pendiente_seca"] * min(x - m["quiebre_seco"], 0.0)
        + m["pendiente_humeda"] * max(x - m["quiebre_humedo"], 0.0)
    )
    bajo, alto = m["limites"]
    return float(min(alto, max(bajo, y)))


def cifras_pagina(
    web: dict[str, Any],
    campana: int,
    lluvia_pct: float = 0.0,
    recepcion_t_dia: float | None = None,
    modelo: str = "cuadratico",
) -> dict[str, Any]:
    """Lo que muestran las cuatro cifras de la página para una campaña (cuenta de ``agro.tsx``).

    ``modelo="tramos"`` hace la misma cuenta con ``modelo_tramos`` en vez de ``modelo``.
    """
    coef, planta = web["modelo"], web["planta"]
    elegida = next(c for c in web["campanas"] if c["campana"] == campana)
    capacidad_dia = planta["recepcion_t_dia"] if recepcion_t_dia is None else recepcion_t_dia

    def relativo(mm: float) -> float:
        if modelo == "tramos":
            return relativo_tramos(web["modelo_tramos"], mm)
        x = mm / 1000
        return float(min(3.4, max(0.3, coef["a"] + coef["b"] * x + coef["c"] * x * x)))

    toneladas = [
        z["ha"]
        * relativo(elegida["mm"][z["zona"]] * (1 + lluvia_pct / 100))
        * z["factor"]
        * planta["participacion"]
        for z in web["zonas"]
    ]
    capacidad_semana = capacidad_dia * planta["dias_semana"]
    inicio = date.fromisoformat(planta["primera_semana"])
    cola = cola_max = 0.0
    semanas = []
    for i in range(len(web["zonas"][0]["curva"])):
        llega = sum(t * z["curva"][i] for t, z in zip(toneladas, web["zonas"], strict=True))
        cola = max(0.0, cola + llega - capacidad_semana)
        cola_max = max(cola_max, cola)
        semanas.append((inicio + timedelta(weeks=i), llega, llega > capacidad_semana))
    pico = max(semanas, key=lambda s: s[1])
    return {
        "campana": campana,
        "acopio_t": round(sum(toneladas)),
        "camiones_dia_pico": round(pico[1] / planta["dias_semana"] / planta["camion_t"], 1),
        "semana_pico": pico[0].isoformat(),
        "semanas_sobre_capacidad": sum(1 for s in semanas if s[2]),
        "cola_max_t": round(cola_max),
        "dias_cola": round(cola_max / capacidad_dia, 2),
    }
