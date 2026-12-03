"""La cola en la balanza, camión por camión y hora por hora (simulación de eventos discretos).

El modelo de la red trabaja por semana: lo que llega en la semana, lo que se recibe y la cola al
cierre. Dentro de la semana supone que el grano llega parejo. Aquí se mira lo que esa cuenta no
ve: los camiones llegan sobre todo de tarde, unos días más que otros, la planta recibe de día y
solo de noche si se trabaja un turno extra, y un camión que espera más de un día se va.

Para cada semana, lo que el plan manda a la planta (``Plan.envio``) se convierte en camiones de
28 t. Cada camión cae en un día y una hora: el día según pesos ``1 ± variación`` sorteados para
esa semana, la hora según el perfil de llegada (``SupuestosCamiones.perfil_llegada``). Después,
hora por hora:

1. los camiones que llegan se suman a la fila;
2. la planta descarga hasta su ritmo de esa hora (de 6 a 22 h, 6.500 t en 16 h; de noche, 1.000 t
   en 8 h si esa noche se trabaja un turno extra), siempre primero el que llegó antes;
3. a las 22 h se decide el turno nocturno: se trabaja si queda al menos un camión en la fila y a
   esa semana le quedan turnos reservados (el plan habitual no tiene);
4. el que ya esperó ``paciencia_h`` horas sin descargar se va a otra planta: soya sin atender.

Al terminar las 12 semanas se siguen dos días sin llegadas para vaciar la fila. La espera es la
que pasa hasta empezar a descargar, en horas enteras (la resolución de la simulación). Se repite
con ``replicas`` sorteos (``numpy.random.Generator`` sembrado). Solo se sortean uniformes, y las
toneladas que entran a la fila y salen de ella son múltiplos de 0,25 t (camiones de 28 t, ritmos
de 406,25 y 125 t/h), así que las sumas de la fila son exactas en coma flotante: el resultado no
depende del procesador.

Lo que no hace: no hay balanzas, caladores ni fosas por separado (la planta es un solo ritmo), no
hay prioridades ni turnos de llegada, y la paciencia es la misma para todos.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt

from acopio.config import SupuestosCamiones

Vector = npt.NDArray[np.float64]
Matriz = npt.NDArray[np.float64]

HORAS_DIA = 24


@dataclass(frozen=True)
class Simulacion:
    """Resultado de las réplicas de una campaña con un plan."""

    llegado_t: Vector = field(repr=False)  # por réplica
    descargado_t: Vector = field(repr=False)
    sin_atender_t: Vector = field(repr=False)
    espera_th: Vector = field(repr=False)  # Σ toneladas × horas de espera, por réplica
    espera_hist_t: Matriz = field(repr=False)  # réplica × horas de espera (0 … paciencia − 1)
    fila_max_t: Vector = field(repr=False)  # por réplica, la fila más larga (t)
    turnos_usados: Vector = field(repr=False)  # por réplica
    camion_t: float
    #: réplica × hora: toneladas esperando al cierre de cada hora (solo si se pidió guardarla).
    fila_t: Matriz | None = field(default=None, repr=False)

    @property
    def replicas(self) -> int:
        return int(self.llegado_t.size)

    @property
    def espera_media_h(self) -> float:
        """Horas medias de espera por tonelada descargada, sobre todas las réplicas."""
        return float(self.espera_th.sum() / self.descargado_t.sum())

    def espera_cuantil_h(self, nivel: float) -> int:
        """Horas de espera que no supera la fracción ``nivel`` de lo descargado."""
        total = self.espera_hist_t.sum(axis=0)
        acumulado = np.cumsum(total) / total.sum()
        return int(np.searchsorted(acumulado, nivel - 1e-12, side="left"))

    def parte_espera_mayor(self, horas: int) -> float:
        """Fracción de lo descargado que esperó ``horas`` o más."""
        total = self.espera_hist_t.sum(axis=0)
        return float(total[horas:].sum() / total.sum())

    @property
    def sin_atender_medio_t(self) -> float:
        return float(self.sin_atender_t.mean())

    def sin_atender_cuantil_t(self, nivel: float) -> float:
        """El cuantil ``nivel`` de lo sin atender entre las réplicas (sin interpolar)."""
        orden = np.sort(self.sin_atender_t)
        return float(orden[min(max(int(np.ceil(nivel * orden.size)) - 1, 0), orden.size - 1)])

    @property
    def fila_max_camiones(self) -> Vector:
        """Por réplica, la fila más larga (camiones)."""
        return np.asarray(self.fila_max_t / self.camion_t, dtype=np.float64)


def camiones_por_semana(envio_t: Vector, camion_t: float) -> npt.NDArray[np.int_]:
    """Toneladas por semana a camiones enteros (redondeo)."""
    return np.asarray(np.round(np.asarray(envio_t) / camion_t), dtype=np.int_)


def llegadas_por_hora(
    camiones: npt.NDArray[np.int_], s: SupuestosCamiones, rng: np.random.Generator
) -> Matriz:
    """Réplica × hora (semanas × días × 24): toneladas que llegan en cada hora."""
    perfil = np.asarray(s.perfil_llegada, dtype=np.float64)
    if perfil.shape != (HORAS_DIA,) or (perfil < 0).any() or perfil.sum() <= 0:
        raise ValueError("el perfil de llegada son 24 pesos no negativos")
    if not 0 <= s.variacion_diaria < 1:
        raise ValueError("la variación diaria va de 0 a 1 (sin incluir)")
    dias, r = s.dias_semana, s.replicas
    celdas = dias * HORAS_DIA
    salida = np.zeros((r, len(camiones) * celdas))
    filas = np.arange(r, dtype=np.float64)[:, None]
    for semana, n in enumerate(camiones):
        if n <= 0:
            continue
        # Pesos de los días: 1 ± variación, sorteados para cada réplica y semana.
        peso_dia = 1 + s.variacion_diaria * (2 * rng.random((r, dias)) - 1)
        celda_peso = (peso_dia[:, :, None] * perfil[None, None, :]).reshape(r, -1)
        acumulado = np.cumsum(celda_peso, axis=1)
        acumulado = acumulado / acumulado[:, -1:]
        # Todas las réplicas en una sola búsqueda: la réplica i ocupa el tramo (i, i + 1]. Los
        # sorteos se ordenan antes de buscar: solo se cuentan camiones por celda, así que el
        # orden no cambia el resultado y la búsqueda ordenada tarda la mitad.
        sorteo = np.sort((rng.random((r, int(n))) + filas).ravel())
        celda = np.searchsorted((acumulado + filas).ravel(), sorteo, side="right")
        cuenta = np.bincount(np.minimum(celda, r * celdas - 1), minlength=r * celdas)
        salida[:, semana * celdas : (semana + 1) * celdas] = cuenta.reshape(r, celdas) * s.camion_t
    return salida


def simular_lote(
    envios: Matriz,
    turnos: Matriz,
    s: SupuestosCamiones,
    semillas: Sequence[int | tuple[int, ...]],
    *,
    guardar_fila: bool = False,
) -> list[Simulacion]:
    """Varias campañas o planes a la vez: ``envios`` y ``turnos`` son plan × semana.

    Cada plan sortea con su propia semilla, así que su resultado no depende de con qué otros
    planes se simule. La simulación recorre las horas una sola vez, con todas las réplicas de
    todos los planes juntas.
    """
    envios = np.atleast_2d(np.asarray(envios, dtype=np.float64))
    turnos = np.atleast_2d(np.asarray(turnos, dtype=np.float64))
    if envios.shape != turnos.shape or len(semillas) != envios.shape[0]:
        raise ValueError("hace falta un plan de turnos y una semilla por envío")
    if (envios < 0).any() or (turnos < 0).any():
        raise ValueError("no puede haber envíos ni turnos negativos")
    r, b, paciencia = s.replicas, envios.shape[0], s.paciencia_h
    llegan = np.vstack(
        [
            llegadas_por_hora(camiones_por_semana(e, s.camion_t), s, np.random.default_rng(sem))
            for e, sem in zip(envios, semillas, strict=True)
        ]
    )  # (plan, réplica) × hora
    filas_total = b * r
    horas_semana = s.dias_semana * HORAS_DIA
    horas = llegan.shape[1] + s.horas_vaciado
    abre, cierra = s.horas_recepcion
    ritmo_dia = s.recepcion_t_dia / (cierra - abre)
    ritmo_noche = s.turno_t / (HORAS_DIA - (cierra - abre))
    semanas = turnos.shape[1]

    fila = np.zeros((filas_total, paciencia))  # t por antigüedad en horas (0 = recién llegado)
    restantes = np.repeat(np.round(turnos), r, axis=0)
    noche = np.zeros(filas_total, dtype=bool)
    descargado = np.zeros(filas_total)
    perdido = np.zeros(filas_total)
    espera = np.zeros(filas_total)
    hist = np.zeros((filas_total, paciencia))
    maximo = np.zeros(filas_total)
    traza = np.zeros((filas_total, horas)) if guardar_fila else None
    edades = np.arange(paciencia, dtype=np.float64)
    for h in range(horas):
        if h < llegan.shape[1]:
            fila[:, 0] += llegan[:, h]
        hora = h % HORAS_DIA
        semana = min(h // horas_semana, semanas - 1)
        if hora == cierra:  # a las 22 h: se trabaja la noche si queda fila y quedan turnos
            noche = (fila.sum(axis=1) >= s.camion_t) & (restantes[:, semana] >= 1)
            restantes[noche, semana] -= 1
        elif hora == abre:
            noche[:] = False
        if abre <= hora < cierra:
            ritmo = np.full(filas_total, ritmo_dia)
        else:
            ritmo = np.where(noche, ritmo_noche, 0.0)
        # Primero el que llegó antes: lo que va adelante de cada antigüedad es lo más viejo.
        adelante = np.cumsum(fila[:, ::-1], axis=1)[:, ::-1] - fila
        # (mínimo y máximo por separado: lo mismo que np.clip, que con topes en matriz tarda más)
        sale = np.minimum(np.maximum(ritmo[:, None] - adelante, 0.0), fila)
        fila -= sale
        descargado += sale.sum(axis=1)
        espera += sale @ edades
        hist += sale
        perdido += fila[:, -1]  # ya esperó ``paciencia`` horas sin descargar: se va
        fila[:, 1:] = fila[:, :-1].copy()
        fila[:, 0] = 0.0
        en_fila = fila.sum(axis=1)
        maximo = np.maximum(maximo, en_fila)
        if traza is not None:
            traza[:, h] = en_fila
    perdido += fila.sum(axis=1)  # lo que no se vació en las horas extra
    usados = np.repeat(np.round(turnos).sum(axis=1), r) - restantes.sum(axis=1)
    llegado = llegan.sum(axis=1)
    resultados = []
    for i in range(b):
        tramo = slice(i * r, (i + 1) * r)
        resultados.append(
            Simulacion(
                llegado_t=llegado[tramo],
                descargado_t=descargado[tramo],
                sin_atender_t=perdido[tramo],
                espera_th=espera[tramo],
                espera_hist_t=hist[tramo],
                fila_max_t=maximo[tramo],
                turnos_usados=np.asarray(usados[tramo], dtype=np.float64),
                camion_t=s.camion_t,
                fila_t=None if traza is None else traza[tramo],
            )
        )
    return resultados


def simular(
    envio_t: Vector,
    turnos: Vector,
    s: SupuestosCamiones,
    *,
    semilla: int | tuple[int, ...],
    guardar_fila: bool = False,
) -> Simulacion:
    """Las réplicas de una campaña: ``envio_t`` (t por semana a la planta) y turnos por semana."""
    if len(envio_t) != len(turnos):
        raise ValueError("hace falta un valor de turnos por semana")
    return simular_lote(
        np.asarray(envio_t, dtype=np.float64)[None, :],
        np.asarray(turnos, dtype=np.float64)[None, :],
        s,
        [semilla],
        guardar_fila=guardar_fila,
    )[0]
