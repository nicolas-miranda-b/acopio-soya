# Reporte: pronóstico de acopio de soya

> Generado por `python -m acopio report` desde `outputs/resumen.json`. La lluvia es real (NASA POWER, PRECTOTCORR). Las superficies, los rendimientos, la participación de la planta y su capacidad son simulados.

## Datos

- Lluvia: NASA POWER (PRECTOTCORR), comunidad AG; la API da mm/día (promedio diario del mes), multiplicado por los días del mes.
- Campañas 2002 a 2024 (23), 115 filas zona × campaña. Semilla 20261129.
- Zonas (coordenadas reales; superficie, factor y atraso simulados):

| Zona | Latitud | Longitud | Superficie (ha) | Factor | Atraso (semanas) |
| :-- | --: | --: | --: | --: | --: |
| Cuatro Cañadas | −17,27 | −62,38 | 240.000 | 1,00 | 1 |
| San Julián | −16,91 | −62,62 | 190.000 | 0,97 | 0 |
| San Pedro | −16,82 | −63,48 | 150.000 | 1,06 | 2 |
| Mineros | −17,12 | −63,23 | 110.000 | 1,04 | 1 |
| Charagua | −19,79 | −63,20 | 60.000 | 0,86 | 3 |

![Lluvia de campaña por zona](../docs/img/lluvia_campanas.png)

## Modelos de rendimiento

| Modelo | Parámetros | MAE dentro (t/ha) | R² dentro | MAE fuera (t/ha) | Error estándar | R² fuera |
| :-- | --: | --: | --: | --: | --: | --: |
| Lineal | 2 | 0,281 | 0,34 | 0,301 | ± 0,034 | 0,19 |
| Cuadrático | 3 | 0,140 | 0,85 | 0,149 | ± 0,012 | 0,84 |
| Por tramos **(elegido)** | 5 | 0,115 | 0,89 | 0,119 | ± 0,010 | 0,88 |

**Elegido: por tramos.** Tiene el menor error fuera de muestra (0,119 t/ha; el lineal 0,301 y el cuadrático 0,149) y ningún modelo más simple queda dentro de un error estándar (0,010 t/ha), así que la complejidad extra se paga. El por tramos se equivoca menos que el cuadrático en 17 de las 23 campañas dejadas fuera.

|  | Con qué se simuló | Estimado por tramos |
| :-- | --: | --: |
| Quiebre seco (mm) | 650 | 670 |
| Quiebre húmedo (mm) | 900 | 770 |
| Meseta (t/ha) | 2,75 | 2,79 |
| Pendiente bajo el quiebre seco (t/ha cada 100 mm) | 0,53 | 0,49 |
| Pendiente sobre el quiebre húmedo (t/ha cada 100 mm) | −0,20 | −0,14 |

![Ajuste de los modelos](../docs/img/modelos.png)

## Escenarios (planta de 6.500 t/día, 6 días)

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

![Llegadas semanales contra la capacidad](../docs/img/llegadas.png)

## Capacidad mínima de recepción (t/día)

| Cola tolerada | Seco (2016) | Normal (2021) | Lluvioso (2008) | Los tres |
| :-- | --: | --: | --: | --: |
| Sin cola | 6.154 | 8.087 | 6.939 | 8.087 |
| Cola de hasta 1 día | 5.390 | 7.087 | 6.095 | 7.087 |
| Cola de hasta 2 días | 5.120 | 6.733 | 5.783 | 6.733 |
| Cola de hasta 3 días | 4.877 | 6.412 | 5.508 | 6.412 |

## Sensibilidad

| Escenario | −40 % | −20 % | 0 % | +20 % | +40 % |
| :-- | --: | --: | --: | --: | --: |
| Seco (2016) | 93 mil t | 140 mil t | 187 mil t | 233 mil t | 244 mil t |
| Normal (2021) | 134 mil t | 194 mil t | 246 mil t | 243 mil t | 228 mil t |
| Lluvioso (2008) | 240 mil t | 236 mil t | 213 mil t | 186 mil t | 160 mil t |

En el normal, +20 % de lluvia baja el acopio de 246 mil t a 243 mil t; con la regla con que se simuló, sube de 243 mil t a 246 mil t. La baja la pone el modelo, no la lluvia: el quiebre húmedo estimado queda en 770 mm, contra 900 de la regla, porque con pocas campañas muy lluviosas el exceso de agua queda mal medido (Validación).

| Días de cola con… | 3.000 t/día | 4.500 t/día | 6.000 t/día | 6.500 t/día | 7.500 t/día | 9.000 t/día | 12.000 t/día |
| :-- | --: | --: | --: | --: | --: | --: | --: |
| Seco (2016) | 19,3 | 4,8 | 0,1 | 0,0 | 0,0 | 0,0 | 0,0 |
| Normal (2021) | 34,9 | 13,3 | 4,4 | 2,7 | 0,5 | 0,0 | 0,0 |
| Lluvioso (2008) | 25,9 | 7,7 | 1,3 | 0,4 | 0,0 | 0,0 | 0,0 |

![Sensibilidad lluvia × capacidad](../docs/img/sensibilidad.png)

![Acopio según la lluvia](../docs/img/produccion_lluvia.png)

## Red de acopio: qué contratar antes de la cosecha

> Red de acopio simulada: la ubicación de la planta y del acopio de terceros, el flete, las tarifas, el silo bolsa, los turnos y la penalidad son supuestos. Las cosechas salen del pronóstico con lluvia real; el ahorro es de escenario, no medido.

**Antes de la cosecha: reservar 12 turnos extra de recepción en la planta (3 en la semana del 14 de abril, 6 en la del 21 y 3 en la del 28) y no contratar silo bolsa.** Lo que en el pico no entre se manda al acopio de terceros (Pailón), con su cupo de 500 t/día a Bs 80/t, que se paga solo si se usa.

- **De dónde salen los 12: del mismo programa que da 9, con otra cola tolerada.** El programa entero en dos etapas decide por semana y admite que al cierre de cada semana quede en cola hasta 1 día de recepción; así pide 9 turnos (2 en la semana del 14 de abril, 6 en la del 21 y 1 en la del 28). Pero dentro de la semana los camiones llegan amontonados y el que espera más de 24 h se va. Por eso el mismo programa se resolvió con 4 colas toleradas (0 días: 13 turnos + 1.000 t de silo; medio día: 12 turnos; 1 día: 9 turnos; 2 días: 2 turnos) y cada plan se pasó por una simulación de la fila hora por hora, que le cobra la soya que se va. La simulación no calcula cuántos turnos reservar: elige, entre esas 4 reglas, la más barata. Ganó medio día de cola, y de ahí los 12 turnos.
- **Cuánto vale, fuera de muestra** (cada una de las 23 campañas decidida sin ella, operada con su cosecha simulada y revisada hora por hora): cuesta Bs 676 mil menos por campaña que lo de siempre y **Bs 107 mil menos que los 9 turnos** (dentro de muestra, con las mismas campañas con que se eligió la regla, Bs 101 mil). Se van de la fila 461 t por campaña, contra 1.620 t con 9 turnos y 7.101 t con lo de siempre, y un camión espera en promedio 4,2 h, contra 5,0 h y 7,5 h. Decidida sin cada campaña, la regla reserva de 11 a 13 turnos.
- **Lo que no arregla:** con 12 turnos todavía se van más de 500 t en 10 de las 23 campañas (con 9 turnos, en 11; con lo de siempre, en 16). Y en la cuenta semanal sola, que no ve la fila, los 12 turnos cuestan Bs 70 mil más por campaña que los 9: todo lo que ganan lo ganan en la simulación.
- **En qué descansa:** en cómo llegan los camiones dentro de la semana, que aquí se supone y no se midió (más camiones de tarde, días que cambian ±30 % y 24 h de paciencia en la fila). **Si el camión espera hasta 48 h antes de irse, los 12 turnos dejan de ganarle a los 9: cuestan Bs 70 mil más por campaña.** Con los otros 7 supuestos probados siguen ganando: entre Bs 20 mil por campaña (si el camión espera hasta 36 h antes de irse) y Bs 136 mil (si los camiones llegan parejo las 24 h). Con los dos planes fijos, los 12 turnos dejan de convenir si perder una tonelada cuesta menos de Bs 58 (el caso: Bs 150). La tabla está en «La fila hora por hora».

![Uso de la capacidad semana a semana con los 12 turnos recomendados: planta, turnos extra, acopio de terceros y cola](../docs/img/uso_capacidad.png)

### El paso intermedio: lo que pedía el programa semanal (9 turnos)

Lo que sigue es el programa semanal con 1 día de cola tolerada, antes de la revisión hora por hora: explica de dónde sale la cantidad de turnos y por qué hubo que revisarla. No es otra recomendación. Sus costos son los de la cuenta semanal, que no ve la fila dentro de la semana, y es lo que guarda `red.decision` en el JSON de la página (la recomendación está en `decision_revisada`).

**El programa semanal, con 1 día de cola tolerada al cierre de cada semana, pide reservar 9 turnos extra de recepción en la planta (2 en la semana del 14 de abril, 6 en la del 21 y 1 en la del 28) y no contratar silo bolsa.** Lo que en el pico no entre se manda al acopio de terceros (Pailón), con su cupo de 500 t/día a Bs 80/t, que se paga solo si se usa.

- **En la cuenta semanal ahorra Bs 635 mil por campaña** frente al plan habitual, en promedio sobre las 23 campañas, cada una con su cosecha pronosticada (Bs 15,57 millones contra 14,94). En un año como el normal (2021) ahorra Bs 1,38 millones y no deja soya sin atender, contra 11.141 t del habitual; en el seco y el lluvioso cuesta Bs 180 mil más: es lo que se paga por tener la capacidad reservada sin usarla.
- **Probada fuera de muestra en la cuenta semanal, queda corta en 1 de las 23 campañas** (2004: 2.574 t sin atender). Cada campaña se decide con el modelo y las otras 22, y se opera con lo que de verdad cosechó (la cosecha simulada, no la pronosticada): el robusto ahorra en promedio Bs 600 mil por campaña, contra Bs 635 mil dentro de muestra; los turnos que se habrían reservado van de 8 a 9; el habitual deja soya sin atender en 14 de 23. Dentro de muestra, con la cosecha pronosticada que usa la decisión, el robusto no deja soya sin atender en ninguna (Validación).
- **Por qué 9 turnos en la cuenta semanal:** un turno cuesta Bs 20.000 en todas las campañas y recibe soya solo en las que aprietan (con los 9, en 21 de 23). El noveno ahorra en promedio Bs 20.336 por campaña en flete, tarifa del tercero y soya perdida, más de lo que cuesta (con 8, el costo medio sube Bs 336); un décimo ahorraría Bs 17.394, menos (con 10, sube Bs 2.606). El programa entero hace esa cuenta para todas las semanas a la vez y, si dos repartos entre semanas cuestan lo mismo, elige el que menos grano deja esperando. Redondear hacia arriba lo que pedía el programa lineal (3, 6 y 0,29 turnos) daría 10 turnos y costaría Bs 2.606 más por campaña.
- **Por qué sin silo bolsa:** el silo cuesta Bs 35 por tonelada de capacidad y un turno extra recibe la tonelada por Bs 20: el robusto no lo contrata, y sabiendo el año el perfecto solo contrata 200 t en el normal (1 bolsa), para lo poco que no cubre un turno entero. Con el turno a Bs 40.000, el robusto contrataría 3.400 t de silo (Sensibilidad).
- **Saber cómo viene el año vale Bs 101 mil por campaña** (valor de la información, promedio sobre las 23 campañas): el plan perfecto, que también contrata bolsas y turnos enteros pero sabiendo el año, cuesta Bs 14,84 millones contra 14,94 del robusto. Es lo máximo que convendría pagar por un pronóstico perfecto de la lluvia, solo para esta decisión; fuera de muestra, con la cosecha que de verdad llegó, vale Bs 150 mil.

### Supuestos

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

| Zona | Ruta a la planta (km) | Ruta al tercero (km) | Flete a la planta (Bs/t) | Flete al tercero (Bs/t) | Penalidad (Bs/t) |
| :-- | --: | --: | --: | --: | --: |
| Cuatro Cañadas | 120 | 73 | 72 | 44 | 222 |
| San Julián | 107 | 109 | 64 | 66 | 214 |
| San Pedro | 82 | 160 | 49 | 96 | 199 |
| Mineros | 32 | 105 | 19 | 63 | 169 |
| Charagua | 354 | 315 | 213 | 189 | 363 |

### Los tres planes de la cuenta semanal (millones de Bs · t sin atender)

| Plan | Seco (2016) | Normal (2021) | Lluvioso (2008) | Promedio en las 23 campañas |
| :-- | --: | --: | --: | --: |
| Habitual | 11,48 · 0 t | 17,43 · 11.141 t | 14,67 · 0 t | 15,57 · 5.685 t |
| Robusto (dos etapas) | 11,66 · 0 t | 16,05 · 0 t | 14,85 · 0 t | 14,94 · 0 t |
| Perfecto (sabiendo el año) | 11,48 · 0 t | 15,98 · 0 t | 14,67 · 0 t | 14,84 · 0 t |

| Plan | Seco (2016) | Normal (2021) | Lluvioso (2008) |
| :-- | --: | --: | --: |
| Habitual | nada | nada | nada |
| Robusto (dos etapas) | 9 turnos | 9 turnos · 2.141 t a terceros | 9 turnos |
| Perfecto (sabiendo el año) | nada | 11 turnos · 200 t de silo | nada |

| Millones de Bs | Habitual | Robusto (dos etapas) | Perfecto (sabiendo el año) |
| :-- | --: | --: | --: |
| Flete | 15,056 | 15,697 | 15,758 |
| Tarifa del tercero | 0,000 | 0,171 | 0,000 |
| Silo bolsa | 0,000 | 0,000 | 0,007 |
| Turnos extra | 0,000 | 0,180 | 0,220 |
| Penalidad (soya sin atender) | 2,373 | 0,000 | 0,000 |
| **Total** | 17,429 | 16,048 | 15,985 |

![Costo y soya sin atender por plan](../docs/img/planes.png)

### El programa semanal en todas las campañas

| Plan | Contrata | Costo medio (millones de Bs) | Sin atender medio (t) | Campañas con soya sin atender |
| :-- | :-- | --: | --: | --: |
| Habitual | nada | 15,57 | 5.685 | 15 de 23 |
| Robusto (dos etapas) | 9 turnos | 14,94 | 0 | 0 de 23 |
| Perfecto (sabiendo el año) | lo justo para cada campaña | 14,84 | 0 | 0 de 23 |

### El programa semanal fuera de muestra

| Plan | Contrata | Costo medio (millones de Bs) | Sin atender medio (t) | Campañas con soya sin atender |
| :-- | :-- | --: | --: | --: |
| Habitual | nada | 15,58 | 5.797 | 14 de 23 |
| Robusto (dos etapas) | 8 a 9 turnos, decididos sin la campaña | 14,98 | 112 | 1 de 23 (2004) |
| Perfecto (sabiendo el año) | lo justo para cada campaña | 14,83 | 0 | 0 de 23 |

### Sensibilidad del programa semanal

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

## Lo que muestra la demo web

Lo que muestra la demo web con el JSON de export-web: calcula con `modelo_tramos`, el modelo elegido. La página elige las campañas igual que el repo. La última columna es lo que mostraría una página sin la clave `modelo_tramos`, con el cuadrático.

| Escenario | Acopio (página / repo) | Semanas sobre (página / repo) | Días de cola (página / repo) | Sin `modelo_tramos`, con el cuadrático (acopio · cola) |
| :-- | --: | --: | --: | --: |
| Seco (2016) | 186 mil t / 187 mil t | 0 / 0 | 0,0 / 0,0 | 192 mil t · 0,0 días |
| Normal (2021) | 246 mil t / 246 mil t | 3 / 3 | 2,7 / 2,7 | 238 mil t · 2,0 días |
| Lluvioso (2008) | 213 mil t / 213 mil t | 1 / 1 | 0,4 / 0,4 | 202 mil t · 0,1 días |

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

![El acopio semanal de la campaña normal en abanico, en tres momentos](../docs/img/abanico.png)

![Cobertura de los intervalos y CRPS de cada momento, con y sin El Niño](../docs/img/calibracion.png)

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

![La fila en la balanza hora por hora en el año normal y cuánto espera un camión](../docs/img/cola_horaria.png)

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

![Lo que los 12 turnos cuestan de menos que los 9 con otros supuestos de llegada de los camiones](../docs/img/sensibilidad_horaria.png)

## Cuántos turnos y cuándo decidir

**Costo según los turnos** (cuenta semanal, la mejor decisión entera con cada cantidad): el mínimo está en 9 turnos, pero la curva es plana: de 5 a 11 turnos el costo medio no se aparta más de Bs 20 mil por campaña del mínimo. Por eso la revisión hora por hora, que la cuenta semanal no ve, decide la cantidad. En esta cuenta los 12 turnos recomendados cuestan Bs 65 mil más por campaña que el mínimo (dentro de muestra): lo recuperan en la fila.

![Costo medio según los turnos reservados, semanal y revisado hora por hora](../docs/img/costo_turnos.png)

**Decidir en enero.** La decisión del programa semanal (cola de 1 día), dejando cada campaña fuera, pero tomada en enero con la lluvia de noviembre y diciembre ya caída (las otras campañas aportan su enero a marzo):

| Cuándo se decide | Costo medio (millones de Bs) | Sin atender medio (t) |
| :-- | --: | --: |
| En octubre (el programa semanal) | 14,98 | 112 |
| En enero | 14,95 | 112 |
| Sabiendo el año (perfecto) | 14,83 | 0 |

Esperar a enero vale **Bs 25 mil por campaña**, de los Bs 150 mil que valdría saber el año: si reservar en enero encareciera los turnos en más que eso por campaña, conviene reservarlos antes. Los turnos que se habrían reservado en enero van de 1 a 10 según la campaña. Es una cuenta semanal hecha con el programa de 1 día de cola: no se repitió con la regla de medio día ni se pasó por la simulación de la fila, así que mide cuánto vale decidir más tarde, no si en enero convendrían 9 o 12 turnos.

![Costo de más contra saber el año: decidir en octubre o en enero](../docs/img/decidir_cuando.png)
