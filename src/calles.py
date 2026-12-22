#!/usr/bin/env python3
"""Prepara el plano de la web a partir de OpenStreetMap. Uso: calles.py osm.json web/plano.json

`osm.json` sale de Overpass con la consulta de abajo. Los datos son © colaboradores de OpenStreetMap (ODbL).
Todo queda en metros enteros desde el centro (x hacia el este, y hacia el sur), en deltas, para que ocupe poco.
"""
import json
import math
import sys
from pathlib import Path

CONSULTA = """[out:json][timeout:60][bbox:39.425,-0.425,39.512,-0.305];
(way[highway~"^(motorway|trunk|primary|secondary|tertiary|residential|pedestrian|living_street)$"];
way[natural=coastline];way[natural=water];relation[natural=water];
way[leisure=park];relation[leisure=park];relation[leisure=garden];);out geom qt;"""
CENTRO = (39.4700, -0.3700)
KX, KY = 111320 * math.cos(math.radians(CENTRO[0])), 110574
MARCO = (-6000, -5200, 6600, 5600)  # lo que se dibuja, en metros
VIAS = {'motorway': 'grande', 'trunk': 'grande', 'primary': 'grande', 'secondary': 'media', 'tertiary': 'media',
        'residential': 'calle', 'living_street': 'calle', 'pedestrian': 'calle'}


def metros(geometria):
    return [((p['lon'] - CENTRO[1]) * KX, (CENTRO[0] - p['lat']) * KY) for p in geometria if p]


def simplificar(p, tolerancia):
    """Douglas-Peucker sin recursión."""
    if len(p) < 3:
        return p
    vale, pila = {0, len(p) - 1}, [(0, len(p) - 1)]
    while pila:
        a, b = pila.pop()
        (x1, y1), (x2, y2) = p[a], p[b]
        largo = math.hypot(x2 - x1, y2 - y1)
        lejos, donde = 0, None
        for i in range(a + 1, b):
            x, y = p[i]
            d = abs((x2 - x1) * (y1 - y) - (x1 - x) * (y2 - y1)) / largo if largo else math.hypot(x - x1, y - y1)
            if d > lejos:
                lejos, donde = d, i
        if lejos > tolerancia:
            vale.add(donde)
            pila += [(a, donde), (donde, b)]
    return [p[i] for i in sorted(vale)]


def unir(tramos):
    """Encadena tramos cuando uno acaba donde empieza otro. No les da la vuelta: en la costa el sentido importa."""
    tramos = [t for t in tramos if len(t) > 1]
    empiezan = {}
    for i, t in enumerate(tramos):
        empiezan.setdefault(t[0], []).append(i)
    finales = {t[-1] for t in tramos}
    usado, salen = set(), []
    # primero los que nadie precede; después lo que quede, que son anillos
    for i in sorted(range(len(tramos)), key=lambda i: tramos[i][0] in finales):
        if i in usado:
            continue
        usado.add(i)
        cadena = list(tramos[i])
        while cadena[-1] != cadena[0]:
            k = next((k for k in empiezan.get(cadena[-1], ()) if k not in usado), None)
            if k is None:
                break
            usado.add(k)
            cadena += tramos[k][1:]
        salen.append(cadena)
    return salen


def anillos(tramos):
    """Une los trozos del contorno de una relación, dándoles la vuelta si hace falta."""
    quedan, salen = [list(t) for t in tramos if len(t) > 1], []
    while quedan:
        a = quedan.pop()
        while a[0] != a[-1]:
            k = next((k for k, t in enumerate(quedan) if a[-1] in (t[0], t[-1])), None)
            if k is None:
                break
            t = quedan.pop(k)
            a += (t if t[0] == a[-1] else t[::-1])[1:]
        salen.append(a)
    return salen


def area(p):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))) / 2


def dentro(p):
    x0, y0, x1, y1 = MARCO
    return any(x0 <= x <= x1 and y0 <= y <= y1 for x, y in p)


def deltas(p):
    fuera, x0, y0 = [], 0, 0
    for x, y in p:
        x, y = round(x), round(y)
        fuera += [x - x0, y - y0]
        x0, y0 = x, y
    return fuera


def plano(osm):
    capas = {k: [] for k in ('grande', 'media', 'calle', 'parque', 'agua', 'mar', 'tierra')}
    costa = []
    for e in osm['elements']:
        t = e.get('tags', {})
        clase = VIAS.get(t.get('highway'))
        if clase:
            p = metros(e['geometry'])
            capas['calle' if clase != 'calle' and t.get('tunnel') == 'yes' else clase].append(p)
        elif t.get('natural') == 'coastline':
            costa.append(metros(e['geometry']))
        elif t.get('natural') == 'water' or t.get('leisure') in ('park', 'garden'):
            capa = 'agua' if t.get('natural') == 'water' else 'parque'
            if e['type'] == 'way':
                capas[capa].append(metros(e['geometry']))
            else:
                capas[capa] += anillos([metros(m['geometry']) for m in e['members']
                                        if m.get('role') == 'outer' and m.get('geometry')])
    lejos, cadenas = 60000, unir(costa)
    abiertas = [c for c in cadenas if c[0] != c[-1]]
    capas['tierra'] = [c for c in cadenas if c[0] == c[-1]]  # islas y espigones sueltos
    if abiertas:
        # La costa va de sur a norte con la tierra a la izquierda. Los trozos cortados por el borde de la consulta
        # (el dique del puerto) se unen en ese orden y el mar se cierra por el este.
        c = [p for t in sorted(abiertas, key=lambda t: -t[0][1]) for p in t]
        capas['mar'].append(c + [(c[-1][0], -lejos), (lejos, -lejos), (lejos, lejos), (c[0][0], lejos)])
    salida = {}
    for k, lineas in capas.items():
        cerrada = k in ('parque', 'agua', 'mar', 'tierra')
        tolerancia = 5 if cerrada else 4
        salida[k] = [deltas(simplificar(p, tolerancia)) for p in (lineas if cerrada else unir(lineas))
                     if dentro(p) and (not cerrada or area(p) > 1500)]
    return salida


if __name__ == '__main__':
    r = plano(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8')))
    Path(sys.argv[2]).write_text(json.dumps(r, separators=(',', ':')), encoding='utf-8')
    print({k: (len(v), sum(map(len, v)) // 2) for k, v in r.items()}, Path(sys.argv[2]).stat().st_size // 1024, 'KB')
