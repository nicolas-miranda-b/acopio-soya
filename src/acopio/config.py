"""Parámetros del caso: zonas, planta, red de acopio, semilla y supuestos de la simulación.

Lo único real son las coordenadas de las zonas (centros urbanos aproximados), que se usan para
pedir la lluvia a NASA POWER. Superficies, factores de rendimiento, atrasos de cosecha,
participación de la planta y su capacidad son **simulados**, en el orden de magnitud de la región,
y coinciden con los de la demo web para que las dos cuenten lo mismo. La red de acopio (ubicación
de la planta, el acopio de terceros, flete, silo bolsa, turnos, penalidad y cola tolerada) son
**supuestos** con nombre, también en el orden de magnitud de la región (``SupuestosRed``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

#: Semilla de los proyectos de muestra; el acopio usa ``SEMILLA + 1``, igual que la demo web.
SEMILLA = 20261128
SEMILLA_ACOPIO = SEMILLA + 1


@dataclass(frozen=True)
class Zona:
    """Una zona productora: dónde está (real) y cuánto siembra y cuándo cosecha (simulado)."""

    nombre: str
    lat: float
    lon: float
    ha: int  # superficie de soya de verano (simulada)
    factor: float  # rendimiento potencial relativo a la región (simulado)
    atraso: int  # semanas de atraso de la cosecha respecto de la zona más temprana (simulado)

    @property
    def clave(self) -> str:
        """Nombre sin acentos ni espacios, para columnas de CSV."""
        tabla = str.maketrans("áéíóúñÁÉÍÓÚÑ ", "aeiounAEIOUN_")
        return self.nombre.translate(tabla).lower()


#: El orden importa: es el de la demo y fija qué número aleatorio le toca a cada fila.
ZONAS: tuple[Zona, ...] = (
    Zona("Cuatro Cañadas", -17.27, -62.38, 240_000, 1.00, 1),
    Zona("San Julián", -16.91, -62.62, 190_000, 0.97, 0),
    Zona("San Pedro", -16.82, -63.48, 150_000, 1.06, 2),
    Zona("Mineros", -17.12, -63.23, 110_000, 1.04, 1),
    Zona("Charagua", -19.79, -63.20, 60_000, 0.86, 3),
)


@dataclass(frozen=True)
class Planta:
    """La planta acopiadora (simulada)."""

    participacion: float = 0.12  # parte de la cosecha de las zonas que llega a esta planta
    recepcion_t_dia: float = 6500.0  # t/día que puede pesar, muestrear y descargar
    dias_semana: int = 6  # días de recepción por semana
    camion_t: float = 28.0  # carga media de un camión
    primera_semana: date = date(2025, 3, 17)  # lunes de la primera semana de llegada (nominal)
    # Ubicación (supuesto): Montero, en el corredor agroindustrial del Norte Integrado.
    lugar: str = "Montero"
    lat: float = -17.34
    lon: float = -63.25

    @property
    def capacidad_semana(self) -> float:
        return self.recepcion_t_dia * self.dias_semana


PLANTA = Planta()


@dataclass(frozen=True)
class AcopioTerceros:
    """La segunda opción de recepción: un acopio de terceros que cobra por tonelada (supuesto).

    Está en Pailón, el otro polo de silos de la región, más cerca de Cuatro Cañadas y de Charagua
    que la planta. En plena cosecha el tercero también recibe a sus propios clientes, así que solo
    le ofrece a la empresa un cupo diario chico. La tarifa cubre recepción, secado y almacenaje.
    """

    lugar: str = "Pailón"
    lat: float = -17.66
    lon: float = -62.72
    recepcion_t_dia: float = 500.0  # cupo para la empresa, no la capacidad entera del tercero
    dias_semana: int = 6
    tarifa_bs_t: float = 80.0  # Bs por tonelada recibida


ACOPIO_TERCEROS = AcopioTerceros()


@dataclass(frozen=True)
class SupuestosRed:
    """Costos y topes de la red de acopio. Todos son **supuestos**, en el orden de la región.

    Ninguno sale de una tarifa publicada ni de una empresa: sirven para mostrar la decisión y su
    sensibilidad (``docs/metodo.md`` §9 y §10, y el README, dicen de dónde sale cada uno).
    """

    #: Flete de grano en camión de 28 t que vuelve vacío, por tonelada y kilómetro de ruta.
    flete_bs_t_km: float = 0.60
    #: La ruta es la distancia en línea recta por este factor (caminos, puentes, rodeos).
    rodeo: float = 1.3
    #: Silo bolsa por tonelada de capacidad y campaña: bolsa, embolsado y extracción.
    silo_bs_t: float = 35.0
    #: Silo bolsa que se puede alquilar en cada zona (bolsas y embolsadoras libres en la cosecha).
    silo_tope_t: float = 6_000.0
    #: El silo se contrata en bolsas enteras de este tamaño.
    silo_bolsa_t: float = 200.0
    #: Un turno extra es un turno nocturno en un día de recepción: personal con recargo,
    #: laboratorio y energía. Agrega menos que un turno normal porque la secadora limita.
    turno_bs: float = 20_000.0
    turno_t: float = 1_000.0  # t que agrega el día en que se trabaja
    turnos_tope_semana: int = 6  # uno por día de recepción
    #: Margen de acopio que se pierde por tonelada que se va a la competencia: lo que la empresa
    #: gana entre comprar en la zona y vender, antes de pagar el flete. La penalidad por tonelada
    #: sin atender es este margen más el flete hasta la planta (ver ``red.armar_red``).
    margen_bs_t: float = 150.0
    #: Cola tolerada, en días de recepción: lo que espera más que esto se va a otra planta.
    dias_cola: float = 1.0


SUPUESTOS_RED = SupuestosRed()


@dataclass(frozen=True)
class SupuestosCamiones:
    """La recepción hora por hora (``camiones.py``). Todos son **supuestos**, como los de la red.

    El ritmo de la planta es el mismo de la red (6.500 t en el día, 1.000 t más con un turno
    nocturno); lo nuevo es cómo se reparten las llegadas dentro de la semana y la paciencia.
    """

    camion_t: float = 28.0
    dias_semana: int = 6  # días de recepción; el domingo no se cosecha ni se recibe
    recepcion_t_dia: float = 6_500.0  # lo que la planta descarga en su horario normal
    #: Horario normal de recepción (de 6 a 22 h); fuera de él solo se descarga con turno extra.
    horas_recepcion: tuple[int, int] = (6, 22)
    turno_t: float = 1_000.0  # lo que agrega un turno nocturno (de 22 a 6 h)
    #: Peso de cada hora del día en las llegadas (0 h … 23 h): los camiones salen de la chacra
    #: después de cosechar con el rocío ya seco, así que llegan sobre todo de tarde y al anochecer.
    perfil_llegada: tuple[float, ...] = (
        0.2, 0.2, 0.1, 0.1, 0.1, 0.2, 0.4, 0.6, 0.8, 1.0, 1.0, 1.1,
        1.2, 1.4, 1.6, 1.8, 1.9, 1.9, 1.8, 1.6, 1.3, 1.0, 0.6, 0.4,
    )  # fmt: skip
    #: Cuánto cambia la llegada de un día a otro dentro de la semana: pesos uniformes 1 ± 0,3
    #: (lluvias que frenan la cosecha, cosechadoras que se mueven de chacra).
    variacion_diaria: float = 0.3
    paciencia_h: int = 24  # el camión que espera un día sin descargar se va (cola tolerada)
    horas_vaciado: int = 48  # al terminar la campaña, horas sin llegadas para vaciar la fila
    replicas: int = 200  # para mostrar un año
    #: Réplicas por campaña al evaluar reglas en las 23 campañas (todas en un solo lote).
    replicas_evaluacion: int = 50
    semilla: int = SEMILLA + 2


SUPUESTOS_CAMIONES = SupuestosCamiones()

#: Campañas con los cinco meses completos (nov-mar) en los datos 2001-2024.
PRIMERA_CAMPANA = 2002
ULTIMA_CAMPANA = 2024

# Rendimiento simulado: ver ``simulacion.respuesta`` y docs/metodo.md.
RENDIMIENTO_BASE_T_HA = 2.75
RUIDO_RELATIVO = 0.06
RENDIMIENTO_MINIMO_T_HA = 0.4

# Curva de llegada: campana de 12 semanas desde mediados de marzo.
SEMANAS = 12
PICO_SEMANA = 4.2
ANCHO_SEMANAS = 1.9
SEMANAS_POR_ATRASO = 0.8

#: La predicción del modelo se recorta a este rango (t/ha relativas), igual que la página.
LIMITES_RENDIMIENTO = (0.3, 3.4)

# Sensibilidad: los mismos rangos que los controles de la página.
LLUVIA_PCT = tuple(range(-40, 41, 5))
CAPACIDADES_T_DIA = tuple(float(c) for c in range(3000, 12001, 250))

#: Días de cola tolerados para la optimización de la capacidad de recepción.
DIAS_COLA_OBJETIVO = (0.0, 1.0, 2.0, 3.0)
