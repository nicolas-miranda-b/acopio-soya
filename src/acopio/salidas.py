"""Archivos de ``outputs/``: tablas CSV y ``resumen.json``.

* ``campanas.csv``: cada zona en cada campaña (lluvia real, rendimiento simulado, acopio) y la
  predicción fuera de muestra de cada modelo;
* ``validacion.csv``: los tres modelos, con error dentro y fuera de muestra;
* ``validacion_por_campana.csv``: error de cada modelo en cada campaña dejada fuera;
* ``semanas_<escenario>.csv``: llegadas, recibido y cola, semana a semana;
* ``sensibilidad.csv``: la grilla lluvia × capacidad de cada escenario;
* ``resumen.json``: las cifras que citan el README y el reporte;
* la red de acopio (``red.py``): ``red_planes.csv`` (plan × escenario: costo y sin atender),
  ``red_semanas.csv`` (uso de la capacidad semana a semana), ``red_zonas.csv`` (distancias, flete
  y penalidad), ``red_campanas.csv`` (los planes en las 23 campañas), ``red_fuera.csv`` (cada
  campaña decidida sin ella y operada con su cosecha simulada), ``red_sensibilidad.csv`` (la
  decisión con otros supuestos) y ``red.json`` (todo junto);
* lo nuevo: ``pronostico_probabilistico.csv`` (cuantiles del acopio de cada campaña dejada fuera,
  en cada momento), ``calibracion.csv`` (CRPS, habilidad y cobertura por momento),
  ``red_turnos.csv`` (costo según los turnos reservados), ``red_enero.csv`` (decidir en octubre o
  en enero, fuera de muestra), ``camiones.csv`` (las reglas revisadas hora por hora, dentro y
  fuera de muestra), ``camiones_fila.csv`` (la fila hora por hora del año normal) y
  ``camiones_sensibilidad.csv`` (la regla que elige la simulación y lo que vale la recomendada
  frente al programa semanal con otros supuestos de llegada horaria).
"""

from __future__ import annotations

import csv
import json
from datetime import timedelta
from pathlib import Path
from typing import Any

import numpy as np

from acopio.config import DIAS_COLA_OBJETIVO, RENDIMIENTO_BASE_T_HA, SEMILLA_ACOPIO
from acopio.modelos import PorTramos
from acopio.pipeline import Resultado
from acopio.probabilistico import INTERVALOS, NIVELES
from acopio.pronostico import Escenario
from acopio.red import NOMBRES_PLAN, capacidad, costo, resumen_red, uso
from acopio.simulacion import CAIDA_HUMEDA_MM, CAIDA_SECA_MM, QUIEBRE_HUMEDO_MM, QUIEBRE_SECO_MM
from acopio.web import cifras_pagina, exportar_web, extremos_pagina, resumen_nuevo

AVISO = (
    "La lluvia es real (NASA POWER, PRECTOTCORR). Las superficies, los rendimientos, la "
    "participación de la planta y su capacidad son simulados."
)


def _csv(archivo: Path, columnas: list[str], filas: list[list[Any]]) -> None:
    archivo.parent.mkdir(parents=True, exist_ok=True)
    with archivo.open("w", encoding="utf-8", newline="") as salida:
        escritor = csv.writer(salida, lineterminator="\n")
        escritor.writerow(columnas)
        escritor.writerows(filas)


def _clave(dias: float) -> str:
    return f"{dias:g}"


def escribir_campanas(resultado: Resultado, archivo: Path) -> None:
    factores = {z.nombre: z for z in resultado.zonas}
    modelos = list(resultado.validaciones)
    filas = []
    for i, r in enumerate(resultado.historia):
        zona = factores[r.zona]
        produccion = zona.ha * r.t_ha
        filas.append(
            [
                r.zona,
                r.campana,
                r.mm,
                f"{r.t_ha:.2f}",
                f"{r.relativo:.3f}",
                round(produccion),
                round(produccion * resultado.planta.participacion),
                *(f"{resultado.validaciones[m].predicciones_fuera[i]:.3f}" for m in modelos),
            ]
        )
    _csv(
        archivo,
        [
            "zona",
            "campana",
            "lluvia_nov_mar_mm",
            "rendimiento_t_ha",
            "rendimiento_relativo_t_ha",
            "produccion_t",
            "acopio_t",
            *(f"pred_fuera_{m}_t_ha" for m in modelos),
        ],
        filas,
    )


def escribir_validacion(resultado: Resultado, archivo: Path, por_campana: Path) -> None:
    filas = []
    for nombre, v in resultado.validaciones.items():
        parametros = "; ".join(f"{k}={p:.4f}" for k, p in v.modelo.parametros().items())
        filas.append(
            [
                nombre,
                v.modelo.n_parametros,
                parametros,
                f"{v.mae_dentro:.4f}",
                f"{v.r2_dentro:.4f}",
                f"{v.mae_fuera:.4f}",
                f"{v.r2_fuera:.4f}",
                f"{v.error_estandar:.4f}",
                int(v is resultado.elegido),
            ]
        )
    _csv(
        archivo,
        [
            "modelo",
            "n_parametros",
            "parametros",
            "mae_dentro_t_ha",
            "r2_dentro",
            "mae_fuera_t_ha",
            "r2_fuera",
            "error_estandar_mae_fuera",
            "elegido",
        ],
        filas,
    )
    _csv(
        por_campana,
        ["modelo", "campana_fuera", "mae_t_ha"],
        [
            [nombre, campana, f"{error:.4f}"]
            for nombre, v in resultado.validaciones.items()
            for campana, error in v.mae_por_campana.items()
        ],
    )


def escribir_semanas(resultado: Resultado, escenario: Escenario, archivo: Path) -> None:
    cola = escenario.cola
    camiones = cola.camiones_dia(resultado.planta.camion_t)
    inicio = resultado.planta.primera_semana
    filas = []
    for s in range(len(cola.llegadas)):
        filas.append(
            [
                s + 1,
                (inicio + timedelta(weeks=s)).isoformat(),
                round(float(cola.llegadas[s])),
                round(float(cola.recibido[s])),
                round(float(cola.cola[s])),
                int(cola.sobre_capacidad[s]),
                f"{camiones[s]:.1f}",
                *(round(float(escenario.llegadas_zona[z.nombre][s])) for z in resultado.zonas),
            ]
        )
    _csv(
        archivo,
        [
            "semana",
            "inicio",
            "llegada_t",
            "recibido_t",
            "cola_t",
            "sobre_capacidad",
            "camiones_dia",
            *(f"llegada_{z.clave}_t" for z in resultado.zonas),
        ],
        filas,
    )


def escribir_sensibilidad(resultado: Resultado, archivo: Path) -> None:
    _csv(
        archivo,
        [
            "escenario",
            "campana",
            "lluvia_pct",
            "capacidad_t_dia",
            "acopio_t",
            "semanas_sobre_capacidad",
            "cola_max_t",
            "dias_cola",
            "cola_final_t",
            "camiones_dia_pico",
        ],
        [
            [
                f.escenario,
                f.campana,
                f"{f.lluvia_pct:g}",
                f"{f.capacidad_t_dia:g}",
                round(f.acopio_t),
                f.semanas_sobre,
                round(f.cola_max_t),
                f"{f.dias_cola:.2f}",
                round(f.cola_final_t),
                f"{f.camiones_dia_pico:.1f}",
            ]
            for f in resultado.sensibilidad
        ],
    )


def resumen_escenario(resultado: Resultado, e: Escenario) -> dict[str, Any]:
    cola = e.cola
    pico = cola.semana_pico
    return {
        "campana": e.campana,
        "lluvia_total_mm": round(resultado.lluvia_total(e.campana)),
        "lluvia_media_mm": round(resultado.lluvia_total(e.campana) / len(resultado.zonas)),
        "lluvia_mm": {zona: round(mm) for zona, mm in e.lluvia_mm.items()},
        "rendimiento_t_ha": {zona: round(t, 2) for zona, t in e.rendimiento_t_ha.items()},
        "acopio_t": {zona: round(t) for zona, t in e.acopio_t.items()},
        "produccion_total_t": round(e.produccion_total),
        "acopio_total_t": round(e.acopio_total),
        "semana_pico": (resultado.planta.primera_semana + timedelta(weeks=pico)).isoformat(),
        "llegada_pico_t": round(float(cola.llegadas[pico])),
        "camiones_dia_pico": round(float(cola.camiones_dia(resultado.planta.camion_t)[pico]), 1),
        "semanas_sobre_capacidad": cola.semanas_sobre,
        "semanas_con_cola": cola.semanas_con_cola,
        "cola_max_t": round(cola.cola_max),
        "dias_cola": round(cola.dias_cola, 2),
        "cola_final_t": round(cola.cola_final),
    }


def resumen(resultado: Resultado) -> dict[str, Any]:
    """Las cifras del proyecto, redondeadas para leer."""
    planta = resultado.planta
    elegido = resultado.elegido
    tramos = resultado.validaciones["tramos"].modelo
    if not isinstance(tramos, PorTramos):
        raise TypeError("el modelo 'tramos' tiene que ser PorTramos")
    cuadratico = resultado.validaciones["cuadratico"]
    mejores = sum(
        1
        for c in resultado.campanas
        if resultado.validaciones["tramos"].mae_por_campana[c] < cuadratico.mae_por_campana[c]
    )
    base = planta.recepcion_t_dia
    sens_lluvia: dict[str, dict[str, int]] = {}
    sens_capacidad: dict[str, dict[str, float]] = {}
    for f in resultado.sensibilidad:
        if f.capacidad_t_dia == base:
            sens_lluvia.setdefault(f.escenario, {})[f"{f.lluvia_pct:g}"] = round(f.acopio_t)
        if f.lluvia_pct == 0:
            sens_capacidad.setdefault(f.escenario, {})[f"{f.capacidad_t_dia:g}"] = round(
                f.dias_cola, 2
            )
    web = exportar_web(resultado)
    extremos = extremos_pagina(web)
    return {
        "proyecto": "Pronóstico de acopio de soya",
        "aviso": AVISO,
        "semilla": SEMILLA_ACOPIO,
        "datos": {
            "fuente": resultado.fuente,
            "parametro": "PRECTOTCORR",
            "unidad": "mm/día (promedio diario del mes), multiplicado por los días del mes",
            "comunidad": "AG",
            "campanas": [resultado.campanas[0], resultado.campanas[-1]],
            "n_campanas": len(resultado.campanas),
            "n_filas": len(resultado.historia),
        },
        "zonas": [
            {
                "zona": z.nombre,
                "lat": z.lat,
                "lon": z.lon,
                "ha": z.ha,
                "factor": z.factor,
                "atraso_semanas": z.atraso,
            }
            for z in resultado.zonas
        ],
        "planta": {
            "participacion": planta.participacion,
            "recepcion_t_dia": planta.recepcion_t_dia,
            "dias_semana": planta.dias_semana,
            "capacidad_semana_t": planta.capacidad_semana,
            "camion_t": planta.camion_t,
            "primera_semana": planta.primera_semana.isoformat(),
            "lugar": planta.lugar,
            "lat": planta.lat,
            "lon": planta.lon,
        },
        "modelos": {
            nombre: {
                "n_parametros": v.modelo.n_parametros,
                "parametros": {k: round(p, 4) for k, p in v.modelo.parametros().items()},
                "mae_dentro_t_ha": round(v.mae_dentro, 3),
                "r2_dentro": round(v.r2_dentro, 4),
                "mae_fuera_t_ha": round(v.mae_fuera, 3),
                "r2_fuera": round(v.r2_fuera, 4),
                "error_estandar_t_ha": round(v.error_estandar, 3),
            }
            for nombre, v in resultado.validaciones.items()
        },
        "modelo_elegido": {
            "modelo": elegido.nombre,
            "motivo": resultado.motivo,
            "campanas_tramos_mejor_que_cuadratico": mejores,
        },
        "respuesta_simulada_contra_estimada": {
            "quiebre_seco_mm": [QUIEBRE_SECO_MM, round(tramos.quiebre_seco * 1000)],
            "quiebre_humedo_mm": [QUIEBRE_HUMEDO_MM, round(tramos.quiebre_humedo * 1000)],
            "meseta_t_ha": [RENDIMIENTO_BASE_T_HA, round(tramos.nivel, 2)],
            "pendiente_seca_t_ha_cada_100_mm": [
                round(RENDIMIENTO_BASE_T_HA / CAIDA_SECA_MM * 100, 3),
                round(tramos.pendiente_seca / 10, 3),
            ],
            "pendiente_humeda_t_ha_cada_100_mm": [
                round(-RENDIMIENTO_BASE_T_HA / CAIDA_HUMEDA_MM * 100, 3),
                round(tramos.pendiente_humeda / 10, 3),
            ],
        },
        "escenarios": {
            nombre: resumen_escenario(resultado, e) for nombre, e in resultado.escenarios.items()
        },
        "capacidad_minima_t_dia": {
            nombre: {_clave(d): cap for d, cap in caps.items()}
            for nombre, caps in resultado.capacidad_minima.items()
        },
        "capacidad_minima_todos_t_dia": {
            _clave(d): max(caps[d] for caps in resultado.capacidad_minima.values())
            for d in DIAS_COLA_OBJETIVO
        },
        "sensibilidad": {
            "acopio_t_segun_lluvia_pct": sens_lluvia,
            "acopio_t_segun_lluvia_pct_regla": {
                nombre: {f"{pct:g}": round(t) for pct, t in serie.items()}
                for nombre, serie in resultado.acopio_regla.items()
            },
            "dias_cola_segun_capacidad_t_dia": sens_capacidad,
        },
        "pagina": {
            "modelo": "tramos",
            "nota": "Lo que muestra la demo web con el JSON de export-web: calcula con "
            "`modelo_tramos`, el modelo elegido.",
            "escenarios": {
                nombre: cifras_pagina(web, campana, modelo="tramos")
                for nombre, campana in extremos.items()
            },
            "escenarios_cuadratico": {
                nombre: cifras_pagina(web, campana) for nombre, campana in extremos.items()
            },
        },
        "red": resumen_red(resultado.red_calculada, planta.primera_semana, detalle=False),
        **resumen_nuevo(resultado, detalle=False),
    }


def escribir_red(resultado: Resultado, carpeta: Path) -> list[Path]:
    """Las tablas de la red de acopio y ``red.json``."""
    r = resultado.red_calculada
    red = r.red
    inicio = resultado.planta.primera_semana
    planes, semanas = [], []
    for nombre in r.campanas_escenario:
        for plan in NOMBRES_PLAN:
            p = r.planes[plan][nombre]
            c = costo(p, red)
            recibido = p.recibido.sum(axis=1)
            planes.append(
                [
                    nombre,
                    r.campanas_escenario[nombre],
                    plan,
                    round(c.total),
                    round(c.flete),
                    round(c.tarifas),
                    round(c.silo),
                    round(c.turnos),
                    round(c.penalidad),
                    *(round(float(t)) for t in recibido),
                    round(p.total_sin_atender),
                    round(float(p.silo_contratado.sum())),
                    f"{float(p.turnos.sum()):.2f}",
                ]
            )
            columnas = uso(p, red)
            cap = capacidad(p, red)
            for s in range(len(p.turnos)):
                semanas.append(
                    [
                        nombre,
                        plan,
                        s + 1,
                        (inicio + timedelta(weeks=s)).isoformat(),
                        *(round(float(columnas[k][s])) for k in columnas if k != "turnos"),
                        f"{float(p.turnos[s]):.2f}",
                        *(round(float(cap[d, s])) for d in range(len(red.destinos))),
                    ]
                )
    escritos = [carpeta / f"red_{n}.csv" for n in ("planes", "semanas", "zonas")]
    _csv(
        escritos[0],
        [
            "escenario",
            "campana",
            "plan",
            "costo_total_bs",
            "flete_bs",
            "tarifas_bs",
            "silo_bs",
            "turnos_bs",
            "penalidad_bs",
            *(f"recibido_{d.clave}_t" for d in red.destinos),
            "sin_atender_t",
            "silo_contratado_t",
            "turnos",
        ],
        planes,
    )
    claves = [k for k in uso(r.planes["habitual"]["normal"], red) if k != "turnos"]
    _csv(
        escritos[1],
        [
            "escenario",
            "plan",
            "semana",
            "inicio",
            *claves,
            "turnos",
            *(f"tope_{d.clave}_t" for d in red.destinos),
        ],
        semanas,
    )
    _csv(
        escritos[2],
        [
            "zona",
            "destino_habitual",
            *(f"km_{d.clave}" for d in red.destinos),
            *(f"flete_{d.clave}_bs_t" for d in red.destinos),
            "penalidad_bs_t",
            "silo_tope_t",
            "silo_robusto_t",
        ],
        [
            [
                z,
                red.destinos[red.habitual[i]].clave,
                *(f"{float(km):.1f}" for km in red.km[i]),
                *(f"{float(f):.2f}" for f in red.flete_bs_t[i]),
                f"{float(red.penalidad_bs_t[i]):.2f}",
                round(red.silo_tope_t),
                round(float(r.robusto.silo[i])),
            ]
            for i, z in enumerate(red.zonas)
        ],
    )
    planes_historia = list(r.historia[0].costo) if r.historia else []
    archivo = carpeta / "red_campanas.csv"
    _csv(
        archivo,
        [
            "campana",
            "tercil",
            "acopio_t",
            *(f"costo_{p}_bs" for p in planes_historia),
            *(f"sin_atender_{p}_t" for p in planes_historia),
        ],
        [
            [
                f.campana,
                f.tercil,
                round(f.acopio_t),
                *(round(f.costo[p]) for p in planes_historia),
                *(round(f.sin_atender[p]) for p in planes_historia),
            ]
            for f in r.historia
        ],
    )
    escritos.append(archivo)
    if r.fuera is not None:
        archivo = carpeta / "red_fuera.csv"
        _csv(
            archivo,
            [
                "campana",
                "acopio_t",
                "pronosticado_sin_la_campana_t",
                "silo_contratado_t",
                "turnos_contratados",
                *(f"costo_{p}_bs" for p in NOMBRES_PLAN),
                *(f"sin_atender_{p}_t" for p in NOMBRES_PLAN),
            ],
            [
                [
                    f.campana,
                    round(f.acopio_t),
                    round(f.pronosticado_t),
                    round(f.silo_t),
                    round(f.turnos),
                    *(round(f.costo[p]) for p in NOMBRES_PLAN),
                    *(round(f.sin_atender[p]) for p in NOMBRES_PLAN),
                ]
                for f in r.fuera.filas
            ],
        )
        escritos.append(archivo)
    archivo = carpeta / "red_sensibilidad.csv"
    _csv(
        archivo,
        [
            "supuesto",
            "valor",
            "valor_caso",
            "silo_robusto_t",
            "turnos_robusto",
            *(f"costo_promedio_{p}_bs" for p in NOMBRES_PLAN),
            *(f"sin_atender_promedio_{p}_t" for p in NOMBRES_PLAN),
            *(f"campanas_sin_atender_{p}" for p in NOMBRES_PLAN),
        ],
        [
            [
                v.campo,
                f"{v.valor:g}",
                f"{v.base:g}",
                round(v.silo_t),
                round(v.turnos),
                *(round(v.costo_esperado[p]) for p in NOMBRES_PLAN),
                *(round(v.sin_atender[p]) for p in NOMBRES_PLAN),
                *(v.campanas_cortas[p] for p in NOMBRES_PLAN),
            ]
            for v in r.variantes
        ],
    )
    escritos.append(archivo)
    archivo = carpeta / "red.json"
    archivo.write_text(
        json.dumps(resumen_red(r, inicio, detalle=True), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    escritos.append(archivo)
    return escritos


def escribir_todo(resultado: Resultado, carpeta: Path) -> list[Path]:
    """Escribe todas las salidas de ``build`` y devuelve las rutas."""
    carpeta.mkdir(parents=True, exist_ok=True)
    escritos = [
        carpeta / "campanas.csv",
        carpeta / "validacion.csv",
        carpeta / "validacion_por_campana.csv",
    ]
    escribir_campanas(resultado, escritos[0])
    escribir_validacion(resultado, escritos[1], escritos[2])
    for nombre, escenario in resultado.escenarios.items():
        archivo = carpeta / f"semanas_{nombre}.csv"
        escribir_semanas(resultado, escenario, archivo)
        escritos.append(archivo)
    escribir_sensibilidad(resultado, carpeta / "sensibilidad.csv")
    escritos.append(carpeta / "sensibilidad.csv")
    escritos += escribir_red(resultado, carpeta)
    escritos += escribir_nuevo(resultado, carpeta)
    archivo = carpeta / "resumen.json"
    archivo.write_text(
        json.dumps(resumen(resultado), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    escritos.append(archivo)
    return escritos


def escribir_nuevo(resultado: Resultado, carpeta: Path) -> list[Path]:
    """Las tablas de los métodos nuevos (ver el docstring del módulo)."""
    escritos: list[Path] = []
    p = resultado.probabilistico
    if p is not None:
        archivo = carpeta / "pronostico_probabilistico.csv"
        filas = []
        for f in p.filas:
            for m in p.momentos:
                e = f.ensambles[m]
                filas.append(
                    [
                        f.campana,
                        m,
                        round(f.llegado),
                        *(round(float(q)) for q in e.cuantiles_total()),
                        f"{f.pit(m):.3f}",
                        round(f.crps(m)),
                    ]
                )
        _csv(
            archivo,
            [
                "campana",
                "momento",
                "llegado_t",
                *(f"p{round(n * 100):02d}_t" for n in NIVELES),
                "pit",
                "crps_t",
            ],
            filas,
        )
        escritos.append(archivo)
        archivo = carpeta / "calibracion.csv"
        _csv(
            archivo,
            [
                "momento",
                "crps_t",
                "habilidad",
                *(f"cubre_{round(i * 100)}" for i in INTERVALOS),
                *(f"cubre_semanas_{round(i * 100)}" for i in INTERVALOS),
                "ancho_80_t",
                "campanas",
            ],
            [
                [
                    m,
                    round(p.crps_medio(m)),
                    f"{p.habilidad(m):.3f}",
                    *(p.cobertura_total(m, i) for i in INTERVALOS),
                    *(f"{c / t:.3f}" for c, t in (p.cobertura_semanal(m, i) for i in INTERVALOS)),
                    round(p.ancho_medio(m, 0.8)),
                    len(p.filas),
                ]
                for m in p.momentos
            ],
        )
        escritos.append(archivo)
    if resultado.curva_turnos:
        archivo = carpeta / "red_turnos.csv"
        _csv(
            archivo,
            ["turnos", "costo_medio_bs"],
            [[k, round(v)] for k, v in resultado.curva_turnos.items()],
        )
        escritos.append(archivo)
    fuera = resultado.red_calculada.fuera
    if fuera is not None and all("enero" in f.alternativas for f in fuera.filas):
        archivo = carpeta / "red_enero.csv"
        _csv(
            archivo,
            [
                "campana",
                "turnos_octubre",
                "turnos_enero",
                "silo_enero_t",
                "costo_octubre_bs",
                "costo_enero_bs",
                "costo_perfecto_bs",
                "sin_atender_octubre_t",
                "sin_atender_enero_t",
            ],
            [
                [
                    f.campana,
                    round(f.turnos),
                    round(float(f.alternativas["enero"].turnos.sum())),
                    round(f.alternativas["enero"].silo_t),
                    round(f.costo["robusto"]),
                    round(f.alternativas["enero"].costo),
                    round(f.costo["perfecto"]),
                    round(f.sin_atender["robusto"]),
                    round(f.alternativas["enero"].sin_atender),
                ]
                for f in fuera.filas
            ],
        )
        escritos.append(archivo)
    h = resultado.horaria
    if h is not None:
        archivo = carpeta / "camiones.csv"
        columnas = [
            "muestra",
            "plan",
            "dias_cola",
            "silo_t",
            "turnos",
            "costo_semanal_bs",
            "costo_revisado_bs",
            "sin_atender_semanal_t",
            "sin_atender_hora_a_hora_t",
            "espera_media_h",
            "parte_espera_12h_o_mas",
        ]

        def fila(
            muestra: str, plan: str, dias: str, silo: float | None, turnos: float | None, e: Any
        ) -> list[Any]:
            # Fuera de muestra lo contratado cambia de una campaña a otra: queda en blanco.
            return [
                muestra,
                plan,
                dias,
                "" if silo is None else round(silo),
                "" if turnos is None else round(turnos),
                round(e.costo_semanal_medio),
                round(e.costo_medio),
                round(float(e.sin_atender_semanal.mean())),
                round(e.sin_atender_medio),
                f"{e.espera_media:.2f}",
                f"{float(e.parte_mas_12h.mean()):.3f}",
            ]

        filas = [fila("dentro", "habitual", "", 0, 0, h.habitual)]
        filas += [
            fila(
                "dentro",
                "revisado" if g.dias_cola == h.elegida else "regla",
                f"{g.dias_cola:g}",
                float(g.silo.sum()),
                float(g.turnos.sum()),
                g.evaluacion,
            )
            for g in h.reglas
        ]
        dias_fuera = {"robusto": f"{h.caso:g}", "revisado": f"{h.elegida:g}"}
        for n, ev in resultado.fuera_horaria.items():
            nada = 0.0 if n == "habitual" else None
            filas.append(fila("fuera", n, dias_fuera.get(n, ""), nada, nada, ev))
        _csv(archivo, columnas, filas)
        escritos.append(archivo)
        archivo = carpeta / "camiones_fila.csv"
        inicio = resultado.planta.primera_semana
        sims = h.mostrados
        horas = next(iter(sims.values())).fila_t
        if horas is None:
            raise ValueError("la simulación del año mostrado no guardó la fila hora por hora")
        cuantiles = {
            n: (
                np.quantile(sim.fila_t / sim.camion_t, 0.5, axis=0, method="lower"),
                np.quantile(sim.fila_t / sim.camion_t, 0.9, axis=0, method="lower"),
            )
            for n, sim in sims.items()
            if sim.fila_t is not None
        }
        dias = h.supuestos.dias_semana
        filas = []
        for i in range(horas.shape[1]):
            semana, resto = divmod(i, dias * 24)
            dia, hora = divmod(resto, 24)
            filas.append(
                [
                    i,
                    (inicio + timedelta(weeks=semana, days=dia)).isoformat(),
                    hora,
                    *(f"{float(q[k][i]):.1f}" for q in cuantiles.values() for k in (0, 1)),
                ]
            )
        _csv(
            archivo,
            [
                "hora",
                "fecha",
                "hora_del_dia",
                *(f"fila_{n}_{q}_camiones" for n in cuantiles for q in ("p50", "p90")),
            ],
            filas,
        )
        escritos.append(archivo)
        if resultado.sensibilidad_horaria:
            archivo = carpeta / "camiones_sensibilidad.csv"
            contrato = {g.dias_cola: (float(g.turnos.sum()), float(g.silo.sum())) for g in h.reglas}
            _csv(
                archivo,
                [
                    "clave",
                    "supuesto",
                    "cambio",
                    "perfil",
                    "variacion_diaria",
                    "paciencia_h",
                    "replicas",
                    "dias_cola_elegida",
                    "turnos_elegidos",
                    "silo_elegido_t",
                    "ahorro_frente_a_semanal_dentro_bs",
                    "ahorro_frente_a_semanal_fuera_bs",
                    "sin_atender_semanal_t",
                    "sin_atender_revisada_t",
                    "espera_media_semanal_h",
                    "espera_media_revisada_h",
                    "gana_la_revisada",
                ],
                [
                    [
                        f.supuesto.clave,
                        f.supuesto.grupo,
                        f.supuesto.cambio,
                        f.supuesto.perfil,
                        f"{f.supuesto.supuestos.variacion_diaria:g}",
                        f.supuesto.supuestos.paciencia_h,
                        f.replicas,
                        f"{f.elegida:g}",
                        round(contrato[f.elegida][0]),
                        round(contrato[f.elegida][1]),
                        round(f.ahorro_dentro),
                        round(f.ahorro_fuera),
                        round(f.semanal.sin_atender_medio),
                        round(f.revisada.sin_atender_medio),
                        f"{f.semanal.espera_media:.2f}",
                        f"{f.revisada.espera_media:.2f}",
                        "si" if f.gana else "no",
                    ]
                    for f in resultado.sensibilidad_horaria
                ],
            )
            escritos.append(archivo)
    return escritos
