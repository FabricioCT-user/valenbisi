#!/usr/bin/env python3
"""Cuántas fotos faltan en el histórico. Uso: cobertura.py CARPETA_DE_DATOS"""
import csv
import sys
from datetime import datetime, timedelta
from pathlib import Path

INTERVALO = timedelta(minutes=15)


def momentos(carpeta):
    vistos = set()
    for fichero in sorted(carpeta.glob('????-??-??.csv')):
        with fichero.open(encoding='utf-8') as fh:
            vistos.update(fila['momento'] for fila in csv.DictReader(fh))
    return sorted(datetime.strptime(m, '%Y-%m-%dT%H:%M:%SZ') for m in vistos)


def resumen(tiempos):
    """Fotos, porcentaje que falta frente a una cada 15 min y mayor hueco."""
    if len(tiempos) < 2:
        return {'fotos': len(tiempos), 'faltan_pct': 0.0, 'mayor_hueco': timedelta(0), 'horas': 0.0}
    tramo = tiempos[-1] - tiempos[0]
    esperadas = round(tramo / INTERVALO) + 1
    return {'fotos': len(tiempos),
            'faltan_pct': round(max(0, 1 - len(tiempos) / esperadas) * 100, 1),
            'mayor_hueco': max(b - a for a, b in zip(tiempos, tiempos[1:])),
            'horas': round(tramo / timedelta(hours=1), 1)}


if __name__ == '__main__':
    r = resumen(momentos(Path(sys.argv[1] if len(sys.argv) > 1 else 'datos')))
    print(f"{r['fotos']} fotos en {r['horas']} h · faltan {r['faltan_pct']} % · mayor hueco {r['mayor_hueco']}")
