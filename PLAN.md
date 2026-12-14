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

## Riesgos

- Las tareas programadas de GitHub se retrasan o se saltan; la fase 1 mide cuántas faltan.
- GitHub desactiva los horarios tras 60 días sin actividad en el repositorio.
- Con datos desde diciembre no se puede aprender la variación anual.
