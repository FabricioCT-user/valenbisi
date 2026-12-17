# Valenbisi: cuántas bicis habrá

[![Tests](https://github.com/FabricioCT-user/valenbisi/actions/workflows/tests.yml/badge.svg)](https://github.com/FabricioCT-user/valenbisi/actions/workflows/tests.yml)
[![Recoger datos](https://github.com/FabricioCT-user/valenbisi/actions/workflows/recoger.yml/badge.svg)](https://github.com/FabricioCT-user/valenbisi/actions/workflows/recoger.yml)

Predicción de la disponibilidad de las estaciones de Valenbisi a 30 y 60 minutos. En construcción: ahora mismo solo recoge el histórico (ver [PLAN.md](PLAN.md)).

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

Reserva: si esa fuente falla o lleva más de una hora parada, la foto sale del [GBFS de JCDecaux](https://api.cyclocity.fr/contracts/valence/gbfs/gbfs.json), con [licencia abierta de JCDecaux](https://developer.jcdecaux.com/#/opendata/licence), siempre que esté al día. Los momentos de esas fotos se apuntan en `reserva.csv`.

## Histórico y modelos

Con el [histórico 2022-2025](PLAN.md#histórico) descargado en una carpeta aparte:

```sh
pip install -r requirements.txt
python3 src/referencias.py ../valenbisi-historico
```

## Uso

```sh
python3 src/recoger.py datos        # guarda una foto
python3 src/cobertura.py datos      # cuántas fotos faltan
python3 -m unittest discover -s tests
```
