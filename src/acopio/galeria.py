"""Figuras de los métodos nuevos (PNG en ``docs/img/``), con el estilo y la paleta de ``figuras``.

* ``abanico.png``: el acopio semanal del año normal pronosticado en tres momentos, con sus bandas;
* ``calibracion.png``: cobertura de los intervalos y CRPS de cada momento (y con El Niño);
* ``costo_turnos.png``: costo según los turnos reservados, semanal y revisado hora por hora;
* ``cola_horaria.png``: la fila en la balanza hora por hora y cuánto espera un camión;
* ``sensibilidad_horaria.png``: lo que vale la regla revisada frente al programa semanal con
  otros supuestos de llegada de los camiones;
* ``decidir_cuando.png``: cuánto cuesta decidir en octubre, en enero o sabiendo el año.

Los colores de identidad son los de ``figuras`` en el mismo orden (azul, naranja, aguamarina) y
un cuarto, amarillo (``#f2a600``), para el plan revisado: la paleta de cuatro se validó contra
daltonismo con el validador de la guía de gráficos (ΔE ≥ 11,8 entre vecinos). El amarillo y el
aguamarina tienen poco contraste con el fondo blanco, así que siempre llevan etiqueta directa.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import matplotlib as mpl
import numpy as np
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter, MultipleLocator
from scipy.stats import binom

from acopio.figuras import (
    AZULES,
    COLOR_PLAN,
    ESTILO,
    GRILLA,
    SUPERFICIE,
    TINTA,
    TINTA_2,
    _fecha,
    _guardar,
    _miles,
)
from acopio.formato import monto_bs, num
from acopio.hora_a_hora import _t
from acopio.pipeline import Resultado
from acopio.probabilistico import INTERVALOS, MOMENTOS, TITULO_MOMENTO, Probabilistico

#: El cuarto color de identidad (validado junto a los tres de ``figuras``).
AMARILLO = "#f2a600"
GRIS = "#a3a3a3"
COLOR_MOMENTO = {"antes": "#257de0", "enero": "#f47230", "cosecha": "#00b894", "clima": GRIS}
COLOR_HORARIO = {"habitual": COLOR_PLAN["habitual"], "robusto": COLOR_PLAN["robusto"]}
COLOR_HORARIO["revisado"] = AMARILLO


def _titulo(fig: Figure, titulo: str, subtitulo: str) -> None:
    fig.suptitle(titulo, x=0.015, y=0.995, ha="left", fontweight="bold", fontsize=10.5)
    fig.text(0.015, 0.94, subtitulo, ha="left", va="top", fontsize=8.5, color=TINTA_2)


def _dias(dias: float) -> str:
    """0,5 → «medio día»; 1 → «1 día»; 2 → «2 días»."""
    if dias == 0.5:
        return "medio día"
    return f"{num(dias, 1) if dias % 1 else num(dias)} día" + ("" if dias == 1 else "s")


def _prob(resultado: Resultado) -> Probabilistico:
    if resultado.probabilistico is None:
        raise ValueError("falta el pronóstico probabilístico")
    return resultado.probabilistico


def abanico(resultado: Resultado, archivo: Path) -> Path:
    """El acopio semanal del año normal en tres momentos: bandas del 90 % y del 50 %."""
    p = _prob(resultado)
    campana = resultado.campanas_escenario["normal"]
    fila = p.fila(campana)
    inicio = resultado.planta.primera_semana
    semanas = np.arange(fila.llegado_semanal.size)
    cuantiles = {m: fila.ensambles[m].cuantiles_semana() for m in MOMENTOS}  # semana × nivel
    tope = max(float(q.max()) for q in cuantiles.values()) * 1.1
    pico = int(np.argmax(fila.llegado_semanal))
    ancho = {m: (q[pico, -1] - q[pico, 0]) for m, q in cuantiles.items()}
    with mpl.rc_context(ESTILO):
        fig = Figure(figsize=(12, 4.4))
        ejes = fig.subplots(1, 3, sharey=True)
        for ax, m in zip(ejes, MOMENTOS, strict=True):
            q = cuantiles[m]
            ax.grid(True, axis="y")
            ax.fill_between(semanas, q[:, 0], q[:, -1], color=AZULES[0], linewidth=0, zorder=1)
            ax.fill_between(semanas, q[:, 2], q[:, 4], color=AZULES[2], linewidth=0, zorder=2)
            ax.plot(semanas, q[:, 3], color=AZULES[5], linewidth=2, zorder=3)
            ax.axhline(
                p.capacidad_semana, color=TINTA_2, linewidth=1.2, linestyle=(0, (5, 3)), zorder=3
            )
            ax.plot(
                semanas,
                fila.llegado_semanal,
                color=TINTA,
                linewidth=0,
                marker="o",
                markersize=5,
                markeredgecolor=SUPERFICIE,
                markeredgewidth=1,
                zorder=4,
            )
            prob = fila.ensambles[m].prob_sobre(p.capacidad_semana)[pico]
            ax.set_title(TITULO_MOMENTO[m], pad=34)
            sub = ax.text(
                0,
                1.03,
                f"Semana pico: banda del 90 % de {num(ancho[m])} t\n"
                f"Probabilidad de pasar la capacidad: {num(prob * 100)} %",
                transform=ax.transAxes,
                fontsize=8.5,
                color=TINTA_2,
                linespacing=1.4,
            )
            sub.set_in_layout(False)
            fechas = [inicio + timedelta(weeks=int(s)) for s in semanas]
            ax.set_xticks(semanas[::2], [_fecha(f) for f in fechas[::2]])
            ax.set_ylim(0, tope)
            ax.yaxis.set_major_formatter(FuncFormatter(_miles))
        ejes[0].set_ylabel("Toneladas por semana que llegan a la planta")
        fig.legend(
            handles=[
                Patch(color=AZULES[0], label="90 % de los casos (5 a 95)"),
                Patch(color=AZULES[2], label="50 % de los casos (25 a 75)"),
                Line2D([], [], color=AZULES[5], linewidth=2, label="Mediana"),
                Line2D(
                    [],
                    [],
                    color=TINTA,
                    linewidth=0,
                    marker="o",
                    markersize=5,
                    label="Lo que llegó (cosecha simulada)",
                ),
                Line2D(
                    [],
                    [],
                    color=TINTA_2,
                    linewidth=1.2,
                    linestyle=(0, (5, 3)),
                    label=f"Capacidad: {num(p.capacidad_semana)} t/semana",
                ),
            ],
            loc="lower center",
            ncol=5,
            bbox_to_anchor=(0.5, -0.05),
        )
        reduccion = 1 - ancho["cosecha"] / ancho["antes"]
        _titulo(
            fig,
            f"Saber la lluvia angosta el pronóstico: en la semana pico de {campana}, la banda del "
            f"90 % se achica un {num(reduccion * 100)} % entre la siembra y la cosecha",
            f"Campaña {campana} (el año normal) pronosticada sin ella: modelo y errores ajustados "
            "con las otras 22; la lluvia que falta, la de esas 22 campañas.",
        )
        fig.tight_layout(rect=(0, 0.05, 1, 0.9))
        return _guardar(fig, archivo)


def calibracion(resultado: Resultado, archivo: Path) -> Path:
    """Cobertura de los intervalos (izquierda) y CRPS de cada momento (derecha)."""
    p = _prob(resultado)
    n = len(p.filas)
    nominales = np.array(INTERVALOS)
    momentos = [*MOMENTOS, "clima"]
    with mpl.rc_context(ESTILO):
        fig = Figure(figsize=(12, 4.6))
        izq, der = fig.subplots(1, 2, gridspec_kw={"width_ratios": [1, 1.25]})
        # Banda binomial del 90 %: lo que cubriría por azar un pronóstico bien calibrado.
        grilla = np.linspace(0.45, 0.95, 51)
        bajo = binom.ppf(0.05, n, grilla) / n
        alto = binom.ppf(0.95, n, grilla) / n
        izq.fill_between(grilla * 100, bajo * 100, alto * 100, color=GRILLA, linewidth=0, zorder=1)
        izq.plot([45, 95], [45, 95], color=TINTA_2, linewidth=1, linestyle=(0, (5, 3)), zorder=2)
        for i, m in enumerate(momentos):
            cubre = np.array([p.cobertura_total(m, c) for c in INTERVALOS]) / n
            desplazo = (i - 1.5) * 0.6  # que los puntos iguales no se tapen
            izq.plot(
                nominales * 100 + desplazo,
                cubre * 100,
                color=COLOR_MOMENTO[m],
                linewidth=2,
                marker="o",
                markersize=7,
                markeredgecolor=SUPERFICIE,
                markeredgewidth=1.5,
                zorder=3,
                label=TITULO_MOMENTO[m],
            )
        izq.set_xlim(45, 95)
        izq.set_ylim(30, 100)
        izq.set_xticks([50, 80, 90], ["50 %", "80 %", "90 %"])
        izq.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: f"{num(v)} %"))
        izq.grid(True)
        izq.set_xlabel("Intervalo central pronosticado (nominal)")
        izq.set_ylabel(f"Campañas en que lo que llegó cayó dentro (de {n})")
        izq.set_title("Cobertura: cerca de la diagonal está calibrado", pad=8)
        izq.legend(loc="upper left", fontsize=8)
        izq.text(
            94,
            33,
            f"gris: lo que daría el azar con {n} campañas",
            ha="right",
            fontsize=7.5,
            color=TINTA_2,
        )

        filas = [
            ("clima", "Climatología (sin modelo)", None),
            ("antes", "Al sembrar", None),
            ("antes_oni", "Al sembrar + El Niño", "//"),
            ("enero", "En enero", None),
            ("enero_oni", "En enero + El Niño", "//"),
            ("cosecha", "Al cosechar", None),
        ]
        filas = [f for f in filas if f[0] in p.momentos]
        ys = np.arange(len(filas))[::-1]
        valores = [p.crps_medio(m) for m, _, _ in filas]
        tope = max(valores) * 1.45
        for y, (m, _etiqueta, trama), v in zip(ys, filas, valores, strict=True):
            base = m.removesuffix("_oni")
            der.barh(
                y,
                v,
                height=0.62,
                color=COLOR_MOMENTO[base] if trama is None else SUPERFICIE,
                edgecolor=COLOR_MOMENTO[base],
                hatch=trama,
                linewidth=1.5 if trama else 0,
                zorder=2,
            )
            habilidad = p.habilidad(m)
            texto = f"{num(v)} t" + (
                "" if m == "clima" else f" · habilidad {num(habilidad * 100)} %"
            )
            der.text(v + tope * 0.01, y, texto, va="center", fontsize=8, color=TINTA)
        der.set_yticks(ys, [f[1] for f in filas])
        der.set_xlim(0, tope)
        der.xaxis.set_major_formatter(FuncFormatter(_miles))
        der.grid(True, axis="x")
        der.set_xlabel("CRPS medio del acopio de la campaña (t; menos es mejor)")
        der.set_title("Error probabilístico, campaña por campaña dejada fuera", pad=8)
        con_oni = "antes_oni" in p.momentos and "enero_oni" in p.momentos
        oni = p.habilidad("antes_oni") - p.habilidad("antes") if con_oni else 0.0
        oni_enero = p.habilidad("enero_oni") - p.habilidad("enero") if con_oni else 0.0
        _titulo(
            fig,
            "El pronóstico está calibrado; mejora con la lluvia de noviembre y diciembre, y "
            "El Niño no agrega nada que se sostenga",
            f"Habilidad = 1 − CRPS / CRPS de la climatología. El Niño (ONI de agosto a octubre, "
            f"NOAA) pesa las campañas parecidas: {num(oni * 100, 1)} puntos de habilidad al "
            f"sembrar y {num(oni_enero * 100, 1)} en enero.",
        )
        fig.tight_layout(rect=(0, 0, 1, 0.9))
        return _guardar(fig, archivo)


def costo_turnos(resultado: Resultado, archivo: Path) -> Path:
    """Costo medio según los turnos reservados: la cuenta semanal y la revisión hora por hora."""
    curva = resultado.curva_turnos
    h = resultado.horaria
    if not curva or h is None:
        raise ValueError("faltan la curva de turnos o la revisión hora por hora")
    ks = np.array(list(curva))
    semanal = np.array(list(curva.values())) / 1e6
    k_min = int(ks[np.argmin(semanal)])
    with mpl.rc_context(ESTILO):
        fig = Figure(figsize=(11, 4.8))
        ax = fig.subplots()
        ax.grid(True, axis="y")
        ax.plot(ks, semanal, color=COLOR_PLAN["habitual"], linewidth=2, zorder=3)
        ax.plot(
            [k_min],
            [semanal[k_min]],
            color=COLOR_PLAN["habitual"],
            marker="o",
            markersize=8,
            markeredgecolor=SUPERFICIE,
            markeredgewidth=1.5,
            zorder=4,
        )
        ax.annotate(
            f"Cuenta semanal: mínimo con {k_min} turnos\n(Bs {num(semanal[k_min], 3)} millones)",
            (k_min, semanal[k_min]),
            xytext=(k_min - 5.5, semanal[k_min] + 0.12),
            fontsize=8,
            color=TINTA,
            arrowprops={"arrowstyle": "-", "color": TINTA_2, "linewidth": 0.8},
        )
        revisado = [
            (
                float(r.turnos.sum()),
                r.evaluacion.costo_medio / 1e6,
                r.dias_cola,
                float(r.silo.sum()),
            )
            for r in h.reglas
        ]
        xs = [x for x, *_ in revisado]
        ys = [y for _, y, *_ in revisado]
        ax.plot(
            xs,
            ys,
            color=COLOR_PLAN["robusto"],
            linewidth=0,
            marker="D",
            markersize=8,
            markeredgecolor=SUPERFICIE,
            markeredgewidth=1.5,
            zorder=5,
        )
        for x, y, dias, silo in revisado:
            etiqueta = f"cola {_dias(dias)}"
            if silo:
                etiqueta += f" + {num(silo)} t silo"
            if dias == h.elegida:
                etiqueta += " (la recomendación)"
            if dias == h.caso:
                etiqueta += " (programa semanal)"
            es_elegida = dias == h.elegida
            ax.annotate(
                etiqueta,
                (x, y),
                xytext=(-9, 0) if es_elegida else (0, 9),
                textcoords="offset points",
                ha="right" if es_elegida else "center",
                va="center" if es_elegida else "baseline",
                fontsize=8,
                fontweight="bold" if es_elegida else "normal",
                color=TINTA,
            )
        habitual = h.habitual.costo_medio / 1e6
        ax.plot(
            [0],
            [habitual],
            color=COLOR_PLAN["robusto"],
            marker="D",
            markersize=8,
            markeredgecolor=SUPERFICIE,
            markeredgewidth=1.5,
            linewidth=0,
            zorder=5,
        )
        ax.annotate(
            "habitual (sin contratar)",
            (0, habitual),
            xytext=(6, -3),
            textcoords="offset points",
            va="top",
            fontsize=8,
            color=TINTA,
        )
        ax.set_xlim(-0.6, max(ks) + 0.6)
        lo = min(float(semanal.min()), min(ys)) - 0.08
        hi = max(habitual, min(float(semanal.max()), max(ys) + 0.1)) + 0.06
        ax.set_ylim(lo, hi)
        ax.xaxis.set_major_locator(MultipleLocator(1))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: num(v, 2)))
        ax.set_xlabel("Turnos extra reservados antes de la cosecha (en la campaña)")
        ax.set_ylabel("Costo medio por campaña (millones de Bs)")
        ax.legend(
            handles=[
                Line2D(
                    [],
                    [],
                    color=COLOR_PLAN["habitual"],
                    linewidth=2,
                    label="Cuenta semanal: la mejor decisión con esa cantidad de turnos",
                ),
                Line2D(
                    [],
                    [],
                    color=COLOR_PLAN["robusto"],
                    linewidth=0,
                    marker="D",
                    markersize=7,
                    label="Revisado hora por hora (lo perdido en la fila se cobra)",
                ),
            ],
            loc="upper right",
        )
        caso, elegida = h.regla(h.caso), h.regla(h.elegida)
        ahorro = caso.evaluacion.costo_medio - elegida.evaluacion.costo_medio
        fuera = resultado.fuera_horaria
        ahorro_fuera = (
            fuera["robusto"].costo_medio - fuera["revisado"].costo_medio
            if {"robusto", "revisado"} <= set(fuera)
            else None
        )
        _titulo(
            fig,
            f"La cuenta semanal pide {k_min} turnos; revisada camión por camión, conviene "
            f"planificar con {_dias(h.elegida)} de cola y reservar "
            f"{num(float(elegida.turnos.sum()))}",
            f"Promedio sobre las {len(h.habitual.campanas)} campañas con su cosecha pronosticada "
            f"(dentro de muestra).\nLa regla elegida cuesta {monto_bs(ahorro)} menos por "
            "campaña que la del programa semanal una vez que se cobra la soya que se va de la fila"
            + (
                f" (fuera de muestra, {monto_bs(ahorro_fuera)})."
                if ahorro_fuera is not None
                else "."
            ),
        )
        fig.tight_layout(rect=(0, 0, 1, 0.87))
        return _guardar(fig, archivo)


def cola_horaria(resultado: Resultado, archivo: Path) -> Path:
    """Camiones en la fila hora por hora en el año normal, y cuánto espera cada uno."""
    h = resultado.horaria
    if h is None:
        raise ValueError("falta la revisión hora por hora")
    s = h.supuestos
    horas_semana = s.dias_semana * 24
    sims = h.mostrados
    medianas = {}
    altos = {}
    for n, sim in sims.items():
        if sim.fila_t is None:
            raise ValueError("la simulación mostrada no guardó la fila")
        camiones = sim.fila_t / s.camion_t
        medianas[n] = np.quantile(camiones, 0.5, axis=0, method="lower")
        altos[n] = np.quantile(camiones, 0.9, axis=0, method="lower")
    # Las semanas donde se aprieta: de la 4 a la 8 (del 7 de abril al 10 de mayo).
    desde, hasta = 3 * horas_semana, 8 * horas_semana
    horas = np.arange(desde, hasta)
    inicio = resultado.planta.primera_semana
    titulos = {
        "habitual": "Habitual: sin turnos",
        "robusto": f"Programa semanal: {num(float(h.turnos_mostrados['robusto'].sum()))} turnos",
        "revisado": f"Recomendado: {num(float(h.turnos_mostrados['revisado'].sum()))} turnos",
    }
    with mpl.rc_context(ESTILO):
        fig = Figure(figsize=(12, 5.2))
        arriba, abajo = fig.subplots(1, 2, gridspec_kw={"width_ratios": [2.3, 1]})
        arriba.grid(True, axis="y")
        for n in sims:
            arriba.fill_between(
                horas, medianas[n][horas], altos[n][horas], color=COLOR_HORARIO[n], alpha=0.14,
                linewidth=0, zorder=1,
            )  # fmt: skip
            arriba.plot(horas, medianas[n][horas], color=COLOR_HORARIO[n], linewidth=1.4, zorder=3)
        marcas = np.arange(desde, hasta + 1, horas_semana)
        arriba.set_xticks(
            marcas, [_fecha(inicio + timedelta(weeks=int(m // horas_semana))) for m in marcas]
        )
        arriba.set_xlim(desde, hasta)
        arriba.set_ylim(0, None)
        arriba.set_ylabel("Camiones esperando en la balanza")
        arriba.set_title(
            f"La fila hora por hora, campaña {h.campana_mostrada} (línea: mediana; banda: hasta "
            "el percentil 90)",
            pad=8,
        )
        arriba.yaxis.set_major_formatter(FuncFormatter(_miles))

        edades = np.arange(s.paciencia_h)
        for n, sim in sims.items():
            hist = sim.espera_hist_t.sum(axis=0)
            mayor = 1 - np.concatenate([[0.0], np.cumsum(hist)[:-1]]) / hist.sum()
            abajo.plot(edades, mayor * 100, color=COLOR_HORARIO[n], linewidth=2, zorder=3)
        abajo.grid(True)
        abajo.set_xlim(0, s.paciencia_h - 1)
        abajo.set_ylim(0, 100)
        abajo.xaxis.set_major_locator(MultipleLocator(6))
        abajo.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: f"{num(v)} %"))
        abajo.set_xlabel("Horas de espera antes de descargar")
        abajo.set_ylabel("Soya descargada que esperó al menos eso")
        abajo.set_title("Cuánto espera un camión (todo el año)", pad=8)
        fig.legend(
            handles=[
                Line2D(
                    [],
                    [],
                    color=COLOR_HORARIO[n],
                    linewidth=2,
                    label=f"{titulos[n]} · espera media {num(sim.espera_media_h, 1)} h · "
                    f"{num(sim.sin_atender_medio_t)} t se van",
                )
                for n, sim in sims.items()
            ],
            loc="lower center",
            ncol=3,
            bbox_to_anchor=(0.5, -0.04),
        )
        robusto, revisado = sims["robusto"], sims["revisado"]
        _titulo(
            fig,
            f"Hora por hora, los {num(float(h.turnos_mostrados['robusto'].sum()))} turnos del "
            f"programa semanal pierden {num(robusto.sin_atender_medio_t)} t en el año normal; con "
            f"{num(float(h.turnos_mostrados['revisado'].sum()))} turnos, "
            f"{num(revisado.sin_atender_medio_t)} t",
            f"{s.replicas} réplicas con llegadas sorteadas (más de tarde, días de ±"
            f"{num(s.variacion_diaria * 100)} %); la planta descarga "
            f"{num(s.recepcion_t_dia)} t de 6 "
            f"a 22 h y {num(s.turno_t)} t de noche con turno; el camión que espera "
            f"{s.paciencia_h} h se va.",
        )
        fig.tight_layout(rect=(0, 0.04, 1, 0.9))
        return _guardar(fig, archivo)


def sensibilidad_horaria(resultado: Resultado, archivo: Path) -> Path:
    """Lo que la regla revisada cuesta de menos que el programa semanal, supuesto por supuesto."""
    h = resultado.horaria
    filas = resultado.sensibilidad_horaria
    if h is None or not filas:
        raise ValueError("falta la sensibilidad a los supuestos de llegada")
    nuevos = num(float(h.regla(h.elegida).turnos.sum()))
    viejos = num(float(h.regla(h.caso).turnos.sum()))
    ahorros = [_t(f.ahorro_fuera) / 1e3 for f in filas]
    etiquetas = [
        f"{f.supuesto.grupo}: {f.supuesto.valor}" if f.supuesto.clave != "caso" else "Caso"
        for f in filas
    ]

    def elige(dias: float) -> str:
        regla = h.regla(dias)
        silo = float(regla.silo.sum())
        return f"{num(float(regla.turnos.sum()))} turnos" + (
            f" + {num(silo)} t de silo" if silo else ""
        )

    with mpl.rc_context(ESTILO):
        fig = Figure(figsize=(12, 4.9))
        ax = fig.subplots()
        ys = np.arange(len(filas))[::-1]
        ancho = max(abs(v) for v in ahorros)
        izquierda = min(0.0, min(ahorros)) - ancho * 0.08
        derecha = max(ahorros) + ancho * 0.45
        ax.grid(True, axis="x")
        for y, f, v in zip(ys, filas, ahorros, strict=True):
            color = COLOR_HORARIO["revisado"] if f.gana else COLOR_HORARIO["robusto"]
            ax.barh(y, v, height=0.56, color=color, zorder=2)
            # El valor va a la derecha de la barra; si la barra es negativa, a la derecha del
            # cero, para no pisar el nombre de la fila.
            ax.text(
                max(v, 0.0) + ancho * 0.012,
                y,
                f"Bs {num(v)} mil" if v >= 0 else f"cuestan Bs {num(-v)} mil más",
                va="center",
                ha="left",
                fontsize=8.5,
                color=TINTA,
            )
            ax.text(
                1.015,
                y,
                elige(f.elegida),
                transform=ax.get_yaxis_transform(),
                va="center",
                ha="left",
                fontsize=8.5,
                color=TINTA if f.elegida != h.elegida else TINTA_2,
                fontweight="bold" if f.elegida != h.elegida else "normal",
            )
        ax.text(
            1.015,
            len(filas) - 0.42,
            "La simulación elige",
            transform=ax.get_yaxis_transform(),
            va="center",
            ha="left",
            fontsize=8.5,
            color=TINTA_2,
        )
        ax.axvline(0, color=TINTA_2, linewidth=1, zorder=3)
        ax.set_yticks(ys, etiquetas)
        ax.get_yticklabels()[0].set_fontweight("bold")
        ax.set_ylim(-0.6, len(filas) - 0.15)
        ax.set_xlim(izquierda, derecha)
        ax.xaxis.set_major_formatter(FuncFormatter(_miles))
        ax.set_xlabel(
            f"Lo que los {nuevos} turnos cuestan de menos que los {viejos} "
            "(miles de Bs por campaña, fuera de muestra)"
        )
        ax.legend(
            handles=[
                Patch(color=COLOR_HORARIO["revisado"], label=f"Ganan los {nuevos} turnos"),
                Patch(color=COLOR_HORARIO["robusto"], label=f"Ganan los {viejos} turnos"),
            ],
            loc="lower center",
            ncol=2,
            bbox_to_anchor=(0.5, -0.26),
        )
        otras = [f for f in filas if f.supuesto.clave != "caso"]
        pierden = [f for f in otras if not f.gana]
        if pierden:
            condiciones = " ni ".join(f.supuesto.frase for f in pierden)
            titulo = (
                f"Los {nuevos} turnos le ganan a los {viejos} con {len(otras) - len(pierden)} de "
                f"{len(otras)} supuestos de llegada alternativos, pero no {condiciones}"
            )
        else:
            titulo = (
                f"Los {nuevos} turnos le ganan a los {viejos} con los {len(otras)} supuestos de "
                "llegada alternativos"
            )
        _titulo(
            fig,
            titulo,
            "Fuera de muestra: los mismos planes pasados por la simulación de la fila con otros "
            f"supuestos de llegada (caso: {filas[0].supuesto.valor}).\n"
            f"{filas[0].replicas} sorteos por campaña, semillas fijas; supuestos simulados, no "
            "medidos.",
        )
        fig.tight_layout(rect=(0, 0.02, 0.85, 0.87))
        return _guardar(fig, archivo)


def decidir_cuando(resultado: Resultado, archivo: Path) -> Path:
    """Fuera de muestra: lo que cuesta de más cada plan contra saber el año."""
    fuera = resultado.red_calculada.fuera
    if fuera is None or not all("enero" in f.alternativas for f in fuera.filas):
        raise ValueError("falta la decisión de enero fuera de muestra")
    perfecto = fuera.promedio("perfecto")
    enero = float(np.mean([f.alternativas["enero"].costo for f in fuera.filas]))
    filas = [
        ("Habitual (no contratar nada)", fuera.promedio("habitual"), COLOR_PLAN["habitual"]),
        ("Decidir en octubre (programa semanal)", fuera.promedio("robusto"), COLOR_PLAN["robusto"]),
        ("Decidir en enero (con nov. y dic.)", enero, AMARILLO),
    ]
    extra = [(e, (c - perfecto) / 1e3, color) for e, c, color in filas]
    with mpl.rc_context(ESTILO):
        fig = Figure(figsize=(10, 3.4))
        ax = fig.subplots()
        ys = np.arange(len(extra))[::-1]
        tope = max(v for _, v, _ in extra) * 1.25
        for y, (_etiqueta, v, color) in zip(ys, extra, strict=True):
            ax.barh(y, v, height=0.6, color=color, zorder=2)
            ax.text(v + tope * 0.01, y, f"Bs {num(v)} mil", va="center", fontsize=8.5, color=TINTA)
        ax.set_yticks(ys, [e for e, _, _ in extra])
        ax.set_xlim(0, tope)
        ax.grid(True, axis="x")
        ax.xaxis.set_major_formatter(FuncFormatter(_miles))
        ax.set_xlabel("Costo de más por campaña contra el plan que sabe el año (miles de Bs)")
        valor = (fuera.promedio("robusto") - enero) / 1e3
        total = (fuera.promedio("robusto") - perfecto) / 1e3
        _titulo(
            fig,
            f"Esperar a enero vale Bs {num(valor)} mil por campaña: recupera "
            f"{num(valor / total * 100)} % de lo que valdría saber el año",
            f"Fuera de muestra: cada una de las {len(fuera.filas)} campañas decidida sin ella y "
            "operada con su cosecha simulada (cuenta semanal).",
        )
        fig.tight_layout(rect=(0, 0, 1, 0.84))
        return _guardar(fig, archivo)


def todas(resultado: Resultado, carpeta: Path) -> list[Path]:
    """Las seis figuras de los métodos nuevos (la de la sensibilidad horaria, si se calculó)."""
    return [
        abanico(resultado, carpeta / "abanico.png"),
        calibracion(resultado, carpeta / "calibracion.png"),
        costo_turnos(resultado, carpeta / "costo_turnos.png"),
        cola_horaria(resultado, carpeta / "cola_horaria.png"),
        *(
            [sensibilidad_horaria(resultado, carpeta / "sensibilidad_horaria.png")]
            if resultado.sensibilidad_horaria
            else []
        ),
        decidir_cuando(resultado, carpeta / "decidir_cuando.png"),
    ]
