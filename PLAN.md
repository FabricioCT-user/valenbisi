# Plan

**Pregunta:** ¿cuántas bicis habrá en una estación de Valenbisi dentro de 30 y 60 minutos?

| Fase | Qué | Hecho cuando |
|---|---|---|
| 0 | Plan y fuente de datos | Fuente, licencia y formato confirmados |
| 1 | Recolector cada 15 min con GitHub Actions | 48 h seguidas con menos de un 20 % de huecos |
| 2 | Exploración: patrones por hora, día y estación | Informe con gráficos (≥ 2 semanas de datos) |
| 3 | Modelos: referencias simples y LightGBM | Validación temporal, sin mezclar futuro y pasado |
| 4 | Evaluación por franja y estación | Se dice dónde gana y dónde no a la referencia |
| 5 | Mapa en GitHub Pages con la predicción | Se actualiza solo |
| 6 | Ficha del modelo, documentación y release | v1.0.0 |

Referencias a batir en la fase 3: «habrá las mismas que ahora» y «la media de esa estación a esa hora».

## Histórico

[Valencia Urban Mobility Open-Data Archive](https://huggingface.co/datasets/femartip/valencia-urban-mobility) (Ferri y otros, CC BY 4.0): fotos cada 15 min de diciembre de 2022 a septiembre de 2025. Trae algún tramo parado y un fichero truncado (2 de marzo de 2025); se descartan. Permite adelantar las fases 2 y 3 sin esperar a la recogida propia.

## Primeros resultados

Error medio en bicis, entrenando hasta 2024 y probando de enero a septiembre de 2025 (`src/referencias.py`):

| Horizonte | Igual que ahora | Media habitual | LightGBM |
|---|---|---|---|
| 30 min | 0,987 | 4,155 | 0,962 |
| 60 min | 1,514 | 4,155 | 1,408 |

El modelo mejora a «igual que ahora» un 2,5 % a 30 minutos y un 7 % a 60. Es un primer intento, sin meteorología ni ajuste.

## Estado (22 de diciembre de 2026)

Fases 0, 2, 3, 4 y 5 hechas: [exploración](docs/exploracion.md), una red que predice en el navegador y el mapa. La 1 está pendiente: la fuente principal lleva días parada y la reserva congela la fecha, así que el recolector guardaba muy poco; ahora acepta la reserva si sus bicis siguen cambiando. De la 6 queda publicar la versión.

## Riesgos

- Las tareas programadas de GitHub se retrasan o se saltan; la fase 1 mide cuántas faltan.
- GitHub desactiva los horarios tras 60 días sin actividad en el repositorio.
- El histórico termina en septiembre de 2025. Con día y medio de datos propios el modelo sigue valiendo; hay que repetirlo con semanas enteras (`src/comprobar.mjs`).
- El histórico y la recogida propia usan relojes distintos (hora de la fuente y UTC); hay que convertirlos antes de juntarlos.
