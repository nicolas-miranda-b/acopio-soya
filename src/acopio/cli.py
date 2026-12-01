"""Línea de comandos: ``python -m acopio <comando>`` (``--help`` los lista).

``reproducir`` hace lo mismo que ``build``, ``report`` y ``export-web`` seguidos, pero calcula una
sola vez (el cálculo completo tarda alrededor de un minuto y medio).

Las rutas por defecto son relativas a la carpeta del repo, desde donde se corre ``make``.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from acopio.figuras import todas
from acopio.nasa_power import bajar_lluvia, cargar_lluvia
from acopio.oni import ARCHIVO as ARCHIVO_ONI
from acopio.oni import obtener as obtener_oni
from acopio.pipeline import Resultado, calcular
from acopio.reporte import actualizar_readme, reporte_md
from acopio.salidas import escribir_todo, resumen
from acopio.web import (
    comparar_claves,
    diferencias_valores,
    es_nueva,
    escribir_web,
    exportar_web,
)

DATOS = Path("data/lluvia_scz.json")


def _build(args: argparse.Namespace, resultado: Resultado | None = None) -> int:
    resultado = calcular(args.datos) if resultado is None else resultado
    for archivo in escribir_todo(resultado, args.salida):
        print(f"  {archivo}")
    print(f"Modelo elegido: {resultado.elegido.modelo.titulo.lower()}. {resultado.motivo}")
    return 0


def _report(args: argparse.Namespace, resultado: Resultado | None = None) -> int:
    resultado = calcular(args.datos) if resultado is None else resultado
    cifras = resumen(resultado)
    for archivo in todas(resultado, args.img):
        print(f"  {archivo}")
    destino = args.salida / "reporte.md"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(reporte_md(cifras), encoding="utf-8", newline="\n")
    print(f"  {destino}")
    if args.readme is not None:
        cambio = actualizar_readme(args.readme, cifras)
        print(f"  {args.readme}: {'resultados actualizados' if cambio else 'sin cambios'}")
    return 0


def _export_web(args: argparse.Namespace, resultado: Resultado | None = None) -> int:
    datos = exportar_web(calcular(args.datos) if resultado is None else resultado)
    escribir_web(datos, args.destino)
    print(f"  {args.destino}")
    if args.comparar is None:
        return 0
    actual = json.loads(args.comparar.read_text(encoding="utf-8"))
    faltan, sobran = comparar_claves(datos, actual)
    inesperadas = [ruta for ruta in sobran if not es_nueva(ruta)]
    if faltan or inesperadas:
        for ruta in faltan:
            print(f"  falta: {ruta}")
        for ruta in inesperadas:
            print(f"  sobra: {ruta}")
        print(f"Las claves NO coinciden con {args.comparar}.")
        return 1
    cambios = list(diferencias_valores(datos, actual))
    nuevas = sorted({ruta.split(".")[1].split(":")[0] for ruta in sobran})
    print(f"Mismas claves y estructura que {args.comparar}.")
    if nuevas:
        print(f"Claves nuevas (solo se agregan): {', '.join(nuevas)}.")
    if cambios:
        print(f"Valores distintos en {len(cambios)} lugares, por ejemplo:")
        for ruta in cambios[:10]:
            print(f"    {ruta}")
    else:
        print("Mismos valores en las claves de hoy: lo que ya usa la página no cambia.")
    return 0


def _reproducir(args: argparse.Namespace) -> int:
    resultado = calcular(args.datos)
    for paso in (_build, _report, _export_web):
        codigo = paso(args, resultado)
        if codigo != 0:
            return codigo
    return 0


def _bajar_oni(args: argparse.Namespace) -> int:
    datos = obtener_oni(args.destino, refrescar=args.refrescar)
    ultima = max(datos, key=lambda clave: (clave[1], clave[0]))
    print(f"  {args.destino}: {len(datos)} temporadas (la última: {ultima[0]} {ultima[1]})")
    return 0


def _bajar_lluvia(args: argparse.Namespace) -> int:
    datos = bajar_lluvia(args.cache, refrescar=args.refrescar)
    for zona, meses in datos["zonas"].items():
        print(f"  {zona}: {len(meses)} meses")
    if args.destino.exists() and cargar_lluvia(args.destino) == datos["zonas"]:
        print(f"  {args.destino}: sin cambios (la misma lluvia que ya estaba)")
        return 0
    args.destino.parent.mkdir(parents=True, exist_ok=True)
    args.destino.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    print(f"  {args.destino}: escrito")
    return 0


def parser() -> argparse.ArgumentParser:
    raiz = argparse.ArgumentParser(
        prog="python -m acopio",
        description="Pronóstico de acopio de soya: lluvia real, cosecha y planta simuladas.",
    )
    sub = raiz.add_subparsers(dest="comando", required=True)

    build = sub.add_parser("build", help="calcula y escribe las tablas de outputs/")
    build.add_argument("--datos", type=Path, default=DATOS)
    build.add_argument("--salida", type=Path, default=Path("outputs"))
    build.set_defaults(funcion=_build)

    report = sub.add_parser("report", help="figuras en docs/img/, outputs/reporte.md y README")
    report.add_argument("--datos", type=Path, default=DATOS)
    report.add_argument("--salida", type=Path, default=Path("outputs"))
    report.add_argument("--img", type=Path, default=Path("docs/img"))
    report.add_argument(
        "--readme", type=Path, default=Path("README.md"), help="README a actualizar"
    )
    report.add_argument(
        "--sin-readme", dest="readme", action="store_const", const=None, help="no tocar el README"
    )
    report.set_defaults(funcion=_report)

    web = sub.add_parser("export-web", help="JSON de la demo web, con las claves de agro.json")
    web.add_argument("--datos", type=Path, default=DATOS)
    web.add_argument("--destino", type=Path, default=Path("outputs/web/agro.json"))
    web.add_argument(
        "--comparar",
        type=Path,
        default=Path("data/referencia/agro.json"),
        help="JSON actual de la página con el que comparar claves",
    )
    web.set_defaults(funcion=_export_web)

    todo = sub.add_parser(
        "reproducir", help="build + report + export-web con un solo cálculo (lo que corre la CI)"
    )
    todo.add_argument("--datos", type=Path, default=DATOS)
    todo.add_argument("--salida", type=Path, default=Path("outputs"))
    todo.add_argument("--img", type=Path, default=Path("docs/img"))
    todo.add_argument("--readme", type=Path, default=Path("README.md"))
    todo.add_argument("--destino", type=Path, default=Path("outputs/web/agro.json"))
    todo.add_argument("--comparar", type=Path, default=Path("data/referencia/agro.json"))
    todo.set_defaults(funcion=_reproducir)

    oni = sub.add_parser("bajar-oni", help="el índice ONI de la NOAA en data/noaa/ (con caché)")
    oni.add_argument("--destino", type=Path, default=ARCHIVO_ONI)
    oni.add_argument(
        "--refrescar", action="store_true", help="volver a pedirlo a la NOAA aunque esté guardado"
    )
    oni.set_defaults(funcion=_bajar_oni)

    lluvia = sub.add_parser("bajar-lluvia", help="rearma data/lluvia_scz.json desde NASA POWER")
    lluvia.add_argument("--cache", type=Path, default=Path("data/nasa_power"))
    lluvia.add_argument("--destino", type=Path, default=DATOS)
    lluvia.add_argument(
        "--refrescar", action="store_true", help="volver a pedir a la API aunque esté en caché"
    )
    lluvia.set_defaults(funcion=_bajar_lluvia)
    return raiz


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    codigo: int = args.funcion(args)
    return codigo


if __name__ == "__main__":
    sys.exit(main())
