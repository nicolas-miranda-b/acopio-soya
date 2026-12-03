# Pronóstico de acopio de soya

[![CI](https://github.com/nicolas-miranda-b/acopio-soya/actions/workflows/ci.yml/badge.svg)](https://github.com/nicolas-miranda-b/acopio-soya/actions/workflows/ci.yml) · **Demo interactiva:** <https://nicolas-miranda-b.github.io/proyectos/acopio/>

**¿Cuánta soya va a llegar, en qué semanas, me alcanza la planta y qué conviene contratar antes de
la cosecha?** Una planta acopiadora de Santa Cruz (Bolivia), simulada, frente a la lluvia real de
23 veranos.

<!-- cifras-portada:inicio -->
<!-- Este bloque lo escribe `make reproducir` (python -m acopio report) desde outputs/resumen.json. No lo edites a mano. -->

**La decisión: antes de la cosecha, reservar 12 turnos extra de recepción (3 en la semana del 14 de abril, 6 en la del 21 y 3 en la del 28) y no contratar silo bolsa.** Sale del mismo programa entero que, tolerando 1 día de cola al cierre de cada semana, pedía 9 turnos: una simulación de los camiones hora por hora mostró que con esos se va soya de la fila y, entre 4 colas toleradas (0, medio, 1 y 2 días), eligió medio día, que son 12 turnos. No lo arregla todo: fuera de muestra se siguen yendo 461 t por campaña (1.620 t con 9 turnos) y, en 10 de las 23 campañas, más de 500 t (con 9 turnos, en 11).

**El paso de 9 a 12 turnos descansa en supuestos de llegada horaria simulados, no medidos** (más camiones de tarde, días que cambian ±30 % y 24 h de paciencia en la fila). **Si el camión espera hasta 48 h antes de irse, los 12 turnos dejan de ganarle a los 9: cuestan Bs 70 mil más por campaña.** Con los otros 7 supuestos probados siguen ganando: entre Bs 20 mil por campaña (si el camión espera hasta 36 h antes de irse) y Bs 136 mil (si los camiones llegan parejo las 24 h). El detalle está en «La fila hora por hora».

| Cifra | Valor | Cómo se mide |
| :-- | --: | :-- |
| Ahorro frente a lo de siempre | **Bs 676 mil** por campaña | fuera de muestra: cada una de las 23 campañas decidida sin ella, operada con su cosecha simulada y revisada hora por hora |
| Ahorro frente a los 9 turnos del programa semanal | **Bs 107 mil** por campaña fuera de muestra (Bs 101 mil dentro de muestra) | fuera de muestra: ídem; dentro de muestra: las 23 campañas con su cosecha pronosticada, las mismas con que se eligió la regla. En la cuenta semanal sola, que no ve la fila, los 12 turnos cuestan Bs 70 mil más |
| Soya que se va de la fila | **461 t** por campaña, contra 1.620 t con 9 turnos y 7.101 t con lo de siempre | fuera de muestra |
| Espera media de un camión | **4,2 h**, contra 5,0 h con 9 turnos y 7,5 h con lo de siempre | fuera de muestra |
| Pronóstico del acopio al cosechar | habilidad **65 %** sobre la climatología; el intervalo del 80 % cubre 18 de 23 campañas | CRPS dejando cada campaña fuera |
| Esperar a enero para contratar | vale **Bs 25 mil** por campaña, de Bs 150 mil que valdría saber el año | fuera de muestra, en la cuenta semanal y con el programa de 1 día de cola (no se rehízo con la regla de los 12 turnos) |

Lluvia real (NASA POWER, 2001-2024) y El Niño real (NOAA); superficies, rendimientos, planta, camiones y costos **simulados**: las cifras son de escenario, no medidas.

### Galería

| | |
| :-- | :-- |
| ![Costo según los turnos reservados](docs/img/costo_turnos.png) | ![La fila en la balanza hora por hora](docs/img/cola_horaria.png) |
| **Cuántos turnos.** La cuenta semanal tiene el mínimo en 9; revisada hora por hora, la regla con medio día de cola (12 turnos) cuesta Bs 107 mil menos por campaña fuera de muestra (la figura dibuja la cuenta dentro de muestra: Bs 101 mil). | **La fila hora por hora** en el año normal: con 9 turnos los camiones de la tarde esperan hasta irse. |
| ![Los turnos recomendados con otros supuestos de llegada](docs/img/sensibilidad_horaria.png) | ![Uso de la capacidad con los turnos recomendados](docs/img/uso_capacidad.png) |
| **En qué descansa.** Si el camión espera hasta 48 h antes de irse, los 12 turnos dejan de ganarle a los 9: cuestan Bs 70 mil más por campaña. Con los otros 7 supuestos probados siguen ganando: entre Bs 20 mil por campaña (si el camión espera hasta 36 h antes de irse) y Bs 136 mil (si los camiones llegan parejo las 24 h). | **Semana a semana**, de dónde sale la capacidad con los 12 turnos recomendados (cuenta semanal: no muestra la fila dentro de la semana). |
| ![El acopio semanal en abanico](docs/img/abanico.png) | ![Calibración del pronóstico](docs/img/calibracion.png) |
| **El abanico del acopio** de la campaña normal pronosticada sin ella, al sembrar, en enero y al cosechar. | **Calibración**: los intervalos cubren lo nominal; El Niño no mejora el pronóstico de forma que se sostenga. |
| ![Cuándo decidir](docs/img/decidir_cuando.png) | ![Lluvia de noviembre a marzo por zona y campaña](docs/img/lluvia_campanas.png) |
| **Cuándo decidir**: esperar a enero recupera Bs 25 mil por campaña (cuenta semanal). | **El dato real**: la lluvia de noviembre a marzo de 23 campañas en las cinco zonas (NASA POWER). |
<!-- cifras-portada:fin -->

## Qué técnica y por qué

| Pregunta | Técnica | Por qué esa |
| :-- | :-- | :-- |
| ¿Cuánto rinde la soya con esta lluvia? | Regresión **por tramos** (meseta con dos quiebres) contra lineal y cuadrática, elegida dejando **campañas enteras** fuera y con la regla de un error estándar | La soya no rinde más con más agua sin límite: hay un óptimo. Dejar fuera la campaña entera evita que el modelo «vea» el verano que se prueba en las otras zonas. |
| ¿Qué tan seguro es el pronóstico cuando se decide? | **Ensamble** de lluvias análogas × errores del modelo, con validación **anidada**; **CRPS**, cobertura y PIT contra la climatología | Para contratar capacidad importa la cola de la distribución, no la media. El CRPS premia acertar sin ser más ancho de lo necesario. |
| ¿Ayuda saber si viene El Niño? | Análogos pesados por el **ONI** de la NOAA | Es la señal estacional pública más usada; se prueba fuera de muestra y se informa aunque no ayude. |
| ¿Qué contratar antes de saber el año? | **Programa entero mixto en dos etapas** (HiGHS, `scipy.optimize.milp`) sobre las 23 campañas, hasta el óptimo y con desempate explícito | Turnos y bolsas son enteros: redondear el programa lineal no es óptimo y cambia de una plataforma a otra. |
| ¿Alcanza de verdad, camión por camión? | **Simulación de eventos discretos** de la fila en la balanza, hora por hora, con réplicas sembradas | La cuenta semanal no ve que los camiones llegan de tarde y unos días más que otros. La simulación cobra la soya que se va de la fila. |
| ¿Conviene esperar a enero? | La misma decisión, **fuera de muestra**, tomada con la lluvia de noviembre y diciembre ya caída | Mide el valor de la flexibilidad: cuánto se pagaría por poder contratar más tarde. |

Cada cifra se prueba **fuera de muestra**: cada campaña se decide y se pronostica sin ella, y se
opera con lo que de verdad cosechó (la cosecha simulada, con su ruido). No es una prueba en el
tiempo: para decidir una campaña también se usan las posteriores.

> **In English.** Soybean intake forecast and harvest-capacity decision for a grain elevator in
> Santa Cruz, Bolivia. Real November–March rainfall for five producing zones (NASA POWER,
> 2001–2024) drives simulated yields; a piecewise-plateau yield model is chosen over linear and
> quadratic ones with leave-one-season-out validation. A probabilistic forecast (analog-rainfall ×
> nested out-of-sample model-error ensembles) gives weekly intake quantiles at sowing, in January
> and at harvest, scored with CRPS, interval coverage and PIT against climatology; weighting
> analogs by the NOAA Oceanic Niño Index is tested and does not help. A simulated intake network
> (own plant, a third-party elevator, silo bags, night shifts, freight and a penalty for grain
> lost to competitors) is planned with a two-stage mixed-integer program over the 23 seasons
> (HiGHS, proven optimality, explicit tie-break). An hour-by-hour discrete-event simulation of the
> truck queue then shows that the weekly plan still loses grain from the queue and that planning
> with half a day of tolerated queue (a few more night shifts) is cheaper out of sample. That
> last step is the recommendation, and it rests on simulated, not measured, hourly-arrival
> assumptions: a sensitivity table shows which of them it survives and where it stops holding.
> Deciding in January instead of October is worth little. Rainfall and ENSO are real; areas,
> yields, plant, trucks and costs are **simulated scenarios**. Currency: bolivianos (Bs); tonnes
> (t); horizon: one harvest season. Every figure here comes from `make reproducir`.

## Recorrido de 3 minutos

1. **La decisión y la galería** (30 s), arriba: qué contratar, cuánto ahorra fuera de muestra y
   en qué supuestos descansa.
2. **[`cola_horaria.png`](docs/img/cola_horaria.png)** (30 s): la fila en la balanza hora por hora
   en el año normal, con lo de siempre, con los turnos del programa semanal y con los
   recomendados.
3. **[`costo_turnos.png`](docs/img/costo_turnos.png)** (30 s): por qué más turnos que los del
   programa semanal: su curva de costo es plana y la revisión hora por hora decide.
4. **[`sensibilidad_horaria.png`](docs/img/sensibilidad_horaria.png)** (30 s): la recomendación
   con otros supuestos de llegada de los camiones, y con cuál deja de valer.
5. **[`abanico.png`](docs/img/abanico.png)** y **[`calibracion.png`](docs/img/calibracion.png)**
   (30 s): cuánta soya llega y qué tan seguro es el pronóstico en cada momento.
6. **Validación** (30 s): el modelo de rendimiento, la decisión dejando cada campaña fuera y la
   revisión hora por hora fuera de muestra.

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

**Antes de la cosecha: reservar 12 turnos extra de recepción en la planta (3 en la semana del 14 de abril, 6 en la del 21 y 3 en la del 28) y no contratar silo bolsa.** Lo que en el pico no entre se manda al acopio de terceros (Pailón), con su cupo de 500 t/día a Bs 80/t, que se paga solo si se usa.

- **De dónde salen los 12: del mismo programa que da 9, con otra cola tolerada.** El programa entero en dos etapas decide por semana y admite que al cierre de cada semana quede en cola hasta 1 día de recepción; así pide 9 turnos (2 en la semana del 14 de abril, 6 en la del 21 y 1 en la del 28). Pero dentro de la semana los camiones llegan amontonados y el que espera más de 24 h se va. Por eso el mismo programa se resolvió con 4 colas toleradas (0 días: 13 turnos + 1.000 t de silo; medio día: 12 turnos; 1 día: 9 turnos; 2 días: 2 turnos) y cada plan se pasó por una simulación de la fila hora por hora, que le cobra la soya que se va. La simulación no calcula cuántos turnos reservar: elige, entre esas 4 reglas, la más barata. Ganó medio día de cola, y de ahí los 12 turnos.
- **Cuánto vale, fuera de muestra** (cada una de las 23 campañas decidida sin ella, operada con su cosecha simulada y revisada hora por hora): cuesta Bs 676 mil menos por campaña que lo de siempre y **Bs 107 mil menos que los 9 turnos** (dentro de muestra, con las mismas campañas con que se eligió la regla, Bs 101 mil). Se van de la fila 461 t por campaña, contra 1.620 t con 9 turnos y 7.101 t con lo de siempre, y un camión espera en promedio 4,2 h, contra 5,0 h y 7,5 h. Decidida sin cada campaña, la regla reserva de 11 a 13 turnos.
- **Lo que no arregla:** con 12 turnos todavía se van más de 500 t en 10 de las 23 campañas (con 9 turnos, en 11; con lo de siempre, en 16). Y en la cuenta semanal sola, que no ve la fila, los 12 turnos cuestan Bs 70 mil más por campaña que los 9: todo lo que ganan lo ganan en la simulación.
- **En qué descansa:** en cómo llegan los camiones dentro de la semana, que aquí se supone y no se midió (más camiones de tarde, días que cambian ±30 % y 24 h de paciencia en la fila). **Si el camión espera hasta 48 h antes de irse, los 12 turnos dejan de ganarle a los 9: cuestan Bs 70 mil más por campaña.** Con los otros 7 supuestos probados siguen ganando: entre Bs 20 mil por campaña (si el camión espera hasta 36 h antes de irse) y Bs 136 mil (si los camiones llegan parejo las 24 h). Con los dos planes fijos, los 12 turnos dejan de convenir si perder una tonelada cuesta menos de Bs 58 (el caso: Bs 150). La tabla está en «La fila hora por hora».

![Uso de la capacidad semana a semana con los 12 turnos recomendados: planta, turnos extra, acopio de terceros y cola](docs/img/uso_capacidad.png)

### El paso intermedio: lo que pedía el programa semanal (9 turnos)

Lo que sigue es el programa semanal con 1 día de cola tolerada, antes de la revisión hora por hora: explica de dónde sale la cantidad de turnos y por qué hubo que revisarla. No es otra recomendación. Sus costos son los de la cuenta semanal, que no ve la fila dentro de la semana, y es lo que guarda `red.decision` en el JSON de la página (la recomendación está en `decision_revisada`).

**El programa semanal, con 1 día de cola tolerada al cierre de cada semana, pide reservar 9 turnos extra de recepción en la planta (2 en la semana del 14 de abril, 6 en la del 21 y 1 en la del 28) y no contratar silo bolsa.** Lo que en el pico no entre se manda al acopio de terceros (Pailón), con su cupo de 500 t/día a Bs 80/t, que se paga solo si se usa.

- **En la cuenta semanal ahorra Bs 635 mil por campaña** frente al plan habitual, en promedio sobre las 23 campañas, cada una con su cosecha pronosticada (Bs 15,57 millones contra 14,94). En un año como el normal (2021) ahorra Bs 1,38 millones y no deja soya sin atender, contra 11.141 t del habitual; en el seco y el lluvioso cuesta Bs 180 mil más: es lo que se paga por tener la capacidad reservada sin usarla.
- **Probada fuera de muestra en la cuenta semanal, queda corta en 1 de las 23 campañas** (2004: 2.574 t sin atender). Cada campaña se decide con el modelo y las otras 22, y se opera con lo que de verdad cosechó (la cosecha simulada, no la pronosticada): el robusto ahorra en promedio Bs 600 mil por campaña, contra Bs 635 mil dentro de muestra; los turnos que se habrían reservado van de 8 a 9; el habitual deja soya sin atender en 14 de 23. Dentro de muestra, con la cosecha pronosticada que usa la decisión, el robusto no deja soya sin atender en ninguna (Validación).
- **Por qué 9 turnos en la cuenta semanal:** un turno cuesta Bs 20.000 en todas las campañas y recibe soya solo en las que aprietan (con los 9, en 21 de 23). El noveno ahorra en promedio Bs 20.336 por campaña en flete, tarifa del tercero y soya perdida, más de lo que cuesta (con 8, el costo medio sube Bs 336); un décimo ahorraría Bs 17.394, menos (con 10, sube Bs 2.606). El programa entero hace esa cuenta para todas las semanas a la vez y, si dos repartos entre semanas cuestan lo mismo, elige el que menos grano deja esperando. Redondear hacia arriba lo que pedía el programa lineal (3, 6 y 0,29 turnos) daría 10 turnos y costaría Bs 2.606 más por campaña.
- **Por qué sin silo bolsa:** el silo cuesta Bs 35 por tonelada de capacidad y un turno extra recibe la tonelada por Bs 20: el robusto no lo contrata, y sabiendo el año el perfecto solo contrata 200 t en el normal (1 bolsa), para lo poco que no cubre un turno entero. Con el turno a Bs 40.000, el robusto contrataría 3.400 t de silo (Sensibilidad).
- **Saber cómo viene el año vale Bs 101 mil por campaña** (valor de la información, promedio sobre las 23 campañas): el plan perfecto, que también contrata bolsas y turnos enteros pero sabiendo el año, cuesta Bs 14,84 millones contra 14,94 del robusto. Es lo máximo que convendría pagar por un pronóstico perfecto de la lluvia, solo para esta decisión; fuera de muestra, con la cosecha que de verdad llegó, vale Bs 150 mil.

Los tres planes de la cuenta semanal en los tres escenarios que se muestran y en promedio sobre las 23 campañas, en Bs y t de la campaña (12 semanas de llegada): **costo total en millones de Bs · soya sin atender**. El robusto es el programa semanal de 9 turnos.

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

![Costo y soya sin atender de los planes habitual, robusto y perfecto en los tres escenarios, en la cuenta semanal](docs/img/planes.png)

## Datos y licencias

Las cifras no valen todas lo mismo: el clima es real, el resto es simulado o supuesto.

|  | Qué es | Origen y licencia |
| :-- | :-- | :-- |
| **Clima observado** | Lluvia mensual de cada zona, 2001 a 2024; coordenadas de las cinco zonas (centro urbano). | **Real.** NASA POWER (PRECTOTCORR), comunidad AG, reanálisis MERRA-2 corregido ([`data/LEEME.md`](data/LEEME.md)). Uso libre citando la fuente. |
| **El Niño observado** | Índice Oceánico de El Niño (ONI), anomalía de la temperatura del mar en Niño 3.4, de agosto a octubre de cada año. | **Real.** NOAA Climate Prediction Center, ERSST.v5 ([`data/noaa/oni.ascii.txt`](data/noaa/oni.ascii.txt)). Dominio público (gobierno de los Estados Unidos). |
| **Volúmenes simulados** | Superficie por zona (60.000 a 240.000 ha), rendimientos (una regla que responde a la lluvia real), participación de la planta (12 %), curva de llegada y capacidad (6.500 t/día). | **Simulado** en el orden de magnitud de la región ([`simulacion.py`](src/acopio/simulacion.py), [`config.py`](src/acopio/config.py)). |
| **Ahorro de escenario** | Costos y ahorros de la red de acopio: ubicaciones, flete, tarifa del tercero, silo bolsa, turnos y penalidad. | **Supuestos** con nombre (tabla de Método). El ahorro es lo que da el modelo con esos supuestos en campañas que ocurrieron, no un ahorro medido. |
| **Camiones simulados** | Hora de llegada en el día, variación entre días, paciencia en la fila y ritmo de descarga de día y de noche. | **Supuestos** ([`config.SupuestosCamiones`](src/acopio/config.py)); las llegadas se sortean con semilla fija. |

Ninguna cifra sale de un cliente ni de una empresa real. El calendario es nominal: semanas de 2025 desde el lunes 17 de marzo.

Lluvia: *These data were obtained from the NASA Langley Research Center (LaRC) POWER Project funded through the NASA Earth Science/Applied Science Program.* El Niño: *NOAA Climate Prediction Center, Oceanic Niño Index (ONI), ERSST.v5.* Código bajo licencia MIT ([`LICENSE`](LICENSE)).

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
8. **Revisión hora por hora**: el programa de 7 se resuelve con 4 colas toleradas y cada plan se pasa por una simulación de la fila en la balanza, camión por camión; se recomienda la regla de menor costo una vez cobrada la soya que se va de la fila (La fila hora por hora).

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

**El programa semanal en las 23 campañas.** Cada campaña con su cosecha pronosticada, operada con lo que contrata cada plan, en la cuenta semanal (Bs y t por campaña):

| Plan | Contrata | Costo medio (millones de Bs) | Sin atender medio (t) | Campañas con soya sin atender |
| :-- | :-- | --: | --: | --: |
| Habitual | nada | 15,57 | 5.685 | 15 de 23 |
| Robusto (dos etapas) | 9 turnos | 14,94 | 0 | 0 de 23 |
| Perfecto (sabiendo el año) | lo justo para cada campaña | 14,84 | 0 | 0 de 23 |

El robusto se decide con las mismas 23 campañas con que se evalúa: es su desempeño dentro de muestra, no un pronóstico de una campaña nueva.

**El programa semanal fuera de muestra.** Para cada una de las 23 campañas, el modelo (por tramos) se ajusta sin ella, se pronostican las otras 22 y se decide con ellas el silo y los turnos; después la campaña se opera con lo que de verdad cosechó (el rendimiento simulado, con su ruido, no el pronosticado). Bs y t por campaña, en la cuenta semanal:

| Plan | Contrata | Costo medio (millones de Bs) | Sin atender medio (t) | Campañas con soya sin atender |
| :-- | :-- | --: | --: | --: |
| Habitual | nada | 15,58 | 5.797 | 14 de 23 |
| Robusto (dos etapas) | 8 a 9 turnos, decididos sin la campaña | 14,98 | 112 | 1 de 23 (2004) |
| Perfecto (sabiendo el año) | lo justo para cada campaña | 14,83 | 0 | 0 de 23 |

No es una prueba en el tiempo: para decidir una campaña se usan también las que vinieron después. El detalle por campaña está en `outputs/red_fuera.csv`. La misma prueba para los turnos recomendados, con la fila hora por hora cobrada, está en «La fila hora por hora».

**Los programas.** Los tres planes pasan por la misma cuenta de costo y las mismas restricciones (`red.verificar`): el grano se conserva por zona y en total, ningún destino recibe más que su capacidad, el silo no pasa de lo contratado ni del tope, la cola no pasa de lo tolerado. Las pruebas comprueban además que el perfecto nunca cuesta más que el habitual ni que el robusto, que con más capacidad no sube lo sin atender, casos chicos resueltos a mano, que la decisión entera es la mejor de todas las posibles en un caso chico (y redondear hacia arriba no), que no depende del orden de las campañas y que dos corridas dan lo mismo ([`tests/test_red.py`](tests/test_red.py)).

**La demo web** calcula con la clave `modelo_tramos`, el modelo elegido, y da las mismas cifras que el repo, salvo redondeo: la página toma la lluvia en mm enteros y el acopio se aparta en menos de 0,1 %. La clave `modelo` (cuadrático) sigue en el JSON para una página que no traiga la nueva:

| Escenario | Acopio (página / repo) | Semanas sobre (página / repo) | Días de cola (página / repo) | Sin `modelo_tramos`, con el cuadrático (acopio · cola) |
| :-- | --: | --: | --: | --: |
| Seco (2016) | 186 mil t / 187 mil t | 0 / 0 | 0,0 / 0,0 | 192 mil t · 0,0 días |
| Normal (2021) | 246 mil t / 246 mil t | 3 / 3 | 2,7 / 2,7 | 238 mil t · 2,0 días |
| Lluvioso (2008) | 213 mil t / 213 mil t | 1 / 1 | 0,4 / 0,4 | 202 mil t · 0,1 días |

## Sensibilidad

**El programa semanal con otros supuestos** (el robusto se vuelve a decidir sobre las 23 campañas con cada cambio; ahorro y valor de la información promedio por campaña, en la cuenta semanal):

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

Esta tabla es del programa semanal: no repite la revisión hora por hora con cada cambio de costo, así que no dice si los 12 turnos recomendados le seguirían ganando a los 9 con otra tarifa, otro silo u otro precio del turno. Lo que sí dice de ellos: las filas de la cola tolerada son las otras reglas que comparó la simulación (0 días: 13 turnos + 1.000 t de silo; 2 días: 2 turnos). Con los dos planes fijos, los 12 turnos le ganan a los 9 mientras perder una tonelada cueste más de Bs 58 (el margen del caso es Bs 150). La sensibilidad a cómo llegan los camiones, que es en lo que descansa el paso de 9 a 12, está en «La fila hora por hora».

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

<!-- cifras-nuevo:inicio -->
<!-- Este bloque lo escribe `make reproducir` (python -m acopio report) desde outputs/resumen.json. No lo edites a mano. -->

## Pronóstico probabilístico del acopio

El pronóstico de la planta es un número por campaña; para contratar antes de la cosecha hace falta saber **qué tan seguro** es en el momento de decidir. Para cada campaña dejada fuera se arma un ensamble: el modelo por tramos ajustado sin ella, cada lluvia posible (la de las otras campañas, zona por zona) y cada error del modelo en las otras campañas (validación anidada: el error de cada una, con un modelo que tampoco la vio). Al sembrar no se sabe nada de la lluvia; en enero ya llovieron noviembre y diciembre; al cosechar se sabe toda. La línea base es la climatología: lo que llegó en las otras campañas, sin modelo. Acopio de la campaña, 23 campañas dejadas fuera:

| Momento | CRPS medio (t) | Habilidad | Cubre 50 · 80 · 90 % (de 23) | Ancho del 80 % (t) |
| :-- | --: | --: | --: | --: |
| Climatología: lo que llegó otros años (línea base) | 12.885 | — | 11 · 17 · 19 | 51.571 |
| Al sembrar (octubre) | 12.756 | 1 % | 12 · 19 · 20 | 55.887 |
| Al sembrar, pesando por El Niño | 12.494 | 3 % | 11 · 20 · 20 | 48.752 |
| En enero (nov. y dic. conocidos) | 10.830 | 16 % | 10 · 16 · 20 | 54.489 |
| En enero, pesando por El Niño | 11.848 | 8 % | 9 · 16 · 19 | 51.623 |
| Al cosechar (lluvia conocida) | 4.539 | 65 % | 11 · 18 · 19 | 21.048 |

- **Calibrado:** el intervalo del 80 % cubre lo que llegó en 19, 16 y 18 de 23 campañas (al sembrar, en enero, al cosechar); con 23 campañas, un pronóstico bien calibrado cubriría entre 15 y 21 (90 % de las veces).
- **Al sembrar no le gana a la climatología** (habilidad 1 %): sin saber la lluvia, el modelo no agrega nada. **En enero gana 16 %** y **al cosechar 65 %**: la banda del 80 % pasa de 55.887 t a 21.048 t.
- Pesar las campañas análogas por su parecido en El Niño (ONI de agosto a octubre, núcleo gaussiano de 0,5 °C fijado de antemano) mueve la habilidad de 1 a 3 % al sembrar y de 16 a 8 % en enero: con 23 campañas y una correlación débil entre El Niño y la lluvia de estas zonas, **no mejora el pronóstico de forma que se sostenga**, así que la decisión no lo usa.

![El acopio semanal de la campaña normal en abanico, en tres momentos](docs/img/abanico.png)

![Cobertura de los intervalos y CRPS de cada momento, con y sin El Niño](docs/img/calibracion.png)

## La fila hora por hora

La red se planifica por semana y tolera hasta un día de cola al cierre de cada semana. Dentro de la semana, los camiones llegan amontonados: más de tarde, unos días más que otros (±30 %). Una simulación de eventos discretos recorre la campaña hora por hora con 50 sorteos por campaña: camiones de 28 t, la planta descarga 6.500 t de 6 a 22 h y 1.000 t de noche si hay fila y quedan turnos reservados esa semana, y el camión que espera 24 h sin descargar se va. Lo que se va cuesta el margen (Bs 150/t) de más. La simulación no calcula cuántos turnos reservar: evalúa el mismo programa semanal resuelto con distinta cola tolerada y se queda con la regla de menor costo. Las 4 reglas, en las 23 campañas con su cosecha pronosticada (dentro de muestra):

| Regla | Contrata | Costo semanal (millones de Bs) | Costo revisado hora por hora | Soya que se va (t) | Espera media (h) |
| :-- | --: | --: | --: | --: | --: |
| Habitual (nada contratado) | — | 15,57 | 15,76 | 6.938 | 7,5 |
| Cola tolerada de 0 días | 13 turnos + 1.000 t de silo | 15,09 | 15,10 | 68 | 3,3 |
| **Cola tolerada de medio día (elegida: la recomendación)** | 12 turnos | 15,00 | 15,06 | 357 | 4,4 |
| Cola tolerada de 1 día (el programa semanal) | 9 turnos | 14,94 | 15,16 | 1.466 | 5,2 |
| Cola tolerada de 2 días | 2 turnos | 14,81 | 15,61 | 5.336 | 6,7 |

- **Validación de la cuenta semanal:** con el plan habitual, la simulación pierde 6.938 t por campaña y la cuenta semanal 5.685 t: el mismo orden con reglas de cola distintas (un día de recepción al cierre de la semana contra un día de reloj por camión).
- **Lo que no ve:** con los 9 turnos del programa semanal, la cuenta semanal no pierde nada y la simulación pierde 1.466 t por campaña: el programa deja la planta justa al cierre de cada semana, y los camiones de la tarde de los días fuertes esperan más de 24 h. Con medio día de cola el mismo programa reserva 12 turnos (3 en la semana del 14 de abril, 6 en la del 21 y 3 en la del 28) y cuesta Bs 101 mil menos por campaña una vez cobrado lo que se va de la fila, aunque en la cuenta semanal sola cuesta Bs 65 mil más.
- **Elegida dentro de muestra, probada fuera:** la regla se eligió entre 4 con las mismas campañas. Por eso se repite la prueba dejando cada campaña fuera (decidida sin ella, operada con su cosecha simulada y revisada hora por hora):

| Plan | Costo semanal (millones de Bs) | Costo revisado | Sin atender, cuenta semanal (t) | Sin atender hora por hora (t) | Espera media (h) | Espera 12 h o más |
| :-- | --: | --: | --: | --: | --: | --: |
| Habitual (nada contratado) | 15,58 | 15,77 | 5.797 | 7.101 | 7,5 | 32 % |
| Programa semanal (cola de 1 día: 8 a 9 turnos) | 14,98 | 15,20 | 112 | 1.620 | 5,0 | 20 % |
| **Recomendado (cola de medio día: 11 a 13 turnos)** | 15,05 | 15,10 | 134 | 461 | 4,2 | 16 % |

Fuera de muestra, la regla recomendada ahorra **Bs 107 mil por campaña** frente al programa semanal (dentro de muestra, Bs 101 mil); en la cuenta semanal sola cuesta Bs 70 mil más. No lo arregla todo: todavía se van más de 500 t en 10 de las 23 campañas (con el programa semanal, en 11; con lo de siempre, en 16). En el año normal (2021), con 200 sorteos: lo de siempre pierde 12.702 t, los 9 turnos 3.212 t y los 12 turnos, 574 t; la espera media es de 10,1 h con lo de siempre, 7,8 h con 9 turnos y 6,7 h con 12.

![La fila en la balanza hora por hora en el año normal y cuánto espera un camión](docs/img/cola_horaria.png)

**¿Y si los camiones no llegan como se supuso?** El perfil del día, la variación entre días y la paciencia son supuestos, no mediciones, y en ellos descansa el paso de 9 a 12 turnos. Los mismos planes (no se vuelve a resolver ningún programa) se pasaron otra vez por la simulación cambiando un supuesto por vez (y, en la última fila, dos a la vez), con las mismas semillas y 20 sorteos por campaña en vez de 50, para no alargar el cálculo:

| Supuesto | Cambio | La simulación elige | Los 12 turnos frente a los 9, fuera de muestra | Ídem dentro de muestra | Soya que se va con 9 · con 12 turnos (t) |
| :-- | :-- | :-- | --: | --: | --: |
| Caso | cargado a la tarde, ±30 % entre días, 24 h de paciencia | medio día de cola: 12 turnos | ahorran Bs 105 mil | ahorran Bs 107 mil | 1.541 · 393 |
| Perfil del día | cargado a la tarde → parejo de 6 a 22 h | medio día de cola: 12 turnos | ahorran Bs 85 mil | ahorran Bs 92 mil | 1.285 · 271 |
| Perfil del día | cargado a la tarde → parejo las 24 h | medio día de cola: 12 turnos | ahorran Bs 136 mil | ahorran Bs 148 mil | 1.965 · 610 |
| Variación entre días | ±30 % → todos los días iguales | medio día de cola: 12 turnos | ahorran Bs 86 mil | ahorran Bs 82 mil | 1.160 · 140 |
| Variación entre días | ±30 % → ±50 % | 0 días de cola: 13 turnos + 1.000 t de silo | ahorran Bs 105 mil | ahorran Bs 115 mil | 2.470 · 1.324 |
| Paciencia en la fila | 24 h → 12 h | 0 días de cola: 13 turnos + 1.000 t de silo | ahorran Bs 126 mil | ahorran Bs 135 mil | 5.748 · 4.457 |
| Paciencia en la fila | 24 h → 36 h | medio día de cola: 12 turnos | ahorran Bs 20 mil | ahorran Bs 29 mil | 736 · 154 |
| Paciencia en la fila | 24 h → 48 h | 1 día de cola: 9 turnos | **cuestan Bs 70 mil más** | cuestan Bs 65 mil más | 113 · 134 |
| Perfil y variación | parejo de 6 a 22 h y todos los días iguales | medio día de cola: 12 turnos | ahorran Bs 50 mil | ahorran Bs 45 mil | 918 · 134 |

**Si el camión espera hasta 48 h antes de irse, los 12 turnos dejan de ganarle a los 9: cuestan Bs 70 mil más por campaña.** Con los otros 7 supuestos probados siguen ganando: entre Bs 20 mil por campaña (si el camión espera hasta 36 h antes de irse) y Bs 136 mil (si los camiones llegan parejo las 24 h). La simulación elegiría otra regla con 3 de los 8: 13 turnos + 1.000 t de silo si los días cambian ±50 % y si el camión espera hasta 12 h antes de irse; 9 turnos si el camión espera hasta 48 h antes de irse. Lo único que da vuelta la comparación entre 12 y 9 turnos es la paciencia: con otro perfil del día u otra variación entre días los 12 siguen ganando. Es el supuesto que habría que medir primero, con la hora de llegada y de salida de las boletas de balanza. Y con los dos planes fijos, los 12 turnos le ganan a los 9 mientras perder una tonelada cueste más de Bs 58 (el margen del caso es Bs 150). Con 20 sorteos el caso da Bs 105 mil y no los Bs 107 mil de arriba: esa diferencia es el ruido del sorteo. «La simulación elige» es la regla de menor costo dentro de muestra, entre las mismas 4; el detalle está en `outputs/camiones_sensibilidad.csv`.

![Lo que los 12 turnos cuestan de menos que los 9 con otros supuestos de llegada de los camiones](docs/img/sensibilidad_horaria.png)

## Cuántos turnos y cuándo decidir

**Costo según los turnos** (cuenta semanal, la mejor decisión entera con cada cantidad): el mínimo está en 9 turnos, pero la curva es plana: de 5 a 11 turnos el costo medio no se aparta más de Bs 20 mil por campaña del mínimo. Por eso la revisión hora por hora, que la cuenta semanal no ve, decide la cantidad. En esta cuenta los 12 turnos recomendados cuestan Bs 65 mil más por campaña que el mínimo (dentro de muestra): lo recuperan en la fila.

![Costo medio según los turnos reservados, semanal y revisado hora por hora](docs/img/costo_turnos.png)

**Decidir en enero.** La decisión del programa semanal (cola de 1 día), dejando cada campaña fuera, pero tomada en enero con la lluvia de noviembre y diciembre ya caída (las otras campañas aportan su enero a marzo):

| Cuándo se decide | Costo medio (millones de Bs) | Sin atender medio (t) |
| :-- | --: | --: |
| En octubre (el programa semanal) | 14,98 | 112 |
| En enero | 14,95 | 112 |
| Sabiendo el año (perfecto) | 14,83 | 0 |

Esperar a enero vale **Bs 25 mil por campaña**, de los Bs 150 mil que valdría saber el año: si reservar en enero encareciera los turnos en más que eso por campaña, conviene reservarlos antes. Los turnos que se habrían reservado en enero van de 1 a 10 según la campaña. Es una cuenta semanal hecha con el programa de 1 día de cola: no se repitió con la regla de medio día ni se pasó por la simulación de la fila, así que mide cuánto vale decidir más tarde, no si en enero convendrían 9 o 12 turnos.

![Costo de más contra saber el año: decidir en octubre o en enero](docs/img/decidir_cuando.png)
<!-- cifras-nuevo:fin -->

## Límites

- **El ajuste muestra el método, no un hallazgo.** Los rendimientos se simularon a partir de la
  lluvia con una regla conocida, así que era de esperar que el modelo la encontrara. Lo que sí
  enseña: cómo se comparan modelos sin engañarse (dejando campañas enteras fuera) y cuánto se
  puede recuperar con 23 campañas. Con esa cantidad, el quiebre de exceso de agua no se identifica
  bien.
- **Los costos de la red son supuestos.** Flete, tarifa y cupo del tercero, silo bolsa, turnos y
  margen están en el orden de magnitud de la región, no son cotizaciones. El ahorro es de
  escenario: lo que da el modelo con esos supuestos, no lo que ahorró alguien. La tabla de
  sensibilidad dice cuáles mueven la decisión del programa semanal; la revisión hora por hora no
  se repitió con cada cambio de costo.
- **La decisión sale de 23 campañas.** Dentro de muestra (decidida y evaluada con las mismas
  campañas, cada una con su cosecha pronosticada) parece no fallar nunca. La prueba fuera de
  muestra de Validación es la que cuenta: cada campaña decidida sin ella y operada con lo que
  cosechó. Esa prueba deja una campaña fuera pero usa las posteriores, no es una prueba en el
  tiempo; y 23 campañas son pocas para estimar las colas de la distribución: una campaña con más
  soya que todas las de la historia podría quedar más corta.
- **Semanas, y después horas.** El programa decide con semanas; la fila hora por hora es una
  revisión, no parte del programa: las reglas que compara son las del mismo programa con otra
  cola tolerada, no la mejor decisión posible hora por hora. El perfil de llegada en el día, la
  variación entre días, la paciencia en la fila y el ritmo nocturno son supuestos, no mediciones,
  y la recomendación descansa en ellos: la sensibilidad de «La fila hora por hora» cambia los
  tres primeros (el ritmo nocturno no) y dice con cuál deja de valer; se hizo con los planes
  fijos y menos sorteos, sin volver a resolver el programa. «Decidir en enero» tampoco se rehízo
  con la regla recomendada. La planta
  es un solo ritmo, sin balanzas ni fosas por separado. Lo que se contrata es entero (bolsas de
  200 t y turnos); la operación semanal admite fracciones de tonelada. Con turnos enteros hay
  contratos distintos con el mismo costo: el programa elige el que menos grano deja esperando,
  pero el reparto exacto entre semanas vale menos que el total.
- **La espera no se cobra.** La estadía de los camiones y la pérdida de calidad del grano que
  espera no tienen costo, ni en la cuenta semanal ni en la hora por hora (que sí cobra lo que se
  va de la fila); con ese costo, los turnos valdrían más. Lo que pasa del tope se pierde entero.
- **El silo se cobra por capacidad.** Una bolsa se llena una sola vez: un plan que llenara, vaciara
  y volviera a llenar la misma capacidad pagaría de menos.
- **El tercero no pide compromiso.** Su cupo se paga solo si se usa; en la realidad puede pedir
  volumen comprometido antes de la cosecha, y en un año grande puede no tener lugar.
- **Lo perdido no tiene dueño fijo.** Perder una tonelada cuesta el margen en cualquier zona, así
  que el programa puede repartir lo sin atender entre zonas de varias formas con el mismo costo:
  se informan totales, no zonas.
- **La lluvia posible es la que ocurrió.** El pronóstico probabilístico y la decisión de enero
  completan la lluvia que falta con la de las otras 22 campañas, zona por zona: no hay un
  generador de clima ni un pronóstico estacional de verdad, y con 22 análogos las colas de la
  distribución quedan cortas. El Niño se probó con un solo índice (ONI de agosto a octubre) y un
  núcleo fijado de antemano; otra forma de usarlo podría dar otra cosa, pero con 23 campañas
  buscarla sería ajustar al ruido. La curva de llegada es fija, así que la incertidumbre de cada
  semana es la del total de la campaña.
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
- **Un pronóstico estacional de verdad** (lluvia de enero a marzo por zona) en lugar de las
  campañas análogas: con el ONI solo, pesar por El Niño no mejoró el pronóstico.
- **Horas de llegada medidas** en las boletas: el perfil del día y la variación entre días que hoy
  supone la simulación de la fila.
- **Prueba hacia atrás con datos reales**: aquí cada campaña se decide sin ella y se opera con la
  cosecha simulada. Con boletas, el plan que se habría decidido en enero de cada campaña, solo con
  las anteriores, contra lo que de verdad llegó y costó.

## Cómo reproducir

Python 3.12. No hace falta internet: la lluvia, las respuestas crudas de NASA POWER y el índice
ONI de la NOAA están en `data/`.

```bash
git clone https://github.com/nicolas-miranda-b/acopio-soya
cd acopio-soya
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"
make check        # ruff (lint y formato), mypy estricto sobre src y tests, pytest
make reproducir   # build + report + export-web, con un solo cálculo
```

`make reproducir` corre `python -m acopio reproducir`: lo mismo que los tres comandos de abajo
seguidos, pero calculando una sola vez.

| Comando | Escribe |
|---|---|
| `python -m acopio build` | `outputs/campanas.csv`, `validacion.csv`, `validacion_por_campana.csv`, `semanas_{seco,normal,lluvioso}.csv`, `sensibilidad.csv`, `resumen.json` y, de la red, `red_planes.csv`, `red_semanas.csv`, `red_zonas.csv`, `red_campanas.csv`, `red_fuera.csv` (cada campaña decidida sin ella), `red_sensibilidad.csv` y `red.json`; de lo nuevo, `pronostico_probabilistico.csv`, `calibracion.csv`, `red_turnos.csv`, `red_enero.csv`, `camiones.csv`, `camiones_fila.csv` y `camiones_sensibilidad.csv` (la revisión hora por hora con otros supuestos de llegada) |
| `python -m acopio report` | las figuras de `docs/img/`, `outputs/reporte.md` y el bloque de cifras de este README |
| `python -m acopio export-web` | `outputs/web/agro.json`: las claves de hoy de la demo web, sin cambios (lo compara con `data/referencia/agro.json`), más `modelo_tramos`, `red`, `pronostico`, `cola_horaria` y `decision_revisada` |

Todo es determinista. La semilla (20261129) fija los rendimientos simulados, y los programas se
resuelven hasta el óptimo con un desempate explícito cuando hay varios (el que menos grano deja
esperando y, si aún empatan, el orden de la lista), así que la solución no depende de cuál
encuentra primero el solver: dos corridas dan
los mismos archivos, en Linux y en Windows, y la CI comprueba que las tablas y el README
versionados son los que salen del código. La simulación de la fila sortea solo uniformes con
semillas fijas y sus toneladas son múltiplos de 0,25 t, así que sus sumas son exactas en coma
flotante. El cálculo completo tarda entre un minuto y medio y dos: rehace la decisión tres veces
por cada campaña dejada fuera (en octubre, en enero y con la regla revisada) y vuelve a pasar los
planes por la simulación de la fila con cada juego de supuestos de llegada. `make lluvia` rearma `data/lluvia_scz.json` desde las respuestas guardadas;
`python -m acopio bajar-lluvia --refrescar` las vuelve a pedir a la API, y
`python -m acopio bajar-oni --refrescar` vuelve a bajar el ONI de la NOAA.

## Para la página: claves nuevas de `agro.json`

`export-web` solo **agrega** claves al final (`modelo_tramos`, `red`, `pronostico`,
`cola_horaria` y, la última, `decision_revisada`) y, dentro de `red`, `costo_por_turnos` y
`decidir_en_enero` al final; `zonas`, `campanas`, `historia`, `modelo` y `planta`, y lo que ya
tenían `red` y `cola_horaria`, quedan iguales (la prueba `tests/test_web.py` lo exige). Tipos
como en TypeScript; los montos en Bs y las toneladas van enteros.

**Qué mostrar como «la decisión».** `red.decision` no cambia y sigue siendo el programa semanal
con la cola tolerada del caso: el paso intermedio. Lo que se recomienda contratar está en
`decision_revisada` (los turnos por semana, con el programa semanal al lado, lo que vale dentro
y fuera de muestra y la sensibilidad a los supuestos de llegada). Una página que muestre una
sola decisión debería leer `decision_revisada` y caer a `red.decision` si la clave no viene.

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

// Dentro de `red`, al final (nuevo):
costo_por_turnos: {                   // la mejor decisión entera con cada cantidad de turnos
  turnos: number[]; costo_bs: number[]  // mismo largo: 0, 1, …, 16 turnos → costo medio (Bs)
  minimo: number; turnos_decididos: number; turno_bs: number; criterio: string
}
decidir_en_enero: {                   // fuera de muestra, cuenta semanal (Bs y t por campaña)
  criterio: string
  esperado_bs: { octubre: number; enero: number; perfecto: number }
  sin_atender_esperado_t: { octubre: number; enero: number; perfecto: number }
  campanas_con_sin_atender: { octubre: number; enero: number }
  valor_esperar_bs: number            // octubre − enero: lo máximo a pagar por reservar tarde
  valor_informacion_bs: number        // octubre − perfecto
  turnos_enero: { min: number; max: number }
  filas: { campana: number; turnos_octubre: number; turnos_enero: number;
           costo_bs: { octubre: number; enero: number; perfecto: number } }[]
}

// Al final del JSON (nuevo):
pronostico: {                         // cada campaña pronosticada dejándola fuera
  criterio: string
  momentos: string[]                  // "antes", "enero", "cosecha", "antes_oni", "enero_oni", "clima"
  titulos: Record<string, string>
  niveles: number[]                   // [0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95]
  intervalos: number[]                // [0.5, 0.8, 0.9]
  capacidad_semana_t: number          // 39.000: la línea de la planta
  calibracion: Record<string, {       // por momento
    crps_t: number; habilidad: number // habilidad = 1 − CRPS / CRPS de "clima"
    cobertura: Record<"0.5" | "0.8" | "0.9", number>          // campañas cubiertas (de 23)
    cobertura_semanal: Record<"0.5" | "0.8" | "0.9", number>  // fracción de campaña × semana
    ancho_80_t: number; pit: number[]; n_campanas: number      // pit: uno por campaña
  }>
  azar_90: Record<"0.5" | "0.8" | "0.9", [number, number]>   // banda binomial del 90 %
  oni: { fuente: string; temporada: string; ancho_nucleo_c: number;
         por_campana: Record<string, number> }               // campaña -> ONI (°C)
  campanas: {
    campana: number; llegado_t: number; llegado_semanal_t: number[]   // lo que llegó
    momentos: Record<"antes" | "enero" | "cosecha" | "clima", {
      total_t: number[]               // 7 cuantiles del acopio de la campaña
      semanal_t: number[][]           // 12 semanas × 7 cuantiles
      prob_sobre_capacidad: number[]  // 12: probabilidad de pasar 39.000 t esa semana
      pit: number; crps_t: number
    }>
  }[]
}
cola_horaria: {                       // la fila en la balanza hora por hora
  aviso: string
  supuestos: { camion_t; dias_semana; recepcion_t_dia; horas_recepcion: [number, number];
               turno_t; perfil_llegada: number[]; variacion_diaria; paciencia_h; replicas;
               replicas_evaluacion; semilla: number }
  margen_bs_t: number; dias_cola_caso: number; dias_cola_elegida: number
  habitual: Evaluacion
  reglas: ({ dias_cola: number; silo_t: number; turnos: number[]; turnos_total: number }
           & Evaluacion)[]            // cola tolerada 0, 0,5, 1 (el caso) y 2 días
  ahorro_revisado_bs: number          // caso − elegida, dentro de muestra
  fuera_de_muestra: { habitual: Evaluacion & Filas; robusto: Evaluacion & Filas;
                      revisado: Evaluacion & Filas; ahorro_revisado_bs: number }
  campana_mostrada: number            // el año normal
  mostrados: Record<"habitual" | "robusto" | "revisado", {
    llegada_planta_t: number[]; turnos: number[]       // 12 semanas
    replicas: number; sin_atender_t: number; sin_atender_p90_t: number
    espera_media_h: number; espera_p50_h: number; espera_p90_h: number
    parte_espera_12h_o_mas: number; fila_max_camiones_p50: number; turnos_usados: number
    espera_hist: number[]             // 24: fracción descargada según las horas de espera
    fila_camiones: { p50: number[]; p90: number[] }  // 1.776 horas (12 × 6 días × 24 + 48)
  }>
}

// La última clave del JSON (nuevo): lo que se recomienda contratar.
decision_revisada: {
  aviso: string; criterio: string
  dias_cola: number                   // la cola tolerada de la regla elegida (días de recepción)
  silo_t: Record<string, number>; silo_total_t: number              // por zona
  turnos: number[]; turnos_total: number                            // 12 semanas
  semanas_con_turnos: { semana: string; turnos: number }[]          // "AAAA-MM-DD"
  costo_contratado_bs: number
  programa_semanal: {                 // lo mismo que red.decision, para comparar
    dias_cola: number; turnos: number[]; turnos_total: number; silo_total_t: number
  }
  reglas_comparadas: number[]         // las colas toleradas entre las que eligió la simulación
  dentro_de_muestra: Comparacion      // las campañas con que se eligió la regla
  fuera_de_muestra: Comparacion & {   // cada campaña decidida sin ella: la cifra que cuenta
    costo_semanal_extra_bs: number    // lo que la recomendada cuesta de más en la cuenta semanal
    margen_indiferencia_bs_t: number | null  // margen por t bajo el cual deja de convenir
    turnos: { min: number; max: number } | null  // lo que reserva la regla sin cada campaña
  }
  sensibilidad_horaria?: {            // los mismos planes con otros supuestos de llegada
    criterio: string; replicas: number
    se_sostiene: boolean              // true: la recomendada gana fuera de muestra en todas
    no_gana: string[]                 // claves de las filas donde no gana
    filas: {                          // la primera es el caso (clave "caso")
      clave: string; supuesto: string; valor: string; cambio: string; frase: string
      perfil: "tarde" | "parejo_recepcion" | "parejo_24h"
      variacion_diaria: number; paciencia_h: number
      dias_cola_elegida: number       // la regla que elige la simulación con esos supuestos
      turnos_elegidos: number; silo_elegido_t: number
      ahorro_frente_a_semanal_bs: { dentro: number; fuera: number }  // negativo: cuesta más
      sin_atender_t: { semanal: number; revisada: number }           // fuera de muestra
      espera_media_h: { semanal: number; revisada: number }          // fuera de muestra
      gana: boolean                   // ahorro_frente_a_semanal_bs.fuera > 0
    }[]
  }
}

type Comparacion = {
  criterio: string; n_campanas: number; replicas: number
  ahorro_frente_a_semanal_bs: number   // semanal − revisada, costo revisado por campaña
  ahorro_frente_a_habitual_bs: number  // habitual − revisada
  revisada: Evaluacion; semanal: Evaluacion; habitual: Evaluacion
}
type Evaluacion = {
  costo_semanal_bs: number; costo_revisado_bs: number    // promedio por campaña
  sin_atender_semanal_t: number; sin_atender_t: number    // la cuenta semanal / hora por hora
  espera_media_h: number; parte_espera_12h_o_mas: number; campanas_mas_de_500_t: number
}
type Filas = { filas: { campana: number; costo_revisado_bs: number; sin_atender_t: number;
                        espera_media_h: number }[] }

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
  prueba_fuera.py la decisión probada fuera de muestra: en octubre, en enero y con la regla revisada
  oni.py          el índice ONI de la NOAA, con caché en data/noaa/
  probabilistico.py  ensambles, cuantiles, CRPS, cobertura y PIT de cada campaña dejada fuera
  camiones.py     la fila en la balanza hora por hora (simulación de eventos discretos)
  hora_a_hora.py  las reglas del programa revisadas con la fila hora por hora, la sensibilidad a
                  los supuestos de llegada y la decisión revisada
  pipeline.py     el cálculo completo
  salidas.py      CSV, resumen.json y red.json
  reporte.py, reporte_red.py, reporte_nuevo.py   reporte y bloques del README
  figuras.py, galeria.py                         las trece figuras
  web.py          JSON de la demo web         cli.py                   python -m acopio
tests/            pytest, sin red (con una respuesta grabada de NASA POWER y el ONI guardado)
data/             lluvia real, respuestas crudas y el JSON actual de la demo
docs/             método y figuras
outputs/          tablas, resumen y reporte (generados)
```
