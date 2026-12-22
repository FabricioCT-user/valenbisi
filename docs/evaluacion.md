# Evaluación

En 2025, el MAE pasa de 0,9933 a 0,9824 a 30 min y de 1,5124 a 1,4334 a 60 min frente a «igual que ahora», pero queda por encima de `referencias.py`: 0,9824 frente a 0,9754 y 1,4334 frente a 1,4155. En la validación 2023–24, las cinco vecinas geográficas llevan la base de 0,9325 a 0,9318 a 30 min y la tendencia de 1,3929 a 1,3914 a 60 min; 60 rondas ganan a 120 y la mezcla seleccionada da peso 1,00 al modelo nuevo en ambos horizontes. Calendario y meteorología no mejoran el MAE; la variante web sin lags queda ligeramente por detrás del modelo completo, pero sus probabilidades calibradas mantienen un Brier menor que las referencias probabilísticas.


## Reproducir

```sh
OMP_NUM_THREADS=4 nice -n 10 .venv/bin/python src/modelo.py historico
```

La pasada se puede separar: `validar historico` compara grupos, rondas y mezclas con bloques de 2023 y 2024; `evaluar historico` repite esa selección temporal y usa 2025 una vez al final. Para que las tablas de 2025 coincidan con esta evaluación, se toma una observación cada hora. El entrenamiento usa una de cada 16 fotos de 15 minutos. El script imprime todas las cifras que aparecen aquí.

`datos_ext/estaciones.csv` es el catálogo de la rama `datos`, y `datos_ext/meteo.csv`, el histórico horario de València descargado de [Open-Meteo](https://open-meteo.com/) (CC BY 4.0). No se guardan en el repositorio.

## Rasgos y selección temporal

La base incluye bicis actuales, los retardos de 15, 30 y 60 min, la media histórica de estación y cuarto de hora, hora, día, mes, estación y aforo. El grupo de vecinas toma la mediana de las cinco estaciones más cercanas según distancia haversine calculada desde `datos_ext/estaciones.csv`. Tendencia resume cambios de los últimos 15, 30 y 60 min. El calendario añade ciclos horarios y semanales y festivos nacionales, autonómicos y locales de València, entre ellos 1 de enero, San Vicente Mártir (22 de enero) y San José (19 de marzo). La meteorología usa la última observación Open-Meteo disponible hasta el instante actual; no usa observaciones de la hora objetivo como si fueran previsiones.

MAE medio de los dos bloques temporales, en bicis disponibles:

| Horizonte | Base | + vecinas | + tendencia | + calendario | + meteo | Todos |
|---|---:|---:|---:|---:|---:|---:|
| 30 min | 0,9325 | **0,9318** | 0,9327 | 0,9387 | 0,9328 | 0,9373 |
| 60 min | 1,3929 | 1,3941 | **1,3914** | 1,3992 | 1,3951 | 1,4025 |

Cada columna añade un grupo aislado a la base; «Todos» añade los cuatro. Por eso se seleccionan vecinas a 30 min y tendencia a 60 min, no todos los grupos. La comparación de rondas sobre los mismos bloques dio MAE medio 1,1699 con 60 y 1,1746 con 120. Para combinar con el referente se probaron pesos del modelo nuevo de 0,00, 0,25, 0,50, 0,75 y 1,00: a 30 min sus MAE fueron 0,9422, 0,9387, 0,9362, 0,9345 y 0,9335; a 60 min fueron 1,4092, 1,4009, 1,3949, 1,3911 y 1,3896. En validación ganó el peso 1,00 en ambos casos.

## Prueba final de 2025

MAE sobre la muestra horaria. El referente se entrena con los rasgos y configuración de LightGBM de `src/referencias.py`, y la misma muestra horaria de evaluación; sus ejemplos de entrenamiento se submuestrean cada cuatro horas para mantener acotada la pasada.

| Horizonte | Igual que ahora | Media habitual | `referencias.py` | Modelo seleccionado | Web, solo ahora |
|---|---:|---:|---:|---:|---:|
| 30 min | 0,9933 | 4,1560 | **0,9754** | 0,9824 | 0,9831 |
| 60 min | 1,5124 | 4,1534 | **1,4155** | 1,4334 | 1,4358 |

La variante web retira `hace15`, `hace30`, `hace60`, tendencias y cambio de vecinas. Mantiene el valor actual, aforo, hora, calendario, vecinas observadas ahora y meteorología ya observada. En esta prueba no supera al referente en MAE. Sí mejora a «igual que ahora» en ambos horizontes.

Por franja y actividad de estación, frente a «igual que ahora» (todas las cifras son MAE; menor es mejor):

| Horizonte | Franja / tipo de estación | Igual que ahora | Modelo | Resultado |
|---|---|---:|---:|---|
| 30 min | Madrugada | 0,4508 | 0,4503 | mejora pequeña |
| 30 min | Mañana | 1,0088 | 0,9787 | mejora |
| 30 min | Tarde | 1,2772 | 1,2686 | mejora |
| 30 min | Noche | 1,2310 | 1,2266 | mejora pequeña |
| 30 min | Estación de poca actividad | 0,4992 | 0,4990 | casi igual |
| 30 min | Estación de actividad media | 0,9723 | 0,9631 | mejora |
| 30 min | Estación de mucha actividad | 1,4945 | 1,4716 | mejora |
| 60 min | Madrugada | 0,7082 | 0,6942 | mejora |
| 60 min | Mañana | 1,6716 | 1,4851 | mejora |
| 60 min | Tarde | 1,8706 | 1,8097 | mejora |
| 60 min | Noche | 1,7965 | 1,7410 | mejora |
| 60 min | Estación de poca actividad | 0,8056 | 0,7930 | mejora |
| 60 min | Estación de actividad media | 1,5032 | 1,4215 | mejora |
| 60 min | Estación de mucha actividad | 2,2094 | 2,0684 | mejora |

La actividad se define con terciles de cambios absolutos por estación en datos anteriores a 2025. No se calcula un MAE de `referencias.py` por segmento en esta salida; el referente sí gana en el agregado de 2025 para los dos horizontes.

## Probabilidades de servicio

Se estiman por separado P(al menos una bici) y P(al menos un hueco). El referente histórico usa la frecuencia del evento según las bicis actuales (0, 1, 2, 3–5 o 6+) y la hora. «Igual que ahora» convierte directamente el estado actual en probabilidad 0 o 1. La calibración isotónica se ajusta con predicciones de 2024 de un modelo entrenado hasta 2023; PAVA se implementa en NumPy, sin dependencias opcionales. Se informa Brier (menor es mejor), ECE (menor implica mejor calibración), probabilidad media y frecuencia real.

| Horizonte | Evento | Brier igual ahora | Brier frecuencia histórica | Brier modelo calibrado | ECE modelo | Brier web calibrada | ECE web | Prob. media / frecuencia real |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 30 min | Al menos 1 bici | 0,0622 | 0,0832 | **0,0474** | 0,0099 | 0,0478 | 0,0035 | 0,8874 / 0,8940 |
| 30 min | Al menos 1 hueco | 0,0256 | 0,0421 | **0,0206** | 0,0038 | 0,0205 | 0,0020 | 0,9555 / 0,9554 |
| 60 min | Al menos 1 bici | 0,0845 | 0,0864 | **0,0570** | 0,0062 | 0,0572 | 0,0029 | 0,8898 / 0,8939 |
| 60 min | Al menos 1 hueco | 0,0350 | 0,0420 | **0,0244** | 0,0024 | 0,0251 | 0,0049 | 0,9564 / 0,9555 |

## Comprobación de fuga

`tests/test_modelo.py` altera una observación futura de bicis y otra de meteorología y comprueba que no cambian los rasgos del instante anterior. También comprueba los festivos añadidos y que la calibración isotónica sea monótona. Los rasgos de cada fila se construyen solo con información observada hasta su momento; las etiquetas futuras se guardan aparte.
