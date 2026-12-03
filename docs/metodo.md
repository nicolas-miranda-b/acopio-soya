# Método

De la lluvia del verano a la fila de camiones en la planta, y de ahí a qué contratar antes de la
cosecha, paso a paso. Cada fórmula dice en qué módulo de `src/acopio/` está. Los símbolos: $z$ es
una zona, $t$ una campaña, $s$ una semana de llegada (0 a 11), $d$ un destino (la planta o el
acopio de terceros) y $\omega$ un escenario. Plata en bolivianos (Bs), cantidades en toneladas (t),
horizonte de una campaña.

## 1. Lluvia de campaña (dato real) · `lluvia.py`

NASA POWER da, para cada mes $m$, el promedio diario de lluvia $p_m$ en mm/día. Los milímetros del
mes son $p_m \cdot d_m$, con $d_m$ los días del mes. La lluvia de la campaña $t$ en la zona $z$ es
la de noviembre del año anterior a marzo:

$$
L_{z,t} = \sum_{m \,\in\, \{\text{nov}_{t-1},\ \text{dic}_{t-1},\ \text{ene}_t,\ \text{feb}_t,\ \text{mar}_t\}} p_m \, d_m
$$

Con los datos de 2001 a 2024 hay 23 campañas completas (2002 a 2024) en 5 zonas: 115 filas.

## 2. Rendimientos simulados · `simulacion.py`

Sin rendimientos públicos por zona y campaña, se simulan con una regla conocida. La respuesta
relativa a la lluvia es una meseta con dos caídas lineales:

$$
r(L) =
\begin{cases}
\max\!\left(0{,}25,\ 1 - \dfrac{650 - L}{520}\right) & L < 650 \\[6pt]
1 & 650 \le L \le 900 \\[6pt]
\max\!\left(0{,}7,\ 1 - \dfrac{L - 900}{1400}\right) & L > 900
\end{cases}
$$

Por debajo de 650 mm cada 100 mm menos cuestan 0,53 t/ha; por encima de 900 mm el exceso de agua
(enfermedades, cosecha difícil) cuesta 0,20 t/ha cada 100 mm. El rendimiento de la zona:

$$
Y_{z,t} = \max\big(0{,}4,\ 2{,}75 \cdot f_z \cdot r(L_{z,t}) \cdot \varepsilon_{z,t}\big),
\qquad \varepsilon_{z,t} \sim \mathcal{N}(1,\ 0{,}06^2)
$$

con $f_z$ el factor de la zona (potencial relativo a la región). El ruido sale de
`numpy.random.default_rng(20261129)`, recorriendo zona por zona y campaña por campaña. Se anota
como se registraría: $L$ en mm enteros y $Y$ con dos decimales.

## 3. Modelos de rendimiento · `modelos.py`

Variable explicativa $x = L / 1000$ (miles de mm). Respuesta: el rendimiento relativo a la región,
$y = Y_{z,t} / f_z$, que pone todas las zonas en la misma base.

| Modelo | Fórmula | Parámetros |
|---|---|---:|
| Lineal | $\hat y = a + b\,x$ | 2 |
| Cuadrático | $\hat y = a + b\,x + c\,x^2$ | 3 |
| Por tramos | $\hat y = \nu + \beta_s \min(x - k_1, 0) + \beta_h \max(x - k_2, 0)$, con $k_1 \le k_2$ | 5 |

Lineal y cuadrático: mínimos cuadrados ordinarios. Por tramos: para cada par de quiebres
$(k_1, k_2)$ de una grilla de 10 mm se resuelve por mínimos cuadrados $(\nu, \beta_s, \beta_h)$ y
se queda el par con menor suma de cuadrados. La grilla va del quinto valor más chico de $x$ al
quinto más grande, para que cada recta tenga datos.

### Validación dejando una campaña fuera

Para cada campaña $t$: se ajusta el modelo con las otras 22 y se predicen las 5 zonas de $t$
($\hat y^{(-t)}$). Se deja fuera la campaña entera y no una fila porque las zonas de un mismo
verano comparten el clima: dejar fuera una fila haría que el modelo ya «viera» ese verano en las
otras cuatro zonas.

$$
\text{MAE}_\text{fuera} = \frac{1}{n} \sum_{i} \left| y_i - \hat y_i^{(-t_i)} \right|,
\qquad
R^2_\text{fuera} = 1 - \frac{\sum_i \big(y_i - \hat y_i^{(-t_i)}\big)^2}{\sum_i (y_i - \bar y)^2}
$$

El error estándar del MAE sale de los 23 MAE por campaña:
$\text{EE} = \text{desvío}(\text{MAE}_t) / \sqrt{23}$.

### Elección: regla de un error estándar

Se toma el modelo de menor $\text{MAE}_\text{fuera}$. Si uno más simple (menos parámetros) queda a
menos de un error estándar de él, se prefiere el más simple: la diferencia no alcanza para pagar
la complejidad extra.

## 4. Producción y acopio · `pronostico.py`

Para una campaña con lluvia $L_z$ en cada zona (movida un $\Delta$ % en la sensibilidad):

$$
\hat Y_z = f_z \cdot \text{clip}\big(\hat y(L_z (1 + \Delta/100) / 1000),\ 0{,}3,\ 3{,}4\big)
$$

El recorte evita extrapolar fuera de lo razonable (es el mismo que usa la página).

$$
P_z = H_z \cdot \hat Y_z \qquad A_z = \pi \cdot P_z
$$

$H_z$ son las hectáreas de la zona, $P_z$ su producción y $A_z$ lo que llega a esta planta, con
$\pi$ su participación (0,12).

## 5. Curva de llegada · `llegada.py`

Una campana de 12 semanas desde mediados de marzo:

$$
g(s) = \exp\!\left(-\tfrac{1}{2} \left(\frac{s - 4{,}2}{1{,}9}\right)^{2}\right), \quad s = 0, \dots, 11
$$

La zona $z$ cosecha $a_z$ semanas más tarde; su curva es la base corrida $0{,}8\,a_z$ semanas
(interpolación lineal, cero antes de la semana 0) y normalizada:

$$
c_z(s) = \frac{g(s - 0{,}8\,a_z)}{\sum_{s'} g(s' - 0{,}8\,a_z)}, \qquad \sum_s c_z(s) = 1,\quad c_z(s) \ge 0
$$

Lo que se corre más allá de la semana 11 se recorta y se reparte al normalizar. Llegada semanal a
la planta:

$$
Q_s = \sum_z A_z \, c_z(s)
$$

## 6. Cola de recepción · `cola.py`

Con capacidad diaria $C$ (t/día) y $D$ días de recepción por semana, la planta recibe hasta
$K = C \cdot D$ por semana. Con cola inicial $W_{-1} = 0$:

$$
R_s = \min(K,\ W_{s-1} + Q_s), \qquad W_s = W_{s-1} + Q_s - R_s
$$

$R_s$ es lo recibido y $W_s$ la cola al cierre de la semana. Se conserva el grano:

$$
\sum_{s' \le s} Q_{s'} = \sum_{s' \le s} R_{s'} + W_s \quad \text{para toda } s
$$

Indicadores:

- **semanas sobre la capacidad**: cuántas $s$ cumplen $Q_s > K$;
- **peor cola**: $W^\ast = \max_s W_s$, y en **días de cola**, $W^\ast / C$: cuántos días de
  recepción a toda marcha hacen falta para vaciarla;
- **camiones por día en la semana pico**: $\max_s Q_s / (D \cdot 28)$, con 28 t por camión;
- **cola al cierre**: $W_{11}$, lo que sigue esperando al terminar las 12 semanas.

## 7. Escenarios y sensibilidad · `pronostico.py`, `pipeline.py`

- **Escenarios**: se ordenan las 23 campañas por la lluvia media de las cinco zonas,
  $\frac{1}{5}\sum_z L_{z,t}$ (la suma ordena igual), y se toman la más seca, la mediana y la más
  lluviosa. Son veranos que ocurrieron, no inventados.
- **Sensibilidad**: para cada escenario, la grilla $\Delta \in \{-40, -35, \dots, +40\}$ % de
  lluvia por $C \in \{3.000, 3.250, \dots, 12.000\}$ t/día (los rangos de la página).

## 8. Capacidad mínima · `pronostico.py`

Para cada escenario y cada tolerancia $N \in \{0, 1, 2, 3\}$ días se busca

$$
C^\ast_N = \min \{ C : W^\ast(C) / C \le N \}
$$

$W^\ast(C)$ no crece cuando $C$ crece (con más capacidad se recibe al menos lo mismo cada semana)
y $1/C$ baja, así que $W^\ast(C)/C$ es no creciente y alcanza con una bisección entre 0 y
$\max_s Q_s / D$ (con esa capacidad nunca hay cola). El resultado se redondea hacia arriba a
toneladas enteras y se comprueba que una tonelada menos ya no cumple.

## 9. La red de acopio · `config.py`, `red.py`

Todo lo de esta sección es **supuesto** (los valores y de dónde sale cada uno están en
`config.SupuestosRed`, `config.AcopioTerceros` y en la tabla de supuestos del README).

**Destinos.** La planta propia $p$ (Montero; $C_p = 6.500$ t/día, $D_p = 6$ días) y un acopio de
terceros $q$ (Pailón; un cupo de $C_q = 500$ t/día, $D_q = 6$ días) que cobra $\tau_q = $ Bs 80 por
tonelada recibida ($\tau_p = 0$). Capacidad semanal $K_d = C_d D_d$.

**Flete.** Con $\text{dist}(z, d)$ la distancia en línea recta entre el centro de la zona y el
destino (fórmula del semiverseno, radio 6.371 km), $\rho = 1{,}3$ de rodeo y
$\varphi = $ Bs 0,60 por t·km:

$$
f_{z,d} = \varphi \, \rho \, \text{dist}(z, d) \qquad \text{(Bs/t)}
$$

**Penalidad.** Con $m = $ Bs 150/t el margen de acopio y $h(z)$ la planta propia más cercana:

$$
\pi_z = m + f_{z,h(z)}
$$

Una tonelada que no llega no paga flete; sin el segundo término, perder la soya de la zona más
lejana parecería barato. Con él, perder una tonelada cuesta $m$ más que recibirla en la planta,
venga de donde venga: es el margen que se va a la competencia.

**Cosecha semanal.** Lo que la zona $z$ tiene para entregar en la semana $s$ de la campaña
$\omega$ es su llegada de §5, con la lluvia de esa campaña y el modelo elegido:
$H_{z,s,\omega} = A_{z,\omega}\, c_z(s)$. En la red, un escenario $\omega$ es una de las 23
campañas 2002 a 2024.

**Cola tolerada.** $N = 1$ día de recepción: un destino puede tener al cierre de la semana hasta
$\bar W_d = N\,C_d$ toneladas esperando (6.500 t en la planta). Lo que pasaría de ahí no espera: se
va a otra planta y queda **sin atender**. Al cierre de la campaña no queda cola ni silo.

## 10. Los tres planes · `red.py`

### Plan habitual (simulado)

Cada zona entrega todo en $h(z)$, la planta propia más cercana (hay una: todas van a Montero), sin
silo ni turnos. La cola de §6 con tope: con $Q_s = \sum_{z: h(z)=p} H_{z,s}$,

$$
R_s = \min(K_p,\ W_{s-1} + Q_s), \quad
U_s = \max\big(0,\ W_{s-1} + Q_s - R_s - \bar W_p\big), \quad
W_s = W_{s-1} + Q_s - R_s - U_s
$$

y en la última semana todo lo que sigue esperando pasa a $U$. Es `cola.simular_cola` con
`max_dias_cola=N`. Lo sin atender de cada semana se reparte entre las zonas en proporción a lo
que cada una cosechó esa semana. Como $\bar W_p < K_p$ (un día es menos que una semana),
$U_s \le Q_s$ y el reparto nunca da envíos negativos.

### El programa (perfecto y robusto)

Variables. **Primera etapa**, comunes a todos los escenarios y **enteras**: $b_z \in \{0, 1,
\dots, 30\}$ bolsas de silo de 200 t contratadas en la zona ($K^\text{silo}_z = 200\, b_z$
toneladas, hasta el tope de 6.000 t) y $r_s \in \{0, 1, \dots, 6\}$ turnos extra reservados para
la semana $s$.
**Segunda etapa**, una copia por escenario $\omega$: el envío $x_{z,d,s,\omega} \ge 0$, lo guardado
en silo al cierre $S_{z,s,\omega} \ge 0$, la cola al cierre $W_{d,s,\omega} \ge 0$ y lo sin
atender $U_{z,s,\omega} \ge 0$.

Objetivo, con $p_\omega$ el peso de cada campaña, $\sigma = $ Bs 35 por t de silo y campaña y
$\kappa = $ Bs 20.000 por turno:

$$
\min\ \sum_z \sigma\, K^\text{silo}_z + \sum_s \kappa\, r_s
+ \sum_\omega p_\omega \Big[ \sum_{z,d,s} (f_{z,d} + \tau_d)\, x_{z,d,s,\omega}
+ \sum_{z,s} \pi_z\, U_{z,s,\omega} \Big]
$$

Restricciones, para cada escenario $\omega$ (con $S_{z,-1} = W_{d,-1} = 0$):

1. **Conservación por zona.** Lo cosechado en la semana más lo que había en el silo es lo enviado
   más lo que queda en el silo más lo no atendido:
   $$H_{z,s,\omega} + S_{z,s-1,\omega} = \sum_d x_{z,d,s,\omega} + S_{z,s,\omega} + U_{z,s,\omega},
   \qquad S_{z,11,\omega} = 0$$
2. **Capacidad de cada destino**, con los turnos extra en la planta ($T = 1.000$ t por turno):
   $$0 \le R_{d,s,\omega} = W_{d,s-1,\omega} + \sum_z x_{z,d,s,\omega} - W_{d,s,\omega}
   \le K_d + T\, r_s\, [d = p]$$
3. **Cola tolerada**: $W_{d,s,\omega} \le \bar W_d$ y $W_{d,11,\omega} = 0$.
4. **Tope de silo**: $S_{z,s,\omega} \le K^\text{silo}_z \le \bar S$, con $\bar S = 6.000$ t por zona.
5. **Tope de turnos**: $r_s \le \bar r = 6$ por semana (uno por día de recepción).

Sumando 1 sobre zonas y semanas y 2 sobre destinos y semanas, con silo y cola vacíos al cierre,
se conserva el grano en total: $\sum H = \sum R + \sum U$.

La cola no tiene costo hasta el tope: es la misma tolerancia del plan habitual. Por eso el
programa la necesita como variable (no está entre lo que se contrata): sin ella, un plan que
deja esperar a los camiones un día no sería factible y el habitual podría salir más barato que el
óptimo.

- **Perfecto**: un solo escenario con $p_\omega = 1$; las bolsas y los turnos (enteros) se eligen
  sabiendo el año.
- **Robusto**: las 23 campañas, cada una con $p_\omega = 1/23$ (aproximación por promedio
  muestral: el costo esperado es el promedio de lo que habría costado cada campaña que ocurrió).
  Es un solo programa con una primera etapa común (17 variables enteras) y 23 copias de la
  segunda (unas 6.100 variables continuas).
- **Seco, normal y lluvioso** (§7) son tres de esas campañas: sus planes son los de su campaña y
  solo se muestran. No se usan pesos por tercil (8/23, 7/23, 8/23): las campañas que representan
  al seco y al lluvioso son las de menos soya de su tercil, así que esos pesos suponían que la
  planta se aprieta en el 30 % de las campañas, contra 15 de 23 en la historia.

**Cómo se resuelve**, con HiGHS y matrices ralas:

1. **Primera etapa entera** (`red.contratar`): el programa completo con $b_z$ y $r_s$ enteros,
   con `scipy.optimize.milp` hasta probar el óptimo (`mip_rel_gap = 0`). Suele haber varias
   primeras etapas con el mismo costo: con un día de cola tolerada, un turno en una semana o en la
   siguiente recibe lo mismo. Así que se resuelve una segunda vez, entre las de costo mínimo
   (con una tolerancia de $10^{-9}$ relativa, un centavo y medio en Bs 15 millones; si HiGHS no la
   acepta, $10^{-7}$), minimizando las toneladas-semana en cola y en silo. Y si aún empatan (una
   bolsa en una zona o en otra guarda lo mismo y el grano paga su flete igual), una tercera vez
   por el orden de la lista: bolsas en las primeras zonas y turnos en las primeras semanas. Sin
   este paso, Linux y Windows ponían la bolsa del perfecto del año normal en zonas distintas.
2. **Segunda etapa** con la primera fija: `scipy.optimize.linprog(method="highs")`, con el mismo
   **desempate**: entre los planes de costo mínimo (la cola no cuesta, y dos semanas pueden dar
   igual), el de menos toneladas-semana en cola y en silo, con el costo fijado en su óptimo (más
   $10^{-11}$ relativa; si HiGHS no la acepta, $10^{-9}$ o $10^{-7}$).

Así el plan no deja esperar grano sin motivo y la solución no depende de qué óptimo encuentra
primero el solver: los mismos archivos en Linux y en Windows. Antes la primera etapa salía del
programa lineal redondeada hacia arriba; eso no es óptimo (en el caso, 10 turnos en vez de 9, Bs
2.606 más por campaña) y, con varios óptimos del programa lineal, cada plataforma redondeaba uno
distinto. Ese redondeo (`red.redondear`) queda solo para compararlo con la decisión entera.

**Por qué esa cantidad de turnos** (`red.explicar`): se resuelve el mismo programa entero
obligando a reservar un turno menos y uno más. La diferencia de costo medio dice cuánto ahorra el
último turno reservado y cuánto ahorraría uno más, contra los Bs 20.000 que cuesta cada uno.

### Por qué el perfecto no cuesta más que el habitual ni que el robusto

El habitual cumple las cinco restricciones (silo y turnos en cero, la cola con su tope, lo que pasa
del tope como $U$): es un punto factible del programa del perfecto, así que el óptimo no puede
costar más. El robusto fija la primera etapa sin saber el año; el perfecto la elige sabiéndolo, con
el mismo programa: en cada escenario $\text{costo}_\text{perfecto} \le \text{costo}_\text{robusto}$.
El robusto sí puede costar más que el habitual en un año que no lo necesita (paga lo reservado sin
usarlo); en promedio sobre las campañas no, porque «no contratar nada» es una primera etapa
entera posible.

### Valor de la información y ahorro

Con $\bar{c}_\text{plan} = \frac{1}{23}\sum_\omega \text{costo}_\text{plan}(\omega)$, el promedio
sobre las 23 campañas:

$$
\text{VI} = \bar c_\text{robusto} - \bar c_\text{perfecto} \ge 0,
\qquad
\text{ahorro} = \bar c_\text{habitual} - \bar c_\text{robusto}
$$

El VI es lo máximo que convendría pagar por saber en enero cómo viene el año, para esta decisión.
Como son promedios sobre todas las campañas, no dependen de qué campaña representa cada tercil.

### Las 23 campañas y la sensibilidad

- Cada campaña se opera con el silo y los turnos del robusto (su segunda etapa), con el habitual y
  con el perfecto. Se informa el costo medio y en cuántas campañas queda soya sin atender. Es una
  evaluación dentro de muestra: la decisión se toma con esas mismas campañas y con su cosecha
  pronosticada.
- Sensibilidad: el robusto se vuelve a decidir sobre las 23 campañas con el margen a la mitad y al
  doble, el silo a la mitad, el turno al doble, el cupo del tercero en cero y al doble, y la cola
  tolerada en 0 y 2 días; ahorro y VI son promedios sobre las 23.

### Fuera de muestra · `prueba_fuera.py`

La evaluación dentro de muestra es optimista dos veces: la decisión se ajusta a las mismas
campañas con que se evalúa, y cada campaña se evalúa con su cosecha **pronosticada**, sin el
error del pronóstico. Para cada campaña $\omega$:

1. se ajusta el modelo de rendimiento (la familia elegida en §3) sin $\omega$;
2. con ese modelo se pronostican las otras 22 y se decide la primera etapa entera con ellas, cada
   una con peso $1/22$;
3. $\omega$ se opera con esa primera etapa y con su cosecha **simulada** (el rendimiento con su
   ruido del 6 %, §2), la que de verdad llegó, y se compara con el habitual y con el perfecto en
   esa misma cosecha.

Se informan el costo medio, la soya sin atender y en cuántas campañas el robusto queda corto, y
cuánto cambia lo contratado de una campaña a otra. No es una prueba en el tiempo: para decidir
$\omega$ se usan también las campañas posteriores. La familia del modelo no se vuelve a elegir en
cada pliegue: el por tramos gana con margen (§3).

## 11. Pronóstico probabilístico · `probabilistico.py`

El pronóstico de §4 es un número por campaña. Para contratar antes de la cosecha importa la
distribución en el momento de decidir. Para cada campaña $t$, dejándola fuera:

1. el modelo elegido (§3) se ajusta sin $t$: $\hat y^{(-t)}$;
2. los **errores** del modelo en las otras campañas $c \neq t$, por zona y juntos (las cinco zonas
   de un verano comparten el clima): $e_{z,c} = y_{z,c} - \hat y^{(-t,-c)}(x_{z,c})$, con un
   modelo ajustado **sin $c$ y sin $t$** (validación anidada: el error de $c$ también es fuera de
   muestra y $t$ no entra en ninguno);
3. las **lluvias posibles** según el momento $m$:
   - al sembrar (octubre): $L^{(c)}_z = L_{z,c}$, la de cada otra campaña;
   - en enero: $L^{(c)}_z = L^{\text{nov-dic}}_{z,t} + L^{\text{ene-mar}}_{z,c}$: lo que ya llovió
     de $t$ y lo que falta según cada otra campaña;
   - al cosechar: $L_z = L_{z,t}$, la de la campaña (sin incertidumbre de lluvia);
4. cada miembro es una lluvia con un error:
   $\tilde y_z = \text{clip}\big(\hat y^{(-t)}(L^{(c)}_z/1000) + e_{z,c'},\ 0{,}3,\ 3{,}4\big)$, y de
   ahí el acopio por zona y semana como en §4 y §5. Con 22 × 22 miembros (22 al cosechar), cada
   uno con el mismo peso. No hay azar: el ensamble es una lista fija.

La **línea base** es la climatología: lo que llegó (la cosecha simulada) en cada una de las otras
22 campañas, sin modelo.

**Puntajes**, contra lo que llegó $y$ (la cosecha simulada de $t$, con su ruido):

- Cuantiles del ensamble con pesos $w_i$: el menor valor con $F(v) \ge p$, sin interpolar.
- CRPS: $\text{CRPS} = \sum_i w_i |x_i - y| - \tfrac12 \sum_{i,j} w_i w_j |x_i - x_j|$, con la
  segunda suma en $O(n \log n)$ ordenando:
  $\sum_{i,j} w_i w_j |x_i - x_j| = 2 \sum_i w_i x_i (2 C_{i-1} + w_i - 1)$, $C$ el peso acumulado.
  Habilidad: $1 - \overline{\text{CRPS}}_m / \overline{\text{CRPS}}_\text{clima}$.
- Cobertura del intervalo central $\alpha$ (50, 80 y 90 %): en cuántas campañas (y en cuántas
  campaña × semana) $y$ cae entre los cuantiles $(1-\alpha)/2$ y $(1+\alpha)/2$. Con 23 campañas,
  un pronóstico calibrado cubre $k \sim \text{Binomial}(23, \alpha)$: se informa la banda del 90 %.
- PIT: $\sum_i w_i [x_i < y] + \tfrac12 \sum_i w_i [x_i = y]$.

**El Niño.** Con el ONI de agosto a octubre del año anterior (NOAA, `oni.py`), cada campaña análoga
pesa $\exp\!\big(-\tfrac12 ((\text{ONI}_c - \text{ONI}_t)/h)^2\big)$ con $h = 0{,}5$ °C, fijado
antes de mirar el resultado y no ajustado. Se informa con los mismos puntajes.

**Rapidez.** El paso 2 ajusta el modelo por tramos $23 \times 22$ veces. `modelos.TramosAnidados`
arma una vez el diseño de todos los pares de quiebres y guarda por campaña las sumas $X^\top X$,
$X^\top y$ e $y^\top y$; sin unas campañas, cada suma es la de las que quedan, la grilla es la que
usaría el ajuste completo con esos datos y el par elegido se reajusta con `lstsq`. Da los mismos
quiebres que `ajustar_tramos` (lo prueba `tests/test_probabilistico.py`).

**Qué no hace.** La lluvia posible son las 22 campañas que ocurrieron, no un generador de clima:
las colas quedan cortas. La curva de llegada es fija, así que la incertidumbre de cada semana es la
del total repartida con la misma curva y la cobertura semanal no es independiente de la del total.

## 12. La fila hora por hora · `camiones.py`, `hora_a_hora.py`

La red (§9 y §10) es semanal: tolera $\bar W = N\,C$ toneladas de cola al cierre de cada semana y
supone que el grano llega parejo. Aquí se simula la recepción **hora por hora** con lo que cada plan
manda a la planta cada semana.

**Llegadas.** Las toneladas de la semana se vuelven $n_s = \text{round}(Q_s / 28)$ camiones. Cada
réplica sortea, para cada semana, pesos de los días $1 + v\,(2u - 1)$ con $u \sim U(0,1)$ y
$v = 0{,}3$, y cada camión cae en la celda día × hora con probabilidad proporcional al peso del día
por el perfil de la hora (`SupuestosCamiones.perfil_llegada`: más de tarde). Solo se sortean
uniformes (`numpy.random.Generator` con semilla por campaña).

**Recepción**, una hora por vez, con la fila guardada por antigüedad $a = 0, \dots, P-1$ horas
($P = 24$, la paciencia):

1. llegan los camiones de la hora ($a = 0$);
2. a las 22 h se decide la noche: se trabaja un turno extra si queda al menos un camión en la fila
   y a la semana le quedan turnos de los reservados; el ritmo es $C/16$ t/h de 6 a 22 h y
   $T/8$ t/h de noche con turno (0 sin turno);
3. se descarga hasta el ritmo, **primero lo más antiguo** (FIFO):
   $\text{sale}_a = \min\!\big(q_a,\ \max(0,\ \rho - \sum_{a' > a} q_{a'})\big)$;
4. lo que llegó a $a = P-1$ sin descargar se va: **sin atender**; el resto envejece una hora.

Al final se siguen 48 h sin llegadas. La espera de lo descargado es su antigüedad (horas enteras).
Todas las toneladas son múltiplos de 0,25 (28; 406,25; 125), así que las sumas son exactas y no
dependen del procesador. Se conserva el grano: llegado = descargado + sin atender, réplica por
réplica.

**Costo revisado.** Una tonelada que llega a la planta y se va de la fila no paga el flete a la
planta y paga la penalidad, que es el margen más ese flete (§9): cuesta $m$ de más. Con $U^h$ lo
perdido hora por hora (media de las réplicas):

$$
\text{costo revisado} = \text{costo semanal} + m\,\big(U^h - U^\text{sem}\,[\text{habitual}]\big)
$$

(en el habitual, cuya pérdida semanal es la misma fila, se descuenta para no contarla dos veces).

**Reglas comparadas.** El programa en dos etapas (§10) con la cola tolerada al cierre de la
semana en $N \in \{0;\ 0{,}5;\ 1;\ 2\}$ días: cada una decide con las 23 campañas y se evalúa hora
por hora en esas mismas campañas (50 réplicas por campaña). La de menor costo revisado se vuelve a
probar **fuera de muestra** (§10, `prueba_fuera.py`): cada campaña decidida sin ella con esa regla,
operada con su cosecha simulada y pasada por la simulación, contra el programa del caso y el
habitual con las mismas réplicas.

**La decisión revisada.** Lo que se recomienda contratar es la primera etapa de la regla de
menor costo revisado (`hora_a_hora.resumen_decision`, clave `decision_revisada` del JSON). La
simulación no calcula turnos: elige entre las cuatro reglas, y los turnos son los del programa
entero con esa cola tolerada. `red.decision` sigue siendo el programa del caso ($N = 1$).

**Sensibilidad a los supuestos de llegada** (`hora_a_hora.sensibilidad_horaria`). El perfil del
día, la variación entre días y la paciencia no se midieron. Con los planes ya resueltos (no se
vuelve a resolver ningún programa: lo que cada plan manda a la planta cada semana no depende de
esos supuestos) se repite la simulación cambiando de a uno: el perfil (parejo en el horario de
recepción o parejo las 24 h), la variación ($v = 0$ y $v = 0{,}5$) y la paciencia ($P = 12$, 36 y
48 h), más un caso con el perfil parejo de día y $v = 0$ juntos, que es el más parecido a la
cuenta semanal. Se usan las mismas semillas por campaña y 20 réplicas en vez de 50, para no
alargar el cálculo. Con cada juego de supuestos se informa (a) la regla de menor costo revisado
dentro de muestra, entre las mismas cuatro, y (b) el costo revisado **fuera de muestra** del
programa del caso menos el de la regla recomendada, con los planes que cada regla habría decidido
sin cada campaña. Si (b) es negativo, con ese supuesto la recomendación no le gana al programa
del caso. No se rehace la elección fuera de muestra con cada supuesto ni se varía el ritmo
nocturno.

**Margen de indiferencia.** Con los dos planes fijos, el ahorro de la regla recomendada frente al
programa del caso es lineal en el margen: cada tonelada que deja de irse vale $m$. Si $\Delta U$
son las toneladas que la regla recomendada pierde de menos y $A$ el ahorro con el margen del
caso, los dos planes cuestan lo mismo con $m^* = m - A / \Delta U$.

**Validación.** Con el plan habitual, la simulación y la cuenta semanal deben perder del mismo
orden (tienen topes de cola distintos: un día de recepción al cierre de la semana contra 24 h de
reloj por camión). Las pruebas comprueban además la conservación, que sin llegadas no pasa nada,
que poca soya de día no espera, que sin recepción todo se va al día, que más turnos nunca pierden
más y que simular solo o en lote da lo mismo.

**Qué no hace.** No optimiza hora por hora: compara reglas del programa semanal. No hay balanzas,
caladores ni fosas por separado, ni prioridades; la paciencia es la misma para todos; el perfil de
llegada, la variación entre días y el ritmo nocturno son supuestos. La espera no se cobra (solo lo
que se va). La sensibilidad a los costos de §10 y «decidir en enero» (§13) son del programa del
caso: no se repitieron con la regla recomendada.

## 13. Cuántos turnos y cuándo decidir · `red.py`, `prueba_fuera.py`

**Costo según los turnos** (`red.curva_turnos`): para $K = 0, \dots, 16$, el programa entero de
§10 con la restricción $\sum_s r_s = K$ (bolsas libres), sin desempate porque solo importa el
costo, que es único. El mínimo es la decisión del caso; $K \pm 1$ coinciden con `red.explicar`.

**Decidir en enero** (`prueba_fuera.lluvia_en_enero`): para cada campaña $t$ dejada fuera, la
misma decisión de §10 pero con las otras campañas pronosticadas con la lluvia de noviembre y
diciembre de $t$ y la de enero a marzo de cada una (el ensamble «enero» de §11 sin el error del
modelo, igual que la decisión del caso). Se opera con la cosecha simulada de $t$. El **valor de
esperar** es la diferencia de costo medio entre decidir en octubre y en enero: lo máximo que
convendría pagar de más por reservar los turnos tarde. No supone que en enero haya turnos
disponibles ni que cuesten lo mismo.

## 14. Lo que comprueban las pruebas · `tests/`

- conservación semana a semana (lo que llega = lo recibido + la cola) en 40 casos al azar y en los
  tres escenarios;
- la curva de llegada suma 1, no tiene negativos y llega más tarde con más atraso;
- cada modelo recupera los parámetros de un caso sintético conocido (incluidos los quiebres de la
  meseta);
- la validación deja fuera cada campaña exactamente una vez y cada fila se prueba una sola vez;
- más lluvia en el tramo seco da más producción, con los tres modelos; más capacidad nunca da más
  cola, en toda la grilla;
- la capacidad mínima cumple y una tonelada menos no;
- el parseo de una respuesta grabada de NASA POWER (sin red), que rechaza una respuesta sin la
  unidad `mm/day` y que las respuestas guardadas rearman `lluvia_scz.json`;
- que la validación elige el modelo por tramos en los datos del caso;
- `export-web` da las mismas claves que el JSON de la página, con el mismo contenido, y solo
  agrega al final las claves nuevas (`web.CLAVES_NUEVAS`); con `modelo_tramos`, la cuenta de la página da el acopio del
  repo;
- la red (`tests/test_red.py`): conservación por zona y en total en el habitual, el perfecto y el
  robusto; ninguna capacidad, tope de silo, tope de turnos ni cola tolerada se excede; el perfecto
  cuesta igual o menos que el habitual y que el robusto en cada escenario; lo sin atender no sube
  si sube la capacidad de la planta, el cupo del tercero o el tope de turnos; casos chicos
  resueltos a mano (silo que guarda una semana, turno más barato que el silo, tercero más barato
  que perder la soya, la cola tolerada, la reserva en dos etapas según la probabilidad); que la
  decisión entera es la mejor de todas las primeras etapas posibles en un caso chico (y que
  redondear hacia arriba no lo es); que a igual costo se elige el contrato que menos hace
  esperar, y a igual costo y espera, el primero de la lista; que el robusto se decide sobre las 23 campañas con peso igual, con bolsas y turnos
  enteros, y cuesta en promedio igual o menos que el habitual, que el continuo redondeado y que
  con un turno menos o uno más; que el perfecto cuesta igual o menos que el robusto en cada
  campaña; que la decisión no cambia si las campañas llegan en otro orden; la penalidad; la cola
  con tope; determinismo;
- fuera de muestra (`tests/test_prueba_fuera.py`): una fila por campaña, la campaña dejada fuera
  no entra en su decisión (cambiar sus rendimientos no cambia lo contratado), la cosecha simulada
  es la de `campanas.csv`, el perfecto no cuesta más que el robusto ni que el habitual, y el
  resumen cuadra con las filas;
- pronóstico probabilístico (`tests/test_probabilistico.py`): cuantiles, CRPS contra la cuenta de
  pares, PIT; el ensamble sin error es el pronóstico puntual; la campaña pronosticada no entra en
  su ensamble (cambiar sus rendimientos no lo cambia); `TramosAnidados` da los mismos quiebres que
  el ajuste completo; el ONI guardado se lee, se rechaza un archivo ajeno y no se sale a la red;
- la fila hora por hora y lo que se decide con ella (`tests/test_camiones.py`): los casos de §12,
  que la regla del caso es la decisión publicada, que la elegida es la de menor costo revisado,
  que la curva de turnos tiene el mínimo en la decisión y coincide con `red.explicar`, y la lluvia
  de enero;
- la decisión revisada (`tests/test_decision.py`): que evaluar varios planes en un lote da lo
  mismo que de a uno; que la sensibilidad con los supuestos del caso repite la revisión y es
  determinista; que `decision_revisada` cuadra con `cola_horaria` y con `red.decision`, que no
  cambia; y que el README y el reporte dicen una sola decisión (la revisada), nombran el programa
  semanal como paso intermedio y citan las cifras fuera de muestra del resumen.
