"""Lluvia de campaña: noviembre a marzo, por zona.

La soya de verano en Santa Cruz se siembra entre octubre y diciembre y se cosecha entre marzo y
mayo; la lluvia que decide el rendimiento es la de noviembre a marzo. La campaña ``2024`` es la
que se siembra en noviembre de 2023 y se cosecha en 2024.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

import numpy as np
import numpy.typing as npt

from acopio.nasa_power import LluviaMensual

#: (desplazamiento de año, mes) de los meses que cuentan para la campaña.
MESES_CAMPANA = ((-1, 11), (-1, 12), (0, 1), (0, 2), (0, 3))
#: Lo que ya llovió en enero, cuando todavía se puede contratar (noviembre y diciembre).
MESES_ENERO = MESES_CAMPANA[:2]
#: Lo que falta en enero: enero a marzo.
MESES_LLENADO = MESES_CAMPANA[2:]


def meses_campana(campana: int) -> list[str]:
    """Claves ``"AAAA-MM"`` de noviembre del año anterior a marzo de la campaña."""
    return [f"{campana + anio:04d}-{mes:02d}" for anio, mes in MESES_CAMPANA]


def lluvia_meses(
    mensual: Mapping[str, float], campana: int, meses: Sequence[tuple[int, int]]
) -> float:
    """Milímetros de algunos de los meses de una campaña (``MESES_ENERO``, ``MESES_LLENADO``)."""
    claves = [f"{campana + anio:04d}-{mes:02d}" for anio, mes in meses]
    faltan = [mes for mes in claves if mes not in mensual]
    if faltan:
        raise KeyError(f"faltan meses para la campaña {campana}: {', '.join(faltan)}")
    return float(sum(mensual[mes] for mes in claves))


def lluvia_campana(mensual: dict[str, float], campana: int) -> float:
    """Milímetros de noviembre a marzo de una campaña en una zona."""
    faltan = [mes for mes in meses_campana(campana) if mes not in mensual]
    if faltan:
        raise KeyError(f"faltan meses para la campaña {campana}: {', '.join(faltan)}")
    return float(sum(mensual[mes] for mes in meses_campana(campana)))


def campanas_completas(lluvia: LluviaMensual) -> list[int]:
    """Campañas con los cinco meses en todas las zonas."""
    anios = sorted({int(mes[:4]) for meses in lluvia.values() for mes in meses})
    return [
        campana
        for campana in range(anios[0], anios[-1] + 2)
        if all(all(mes in meses for mes in meses_campana(campana)) for meses in lluvia.values())
    ]


def tabla_campanas(
    lluvia: LluviaMensual, zonas: Iterable[str], campanas: Iterable[int]
) -> npt.NDArray[np.float64]:
    """Matriz zona × campaña de milímetros de noviembre a marzo."""
    lista = list(campanas)
    return np.array(
        [[lluvia_campana(lluvia[zona], campana) for campana in lista] for zona in zonas],
        dtype=np.float64,
    )
