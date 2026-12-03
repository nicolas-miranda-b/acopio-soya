"""Figuras del reporte (matplotlib, PNG en ``docs/img/``).

Paleta: tintas y grilla neutras, azul/naranja/aguamarina para identidad (validadas contra
daltonismo), rojo de alerta solo para «sobre la capacidad» y «sin atender», rampa azul para la
lluvia y rampa naranja para la congestión. Una sola escala vertical por gráfico.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any

import matplotlib as mpl
import numpy as np
from matplotlib.colors import BoundaryNorm, LinearSegmentedColormap
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle
from matplotlib.ticker import FuncFormatter, MultipleLocator
from matplotlib.typing import RcKeyType

from acopio.config import RENDIMIENTO_BASE_T_HA
from acopio.formato import num, pct
from acopio.pipeline import Resultado
from acopio.red import NOMBRES_PLAN, costo, uso
from acopio.simulacion import respuesta

TINTA = "#191919"
TINTA_2 = "#666666"
GRILLA = "#e7e7e7"
EJE = "#c2c2c2"
SUPERFICIE = "#ffffff"
GRIS_PUNTOS = "#a3a3a3"
COLOR_MODELO = {"lineal": "#257de0", "cuadratico": "#f47230", "tramos": "#00b894"}
COLOR_ESCENARIO = {"seco": "#f47230", "normal": "#00b894", "lluvioso": "#257de0"}
DENTRO = "#257de0"
SOBRE = "#dc3c3d"
AZULES = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
NARANJAS = ["#fff4ec", "#fdd9c0", "#f9b48a", "#f47230", "#c9551b", "#8f3a10"]
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
TITULO_ESCENARIO = {"seco": "Seco", "normal": "Normal", "lluvioso": "Lluvioso"}
#: Los planes en el orden fijo de la paleta de identidad.
COLOR_PLAN = {"habitual": "#257de0", "robusto": "#f47230", "perfecto": "#00b894"}
TITULO_PLAN = {
    "habitual": "Habitual: todo a la planta, sin contratar nada",
    "robusto": "Robusto: lo contratado antes de la cosecha",
    "perfecto": "Perfecto: contratado sabiendo el año",
}
#: Uso de la capacidad: segmentos apilados (orden validado contra daltonismo).
COLOR_USO = {
    "planta": "#257de0",
    "turnos": "#f47230",
    "terceros": "#00b894",
    "sin_atender": SOBRE,
}

ESTILO: dict[RcKeyType, Any] = {
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.edgecolor": EJE,
    "axes.labelcolor": TINTA_2,
    "axes.titlecolor": TINTA,
    "axes.titlesize": 10,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.linewidth": 0.8,
    "axes.facecolor": SUPERFICIE,
    "figure.facecolor": SUPERFICIE,
    "xtick.color": TINTA_2,
    "ytick.color": TINTA_2,
    "xtick.major.size": 0,
    "ytick.major.size": 0,
    "grid.color": GRILLA,
    "grid.linewidth": 0.8,
    "legend.frameon": False,
    "legend.fontsize": 8.5,
    "text.color": TINTA,
    "savefig.dpi": 150,
    "savefig.facecolor": SUPERFICIE,
}


def _fecha(d: date) -> str:
    return f"{d.day} {MESES[d.month - 1]}"


def _guardar(fig: Figure, archivo: Path) -> Path:
    """PNG sin metadatos variables, para que dos corridas den el mismo archivo."""
    archivo.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(archivo, bbox_inches="tight", pad_inches=0.15, metadata={"Software": None})
    return archivo


def _miles(valor: float, _pos: int | None = None) -> str:
    return num(valor)


def lluvia_campanas(resultado: Resultado, archivo: Path) -> Path:
    """Mapa de calor zona × campaña de la lluvia de noviembre a marzo."""
    zonas = [z.nombre for z in resultado.zonas]
    campanas = resultado.campanas
    matriz = np.array([[resultado.lluvia[z][c] for c in campanas] for z in zonas])
    with mpl.rc_context(ESTILO):
        fig = Figure(figsize=(10, 3.4))
        ax = fig.subplots()
        mapa = LinearSegmentedColormap.from_list("azules", AZULES)
        malla = ax.pcolormesh(
            np.arange(len(campanas) + 1),
            np.arange(len(zonas) + 1),
            matriz,
            cmap=mapa,
            vmin=300,
            vmax=1200,
            edgecolors=SUPERFICIE,
            linewidth=1.5,
        )
        ax.set_xticks(np.arange(len(campanas)) + 0.5, [str(c) for c in campanas], rotation=90)
        ax.set_yticks(np.arange(len(zonas)) + 0.5, zonas)
        ax.invert_yaxis()
        for spine in ax.spines.values():
            spine.set_visible(False)
        for nombre, campana in resultado.campanas_escenario.items():
            i = campanas.index(campana)
            ax.add_patch(
                Rectangle((i, 0), 1, len(zonas), fill=False, edgecolor=TINTA, linewidth=1.6)
            )
            ax.text(i + 0.5, -0.12, nombre, ha="center", va="bottom", fontsize=8.5, color=TINTA)
        barra = fig.colorbar(malla, ax=ax, pad=0.015, fraction=0.03)
        barra.set_label("mm de noviembre a marzo")
        barra.outline.set_visible(False)
        barra.ax.yaxis.set_major_formatter(FuncFormatter(_miles))
        ax.set_title("Lluvia de campaña por zona, 2002 a 2024 (NASA POWER, dato real)", pad=30)
        ax.set_xlabel("Campaña (la de 2024 es la de noviembre de 2023 a marzo de 2024)")
        return _guardar(fig, archivo)


def modelos(resultado: Resultado, archivo: Path) -> Path:
    """Ajuste de los tres modelos y su error dentro y fuera de muestra."""
    x = np.array([r.mm for r in resultado.historia], dtype=float)
    y = np.array([r.relativo for r in resultado.historia])
    malla = np.linspace(280, 1250, 300)
    with mpl.rc_context(ESTILO):
        fig = Figure(figsize=(11, 4.2))
        izq, der = fig.subplots(1, 2, gridspec_kw={"width_ratios": [1.7, 1], "wspace": 0.35})
        izq.grid(True)
        izq.scatter(x, y, s=20, color=GRIS_PUNTOS, edgecolors=SUPERFICIE, linewidths=0.6, zorder=2)
        verdad = [RENDIMIENTO_BASE_T_HA * respuesta(mm) for mm in malla]
        izq.plot(malla, verdad, color=TINTA, linewidth=1.2, linestyle=(0, (4, 3)), zorder=3)
        for nombre, v in resultado.validaciones.items():
            elegido = v is resultado.elegido
            izq.plot(
                malla,
                v.modelo.predecir(malla / 1000),
                color=COLOR_MODELO[nombre],
                linewidth=2.6 if elegido else 2,
                solid_capstyle="round",
                zorder=5 if elegido else 4,
            )
        izq.set_xlim(280, 1250)
        izq.set_ylim(0.8, 4.0)
        izq.set_xlabel("Lluvia de noviembre a marzo (mm)")
        izq.set_ylabel("Rendimiento relativo a la región (t/ha)")
        izq.xaxis.set_major_formatter(FuncFormatter(_miles))
        izq.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: num(v, 1)))
        izq.set_title("Rendimiento según la lluvia: los tres modelos")
        leyenda = [
            Line2D(
                [],
                [],
                color=COLOR_MODELO[n],
                linewidth=2,
                label=f"{v.modelo.titulo}{' (elegido)' if v is resultado.elegido else ''}",
            )
            for n, v in resultado.validaciones.items()
        ]
        leyenda += [
            Line2D(
                [],
                [],
                color=TINTA,
                linewidth=1.2,
                linestyle=(0, (4, 3)),
                label="Respuesta con que se simuló",
            ),
            Line2D(
                [],
                [],
                marker="o",
                color=GRIS_PUNTOS,
                linestyle="",
                markersize=5,
                label="Zona × campaña (simulado)",
            ),
        ]
        izq.legend(handles=leyenda, loc="upper left", ncol=2)

        nombres = list(resultado.validaciones)
        posiciones = np.arange(len(nombres))[::-1]
        der.grid(True, axis="x")
        for pos, nombre in zip(posiciones, nombres, strict=True):
            v = resultado.validaciones[nombre]
            der.barh(pos, v.mae_fuera, height=0.3, color=COLOR_MODELO[nombre], zorder=2)
            der.errorbar(
                v.mae_fuera,
                pos,
                xerr=v.error_estandar,
                color=TINTA,
                capsize=3,
                linewidth=1,
                zorder=3,
            )
            der.scatter(
                v.mae_dentro,
                pos,
                marker="D",
                s=26,
                color=TINTA,
                edgecolors=SUPERFICIE,
                linewidths=1,
                zorder=4,
            )
            der.text(
                v.mae_fuera + v.error_estandar + 0.01,
                pos,
                f"{num(v.mae_fuera, 3)} · R² {num(v.r2_fuera, 2)}",
                va="center",
                fontsize=8.5,
                color=TINTA,
            )
        der.set_yticks(posiciones, [resultado.validaciones[n].modelo.titulo for n in nombres])
        der.set_xlim(0, max(v.mae_fuera for v in resultado.validaciones.values()) * 1.6)
        der.xaxis.set_major_formatter(FuncFormatter(lambda v, _p: num(v, 2)))
        der.set_xlabel("Error medio absoluto (t/ha)")
        der.set_title("Error dejando cada campaña fuera")
        der.legend(
            handles=[
                Patch(color=GRIS_PUNTOS, label="Fuera de muestra (±1 error estándar)"),
                Line2D(
                    [],
                    [],
                    marker="D",
                    color=TINTA,
                    linestyle="",
                    markersize=5,
                    label="Dentro de muestra",
                ),
            ],
            loc="upper center",
            bbox_to_anchor=(0.45, -0.16),
        )
        return _guardar(fig, archivo)


def llegadas(resultado: Resultado, archivo: Path) -> Path:
    """Llegadas semanales contra la capacidad y la cola, en los tres escenarios."""
    planta = resultado.planta
    tope = max(float(e.cola.llegadas.max()) for e in resultado.escenarios.values()) * 1.12
    with mpl.rc_context(ESTILO):
        fig = Figure(figsize=(12, 4))
        ejes = fig.subplots(1, 3, sharey=True)
        for ax, (nombre, e) in zip(ejes, resultado.escenarios.items(), strict=True):
            cola = e.cola
            semanas = np.arange(len(cola.llegadas))
            colores = [SOBRE if s else DENTRO for s in cola.sobre_capacidad]
            ax.grid(True, axis="y")
            ax.bar(semanas, cola.llegadas, width=0.72, color=colores, zorder=2)
            ax.axhline(
                cola.capacidad_semana, color=TINTA_2, linewidth=1.2, linestyle=(0, (5, 3)), zorder=3
            )
            con_cola = [int(i) for i in np.flatnonzero(cola.cola > 0)]
            ax.plot(
                semanas,
                cola.cola,
                color=TINTA,
                linewidth=2,
                marker="o",
                markersize=4.5,
                markevery=con_cola,
                markeredgecolor=SUPERFICIE,
                markeredgewidth=1,
                zorder=4,
            )
            fechas = [planta.primera_semana + timedelta(weeks=int(s)) for s in semanas]
            ax.set_xticks(semanas[::2], [_fecha(f) for f in fechas[::2]])
            ax.set_ylim(0, tope)
            ax.yaxis.set_major_formatter(FuncFormatter(_miles))
            dias = f"peor cola {num(cola.dias_cola, 1)} días" if cola.cola_max else "sin cola"
            ax.set_title(f"{TITULO_ESCENARIO[nombre]} · campaña {e.campana}", pad=20)
            subtitulo = ax.text(
                0,
                1.03,
                f"{num(e.acopio_total / 1000)} mil t · {cola.semanas_sobre} sem. "
                f"sobre la capacidad · {dias}",
                transform=ax.transAxes,
                fontsize=8.5,
                color=TINTA_2,
            )
            subtitulo.set_in_layout(False)
        ejes[0].set_ylabel("Toneladas por semana")
        fig.legend(
            handles=[
                Patch(color=DENTRO, label="Llega dentro de la capacidad"),
                Patch(color=SOBRE, label="Llega más de lo que se recibe"),
                Line2D(
                    [],
                    [],
                    color=TINTA_2,
                    linewidth=1.2,
                    linestyle=(0, (5, 3)),
                    label=f"Capacidad: {num(planta.capacidad_semana)} t/semana",
                ),
                Line2D(
                    [],
                    [],
                    color=TINTA,
                    linewidth=2,
                    marker="o",
                    markersize=4,
                    label="Cola al cierre de la semana",
                ),
            ],
            loc="lower center",
            ncol=4,
            bbox_to_anchor=(0.5, -0.06),
        )
        fig.suptitle(
            "Llegada de soya a la planta por semana (planta simulada de "
            f"{num(planta.recepcion_t_dia)} t/día, {planta.dias_semana} días)",
            x=0.06,
            ha="left",
            fontweight="bold",
            fontsize=10.5,
        )
        fig.tight_layout(rect=(0, 0.04, 1, 1))
        return _guardar(fig, archivo)


def sensibilidad(resultado: Resultado, archivo: Path, limite_dias: float = 2.0) -> Path:
    """Semanas sobre la capacidad según lluvia y capacidad de recepción."""
    filas = resultado.sensibilidad
    lluvias = sorted({f.lluvia_pct for f in filas})
    capacidades = sorted({f.capacidad_t_dia for f in filas})
    maximo = max(f.semanas_sobre for f in filas)
    mapa = LinearSegmentedColormap.from_list("naranjas", NARANJAS, N=maximo + 1)
    norma = BoundaryNorm(np.arange(-0.5, maximo + 1.5), mapa.N)
    planta = resultado.planta
    paso_c = capacidades[1] - capacidades[0]
    paso_l = lluvias[1] - lluvias[0]
    with mpl.rc_context(ESTILO):
        fig = Figure(figsize=(12, 4.2))
        ejes = fig.subplots(1, 3, sharey=True)
        for ax, nombre in zip(ejes, resultado.escenarios, strict=True):
            semanas = np.zeros((len(lluvias), len(capacidades)))
            dias = np.zeros_like(semanas)
            for f in filas:
                if f.escenario == nombre:
                    i, j = lluvias.index(f.lluvia_pct), capacidades.index(f.capacidad_t_dia)
                    semanas[i, j] = f.semanas_sobre
                    dias[i, j] = f.dias_cola
            bordes_c = np.r_[np.array(capacidades) - paso_c / 2, capacidades[-1] + paso_c / 2]
            bordes_l = np.r_[np.array(lluvias) - paso_l / 2, lluvias[-1] + paso_l / 2]
            malla = ax.pcolormesh(
                bordes_c,
                bordes_l,
                semanas,
                cmap=mapa,
                norm=norma,
                edgecolors=SUPERFICIE,
                linewidth=0.4,
            )
            ax.contour(
                capacidades, lluvias, dias, levels=[limite_dias], colors=TINTA, linewidths=1.4
            )
            ax.scatter(
                [planta.recepcion_t_dia],
                [0],
                s=60,
                facecolors="none",
                edgecolors=TINTA,
                linewidths=1.6,
                zorder=5,
            )
            ax.set_title(
                f"{TITULO_ESCENARIO[nombre]} · campaña {resultado.escenarios[nombre].campana}"
            )
            ax.set_xlabel("Capacidad de recepción (t/día)")
            ax.xaxis.set_major_formatter(FuncFormatter(_miles))
            ax.set_xticks([3000, 6000, 9000, 12000])
            for spine in ax.spines.values():
                spine.set_visible(False)
        ejes[0].set_ylabel("Lluvia respecto de la campaña (%)")
        ejes[0].set_yticks([-40, -20, 0, 20, 40], [pct(v) for v in (-40, -20, 0, 20, 40)])
        barra = fig.colorbar(malla, ax=ejes, pad=0.015, fraction=0.025, ticks=range(0, maximo + 1))
        barra.set_label("Semanas en que llega más de lo que se recibe")
        barra.outline.set_visible(False)
        fig.legend(
            handles=[
                Line2D(
                    [],
                    [],
                    color=TINTA,
                    linewidth=1.4,
                    label=f"Límite de {num(limite_dias)} días de cola (a la derecha, menos)",
                ),
                Line2D(
                    [],
                    [],
                    marker="o",
                    color=TINTA,
                    markerfacecolor="none",
                    linestyle="",
                    markersize=7,
                    label="Planta simulada, lluvia de la campaña",
                ),
            ],
            loc="lower left",
            ncol=2,
            bbox_to_anchor=(0.06, -0.08),
        )
        fig.suptitle(
            "Sensibilidad: lluvia × capacidad de recepción",
            x=0.06,
            ha="left",
            fontweight="bold",
            fontsize=10.5,
        )
        return _guardar(fig, archivo)


def produccion_lluvia(resultado: Resultado, archivo: Path) -> Path:
    """Acopio de la campaña según cuánto cambia la lluvia, por escenario."""
    filas = [
        f for f in resultado.sensibilidad if f.capacidad_t_dia == resultado.planta.recepcion_t_dia
    ]
    with mpl.rc_context(ESTILO):
        fig = Figure(figsize=(7.5, 4))
        ax = fig.subplots()
        ax.grid(True)
        ax.axvline(0, color=EJE, linewidth=0.8)
        for nombre, e in resultado.escenarios.items():
            puntos = sorted((f.lluvia_pct, f.acopio_t) for f in filas if f.escenario == nombre)
            xs = [p[0] for p in puntos]
            ys = [p[1] / 1000 for p in puntos]
            ax.plot(xs, ys, color=COLOR_ESCENARIO[nombre], linewidth=2, solid_capstyle="round")
            ax.scatter(
                [0],
                [e.acopio_total / 1000],
                s=36,
                color=COLOR_ESCENARIO[nombre],
                edgecolors=SUPERFICIE,
                linewidths=1.5,
                zorder=4,
            )
            ax.text(
                xs[-1] + 1.5,
                ys[-1],
                f"{TITULO_ESCENARIO[nombre]} ({e.campana})",
                va="center",
                fontsize=8.5,
                color=TINTA,
            )
        ax.set_xlim(-42, 58)
        ax.set_xticks([-40, -20, 0, 20, 40], [pct(v) for v in (-40, -20, 0, 20, 40)])
        ax.set_xlabel("Lluvia respecto de la campaña")
        ax.set_ylabel("Soya que llega a la planta (miles de t)")
        ax.yaxis.set_major_formatter(FuncFormatter(_miles))
        ax.legend(
            handles=[
                Line2D(
                    [],
                    [],
                    color=COLOR_ESCENARIO[n],
                    linewidth=2,
                    label=f"{TITULO_ESCENARIO[n]} ({e.campana})",
                )
                for n, e in resultado.escenarios.items()
            ],
            loc="lower right",
        )
        ax.set_title("Acopio según la lluvia (modelo elegido)")
        return _guardar(fig, archivo)


def _rotular_barras(ax: Any, xs: Any, alturas: Any, textos: list[str], tope: float) -> None:
    for x, alto, texto in zip(xs, alturas, textos, strict=True):
        ax.text(x, alto + tope * 0.015, texto, ha="center", va="bottom", fontsize=7.5, color=TINTA)


def planes(resultado: Resultado, archivo: Path) -> Path:
    """Costo y soya sin atender de los tres planes en cada escenario."""
    r = resultado.red_calculada
    escenarios = list(r.campanas_escenario)
    ancho = 0.26
    centros = np.arange(len(escenarios), dtype=float)
    with mpl.rc_context(ESTILO):
        fig = Figure(figsize=(12, 4.4))
        izq, der = fig.subplots(1, 2)
        costos = {p: [r.costo(p, n).total / 1e6 for n in escenarios] for p in NOMBRES_PLAN}
        perdido = {p: [r.planes[p][n].total_sin_atender for n in escenarios] for p in NOMBRES_PLAN}
        tope_costo = max(max(v) for v in costos.values()) * 1.12
        tope_t = max(max(max(v) for v in perdido.values()) * 1.15, 1.0)
        for i, plan in enumerate(NOMBRES_PLAN):
            xs = centros + (i - 1) * (ancho + 0.02)
            izq.bar(xs, costos[plan], width=ancho, color=COLOR_PLAN[plan], zorder=2)
            _rotular_barras(izq, xs, costos[plan], [num(v, 2) for v in costos[plan]], tope_costo)
            der.bar(xs, perdido[plan], width=ancho, color=COLOR_PLAN[plan], zorder=2)
            _rotular_barras(der, xs, perdido[plan], [num(v) for v in perdido[plan]], tope_t)
        etiquetas = [f"{TITULO_ESCENARIO[n]} ({r.campanas_escenario[n]})" for n in escenarios]
        for ax in (izq, der):
            ax.grid(True, axis="y")
            ax.set_xticks(centros, etiquetas)
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: num(v)))
        izq.set_ylim(0, tope_costo)
        izq.yaxis.set_major_locator(MultipleLocator(2))
        izq.set_ylabel("Millones de Bs por campaña")
        izq.set_title("Costo de la campaña: flete, tarifas, silo, turnos y penalidad")
        der.set_ylim(0, tope_t)
        der.set_ylabel("Toneladas por campaña")
        der.set_title("Soya sin atender (se va a la competencia)")
        esperado = " · ".join(f"{p} {num(r.esperado(p) / 1e6, 2)}" for p in NOMBRES_PLAN)
        fig.legend(
            handles=[Patch(color=COLOR_PLAN[p], label=TITULO_PLAN[p]) for p in NOMBRES_PLAN],
            loc="lower center",
            ncol=3,
            bbox_to_anchor=(0.5, -0.08),
        )
        revisado = resultado.horaria is not None and resultado.horaria.elegida != (
            resultado.horaria.caso
        )
        fig.suptitle(
            "Los tres planes de la cuenta semanal en cada escenario: el robusto es el programa "
            f"de {num(float(r.robusto.turnos.sum()))} turnos, antes de la revisión hora por hora"
            if revisado
            else "Los tres planes en cada escenario (red de acopio simulada)",
            x=0.015,
            y=0.995,
            ha="left",
            fontweight="bold",
            fontsize=10.5,
        )
        fig.text(
            0.015,
            0.935,
            f"Costo promedio en las {len(r.historia)} campañas, en millones de Bs: {esperado} "
            "(lo contratado se decide sobre esas campañas)",
            ha="left",
            va="top",
            fontsize=8.5,
            color=TINTA_2,
        )
        fig.tight_layout(rect=(0, 0.04, 1, 0.9))
        return _guardar(fig, archivo)


def uso_capacidad(resultado: Resultado, archivo: Path) -> Path:
    """Semana a semana: dónde se recibe la soya con lo que se recomienda contratar.

    Dibuja el plan de la regla que eligió la revisión hora por hora (``horaria.planes_elegida``)
    en los tres escenarios; si la revisión no cambió la regla o no está, el robusto del caso. Es
    la cuenta semanal del plan: la fila dentro de la semana no se ve aquí.
    """
    r = resultado.red_calculada
    planta = resultado.planta
    escenarios = list(r.campanas_escenario)
    h = resultado.horaria
    revisado = (
        h is not None
        and h.elegida != h.caso
        and resultado.red_revisada is not None
        and all(c in h.planes_elegida for c in r.campanas_escenario.values())
    )
    if revisado and h is not None and resultado.red_revisada is not None:
        red = resultado.red_revisada
        planes = {n: h.planes_elegida[c] for n, c in r.campanas_escenario.items()}
        regla = h.regla(h.elegida)
        silo, turnos = float(regla.silo.sum()), float(regla.turnos.sum())
    else:
        red = r.red
        planes = {n: r.planes["robusto"][n] for n in escenarios}
        silo, turnos = float(r.robusto.silo.sum()), float(r.robusto.turnos.sum())
    columnas = {n: uso(planes[n], red) for n in escenarios}
    base = red.destinos[red.turnos_en].capacidad_semana
    tope = (
        max(
            float((c["planta_t"] + c["terceros_t"] + c["sin_atender_t"]).max())
            for c in columnas.values()
        )
        * 1.14
    )
    hay_silo = any(float(c["silo_t"].max()) > 0.5 for c in columnas.values())
    with mpl.rc_context(ESTILO):
        fig = Figure(figsize=(12, 4.3))
        ejes = fig.subplots(1, 3, sharey=True)
        for ax, nombre in zip(ejes, escenarios, strict=True):
            c = columnas[nombre]
            semanas = np.arange(len(c["planta_t"]))
            en_base = np.minimum(c["planta_t"], base)
            con_turnos = c["planta_t"] - en_base
            ax.grid(True, axis="y")
            abajo = np.zeros_like(en_base)
            for valores, clave in (
                (en_base, "planta"),
                (con_turnos, "turnos"),
                (c["terceros_t"], "terceros"),
                (c["sin_atender_t"], "sin_atender"),
            ):
                ax.bar(
                    semanas,
                    valores,
                    bottom=abajo,
                    width=0.72,
                    color=COLOR_USO[clave],
                    edgecolor=SUPERFICIE,
                    linewidth=0.8,
                    zorder=2,
                )
                abajo = abajo + valores
            ax.axhline(base, color=TINTA_2, linewidth=1.2, linestyle=(0, (5, 3)), zorder=3)
            con_cola = [int(i) for i in np.flatnonzero(c["cola_t"] > 0.5)]
            ax.plot(
                semanas,
                c["cola_t"],
                color=TINTA,
                linewidth=2,
                marker="o",
                markersize=4.5,
                markevery=con_cola,
                markeredgecolor=SUPERFICIE,
                markeredgewidth=1,
                zorder=4,
            )
            if hay_silo:
                ax.plot(
                    semanas,
                    c["silo_t"],
                    color=TINTA,
                    linewidth=1.4,
                    linestyle=(0, (1, 2)),
                    zorder=4,
                )
            fechas = [planta.primera_semana + timedelta(weeks=int(s)) for s in semanas]
            ax.set_xticks(semanas[::2], [_fecha(f) for f in fechas[::2]])
            ax.set_ylim(0, tope)
            ax.yaxis.set_major_formatter(FuncFormatter(_miles))
            p = planes[nombre]
            ax.set_title(
                f"{TITULO_ESCENARIO[nombre]} · campaña {r.campanas_escenario[nombre]}", pad=20
            )
            subtitulo = ax.text(
                0,
                1.03,
                f"Bs {num(costo(p, red).total / 1e6, 1)} millones · "
                f"{num(float(c['terceros_t'].sum()))} t a terceros · "
                f"{num(p.total_sin_atender)} t sin atender",
                transform=ax.transAxes,
                fontsize=8.5,
                color=TINTA_2,
            )
            subtitulo.set_in_layout(False)
        ejes[0].set_ylabel("Toneladas por semana")
        manijas: list[Any] = [
            Patch(color=COLOR_USO["planta"], label="Planta, turnos de siempre"),
            Patch(color=COLOR_USO["turnos"], label="Planta, turnos extra"),
            Patch(color=COLOR_USO["terceros"], label="Acopio de terceros"),
            Patch(color=COLOR_USO["sin_atender"], label="Sin atender"),
            Line2D(
                [],
                [],
                color=TINTA_2,
                linewidth=1.2,
                linestyle=(0, (5, 3)),
                label=f"Capacidad de la planta: {num(base)} t/semana",
            ),
            Line2D(
                [],
                [],
                color=TINTA,
                linewidth=2,
                marker="o",
                markersize=4,
                label="Cola al cierre de la semana",
            ),
        ]
        if hay_silo:
            manijas.append(
                Line2D(
                    [], [], color=TINTA, linewidth=1.4, linestyle=(0, (1, 2)), label="En silo bolsa"
                )
            )
        fig.legend(handles=manijas, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.11))
        contratado = f"{num(turnos)} turnos extra" + (
            f" y {num(silo)} t de silo bolsa" if silo else ", sin silo bolsa"
        )
        base_planta = red.destinos[red.turnos_en].capacidad_semana
        se_usan = {
            n: float((columnas[n]["planta_t"] - base_planta).max()) > 0.5 for n in escenarios
        }
        usan = [f"el {TITULO_ESCENARIO[n].lower()}" for n in escenarios if se_usan[n]]
        sobran = [f"el {TITULO_ESCENARIO[n].lower()}" for n in escenarios if not se_usan[n]]
        if not usan:
            lectura = "en ninguno de los tres años hacen falta"
        elif not sobran:
            lectura = "se usan en los tres años"
        else:
            lectura = (
                f"se usan en {' y en '.join(usan)}; en {' y en '.join(sobran)} quedan sin usar"
            )
        fig.suptitle(
            (
                f"Los {num(turnos)} turnos recomendados, semana a semana: {lectura}"
                if revisado
                else f"El plan robusto, semana a semana: los turnos {lectura}"
            ),
            x=0.06,
            y=0.995,
            ha="left",
            fontweight="bold",
            fontsize=10.5,
        )
        fig.text(
            0.06,
            0.935,
            f"Cuenta semanal del plan con {contratado}"
            + (
                f" (cola tolerada de {'medio' if h.elegida == 0.5 else num(h.elegida, 1)} día "
                "al cierre de la semana). La fila dentro de la semana no se ve aquí."
                if revisado and h is not None
                else "."
            ),
            ha="left",
            va="top",
            fontsize=8.5,
            color=TINTA_2,
        )
        fig.tight_layout(rect=(0, 0.07, 1, 0.92))
        return _guardar(fig, archivo)


def todas(resultado: Resultado, carpeta: Path) -> list[Path]:
    """Dibuja las siete figuras de siempre y las seis de los métodos nuevos (``galeria``)."""
    from acopio import galeria  # importa este módulo: se carga recién aquí

    return [
        lluvia_campanas(resultado, carpeta / "lluvia_campanas.png"),
        modelos(resultado, carpeta / "modelos.png"),
        llegadas(resultado, carpeta / "llegadas.png"),
        sensibilidad(resultado, carpeta / "sensibilidad.png"),
        produccion_lluvia(resultado, carpeta / "produccion_lluvia.png"),
        planes(resultado, carpeta / "planes.png"),
        uso_capacidad(resultado, carpeta / "uso_capacidad.png"),
        *galeria.todas(resultado, carpeta),
    ]
