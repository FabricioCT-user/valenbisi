# Exploración del histórico de Valenbisi (dic 2022 - sep 2025)

Este informe resume los patrones de uso de Valenbisi entre diciembre de 2022 y septiembre de 2025, y qué implican para predecir bicis disponibles a 30 y 60 minutos. Todas las cifras proceden de [src/explorar.py](../src/explorar.py) sobre la rejilla definida en [src/referencias.py](../src/referencias.py) y [datos_ext/meteo.csv](../datos_ext/meteo.csv).

---

## 1. Fuentes, reglas de limpieza y choque entre fuentes

### Hechos

- **Histórico Valenbisi:** según [PLAN.md](../PLAN.md), los datos provienen de [Valencia Urban Mobility Open-Data Archive](https://huggingface.co/datasets/femartip/valencia-urban-mobility) («fotos cada 15 min de diciembre de 2022 a septiembre de 2025. Trae algún tramo parado y un fichero truncado (2 de marzo de 2025); se descartan»).
- **Regla de rejilla:** [src/referencias.py](../src/referencias.py) fija pasos de `15min`, caducidad de `30min` (`snapshot_datetime - station_updated_at <= CADUCIDAD`) y descarta días congelados (`(cambios <= 1).mean(axis=1) > 0.9`).
- **Cobertura tras filtrar:** `src/explorar.py` obtiene **75.910** cuartos de hora válidos de **98.643** (`76,95%`) entre `2022-12-01 11:30` y `2025-09-24 00:00`, con **277** estaciones (**269** estables con al menos `95%` de cobertura). Hay **1.029** días calendario: **210** vacíos completos y **350** parciales (`<96` cuartos de hora).
- **Estación de pruebas detectada:** la columna `299` aparece como `Borna pruebas laboratorio madrid` (aforo `2`, `100%` llena, sin variación). `src/explorar.py` la excluye, dejando **276** estaciones reales (aforo mínimo `9`, mediana `20`, máximo `40`).
- **Meteorología:** [datos_ext/meteo.csv](../datos_ext/meteo.csv) declara en cabecera `39.47276,-0.3734436,23.0,3600,Europe/Madrid,GMT+1` y contiene series horarias de `temperature_2m (°C)`, `precipitation (mm)` y `wind_speed_10m (km/h)` sin nulos.

### Choque entre fuentes y tramos sin datos

- **Documentación del archivo externo frente a los parquets reales:** el `README.md` de `valenbisi-historico` afirma literalmente: `valenbici 7.5% missing` y `valenbici: dynamic throughout, except frozen 2024-04..05 and 2024-08.` Sin embargo, al aplicar la regla de vigencia (`<= 30 min`) de `src/referencias.py` sobre los parquets reales, el tramo continuo sin datos válidos dura **140 días seguidos** del `2024-01-24` al `2024-06-11` (incluidos `2024-02`, `2024-03`, `2024-04` y `2024-05` al `0,0%` de cobertura, más `2024-01` al `56,7%` y `2024-06` al `56,7%`).
- **Otros tramos vacíos de 2 o más días:** `2023-06-10` a `2023-06-11` (2 días), `2024-07-22` a `2024-07-23` (2 días), `2024-07-26` a `2024-08-06` (12 días) y `2024-08-08` a `2024-08-21` (14 días). Por ello, `2024-08` solo alcanza `24,7%` de cobertura.
- **Congelaciones breves intra-día:** en días no descartados por el filtro diario, quedan **496** cuartos de hora válidos donde más del `98%` de estaciones no cambia en 15 min (**169** en horario diurno `7-22 h`).
- **Desajuste horario potencial en verano:** [MAPA.md](../MAPA.md) advierte que «El histórico 2022-2025 usa hora de la fuente y la recogida propia usa UTC». En los parquets del histórico se observa el salto civil `01:45` -> `03:00` en el cambio de hora de marzo (`Europe/Madrid` con horario de verano). En cambio, `datos_ext/meteo.csv` declara `utc_offset_seconds=3600` (`GMT+1`) y mantiene siempre 24 horas diarias sin saltos ni repeticiones.

### Qué no se puede afirmar

- **No medimos viajes reales:** solo observamos bicis disponibles cada 15 min. Si en una estación entran 3 bicis y salen 3 en el mismo cuarto de hora, el saldo neto `|Δ15 min|` marca `0`.
- **No distinguimos demanda de reposición:** un llenado o vaciado brusco puede deberse a usuarios o a camiones de redistribución del operador.
- **No hay calendario oficial de festivos en el repositorio:** los festivos evaluados se definieron por calendario laboral estándar (nacionales, Comunitat Valenciana y ciudad de València).

---

## 2. Ritmo por hora y día

![Los laborables tienen tres picos y el fin de semana arranca más tarde](img/01_ritmo_hora_dia.svg)

### Hechos

- **Laborables no festivos (L-V, `51.908` cuartos de hora):** la actividad media es `0,616` bicis/estación cada 15 min. Hay mínimo nocturno a las `4 h` (`0,072`) y tres picos claros: mañana a las `8 h` (`1,059`), mediodía a las `14 h` (`0,956`) y tarde a las `19 h` (`0,921`).
- **Flota circulando:** en las `269` estaciones estables, las bicis aparcadas alcanzan su máximo a las `4 h` (`2.256` bicis) y caen a su mínimo a las `19 h` (`2.031` bicis): una diferencia de `225` bicis activas fuera de las bases en hora punta.
- **Fines de semana:** los sábados (`10.470` slots, media `0,517`) y domingos (`10.844` slots, media `0,456`) pierden la punta de las `8 h` (`0,320` y `0,252`), suben gradualmente hasta las `19 h` (`0,750` y `0,663`) y mueven mucho más de madrugada: a las `0 h` (`0,575` sábado y `0,540` domingo frente a `0,382` en laborable) y a las `4 h` (`0,224` y `0,226` frente a `0,072`).

### Interpretación para predecir a 30 y 60 min

- El reloj local y el tipo de día separan dos regímenes opuestos: entre las `1-5 h` de un laborable la estación apenas cambia, mientras que a las `7-9 h` concentra la mayor velocidad de cambio del día.
- De madrugada (`0-4 h`), el fin de semana registra `0,224` (sábado) y `0,226` (domingo) a las `4 h` frente a `0,072` en laborable, por lo que una ventana nocturna única mezclaría dinámicas distintas.

---

## 3. Laborable frente a festivo y fin de semana

![En festivo entre semana desaparece la punta de las 8 h](img/02_laborable_festivo_finde.svg)

### Hechos

- **Festivos entre semana (`29` fechas L-V con datos, `2.688` slots):** la media diaria baja a `0,394` bicis/estación cada 15 min frente a `0,616` en laborable común.
- **Desaparición del pico matinal:** a las `8 h`, un festivo entre semana registra `0,243` bicis/15 min, prácticamente idéntico al domingo (`0,252`) y muy por debajo del laborable (`1,059`). A las `14 h` (`0,546`) y `19 h` (`0,637`) también sigue el perfil dominical (`0,610` y `0,663`).
- **Fallas entre semana (`15-19 mar L-V`, `576` slots):** presentan un régimen intermedio (`0,497` de media): mantienen mucha actividad nocturna (`0,279` a las `4 h`, incluso superior al sábado) y un pico de las `8 h` muy rebajado (`0,523` frente a `1,059`).

### Dudas e interpretación para 30 y 60 min

- **Límite actual en `src/referencias.py`:** las variables actuales usan `dia = day_of_week` y la `media` semanal por `franja`, sin bandera de festivo.
- **Implicación:** sin marcar festivos locales y autonómicos, el modelo aplica la tendencia alcista o de vaciado de las `8 h` laborables en días que en realidad se comportan como un domingo, empeorando especialmente la predicción a 60 min por la mañana.

---

## 4. Estaciones que se vacían o se llenan y saturación

![Las estaciones residenciales se vacían por la mañana mientras centro, hospitales y UPV se llenan](img/03_estaciones_vaciado_llenado.svg)

### Hechos

Comparando la ocupación media de mañana (`9-11 h`) frente a la madrugada (`2-4 h`) en laborables no festivos:

- **Estaciones que más se llenan por la mañana (destino trabajo, centro, hospitales y campus):**
  - `16` (*Colón, 60*, aforo `20`): sube de `4,5%` a las `3 h` a `74,2%` a las `10 h` (`+69,7 pp`), luego baja a `43,3%` a las `19 h`.
  - `87` (*Blasco Ibáñez - Doctor Gómez Ferrer (Clínico)*, aforo `33`): pasa de `3,2%` a `69,7%` (`+66,5 pp`) y cae al `9,3%` a las `19 h`.
  - `70` (*Colón, 44*, aforo `17`): de `3,9%` a `70,2%` (`+66,3 pp`).
  - `188` (*Hospital Nueva Fe (consultas externas)*, aforo `40`): de `8,3%` a `74,3%` (`+66,0 pp`) y baja a `8,9%` a las `19 h`.
  - `142` (*Gregorio Gea - Profesor Beltrán Báguena*, aforo `25`): de `10,1%` a `74,5%` (`+64,3 pp`).
- **Estaciones que más se vacían por la mañana (origen residencial):**
  - `72` (*Ramiro de Maeztu - Peris Brell*, aforo `15`): cae de `92,9%` a las `3 h` a `11,6%` a las `10 h` (`-81,3 pp`), recuperando hasta `52,9%` a las `19 h`.
  - `65` (*Av. Puerto - Doctor Manuel Candela*, aforo `19`): de `91,4%` a `24,4%` (`-67,0 pp`).
  - `66` (*Guillem de Anglesola - Av. Puerto*, aforo `25`): de `92,5%` a `27,2%` (`-65,2 pp`).
  - `99` (*Blasco Ibáñez 166 - Pintor José Mongrell*, aforo `21`): de `84,0%` a `19,7%` (`-64,4 pp`).
  - `98` (*Justo y Pastor - Duque de Gaeta*, aforo `15`): de `86,6%` a `25,1%` (`-61,5 pp`).
- **Mayor rotación:** `17` (*Xátiva - Bailén (Estación del Norte)*, aforo `30`) lidera el movimiento medio con `1,527` bicis cada 15 min.
- **Saturación en extremos (censura):** en el conjunto de las `276` estaciones reales, el `10,00%` de los registros marca `0` bicis y el `4,63%` alcanza el aforo completo. En laborables, `15` (*Ribera - Plaza Ayuntamiento*) pasa el `27,2%` del tiempo vacía y `171` (*Gran Canaria - Ingeniero Manuel Maese*) pasa el `16,4%` llena. Si una estación tiene `0` bicis ahora, sigue vacía en el `72,0%` de los casos a 30 min (`61,4%` a 60 min); si está llena, sigue llena en el `72,7%` a 30 min (`62,2%` a 60 min).

### Interpretación para 30 y 60 min

- Cada estación tiene una dirección de flujo distinta entre `7-11 h` y `14-20 h`; incluir la diferencia entre su nivel habitual futuro y el actual (`habitual - ahora`) captura ese empuje asimétrico mejor que una tendencia lineal ciega.
- Como el `10,00%` de los registros está en `0` y el `4,63%` en el aforo completo (`total_docks`), el objetivo está censurado: recortar predicciones fuera de `[0, anclajes]` y mantener el aforo como rasgo evita errores en los bordes.

---

## 5. Efecto de la lluvia y del frío en la misma franja semanal

![Asociación de lluvia y frío con la actividad en la misma franja semanal](img/04_meteo_lluvia_frio.svg)

Para no mezclar la lluvia o el frío con la hora del día ni el día de la semana, cada cuarto de hora se compara frente a la media de su **misma `franja`** semanal (combinación `día_semana × cuarto_de_hora` de `src/referencias.py`).

### Hechos

- **Lluvia frente a seco (`0 mm/h`, `93,7%` de los tramos):**
  - Lluvia débil (`0 < p < 0,5 mm/h`, `n=3.116` cuartos de hora): se asocia con un `-9,3%` en `|Δ15 min|` (`0,564` vs `0,622`) y `-8,2%` en `|Δ60 min|`.
  - Lluvia moderada o fuerte (`p >= 0,5 mm/h`, `2,12%` del tiempo, `n=1.583`): se asocia con un **`-30,0%`** en `|Δ15 min|` (`0,419` vs `0,598`) y **`-25,6%`** en `|Δ60 min|` (`1,124` vs `1,511`).
  - Lluvia intensa (`p >= 1,0 mm/h`, `n=873`): se asocia con **`-34,6%`** en `|Δ15 min|` (`0,384` vs `0,587`) y **`-29,1%`** en `|Δ60 min|`.
- **Temperatura en horas diurnas secas (`7-22 h`, frente a `15-25 °C` en la misma franja):**
  - Frío (`< 10 °C`, `n=3.173`): **`-19,8%`** (`0,584` vs `0,728`). Controlando solo dentro de invierno (`dic-feb`, `<10 °C` vs `>=15 °C`, `n=2.487`), la diferencia persiste en **`-15,8%`** (`0,575` vs `0,683`).
  - Fresco (`10-15 °C`, `n=8.002`): `-12,8%`.
  - Cálido (`25-30 °C`, `n=11.526`): `-1,9%`.
  - Calor intenso (`> 30 °C`, `n=3.056`): `-11,7%`.
- **Sensibilidad al desfase horario de verano en `meteo.csv`:** si se desplaza `meteo.csv` `-1 h` en horario de verano para compensar su cabecera `GMT+1`, la asociación apenas cambia: lluvia `>=0,5 mm/h` pasa de `-30,0%` a `-29,2%` y frío `<10 °C` de `-19,8%` a `-18,3%`.

### Dudas e interpretación para 30 y 60 min

- **Dudas:** la lluvia intensa es rara (`2,12%` de los cuartos de hora) y las series meteorológicas de Open-Meteo son horarias y de malla regional, no pluviómetros por estación. Además, el análisis muestra asociación observacional (no causalidad aislada de otros factores de calendario).
- **Implicación:** cuando llueve o hace frío, las estaciones cambian más despacio y la persistencia (`igual que ahora`) se vuelve más precisa; en un modelo, la lluvia y la temperatura deben modular la amplitud esperada del cambio, no solo un desplazamiento aditivo fijo.

---

## 6. Estacionalidad, agosto y tendencia entre años

![Agosto recorta el pico de las 8 h y la actividad crece entre 2023 y 2025](img/05_estacionalidad_agosto.svg)

### Hechos

- **Crecimiento 2023-2025:** el movimiento medio global `|Δ15 min|` sube un **`+13,6%`** entre 2023 (`0,539`, `MAE30=0,881`, `MAE60=1,372`) y 2025 (`0,613`, `MAE30=0,987`, `MAE60=1,514`). Comparando exactamente los mismos días sin huecos grandes (`1-23 de septiembre`), pasa de `0,607` (2023) a `0,649` (2024) y `0,748` (2025).
- **Ciclo mensual:** los meses de menor actividad laborable son enero-febrero (`0,532`-`0,539` en 2023; `0,512` en ene 2024) y agosto (`0,481` en 2023; `0,552` en 2024 con solo `24,7%` de datos; `0,631` en 2025). Los máximos caen en septiembre y octubre (`0,701` en oct 2023; `0,726` en sep 2024; `0,783` en sep 2025).
- **Agosto frente al resto del año (L-V):** en media diaria baja un `-10,6%` frente al resto del año (`0,556` vs `0,622`) y un `-18,9%` frente a los meses templados de curso (`may-jun` y `sep-oct`, `0,685`). El cambio principal es horario: a las `8 h` cae un **`-36,5%`** (`0,693` vs `1,092`), mientras que por la noche (`0 h`) sube de `0,370` a `0,522`.

### Interpretación para 30 y 60 min

- El aumento de uso del `13,6%` entre 2023 y 2025 explica por qué el error base de «igual que ahora» en la prueba de 2025 ([PLAN.md](../PLAN.md): `0,987` a 30 min y `1,514` a 60 min) supera la media de 2023 (`0,881` y `1,372`). Entrenar con datos de 2023-2024 sin ponderar o ajustar tendencia reciente puede subestimar la velocidad de cambio de 2025-2026.
- La `media habitual` anual de `src/referencias.py` no distingue agosto de octubre; en agosto la curva de mañana es mucho más plana y requiere el rasgo `mes` (o medias estacionales).

---

## 7. Cuánto tarda en cambiar una estación e implicaciones para 30 y 60 min

![Cambio acumulado por horizonte y error de persistencia por hora](img/06_cambio_estacion_horizontes.svg)

### Hechos

Sobre más de `20,6` millones de pares estación-momento en las `276` estaciones reales:

| Horizonte | n pares | MAE «igual que ahora» (bicis) | Mediana \|Δ\| | Percentil 90 \|Δ\| | Sin cambio (Δ=0) | Cambio >= 3 bicis | Autocorrelación nivel |
|---|---:|---:|---:|---:|---:|---:|---:|
| 15 min | 20.648.281 | 0,572 | 0,0 | 2,0 | 64,3% | 4,7% | 0,9826 |
| 30 min | 20.605.378 | 0,927 | 0,0 | 3,0 | 51,1% | 10,1% | 0,9644 |
| 60 min | 20.579.900 | 1,433 | 1,0 | 4,0 | 39,6% | 18,4% | 0,9254 |
| 120 min | 20.489.279 | 2,176 | 1,0 | 6,0 | 29,2% | 29,3% | 0,8436 |
| 180 min | 20.406.800 | 2,757 | 2,0 | 7,0 | 23,7% | 36,6% | 0,7634 |
| 360 min | 20.190.554 | 4,046 | 3,0 | 10,0 | 15,1% | 50,4% | 0,5542 |

- **Variación por hora (L-V frente a fin de semana):** a 30 min en laborable, el MAE de persistencia va de `0,138` bicis a las `4 h` hasta `1,747` a las `8 h` (`1,539` a las `14 h`; `1,401` a las `19 h`). A 60 min sube de `0,273` (`4 h`) a `2,745` (`8 h`). En fin de semana el máximo es a las `19 h` (`1,116` a 30 min y `1,659` a 60 min).
- **Señal predictiva en prueba 2025 (`>= 2025-01-01`):**
  - El cambio futuro `Δfut` apenas correlaciona con el cambio de los últimos 15 min `Δpas15`: `r = 0,031` a 30 min y `r = 0,033` a 60 min.
  - En cambio, correlaciona con la pendiente esperada de la curva horaria `Δhab = habitual(t+h) - habitual(t)` (`r = 0,287` a 30 min y **`r = 0,386`** a 60 min) y con el alejamiento respecto al nivel habitual `hab - ahora` (`r = 0,186` a 30 min y `r = 0,280` a 60 min).
  - En la punta de mañana de 2025 (`L-V 7-9 h`), el MAE de «igual que ahora» sube a `1,492` bicis (30 min) y `2,487` (60 min), frente a `0,332` y `0,552` de madrugada (`1-5 h`).

### Interpretación: qué implica todo esto para predecir a 30 y 60 min

1. **Por qué a 30 min cuesta ganar a la persistencia y a 60 min se gana más:** según [PLAN.md](../PLAN.md), LightGBM mejora a «igual que ahora» un `2,5%` a 30 min (`0,962` vs `0,987`) y un `7%` a 60 min (`1,408` vs `1,514`). Los datos explican ese salto: a 30 min más de la mitad de las observaciones (`51,1%`) no cambia nada y el momento reciente casi no aporta inercia (`r = 0,031`); a 60 min, en cambio, la deriva horaria determinista (`Δhab`, `r = 0,386`) ya supera el ruido de corto plazo.
2. **Dónde está el margen de mejora del modelo:** no en la madrugada (donde `igual que ahora` ya tiene MAE `0,332` a 30 min y `0,552` a 60 min), sino en las horas punta laborables (`7-9 h` y `14 h`), donde el error de persistencia llega a `2,487`-`2,745` bicis a 60 min y las estaciones residenciales/destino siguen trayectorias opuestas y repetibles.
3. **Rasgos prioritarios para la siguiente fase:** incorporar calendario de festivos y mes/agosto (evitar aplicar la punta de `8 h` en festivos o agosto), incluir explícitamente la pendiente esperada `habitual(t+h) - habitual(t)`, añadir lluvia y temperatura desde `datos_ext/meteo.csv` (con precaución por la posible diferencia `GMT+1` en verano) y respetar los límites `[0, total_docks]` en estaciones que pasan más del `20%` del tiempo saturadas (`27,2%` vacía en `15`).
