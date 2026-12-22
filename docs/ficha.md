# Ficha del modelo

**Qué hace.** Dada una foto de las estaciones, da la probabilidad de cada número de bicis en una estación entre 0 y 60 minutos después. De ahí salen «habrá bici» y «habrá hueco».

**Cómo es.** Una red de dos capas de 64 neuronas y unos 9.200 números en total (`src/red.py`), que corre en el navegador (`web/prediccion.js`). No predice las bicis, sino cuánto cambian: 25 opciones, de 12 menos a 12 más, sin salirse de lo que cabe en la estación.

**Qué mira.** Bicis y huecos de ahora, lo habitual en esa estación a esta hora y a la de llegada, cuánto se apartan hoy de lo habitual ella y sus vecinas, la hora, el tipo de día (laborable, sábado o festivo) y los minutos que faltan. No necesita saber qué pasó antes.

**Con qué aprendió.** El [histórico de Valencia Urban Mobility](https://huggingface.co/datasets/femartip/valencia-urban-mobility) (CC BY 4.0), de diciembre de 2022 a septiembre de 2025. Las cifras publicadas son de una versión que solo vio hasta 2024, medida con 2025.

**Cuánto acierta.** Brier a 30 minutos: 0,042 para «habrá bici» (0,062 si se supone que nada cambia) y 0,023 para «habrá hueco» (0,034). Con fotos de diciembre de 2026, 0,049 frente a 0,076.

**Dónde falla o no llega.**

- Entre 15 y 30 minutos, el número exacto de bicis no lo mejora respecto a suponer que nada cambia. Lo que mejora es la probabilidad.
- No sabe del tiempo, de partidos, Fallas u obras, ni de cuándo pasa el camión de reparto.
- Una estación inaugurada después de septiembre de 2025 sale sin predicción hasta volver a entrenar.
- No va más allá de una hora.

**Para qué no sirve.** No es una fuente oficial ni garantiza una bici. No se debe usar para juzgar el servicio de una estación concreta: mezcla demanda, reparto y averías.

**Datos personales.** Ninguno: ni en el entrenamiento ni en la web. Si usas «Cerca de mí», tu posición no sale del navegador.
