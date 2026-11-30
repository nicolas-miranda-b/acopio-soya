# Pronóstico de acopio de soya

[![CI](https://github.com/nicolas-miranda-b/acopio-soya/actions/workflows/ci.yml/badge.svg)](https://github.com/nicolas-miranda-b/acopio-soya/actions/workflows/ci.yml) · **Demo interactiva:** <https://nicolas-miranda-b.github.io/proyectos/acopio/>

**¿Cuánta soya va a llegar, en qué semanas, me alcanza la planta y qué conviene contratar antes de
la cosecha?**

> **In English.** Soybean intake forecast and harvest-capacity decision for a grain elevator in
> Santa Cruz, Bolivia. Real November–March rainfall for five producing zones (NASA POWER,
> 2001–2024) drives simulated yields; three yield models (linear, quadratic, piecewise plateau)
> are compared with leave-one-season-out validation and the piecewise model is kept. Expected
> production becomes a 12-week arrival curve per zone. A simulated intake network (the company's
> plant, a third-party elevator that charges per tonne, rentable silo bags in each zone, extra
> night shifts, freight per tonne-km and a penalty for grain lost to competitors) is then planned
> three ways for a dry, a normal and a wet season: the usual rule (everything to the plant, a
> tolerated queue, nothing contracted), a weekly program solved knowing the season, and a
> two-stage program that fixes whole silo bags and night shifts before the harvest and minimizes
> the average cost over the 23 historical seasons, each with the same weight (sample average
> approximation). What is contracted is solved as a mixed-integer program
> (`scipy.optimize.milp`, HiGHS, to proven optimality, with an explicit tie-break) and the weekly
> operation as a linear program. The README states what to contract, how much it saves on
> average, the value of perfect information, how many seasons are left short when each season is
> decided without it (leave-one-season-out, operated with its simulated harvest), and how the
> decision moves with each assumption. Rainfall is
> real; areas, yields, plant, network costs and savings are **simulated scenarios**, not measured
> results. Currency: bolivianos (Bs); quantities: tonnes (t); horizon: one harvest season. Every
> figure in this README comes from `make reproducir`.

**Demo interactiva:** <https://nicolas-miranda-b.github.io/proyectos/acopio/> ·
**Código:** <https://github.com/nicolas-miranda-b/acopio-soya>

## Recorrido de 3 minutos

1. **La recomendación** (30 s), aquí abajo: qué contratar antes de la cosecha, cuánto ahorra y en
   qué año no alcanza.
2. **[`planes.png`](docs/img/planes.png)** (40 s): costo y soya sin atender de los tres planes en
   cada escenario. Mirar el año normal: es donde el plan habitual pierde soya.
3. **[`uso_capacidad.png`](docs/img/uso_capacidad.png)** (40 s): semana a semana, de dónde sale la
   capacidad con el plan robusto (planta, turnos extra, acopio de terceros) y cuánta cola queda.
4. **[`llegadas.png`](docs/img/llegadas.png)** (30 s): la línea base, cuánta soya llega cada
   semana contra lo que la planta recibe.
5. **[`modelos.png`](docs/img/modelos.png)** (30 s): de dónde sale la cosecha, los tres modelos de
   rendimiento y su error dejando cada campaña fuera.
6. **Validación y Sensibilidad** (10 s): la decisión probada en las 23 campañas, también
   decidiendo cada una sin ella, y con otros supuestos.

## La pregunta

Una planta acopiadora del oriente de Bolivia recibe casi toda la soya de verano entre mediados de
marzo y fines de mayo. Si en una semana llega más grano del que puede pesar, muestrear, secar y
descargar, se forman filas de camiones: el productor espera, el grano húmedo se calienta y otra
planta se queda con el volumen. Lo que lo evita se contrata antes, sin saber cómo viene el año:
turnos extra de recepción, silo bolsa para que el productor guarde en el campo y entregue después,
o cupo en un acopio de terceros.

La lluvia de noviembre a marzo pesa mucho en cuánto rinde la soya de verano en Santa Cruz. Este
proyecto arma la cadena completa, de la lluvia a la fila en la balanza, la corre con veranos
secos, normales y lluviosos, y termina en una decisión: cuánto silo bolsa y cuántos turnos
contratar, cuánto se ahorra frente a lo de siempre y en qué año no alcanza. Todas las cifras de
plata están en **bolivianos (Bs)**, las cantidades en **toneladas (t)** y el horizonte es **una
campaña** (12 semanas de llegada desde mediados de marzo).

<!-- cifras:inicio -->
<!-- Este bloque lo escribe `make reproducir` (python -m acopio report) desde outputs/resumen.json. No lo edites a mano. -->

## Recomendación

**Antes de la cosecha: reservar 9 turnos extra de recepción en la planta (2 en la semana del 14 de abril, 6 en la del 21 y 1 en la del 28) y no contratar silo bolsa.** Lo que en el pico no entre se manda al acopio de terceros (Pailón), con su cupo de 500 t/día a Bs 80/t, que se paga solo si se usa.

- **Ahorra Bs 635 mil por campaña** frente al plan habitual, en promedio sobre las 23 campañas, cada una con su cosecha pronosticada (Bs 15,57 millones contra 14,94). En un año como el normal (2021) ahorra Bs 1,38 millones y no deja soya sin atender, contra 11.141 t del habitual; en el seco y el lluvioso cuesta Bs 180 mil más: es lo que se paga por tener la capacidad reservada sin usarla.
- **Probada fuera de muestra, queda corta en 1 de las 23 campañas** (2004: 2.574 t sin atender). Cada campaña se decide con el modelo y las otras 22, y se opera con lo que de verdad cosechó (la cosecha simulada, no la pronosticada): el robusto ahorra en promedio Bs 600 mil por campaña, contra Bs 635 mil dentro de muestra; los turnos que se habrían reservado van de 8 a 9; el habitual deja soya sin atender en 14 de 23. Dentro de muestra, con la cosecha pronosticada que usa la decisión, el robusto no deja soya sin atender en ninguna (Validación).
- **Por qué 9 turnos:** un turno cuesta Bs 20.000 en todas las campañas y recibe soya solo en las que aprietan (con los 9, en 21 de 23). El noveno ahorra en promedio Bs 20.336 por campaña en flete, tarifa del tercero y soya perdida, más de lo que cuesta (con 8, el costo medio sube Bs 336); un décimo ahorraría Bs 17.394, menos (con 10, sube Bs 2.606). El programa entero hace esa cuenta para todas las semanas a la vez y, si dos repartos entre semanas cuestan lo mismo, elige el que menos grano deja esperando. Redondear hacia arriba lo que pedía el programa lineal (3, 6 y 0,29 turnos) daría 10 turnos y costaría Bs 2.606 más por campaña.
- **Por qué sin silo bolsa:** el silo cuesta Bs 35 por tonelada de capacidad y un turno extra recibe la tonelada por Bs 20: el robusto no lo contrata, y sabiendo el año el perfecto solo contrata 200 t en el normal (1 bolsa), para lo poco que no cubre un turno entero. Con el turno a Bs 40.000, el robusto contrataría 3.400 t de silo (Sensibilidad).
- **Saber cómo viene el año vale Bs 101 mil por campaña** (valor de la información, promedio sobre las 23 campañas): el plan perfecto, que también contrata bolsas y turnos enteros pero sabiendo el año, cuesta Bs 14,84 millones contra 14,94 del robusto. Es lo máximo que convendría pagar por un pronóstico perfecto de la lluvia, solo para esta decisión; fuera de muestra, con la cosecha que de verdad llegó, vale Bs 150 mil.

Los tres planes en los tres escenarios que se muestran y en promedio sobre las 23 campañas, en Bs y t de la campaña (12 semanas de llegada): **costo total en millones de Bs · soya sin atender**.

| Plan | Seco (2016) | Normal (2021) | Lluvioso (2008) | Promedio en las 23 campañas |
| :-- | --: | --: | --: | --: |
| Habitual | 11,48 · 0 t | 17,43 · 11.141 t | 14,67 · 0 t | 15,57 · 5.685 t |
| Robusto (dos etapas) | 11,66 · 0 t | 16,05 · 0 t | 14,85 · 0 t | 14,94 · 0 t |
| Perfecto (sabiendo el año) | 11,48 · 0 t | 15,98 · 0 t | 14,67 · 0 t | 14,84 · 0 t |

Lo que contrata y usa cada plan:

| Plan | Seco (2016) | Normal (2021) | Lluvioso (2008) |
| :-- | --: | --: | --: |
| Habitual | nada | nada | nada |
| Robusto (dos etapas) | 9 turnos | 9 turnos · 2.141 t a terceros | 9 turnos |
| Perfecto (sabiendo el año) | nada | 11 turnos · 200 t de silo | nada |

De dónde sale el costo en el año normal (2021):

| Millones de Bs | Habitual | Robusto (dos etapas) | Perfecto (sabiendo el año) |
| :-- | --: | --: | --: |
| Flete | 15,056 | 15,697 | 15,758 |
| Tarifa del tercero | 0,000 | 0,171 | 0,000 |
| Silo bolsa | 0,000 | 0,000 | 0,007 |
| Turnos extra | 0,000 | 0,180 | 0,220 |
| Penalidad (soya sin atender) | 2,373 | 0,000 | 0,000 |
| **Total** | 17,429 | 16,048 | 15,985 |

![Costo y soya sin atender de los planes habitual, robusto y perfecto en los tres escenarios](docs/img/planes.png)

![Uso de la capacidad semana a semana con el plan robusto: planta, turnos extra, acopio de terceros y cola](docs/img/uso_capacidad.png)

## Datos y licencias

Tres clases de cifras, que no valen lo mismo:

|  | Qué es | Origen y licencia |
| :-- | :-- | :-- |
| **Clima observado** | Lluvia mensual de cada zona, 2001 a 2024; coordenadas de las cinco zonas (centro urbano). | **Real.** NASA POWER (PRECTOTCORR), comunidad AG, reanálisis MERRA-2 corregido ([`data/LEEME.md`](data/LEEME.md)). Uso libre citando la fuente. |
| **Volúmenes simulados** | Superficie por zona (60.000 a 240.000 ha), rendimientos (una regla que responde a la lluvia real), participación de la planta (12 %), curva de llegada y capacidad (6.500 t/día). | **Simulado** en el orden de magnitud de la región ([`simulacion.py`](src/acopio/simulacion.py), [`config.py`](src/acopio/config.py)). |
| **Ahorro de escenario** | Costos y ahorros de la red de acopio: ubicaciones, flete, tarifa del tercero, silo bolsa, turnos y penalidad. | **Supuestos** con nombre (tabla de Método). El ahorro es lo que da el modelo con esos supuestos en campañas que ocurrieron, no un ahorro medido. |

Ninguna cifra sale de un cliente ni de una empresa real. El calendario es nominal: semanas de 2025 desde el lunes 17 de marzo.

Lluvia: *These data were obtained from the NASA Langley Research Center (LaRC) POWER Project funded through the NASA Earth Science/Applied Science Program.* Código bajo licencia MIT ([`LICENSE`](LICENSE)).

![Lluvia de noviembre a marzo por zona y campaña, con los escenarios marcados](docs/img/lluvia_campanas.png)

## Método

```
lluvia nov-mar ──► rendimiento ──► acopio por zona ──► llegada semanal ──► red: dónde se recibe cada semana
 (NASA POWER)     (modelo validado)  (ha simuladas)     (curva por zona)    (programa entero mixto, HiGHS)
```

1. **Lluvia de campaña**: noviembre a marzo, 23 campañas (2002 a 2024) en cinco zonas.
2. **Rendimiento**: lineal, cuadrático y por tramos, comparados dejando una campaña fuera; se elige el más simple a menos de un error estándar del mejor (por tramos).
3. **Llegada**: hectáreas × rendimiento × participación, repartido en una curva de 12 semanas por zona.
4. **Escenarios para mostrar**: la campaña más seca, la mediana y la más lluviosa por la lluvia media de las cinco zonas. Las tablas y figuras los usan; la decisión no.
5. **Plan habitual**: todo a la planta propia; lo que pasa de 1 día de cola se va a la competencia. Es una simulación, no se optimiza.
6. **Plan perfecto**: un programa semanal que decide cuánto manda cada zona a cada destino, cuánto guarda en silo bolsa, cuántas bolsas y turnos extra contrata (enteros) y cuánto queda sin atender, sabiendo el año. Lo que se contrata se resuelve como programa entero mixto (`scipy.optimize.milp`, HiGHS) y la operación, con eso fijo, como programa lineal (`scipy.optimize.linprog`).
7. **Plan robusto**: el mismo programa en dos etapas sobre las 23 campañas, cada una con peso 1/23 (promedio muestral). Primero, el silo por zona y los turnos por semana, sin saber el año; después, la mejor operación de cada campaña con eso. Bolsas y turnos son enteros y el programa se resuelve hasta probar el óptimo; si dos contratos cuestan lo mismo, se elige el que menos grano deja esperando y, si aún empatan, el que pone bolsas y turnos en las primeras zonas y semanas de la lista. No se usan pesos por tercil: las campañas que representan al seco y al lluvioso son las de menos soya de su tercil, así que esos pesos suponían que la planta se aprieta en el 30 % de las campañas, contra 15 de 23 en la historia.

El costo esperado, el valor de la información y el ahorro del robusto son promedios sobre las 23 campañas, así que no dependen de qué campaña representa cada tercil.

La formulación completa está en [`docs/metodo.md`](docs/metodo.md). **Supuestos de la red** (Bs y t, por campaña):

| Supuesto | Valor | De dónde sale |
| :-- | :-- | :-- |
| Planta propia (Montero) | 6.500 t/día, 6 días por semana | La planta del pronóstico. Ubicada en el corredor agroindustrial del Norte Integrado (−17,34; −63,25). |
| Acopio de terceros (Pailón) | cupo de 500 t/día, 6 días; Bs 80/t recibida | El otro polo de silos de la región. En plena cosecha recibe a sus propios clientes y le da a la empresa un cupo chico; la tarifa cubre recepción, secado y almacenaje. |
| Flete | Bs 0,60 por t·km; ruta = línea recta × 1,3 | Camión de 28 t que vuelve vacío. El factor 1,3 cubre caminos, puentes y rodeos. |
| Silo bolsa | Bs 35/t de capacidad por campaña; hasta 6.000 t por zona; bolsas de 200 t | Bolsa, embolsado y extracción. El tope son las bolsas y embolsadoras libres en la zona en plena cosecha. |
| Turno extra | Bs 20.000 por turno; agrega 1.000 t ese día; hasta 6 por semana | Un turno nocturno en un día de recepción: personal con recargo, laboratorio y energía. Agrega menos que un turno normal porque la secadora limita. |
| Penalidad | margen de Bs 150/t + el flete a la planta | Lo que se pierde si la soya se va a la competencia: el margen de acopio (lo que se gana entre comprar en la zona y vender, antes del flete). Se suma el flete porque la tonelada que no llega no lo paga: así perder soya cuesta el margen en todas las zonas. |
| Cola tolerada | 1 día de recepción (6.500 t en la planta) | Un camión con soya recién cosechada espera hasta un día; más que eso, el grano húmedo se calienta y el productor entrega en otra planta. |
| Escenarios de la decisión | las 23 campañas 2002-2024, peso 1/23 cada una | Promedio muestral: el costo esperado es el promedio de lo que habría costado cada campaña que ocurrió. Seco, normal y lluvioso son tres de ellas y solo se muestran. |

Las rutas, con el rodeo de 1,3:

| Zona | Ruta a la planta (km) | Ruta al tercero (km) | Flete a la planta (Bs/t) | Flete al tercero (Bs/t) | Penalidad (Bs/t) |
| :-- | --: | --: | --: | --: | --: |
| Cuatro Cañadas | 120 | 73 | 72 | 44 | 222 |
| San Julián | 107 | 109 | 64 | 66 | 214 |
| San Pedro | 82 | 160 | 49 | 96 | 199 |
| Mineros | 32 | 105 | 19 | 63 | 169 |
| Charagua | 354 | 315 | 213 | 189 | 363 |

## Línea base: el plan habitual

Cada zona entrega todo en la planta propia más cercana (la empresa tiene una: Montero), sin silo bolsa ni turnos extra. Lo que no se recibe en la semana hace cola, y lo que pasa de 1 día de cola (6.500 t) se va a otra planta. La planta recibe 6.500 t/día, 6 días por semana: 39.000 t por semana.

- **Año normal (2021): llegan 246 mil t**, con el pico la semana del 21 de abril (289 camiones por día). Durante 3 semanas llega más de lo que la planta recibe: si todos esperaran, la cola llegaría a 17.641 t (2,7 días); con el tope de 1 día, **11.141 t se van a la competencia** y la campaña cuesta Bs 17,43 millones (flete 15,06 y penalidad 2,37).
- **El año que más aprieta a la planta es el normal**, no el seco ni el lluvioso: la sequía y el exceso de agua bajan la cosecha, y con menos grano la recepción alcanza.
- **Para que la cola no pase de 1 día en un año normal hacen falta 7.087 t/día** de recepción; para que no haya cola, 8.087 t/día.

**Escenarios** (campañas reales elegidas por la lluvia media de las cinco zonas):

|  | Seco (2016) | Normal (2021) | Lluvioso (2008) |
| :-- | --: | --: | --: |
| Lluvia nov-mar (media de las 5 zonas) | 497 mm | 656 mm | 1.038 mm |
| Soya que llega a la planta | 187 mil t | 246 mil t | 213 mil t |
| Semana pico (desde el lunes) | 21 de abril | 21 de abril | 21 de abril |
| Llegada en la semana pico | 36.923 t | 48.522 t | 41.629 t |
| Camiones por día en la semana pico | 220 | 289 | 248 |
| Semanas sobre la capacidad | 0 | 3 | 1 |
| Peor cola si todos esperaran | sin cola | 17.641 t (2,7 días) | 2.629 t (0,4 días) |
| Cola al cierre de la semana 12 | 0 t | 0 t | 0 t |
| Se va a la competencia (cola de más de 1 día) | 0 t | 11.141 t | 0 t |
| Costo del plan habitual (flete y penalidad) | Bs 11,48 millones | Bs 17,43 millones | Bs 14,67 millones |

![Llegada semanal de soya a la planta contra su capacidad, en un año seco, uno normal y uno lluvioso](docs/img/llegadas.png)

**Capacidad mínima de recepción** (t/día) para que la peor cola no pase de N días:

| Cola tolerada | Seco (2016) | Normal (2021) | Lluvioso (2008) | Los tres |
| :-- | --: | --: | --: | --: |
| Sin cola | 6.154 | 8.087 | 6.939 | 8.087 |
| Cola de hasta 1 día | 5.390 | 7.087 | 6.095 | 7.087 |
| Cola de hasta 2 días | 5.120 | 6.733 | 5.783 | 6.733 |
| Cola de hasta 3 días | 4.877 | 6.412 | 5.508 | 6.412 |

## Validación

**Modelos de rendimiento** (validación dejando cada campaña fuera, 23 campañas × 5 zonas). Elegido: por tramos. Tiene el menor error fuera de muestra (0,119 t/ha; el lineal 0,301 y el cuadrático 0,149) y ningún modelo más simple queda dentro de un error estándar (0,010 t/ha), así que la complejidad extra se paga.

| Modelo | Parámetros | MAE dentro (t/ha) | R² dentro | MAE fuera (t/ha) | Error estándar | R² fuera |
| :-- | --: | --: | --: | --: | --: | --: |
| Lineal | 2 | 0,281 | 0,34 | 0,301 | ± 0,034 | 0,19 |
| Cuadrático | 3 | 0,140 | 0,85 | 0,149 | ± 0,012 | 0,84 |
| Por tramos **(elegido)** | 5 | 0,115 | 0,89 | 0,119 | ± 0,010 | 0,88 |

Como los rendimientos son simulados, se puede comparar lo estimado con la regla que los generó. El método encuentra el quiebre seco a 20 mm del verdadero; el húmedo, con una caída suave y pocas campañas muy lluviosas, queda a 130 mm:

|  | Con qué se simuló | Estimado por tramos |
| :-- | --: | --: |
| Quiebre seco (mm) | 650 | 670 |
| Quiebre húmedo (mm) | 900 | 770 |
| Meseta (t/ha) | 2,75 | 2,79 |
| Pendiente bajo el quiebre seco (t/ha cada 100 mm) | 0,53 | 0,49 |
| Pendiente sobre el quiebre húmedo (t/ha cada 100 mm) | −0,20 | −0,14 |

![Rendimiento según la lluvia con los tres modelos y su error dejando cada campaña fuera](docs/img/modelos.png)

**La decisión en las 23 campañas.** Cada campaña con su cosecha pronosticada, operada con lo que contrata cada plan (Bs y t por campaña):

| Plan | Contrata | Costo medio (millones de Bs) | Sin atender medio (t) | Campañas con soya sin atender |
| :-- | :-- | --: | --: | --: |
| Habitual | nada | 15,57 | 5.685 | 15 de 23 |
| Robusto (dos etapas) | 9 turnos | 14,94 | 0 | 0 de 23 |
| Perfecto (sabiendo el año) | lo justo para cada campaña | 14,84 | 0 | 0 de 23 |

El robusto se decide con las mismas 23 campañas con que se evalúa: es su desempeño dentro de muestra, no un pronóstico de una campaña nueva.

**La decisión fuera de muestra.** Para cada una de las 23 campañas, el modelo (por tramos) se ajusta sin ella, se pronostican las otras 22 y se decide con ellas el silo y los turnos; después la campaña se opera con lo que de verdad cosechó (el rendimiento simulado, con su ruido, no el pronosticado). Bs y t por campaña:

| Plan | Contrata | Costo medio (millones de Bs) | Sin atender medio (t) | Campañas con soya sin atender |
| :-- | :-- | --: | --: | --: |
| Habitual | nada | 15,58 | 5.797 | 14 de 23 |
| Robusto (dos etapas) | 8 a 9 turnos, decididos sin la campaña | 14,98 | 112 | 1 de 23 (2004) |
| Perfecto (sabiendo el año) | lo justo para cada campaña | 14,83 | 0 | 0 de 23 |

No es una prueba en el tiempo: para decidir una campaña se usan también las que vinieron después. El detalle por campaña está en `outputs/red_fuera.csv`.

**Los programas.** Los tres planes pasan por la misma cuenta de costo y las mismas restricciones (`red.verificar`): el grano se conserva por zona y en total, ningún destino recibe más que su capacidad, el silo no pasa de lo contratado ni del tope, la cola no pasa de lo tolerado. Las pruebas comprueban además que el perfecto nunca cuesta más que el habitual ni que el robusto, que con más capacidad no sube lo sin atender, casos chicos resueltos a mano, que la decisión entera es la mejor de todas las posibles en un caso chico (y redondear hacia arriba no), que no depende del orden de las campañas y que dos corridas dan lo mismo ([`tests/test_red.py`](tests/test_red.py)).

**La demo web** calcula con la clave `modelo_tramos`, el modelo elegido, y da las mismas cifras que el repo, salvo redondeo: la página toma la lluvia en mm enteros y el acopio se aparta en menos de 0,1 %. La clave `modelo` (cuadrático) sigue en el JSON para una página que no traiga la nueva:

| Escenario | Acopio (página / repo) | Semanas sobre (página / repo) | Días de cola (página / repo) | Sin `modelo_tramos`, con el cuadrático (acopio · cola) |
| :-- | --: | --: | --: | --: |
| Seco (2016) | 186 mil t / 187 mil t | 0 / 0 | 0,0 / 0,0 | 192 mil t · 0,0 días |
| Normal (2021) | 246 mil t / 246 mil t | 3 / 3 | 2,7 / 2,7 | 238 mil t · 2,0 días |
| Lluvioso (2008) | 213 mil t / 213 mil t | 1 / 1 | 0,4 / 0,4 | 202 mil t · 0,1 días |

## Sensibilidad

**La decisión con otros supuestos** (el robusto se vuelve a decidir sobre las 23 campañas con cada cambio; ahorro y valor de la información promedio por campaña):

| Supuesto | Cambio | Silo bolsa (t) | Turnos | Ahorro frente al habitual | Valor de la información | Campañas cortas con el robusto (de 23) |
| :-- | :-- | --: | --: | --: | --: | --: |
| Caso |  | 0 | 9 | Bs 635 mil | Bs 101 mil | 0 |
| Margen de acopio | 150 → 75 Bs/t | 0 | 9 | Bs 209 mil | Bs 101 mil | 0 |
| Margen de acopio | 150 → 300 Bs/t | 0 | 9 | Bs 1,49 millones | Bs 101 mil | 0 |
| Silo bolsa | 35 → 17,5 Bs/t | 9.400 | 0 | Bs 659 mil | Bs 94 mil | 0 |
| Turno extra | 20.000 → 40.000 Bs | 3.400 | 0 | Bs 553 mil | Bs 100 mil | 1 |
| Cupo del acopio de terceros | 500 → 0 t/día | 0 | 11 | Bs 609 mil | Bs 127 mil | 4 |
| Cupo del acopio de terceros | 500 → 1.000 t/día | 0 | 9 | Bs 635 mil | Bs 101 mil | 0 |
| Cola tolerada | 1 → 0 días | 1.000 | 13 | Bs 1,21 millones | Bs 129 mil | 1 |
| Cola tolerada | 1 → 2 días | 0 | 2 | Bs 184 mil | Bs 49 mil | 0 |

Lo que conviene contratar se mueve con cola tolerada, cupo del acopio de terceros, silo bolsa y turno extra; no con margen de acopio. El ahorro frente al habitual es lo que más cambia con margen de acopio (Bs 635 mil en el caso, Bs 1,49 millones con 300 Bs/t): mide sobre todo la soya que el habitual deja ir.

**Lluvia**: soya que llega a la planta si la lluvia de la campaña cambia:

| Escenario | −40 % | −20 % | 0 % | +20 % | +40 % |
| :-- | --: | --: | --: | --: | --: |
| Seco (2016) | 93 mil t | 140 mil t | 187 mil t | 233 mil t | 244 mil t |
| Normal (2021) | 134 mil t | 194 mil t | 246 mil t | 243 mil t | 228 mil t |
| Lluvioso (2008) | 240 mil t | 236 mil t | 213 mil t | 186 mil t | 160 mil t |

En el normal, +20 % de lluvia baja el acopio de 246 mil t a 243 mil t; con la regla con que se simuló, sube de 243 mil t a 246 mil t. La baja la pone el modelo, no la lluvia: el quiebre húmedo estimado queda en 770 mm, contra 900 de la regla, porque con pocas campañas muy lluviosas el exceso de agua queda mal medido (Validación).

![Soya que llega a la planta según cuánto cambia la lluvia de cada escenario](docs/img/produccion_lluvia.png)

**Capacidad**: días de cola en el peor momento, sin tope de cola:

| Días de cola con… | 3.000 t/día | 4.500 t/día | 6.000 t/día | 6.500 t/día | 7.500 t/día | 9.000 t/día | 12.000 t/día |
| :-- | --: | --: | --: | --: | --: | --: | --: |
| Seco (2016) | 19,3 | 4,8 | 0,1 | 0,0 | 0,0 | 0,0 | 0,0 |
| Normal (2021) | 34,9 | 13,3 | 4,4 | 2,7 | 0,5 | 0,0 | 0,0 |
| Lluvioso (2008) | 25,9 | 7,7 | 1,3 | 0,4 | 0,0 | 0,0 | 0,0 |

![Semanas sobre la capacidad según la lluvia y la capacidad de recepción, en los tres escenarios](docs/img/sensibilidad.png)
<!-- cifras:fin -->

## Límites

- **El ajuste muestra el método, no un hallazgo.** Los rendimientos se simularon a partir de la
  lluvia con una regla conocida, así que era de esperar que el modelo la encontrara. Lo que sí
  enseña: cómo se comparan modelos sin engañarse (dejando campañas enteras fuera) y cuánto se
  puede recuperar con 23 campañas. Con esa cantidad, el quiebre de exceso de agua no se identifica
  bien.
- **Los costos de la red son supuestos.** Flete, tarifa y cupo del tercero, silo bolsa, turnos y
  margen están en el orden de magnitud de la región, no son cotizaciones. El ahorro es de
  escenario: lo que da el modelo con esos supuestos, no lo que ahorró alguien. La tabla de
  sensibilidad dice cuáles mueven la decisión.
- **La decisión sale de 23 campañas.** Dentro de muestra (decidida y evaluada con las mismas
  campañas, cada una con su cosecha pronosticada) parece no fallar nunca. La prueba fuera de
  muestra de Validación es la que cuenta: cada campaña decidida sin ella y operada con lo que
  cosechó. Esa prueba deja una campaña fuera pero usa las posteriores, no es una prueba en el
  tiempo; y 23 campañas son pocas para estimar las colas de la distribución: una campaña con más
  soya que todas las de la historia podría quedar más corta.
- **Semanas.** La unidad es la semana: no hay días, horarios ni camiones dentro de ella. Lo que
  se contrata es entero (bolsas de 200 t y turnos) en el robusto y en el perfecto; la operación
  semanal admite fracciones de tonelada. Con turnos enteros hay contratos distintos con el mismo
  costo (un turno una semana antes o después, si la cola pasa el grano de una a otra): el
  programa elige el que menos grano deja esperando, pero el reparto exacto entre semanas vale
  menos que el total.
- **La cola no cuesta hasta el tope.** La espera de los camiones (estadía) y la pérdida de calidad
  del grano que espera no se cobran; con ese costo, el silo bolsa y los turnos valdrían más. Lo
  que pasa del tope se pierde entero, sin términos medios.
- **El silo se cobra por capacidad.** Una bolsa se llena una sola vez: un plan que llenara, vaciara
  y volviera a llenar la misma capacidad pagaría de menos.
- **El tercero no pide compromiso.** Su cupo se paga solo si se usa; en la realidad puede pedir
  volumen comprometido antes de la cosecha, y en un año grande puede no tener lugar.
- **Lo perdido no tiene dueño fijo.** Perder una tonelada cuesta el margen en cualquier zona, así
  que el programa puede repartir lo sin atender entre zonas de varias formas con el mismo costo:
  se informan totales, no zonas.
- **La lluvia de la campaña se toma entera.** Cada escenario usa noviembre a marzo de un verano
  que ya pasó. En enero solo se conocen noviembre y diciembre: un pronóstico de verdad combinaría
  esos dos meses con escenarios (o un pronóstico estacional) para febrero y marzo.
- **Charagua es la zona seca del caso, no zona sojera central.** Está en el Chaco (−19,79;
  −63,20), al sur de la zona de producción: llueve en promedio 515 mm de noviembre a marzo (303 a
  768 mm), contra 720 a 750 mm en las otras cuatro. Se dejó para que el caso tenga una zona
  donde la sequía pesa casi todos los años; con 60.000 ha y factor 0,86 aporta un 5 % de la soya
  que llega a la planta, así que la decisión casi no depende de ella. Con datos de una acopiadora
  se usarían las zonas que de verdad le entregan.
- **Pocas campañas, lluvia de punto, solo lluvia.** 23 veranos son 23 climas; cada zona es una
  celda de MERRA-2 (unos 55 × 65 km) en su centro urbano; el rendimiento real también depende de
  la siembra, la temperatura, las plagas y el manejo, y la lluvia de abril mueve la curva de
  llegada, que aquí es fija.
- **Participación y capacidad fijas.** La parte que llega a la planta depende del precio, del
  crédito al productor y de la competencia, y la recepción depende de la secadora, el calador y
  los turnos.

## Qué haría falta con datos reales de una acopiadora

- **Boletas de balanza** (fecha y hora de llegada y de salida, productor, origen, peso neto,
  humedad): curvas de llegada reales por zona, la participación de la planta, el rendimiento de
  las campañas pasadas y **cuánto espera un camión antes de irse**, que fija la cola tolerada.
- **La planta medida**: toneladas por turno de balanza, calador, fosa y secadora, de día y de
  noche, para saber cuánto agrega de verdad un turno extra y cuánto cuesta (planilla con recargo,
  energía).
- **Contratos y cotizaciones**: flete por ruta, tarifa y cupo del acopio de terceros (y si pide
  volumen comprometido), precio de las bolsas y del embolsado, y el margen por tonelada para la
  penalidad.
- **Orígenes y caminos**: dónde están las chacras que entregan y las distancias por camino
  (OpenStreetMap) en lugar de una línea recta desde el centro de cada zona.
- **Superficies sembradas declaradas** e **imágenes satelitales** (NDVI de Sentinel-2 entre enero y
  febrero) para corregir la cosecha durante la campaña.
- **Escenarios con probabilidades**: un pronóstico estacional (El Niño, La Niña) que dé más peso a
  las campañas parecidas a la que viene, en lugar de las 23 con el mismo peso.
- **Prueba hacia atrás con datos reales**: aquí cada campaña se decide sin ella y se opera con la
  cosecha simulada. Con boletas, el plan que se habría decidido en enero de cada campaña, solo con
  las anteriores, contra lo que de verdad llegó y costó.

## Cómo reproducir

Python 3.12. No hace falta internet: la lluvia y las respuestas crudas de NASA POWER están en
`data/`.

```bash
git clone https://github.com/nicolas-miranda-b/acopio-soya
cd acopio-soya
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"
make check        # ruff (lint y formato), mypy estricto sobre src y tests, pytest
make reproducir   # build + report + export-web
```

`make reproducir` corre:

| Comando | Escribe |
|---|---|
| `python -m acopio build` | `outputs/campanas.csv`, `validacion.csv`, `validacion_por_campana.csv`, `semanas_{seco,normal,lluvioso}.csv`, `sensibilidad.csv`, `resumen.json` y, de la red, `red_planes.csv`, `red_semanas.csv`, `red_zonas.csv`, `red_campanas.csv`, `red_fuera.csv` (cada campaña decidida sin ella), `red_sensibilidad.csv` y `red.json` |
| `python -m acopio report` | las figuras de `docs/img/`, `outputs/reporte.md` y el bloque de cifras de este README |
| `python -m acopio export-web` | `outputs/web/agro.json`: las claves de hoy de la demo web, sin cambios (lo compara con `data/referencia/agro.json`), más `modelo_tramos` y `red` |

Todo es determinista. La semilla (20261129) fija los rendimientos simulados, y los programas se
resuelven hasta el óptimo con un desempate explícito cuando hay varios (el que menos grano deja
esperando y, si aún empatan, el orden de la lista), así que la solución no depende de cuál
encuentra primero el solver: dos corridas dan
los mismos archivos, en Linux y en Windows, y la CI comprueba que las tablas y el README
versionados son los que salen del código. `build` tarda alrededor de medio minuto: rehace la
decisión una vez por cada campaña dejada fuera. `make lluvia` rearma `data/lluvia_scz.json` desde las respuestas guardadas;
`python -m acopio bajar-lluvia --refrescar` las vuelve a pedir a la API.

## Para la página: claves nuevas de `agro.json`

`export-web` solo **agrega** dos claves al final; `zonas`, `campanas`, `historia`, `modelo` y
`planta` quedan iguales (la prueba `tests/test_web.py` lo exige). Tipos como en TypeScript; los
montos en Bs y las toneladas van enteros.

```ts
modelo_tramos: {
  nivel: number            // t/ha relativas en la meseta
  pendiente_seca: number   // t/ha por cada 1 (= 1.000 mm) bajo el quiebre seco
  pendiente_humeda: number // t/ha por cada 1 sobre el quiebre húmedo (negativa)
  quiebre_seco: number     // en miles de mm (0,67 = 670 mm)
  quiebre_humedo: number   // en miles de mm
  limites: [number, number] // recorte de las t/ha relativas, el mismo que usa la página
  elegido: boolean         // true: es el modelo que eligió la validación
  r2: number; mae: number; r2_fuera: number; mae_fuera: number
}

red: {
  aviso: string; moneda: "Bs"; unidad: "t"; horizonte: string; primera_semana: string // "AAAA-MM-DD"
  supuestos: { flete_bs_t_km, rodeo, silo_bs_t, silo_tope_t, silo_bolsa_t, turno_bs, turno_t,
               turnos_tope_semana, margen_bs_t, dias_cola: number }
  destinos: { clave: "planta" | "terceros"; nombre: string; lat: number; lon: number;
              recepcion_t_dia: number; dias_semana: number; tarifa_bs_t: number; propio: boolean }[]
  zonas: { zona: string; destino_habitual: string; km: { planta: number; terceros: number };
           flete_bs_t: { planta: number; terceros: number }; penalidad_bs_t: number }[]
  pesos: {                       // con qué se decide: las campañas históricas, peso igual
    criterio: string; campanas: number[]; peso: number              // peso = 1 / campanas.length
  }
  // Cada campaña decidida sin ella y operada con su cosecha simulada (la prueba que cuenta):
  fuera_de_muestra: {
    criterio: string; n_campanas: number
    esperado_bs: { habitual: number; robusto: number; perfecto: number }
    sin_atender_esperado_t: { habitual: number; robusto: number; perfecto: number }
    campanas_con_sin_atender: { habitual: number[]; robusto: number[]; perfecto: number[] }
    no_alcanza: Record<string, number>   // campaña -> t sin atender con el robusto
    ahorro_robusto_bs: number; valor_informacion_bs: number
    turnos: { min: number; max: number }; silo_t: { min: number; max: number }
    filas: { campana: number; acopio_t: number; pronosticado_t: number; silo_t: number;
             turnos: number; costo_bs: Record<string, number>;
             sin_atender_t: Record<string, number> }[]
  }
  decision: {                                                         // lo que se contrata
    silo_t: Record<string, number>; silo_total_t: number              // por zona
    turnos: number[]; turnos_total: number                            // 12 semanas
    semanas_con_turnos: { semana: string; turnos: number }[]
    costo_contratado_bs: number
    sin_redondear: { silo_t: number; turnos: number[] }   // lo que pedía el programa lineal
    no_alcanza: Record<string, number>   // dentro de muestra: campaña -> t sin atender
    n_campanas: number
    campanas_con_sin_atender: { habitual: number; robusto: number; perfecto: number }  // ídem
    explicacion: {                       // por qué esa cantidad de turnos (Bs por campaña)
      costo_bs: number; costo_un_turno_menos_bs: number | null; costo_un_turno_mas_bs: number | null
      campanas_que_usan_turnos: number
      redondeo_hacia_arriba: { turnos: number[]; turnos_total: number; silo_total_t: number;
                               costo_bs: number; costo_extra_bs: number }
    }
  }
  planes: Record<"seco" | "normal" | "lluvioso", {   // tres de las campañas, para mostrar
    campana: number
    habitual: Plan; robusto: Plan; perfecto: Plan
  }>
  // Promedios sobre todas las campañas de `pesos.campanas` (no sobre los tres escenarios):
  esperado_bs: { habitual: number; robusto: number; perfecto: number }
  sin_atender_esperado_t: { habitual: number; robusto: number; perfecto: number }
  valor_informacion_bs: number   // esperado_bs.robusto − esperado_bs.perfecto
  ahorro_robusto_bs: number      // esperado_bs.habitual − esperado_bs.robusto
}

type Plan = {
  costo_bs: { flete: number; tarifas: number; silo: number; turnos: number; penalidad: number;
              total: number }
  sin_atender_t: number
  recibido_t: { planta: number; terceros: number }
  silo_t: Record<string, number>  // silo bolsa contratado por zona
  turnos: number[]                // turnos extra por semana, enteros
  cola_max_t: number              // planta + tercero, al cierre de la peor semana
  uso: {                          // 12 valores cada uno, semana a semana
    cosecha_t: number[]; planta_t: number[]; terceros_t: number[]; capacidad_planta_t: number[]
    turnos: number[]; silo_t: number[]; cola_t: number[]; sin_atender_t: number[]
  }
}
```

**Modelo por tramos.** Con la lluvia de noviembre a marzo de la zona `mm` (ya movida por el
control de lluvia de la página):

```ts
const m = datos.modelo_tramos
const x = mm / 1000
const y = m.nivel
  + m.pendiente_seca * Math.min(x - m.quiebre_seco, 0)
  + m.pendiente_humeda * Math.max(x - m.quiebre_humedo, 0)
const tHa = Math.min(m.limites[1], Math.max(m.limites[0], y)) * zona.factor
```

Es decir, $\hat y = \nu + \beta_s \min(x - k_1, 0) + \beta_h \max(x - k_2, 0)$ con $x$ en miles de
mm, recortado a `limites` y multiplicado por el factor de la zona. El resto de la cuenta
(hectáreas × t/ha × participación, curva de llegada y cola) no cambia. Es la cuenta que ya hace la
página (`agro.tsx`): da las cifras del repo salvo el redondeo de la lluvia a mm enteros (tabla de
la demo, en Validación).

## Estructura

```
src/acopio/
  config.py       zonas, planta, acopio de terceros y supuestos de la red (lo simulado vive aquí)
  nasa_power.py   cliente de NASA POWER con caché en disco (urllib)
  lluvia.py       lluvia de campaña noviembre-marzo
  simulacion.py   rendimientos simulados que responden a la lluvia
  modelos.py      lineal, cuadrático y por tramos; validación dejando una campaña fuera
  llegada.py      curva de llegada por zona
  cola.py         simulación semanal de la cola de recepción (con tope de cola opcional)
  pronostico.py   producción, escenarios, sensibilidad y capacidad mínima
  red.py          red de acopio: plan habitual, programa entero y lineal (perfecto y en dos etapas)
  prueba_fuera.py la decisión probada fuera de muestra: cada campaña decidida sin ella
  pipeline.py     el cálculo completo
  salidas.py      CSV, resumen.json y red.json
  reporte.py, reporte_red.py, figuras.py   reporte, bloque del README y figuras
  web.py          JSON de la demo web         cli.py                   python -m acopio
tests/            pytest, sin red (con una respuesta grabada de NASA POWER)
data/             lluvia real, respuestas crudas y el JSON actual de la demo
docs/             método y figuras
outputs/          tablas, resumen y reporte (generados)
```
