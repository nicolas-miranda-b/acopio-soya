"""Números en castellano: punto para los miles y coma para los decimales (1.234,5), y bolivianos."""

from __future__ import annotations


def num(valor: float, decimales: int = 0) -> str:
    """``num(23456.78)`` → ``"23.457"``; ``num(-0.1234, 2)`` → ``"−0,12"`` (signo menos)."""
    texto = f"{valor:,.{decimales}f}"
    texto = texto.replace(",", "\0").replace(".", ",").replace("\0", ".")
    if texto.startswith("-"):
        sin_signo = texto[1:]
        redondea_a_cero = set(sin_signo) <= {"0", ",", "."}  # -0,001 con 1 decimal es "0,0"
        texto = sin_signo if redondea_a_cero else f"−{sin_signo}"
    return texto


def miles_t(toneladas: float) -> str:
    """``miles_t(234_567)`` → ``"235 mil t"``."""
    return f"{num(toneladas / 1000)} mil t"


def pct(valor: float) -> str:
    """Variación con signo y espacio fino antes del %: ``"+10 %"``, ``"−40 %"``, ``"0 %"``."""
    if valor == 0:
        return "0 %"
    signo = "+" if valor > 0 else "−"
    return f"{signo}{num(abs(valor))} %"


def monto_bs(valor: float) -> str:
    """Bolivianos para leer: ``"Bs 1,16 millones"``, ``"Bs 325 mil"``, ``"Bs 40"``."""
    absoluto = abs(valor)
    signo = "−" if valor < 0 and round(absoluto) > 0 else ""
    if absoluto >= 999_500:
        return f"{signo}Bs {num(absoluto / 1e6, 2)} millones"
    if absoluto >= 1_000:
        return f"{signo}Bs {num(absoluto / 1e3)} mil"
    return f"{signo}Bs {num(absoluto)}"


def millones(valor: float, decimales: int = 2) -> str:
    """``millones(14_401_500)`` → ``"14,40"`` (para tablas en millones de Bs)."""
    return num(valor / 1e6, decimales)
