# Valenbisi: cuántas bicis habrá

[![Tests](https://github.com/FabricioCT-user/valenbisi/actions/workflows/tests.yml/badge.svg)](https://github.com/FabricioCT-user/valenbisi/actions/workflows/tests.yml)
[![Recoger datos](https://github.com/FabricioCT-user/valenbisi/actions/workflows/recoger.yml/badge.svg)](https://github.com/FabricioCT-user/valenbisi/actions/workflows/recoger.yml)

**[Abrir la web](https://fabricioct-user.github.io/valenbisi/)** · [Ficha del modelo](docs/ficha.md) · [Exploración](docs/exploracion.md) · [Evaluación](docs/evaluacion.md) · [Plan](PLAN.md)

Un mapa que dice qué estaciones de Valenbisi tendrán bici, o hueco para dejarla, cuando llegues. Lee las estaciones en directo y predice en el propio navegador, sin servidor.

![Mapa de València con las estaciones y las cinco mejores cerca de la plaza del Ayuntamiento](docs/img/web.webp)

Cada círculo se llena según la probabilidad. Tocas dónde estás, dices cuándo sales y la lista cuenta también el paseo hasta cada estación. También puedes ver un día entero: cómo se vacían los barrios por la mañana mientras se llenan el centro y las universidades.

![Un laborable normal, de las 5 de la mañana a medianoche](docs/img/dia.webp)

## Cuánto acierta

Una red pequeña (`src/red.py`) entrenada con 2022-2024 y medida una vez con 2025. Error al decir si habrá bici (Brier, 0 es perfecto):

| Dentro de | Suponer que nada cambia | Frecuencia histórica | Red |
|---|---|---|---|
| 15 min | 0,041 | 0,033 | **0,031** |
| 30 min | 0,062 | 0,046 | **0,042** |
| 45 min | 0,075 | 0,053 | **0,048** |
| 60 min | 0,084 | 0,058 | **0,052** |

La frecuencia histórica es lo que solía pasar con esas mismas bicis, a esa hora y en ese tipo de día. Las probabilidades están bien calibradas: cuando dice «7 de cada 10», ocurre 7 de cada 10. No sabe qué tiempo hace ni cuándo pasa el camión de reparto.

### ¿Y hoy?

El histórico acaba en septiembre de 2025. Con las fotos que ha recogido este proyecto el 15 y el 16 de diciembre de 2026, que la red no había visto, `src/comprobar.mjs` da:

| Dentro de | Suponer que nada cambia | Red |
|---|---|---|
| 15 min | 0,055 | **0,039** |
| 30 min | 0,076 | **0,049** |
| 45 min | 0,089 | **0,055** |
| 60 min | 0,100 | **0,060** |

A 30 minutos, cuando dijo 25 % ocurrió el 28 % de las veces, y cuando dijo 75 %, el 75 %. Es solo un día y medio, entre semana: sirve para ver que no se ha quedado vieja, no para afinar más.

Por qué funciona está en la [exploración del histórico](docs/exploracion.md): lo que pasó en los últimos minutos casi no ayuda, y la curva habitual de cada estación sí.

### Lo que se probó y no ayudó

Con árboles (LightGBM) se añadieron por separado las cinco estaciones más cercanas, la tendencia de la última hora, los festivos y el tiempo que hacía. Ninguno mejoró de verdad el error en bicis en 2025, y sus probabilidades quedaron por detrás de las de la red (0,047 frente a 0,042 a 30 minutos). Las tablas, por franja y tipo de estación, están en la [evaluación](docs/evaluacion.md), y el resumen del modelo, en su [ficha](docs/ficha.md).

## Cómo está montado

| Pieza | Qué hace |
|---|---|
| `web/` | La web entera, estática y sin dependencias. Cada minuto lee la disponibilidad del API público de JCDecaux y calcula las probabilidades en el navegador |
| `src/red.py` | Entrena la red, la mide y la exporta a `web/modelo.json` |
| `src/recoger.py` | Guarda una foto de las estaciones cada 15 minutos en la rama `datos`, para comprobar el modelo. La web no depende de esto |
| `src/explorar.py`, `src/modelo.py` | Exploración del histórico y comparación con LightGBM |
| `tests/` | Python, paridad entre Python y JavaScript, y la web en Firefox |

GitHub Actions pasa las pruebas y solo publica la web si van bien. Si usas «Cerca de mí», tu posición no sale del navegador.

## Datos

Cada 15 minutos, GitHub Actions guarda una foto de las estaciones en la rama `datos`, un CSV por día (hora UTC) más `estaciones.csv` con el catálogo.

| Columna | Significado |
|---|---|
| `momento` | última actualización de la fuente, UTC |
| `estacion` | número oficial de la estación |
| `bicis` | bicis disponibles |
| `huecos` | anclajes libres |
| `abierta` | 1 si está operativa |

Fuente: [Valenbisi, disponibilidad](https://opendata.vlci.valencia.es/dataset/valenbisi-disponibilitat-valenbisi-dsiponibilidad), portal de datos abiertos del Ajuntament de València, licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.es).

Reserva: si esa fuente falla o lleva más de una hora parada, la foto sale del [GBFS de JCDecaux](https://api.cyclocity.fr/contracts/valence/gbfs/gbfs.json), con [licencia abierta de JCDecaux](https://developer.jcdecaux.com/#/opendata/licence), siempre que esté al día o que sus bicis sigan cambiando (a veces congela la fecha, pero no el dato). Los momentos de esas fotos se apuntan en `reserva.csv`.

## Histórico y modelos

Con el [histórico 2022-2025](PLAN.md#histórico) descargado en una carpeta aparte:

```sh
pip install -r requirements.txt
python3 src/referencias.py ../valenbisi-historico
```

La red de la web necesita además `torch` y el catálogo de estaciones (rama `datos`):

```sh
python3 src/red.py ../valenbisi-historico estaciones.csv web/modelo.json   # entrena, mide y exporta
python3 src/nombres.py estaciones.csv web/estaciones.json
python3 src/calles.py osm.json web/plano.json                              # la consulta está en el propio archivo
```

## Uso

```sh
python3 -m http.server -d web       # la web, en http://localhost:8000
node src/comprobar.mjs datos        # cuánto acierta con las fotos recogidas
node --test tests/web.test.mjs      # la web calcula lo mismo que Python
python3 tests/navegador.py          # la web entera en Firefox, con el API simulado (pide selenium)
python3 src/recoger.py datos        # guarda una foto
python3 src/cobertura.py datos      # cuántas fotos faltan
python3 -m unittest discover -s tests
```

El plano es © colaboradores de [OpenStreetMap](https://www.openstreetmap.org/copyright) (ODbL). Proyecto independiente, sin relación con Valenbisi, JCDecaux ni el Ayuntamiento.

Las tipografías, Vidaloka y Alegreya Sans, llevan licencia [OFL](web/fuentes/LICENCIAS-OFL.txt).
