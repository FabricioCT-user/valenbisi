#!/usr/bin/env python3
"""Guarda una foto del estado de las estaciones de Valenbisi. Solo biblioteca estándar.

Uso: recoger.py CARPETA_DE_DATOS
"""
import csv
import http.client
import json
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cobertura import momentos

URL = ('https://geoportal.valencia.es/server/rest/services/OPENDATA/Trafico/MapServer/228/query'
       '?where=1=1&outFields=*&f=geojson')
MINIMO_ESTACIONES = 200  # con menos, la respuesta está rota y es mejor no guardar nada
MARGEN = timedelta(hours=2)  # sin datos nuevos durante más tiempo, la ejecución falla y avisa
REPETIR = timedelta(days=1)  # si la caída sigue, vuelve a avisar una vez al día
VENTANA = timedelta(minutes=20)  # algo más que el intervalo entre ejecuciones, para no saltarse el aviso


def descargar(intentos=3, espera=20):
    for i in range(intentos):
        try:
            with urllib.request.urlopen(URL, timeout=30) as r:
                return json.load(r)
        except (OSError, ValueError):
            if i == intentos - 1:
                raise
            time.sleep(espera)


def interpretar(geojson):
    """Devuelve (momento de la foto en UTC, filas de disponibilidad, catálogo de estaciones)."""
    features = geojson.get('features') or []
    if len(features) < MINIMO_ESTACIONES:
        raise ValueError(f'solo llegan {len(features)} estaciones')
    momento = max(f['properties']['update_jcd'] for f in features)
    momento = datetime.fromtimestamp(momento / 1000, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    filas, estaciones = [], []
    for f in sorted(features, key=lambda f: f['properties']['number']):
        p = f['properties']
        lon, lat = f['geometry']['coordinates']
        filas.append([momento, p['number'], p['available'], p['free'], int(p['open'] == 'T')])
        estaciones.append([p['number'], p['name'], p['address'], round(lat, 6), round(lon, 6), p['total']])
    return momento, filas, estaciones


def ya_guardado(fichero, momento):
    if not fichero.exists():
        return False
    with fichero.open(encoding='utf-8') as fh:
        return any(linea.startswith(momento + ',') for linea in fh)


def escribir_csv(fichero, cabecera, filas, modo='w'):
    nuevo = modo == 'w' or not fichero.exists()
    with fichero.open(modo, newline='', encoding='utf-8') as fh:
        w = csv.writer(fh, lineterminator='\n')
        if nuevo:
            w.writerow(cabecera)
        w.writerows(filas)


def guardar(carpeta, geojson):
    """Añade la foto al CSV del día. Devuelve False si la fuente no ha cambiado."""
    momento, filas, estaciones = interpretar(geojson)
    carpeta.mkdir(parents=True, exist_ok=True)
    escribir_csv(carpeta / 'estaciones.csv', ['estacion', 'nombre', 'direccion', 'lat', 'lon', 'anclajes'], estaciones)
    fichero = carpeta / f'{momento[:10]}.csv'
    if ya_guardado(fichero, momento):
        return False
    escribir_csv(fichero, ['momento', 'estacion', 'bicis', 'huecos', 'abierta'], filas, 'a')
    return True


def sin_datos_desde(carpeta, ahora):
    """Tiempo desde la última foto guardada, o None si no hay ninguna."""
    tiempos = momentos(carpeta)
    return ahora - tiempos[-1].replace(tzinfo=timezone.utc) if tiempos else None


def toca_avisar(retraso):
    """Cada fallo manda un correo: solo al superar el margen y después una vez al día."""
    return retraso is None or (retraso > MARGEN and (retraso - MARGEN) % REPETIR < VENTANA)


def ejecutar(carpeta, ahora=None):
    """Intenta guardar una foto. Devuelve 1 si toca avisar de que no llegan datos nuevos."""
    try:
        print('foto guardada' if guardar(carpeta, descargar()) else 'sin cambios en la fuente')
    except (OSError, ValueError, http.client.HTTPException) as e:
        print(f'::warning::la fuente no responde bien: {e}')
    retraso = sin_datos_desde(carpeta, ahora or datetime.now(timezone.utc))
    if toca_avisar(retraso):
        print(f'::error::sin datos nuevos desde hace {retraso or "siempre"}')
        return 1
    if retraso > MARGEN:
        print(f'::warning::sin datos nuevos desde hace {retraso}')
    return 0


if __name__ == '__main__':
    sys.exit(ejecutar(Path(sys.argv[1] if len(sys.argv) > 1 else 'datos')))
