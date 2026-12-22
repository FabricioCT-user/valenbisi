#!/usr/bin/env python3
"""Lista de estaciones para la web con nombres legibles. Uso: nombres.py estaciones.csv web/estaciones.json"""
import csv
import json
import re
import sys
from pathlib import Path

MENUDAS = {'de', 'del', 'la', 'las', 'los', 'el', 'els', 'dels', 'y', 'i', 'e', 'esquina', 'con', 'a'}


def legible(direccion):
    d = re.sub(r'\bC/\s*|\bC\.\s+', '', direccion.strip())
    d = re.sub(r'\s+(esquina|esq\.?)\s+(con\s+)?', ' - ', d, flags=re.I)
    d = re.sub(r'\bAvda?\.?\s+', 'Av. ', d, flags=re.I)
    if d.upper() == d:
        d = ' '.join(p.lower() if p.lower() in MENUDAS and i else p.capitalize() for i, p in enumerate(d.split()))
    return re.sub(r'\s*-\s*', ' · ', re.sub(r'\s+', ' ', d), count=1)


if __name__ == '__main__':
    filas = list(csv.DictReader(open(sys.argv[1], encoding='utf-8')))
    Path(sys.argv[2]).write_text(json.dumps([[int(f['estacion']), legible(f['direccion']), float(f['lat']), float(f['lon'])] for f in filas],
                                            ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(len(filas), 'estaciones')
