#!/usr/bin/env python3
"""Guarda una foto del estado de las estaciones de Valenbisi. Solo biblioteca estándar.

Uso: recoger.py CARPETA_DE_DATOS
"""
import csv
import hashlib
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
RESERVA = 'https://api.cyclocity.fr/contracts/valence/gbfs/v2/'  # JCDecaux, si falla el Ayuntamiento
MINIMO_ESTACIONES = 200  # con menos, la respuesta está rota y es mejor no guardar nada
MARGEN = timedelta(hours=2)  # sin datos nuevos durante más tiempo, la ejecución falla y avisa
REPETIR = timedelta(days=1)  # si la caída sigue, vuelve a avisar una vez al día
FRESCO = timedelta(hours=1)  # una foto o estación más antigua se considera parada
VENTANA = timedelta(minutes=20)  # algo más que el intervalo entre ejecuciones, para no saltarse el aviso


def descargar(url=URL, intentos=3, espera=20):
    for i in range(intentos):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return json.load(r)
        except (OSError, ValueError):
            if i == intentos - 1:
                raise
            time.sleep(espera)


def descargar_reserva():
    return (descargar(RESERVA + 'station_information.json', intentos=1),
            descargar(RESERVA + 'station_status.json', intentos=1))


def se_mueve(carpeta, estado, ahora):
    """¿Ha cambiado el número de bicis de la reserva en la última hora?

    JCDecaux puede seguir actualizando las bicis con `last_reported` congelado (visto en diciembre de 2026), así que
    la fecha no basta. Se guarda una huella de lo último visto; la primera vez no se puede saber y se dice que no.
    """
    cuentas = sorted((e['station_id'], e['num_bikes_available'], e['num_docks_available'])
                     for e in estado['data']['stations'])
    huella = hashlib.sha1(json.dumps(cuentas).encode()).hexdigest()
    fichero = carpeta / 'reserva_vista.json'
    vista = json.loads(fichero.read_text(encoding='utf-8')) if fichero.exists() else None
    if vista is None or vista['huella'] != huella:
        vista = {'huella': huella, 'cambio': int(ahora.timestamp()) if vista else None}
        carpeta.mkdir(parents=True, exist_ok=True)
        fichero.write_text(json.dumps(vista) + '\n', encoding='utf-8')
    return vista['cambio'] is not None and ahora.timestamp() - vista['cambio'] < FRESCO.total_seconds()


def convertir_reserva(informacion, estado, ahora, viva=False):
    """Pasa el GBFS de JCDecaux al formato del Ayuntamiento, solo si está al día (o `viva`: sus bicis cambian)."""
    catalogo = {e['station_id']: e for e in informacion['data']['stations']}
    activas = [e for e in estado['data']['stations'] if e['is_installed'] and e['station_id'] in catalogo]
    al_dia = sum(ahora.timestamp() - e['last_reported'] < FRESCO.total_seconds() for e in activas)
    if al_dia < MINIMO_ESTACIONES and not viva:
        raise ValueError(f'solo {al_dia} estaciones al día')
    # con las fechas congeladas, el momento de la foto es el de la descarga
    congeladas = al_dia < MINIMO_ESTACIONES
    features = []
    for e in activas:
        c = catalogo[e['station_id']]
        features.append({
            'geometry': {'coordinates': [c['lon'], c['lat']]},
            'properties': {'number': int(e['station_id']), 'name': c['name'], 'address': c['address'],
                           'available': e['num_bikes_available'], 'free': e['num_docks_available'],
                           'open': 'T' if e['is_renting'] else 'F', 'total': c['capacity'],
                           'update_jcd': (int(ahora.timestamp()) if congeladas else e['last_reported']) * 1000}})
    return {'features': features}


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


def guardar(carpeta, geojson, reserva=False):
    """Añade la foto al CSV del día. Devuelve False si la fuente no ha cambiado.

    Las fotos de la reserva se apuntan en reserva.csv y no tocan el catálogo del Ayuntamiento.
    """
    momento, filas, estaciones = interpretar(geojson)
    carpeta.mkdir(parents=True, exist_ok=True)
    catalogo = carpeta / 'estaciones.csv'
    if not reserva or not catalogo.exists():
        escribir_csv(catalogo, ['estacion', 'nombre', 'direccion', 'lat', 'lon', 'anclajes'], estaciones)
    fichero = carpeta / f'{momento[:10]}.csv'
    if ya_guardado(fichero, momento):
        return False
    escribir_csv(fichero, ['momento', 'estacion', 'bicis', 'huecos', 'abierta'], filas, 'a')
    if reserva:
        escribir_csv(carpeta / 'reserva.csv', ['momento'], [[momento]], 'a')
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
    ahora = ahora or datetime.now(timezone.utc)
    errores = (OSError, ValueError, KeyError, TypeError, http.client.HTTPException)
    try:
        foto = descargar()
        print('foto guardada' if guardar(carpeta, foto) else 'sin cambios en la fuente')
        momento = max(f['properties']['update_jcd'] for f in foto['features']) / 1000
        parada = ahora.timestamp() - momento > FRESCO.total_seconds()
    except errores as e:
        parada = True
        print(f'::warning::la fuente no responde bien: {e!r}')
    if parada:
        try:
            informacion, estado = descargar_reserva()
            foto = convertir_reserva(informacion, estado, ahora, se_mueve(carpeta, estado, ahora))
            print('reserva:', 'foto guardada' if guardar(carpeta, foto, reserva=True) else 'sin cambios')
        except errores as e:
            print(f'::warning::la reserva tampoco sirve: {e!r}')
    retraso = sin_datos_desde(carpeta, ahora)
    if toca_avisar(retraso):
        print(f'::error::sin datos nuevos desde hace {retraso or "siempre"}')
        return 1
    if retraso > MARGEN:
        print(f'::warning::sin datos nuevos desde hace {retraso}')
    return 0


if __name__ == '__main__':
    sys.exit(ejecutar(Path(sys.argv[1] if len(sys.argv) > 1 else 'datos')))
