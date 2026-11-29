"""Curva de llegada a planta: qué parte de la cosecha de una zona llega cada semana.

Una campana de 12 semanas desde mediados de marzo (pico en la semana 4,2, desvío de 1,9 semanas),
corrida 0,8 semanas por cada semana de atraso de la zona y normalizada para que sume 1. Lo que se
corre más allá de la semana 12 se recorta y se reparte al normalizar.
"""

from __future__ import annotations

import numpy as np
import numpy.typing as npt

from acopio.config import ANCHO_SEMANAS, PICO_SEMANA, SEMANAS, SEMANAS_POR_ATRASO

Vector = npt.NDArray[np.float64]


def curva_base(
    semanas: int = SEMANAS, pico: float = PICO_SEMANA, ancho: float = ANCHO_SEMANAS
) -> Vector:
    """Campana sin normalizar: ``exp(−½·((s − pico)/ancho)²)`` para s = 0 … semanas − 1."""
    s = np.arange(semanas, dtype=np.float64)
    return np.exp(-0.5 * ((s - pico) / ancho) ** 2)


def curva_zona(atraso: float, semanas: int = SEMANAS) -> Vector:
    """Fracción de la cosecha de la zona que llega en cada semana (suma 1, sin negativos)."""
    s = np.arange(semanas, dtype=np.float64)
    corrida = np.interp(s - atraso * SEMANAS_POR_ATRASO, s, curva_base(semanas), left=0, right=0)
    total = corrida.sum()
    if total <= 0:
        raise ValueError(f"el atraso {atraso} saca toda la cosecha de las {semanas} semanas")
    return np.asarray(corrida / total, dtype=np.float64)
