#!/usr/bin/env python3
"""Red pequeña para la web: con lo que hay ahora, ¿cuántas bicis habrá dentro de h minutos?

Uso: red.py HISTORICO datos_ext/estaciones.csv web/modelo.json [--pasos 6000]
Predice la distribución del cambio de bicis (de -12 a +12), y de ella salen P(alguna bici), P(algún hueco) y la media.
Se mide con 2025 una versión que aprende hasta 2024; la que se publica aprende con todo. Solo usa el presente: es lo único que sabe la página.
"""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn

from calendario import tipo_de_dia

CORTE, K, VECINAS = pd.Timestamp('2025-01-01'), 12, 5
HORIZONTES = (15, 30, 45, 60)


def matrices(historico, cache):
    """Bicis, huecos y anclajes en tablas momento x estación. Lo caducado o parado queda vacío."""
    if not cache.exists():
        partes = []
        for f in sorted((historico / 'valenbici').rglob('*.parquet')):
            try:
                d = pd.read_parquet(f, columns=['snapshot_datetime', 'station_updated_at', 'station_number', 'available_bikes', 'free_docks', 'total_docks'])
            except (OSError, ValueError):
                continue  # un día viene truncado en origen
            d = d.dropna(subset=['snapshot_datetime', 'station_number', 'available_bikes', 'free_docks'])
            d = d[d['station_updated_at'].isna() | (d['snapshot_datetime'] - d['station_updated_at'] <= pd.Timedelta('30min'))]
            partes.append(pd.DataFrame({'t': d['snapshot_datetime'].dt.floor('15min'), 'e': d['station_number'].astype(int),
                                        'b': d['available_bikes'].astype('int16'), 'l': d['free_docks'].astype('int16'), 'a': d['total_docks'].fillna(0).astype('int16')}))
        d = pd.concat(partes, ignore_index=True).drop_duplicates(['t', 'e'], keep='last')
        todo = pd.date_range(d['t'].min(), d['t'].max(), freq='15min')
        b, l = (d.pivot(index='t', columns='e', values=c).reindex(todo).astype('float32') for c in 'bl')
        dias = b.index.normalize()  # un día en que casi nada cambia es una fuente parada
        cambios = b.groupby(dias).nunique()
        parados = dias.isin(cambios.index[(cambios <= 1).mean(axis=1) > .9])
        b[parados] = np.nan
        cache.parent.mkdir(exist_ok=True)
        np.savez_compressed(cache, b=b.to_numpy(), l=l.to_numpy(), t=todo.to_numpy(), e=b.columns.to_numpy(), a=d.groupby('e')['a'].max().to_numpy())
    z = np.load(cache)
    return z['b'], z['l'], pd.DatetimeIndex(z['t']), z['e'], z['a'].astype('float32')


class Red(nn.Module):
    def __init__(s, estaciones, ocultas=64, propias=6):
        super().__init__()
        s.estacion = nn.Embedding(estaciones, propias)
        nn.init.normal_(s.estacion.weight, std=.1)
        s.capas = nn.Sequential(nn.Linear(RASGOS + propias, ocultas), nn.ReLU(), nn.Linear(ocultas, ocultas), nn.ReLU(), nn.Linear(ocultas, 2 * K + 1))

    def forward(s, x, e, b, l):
        y = s.capas(torch.cat([x, s.estacion(e)], 1))
        c = torch.arange(-K, K + 1)  # no pueden salir más bicis de las que hay ni entrar más que huecos
        return y.masked_fill((c < -b[:, None]) | (c > l[:, None]), -1e9)


RASGOS = 21


class Datos:
    def __init__(s, b, l, t, estaciones, coord, corte=CORTE):
        s.b, s.l, s.t = b, l, t
        s.aforo = np.maximum(b + l, 1)
        s.oc = b / s.aforo
        s.tipo = np.array([tipo_de_dia(d.date()) for d in t.normalize().unique()])[pd.factorize(t.normalize())[0]]
        s.franja = (t.hour * 2 + t.minute // 30).to_numpy()
        entreno = np.asarray(t < corte)
        # ocupación habitual por estación, tipo de día y media hora: solo con el entrenamiento
        s.hab = np.stack([np.stack([np.nanmean(s.oc[entreno & (s.tipo == d) & (s.franja == f)], 0) for f in range(48)]) for d in range(3)])
        s.hab = np.nan_to_num(s.hab, nan=.5).astype('float32')
        xy = np.array([coord.get(int(e), (np.nan, np.nan)) for e in estaciones])
        xy = np.nan_to_num(xy, nan=99.) * [1, .772]
        s.vec = np.argsort(((xy[:, None] - xy[None]) ** 2).sum(-1), 1)[:, 1:VECINAS + 1]
        s.entreno = np.flatnonzero(entreno)
        s.prueba = np.flatnonzero(~entreno)

    def rasgos(s, i, e, h):
        """i: momento, e: estación, h: minutos. Devuelve la entrada de la red y las bicis y huecos de ahora."""
        b, l, q = s.b[i, e], s.l[i, e], h // 15
        j = np.minimum(i + q, len(s.t) - 1)
        ah, fu = s.hab[s.tipo[i], s.franja[i], e], s.hab[s.tipo[j], s.franja[j], e]
        ve = s.vec[e]
        dv = s.oc[i[:, None], ve] - s.hab[s.tipo[i][:, None], s.franja[i][:, None], ve]
        dv = np.nansum(dv, 1) / np.maximum(1, (~np.isnan(dv)).sum(1))
        w = 2 * np.pi * (s.t.hour.to_numpy()[i] * 60 + s.t.minute.to_numpy()[i] + h) / 1440
        td = s.tipo[j]
        x = np.stack([b / 20, l / 20, b == 0, b == 1, b == 2, l == 0, l == 1, l == 2, s.oc[i, e], ah, fu, (fu - ah) * 4, s.oc[i, e] - ah, dv,
                      h / 60, np.sin(w), np.cos(w), np.sin(2 * w), np.cos(2 * w), td == 0, td == 2], 1).astype('float32')
        return x, b, l

    def lote(s, az, n, momentos):
        i, e, h = az.choice(momentos, n), az.integers(0, s.b.shape[1], n), az.choice(HORIZONTES, n)
        return s.validos(i, e, h)

    def validos(s, i, e, h):
        j = i + h // 15
        v = j < len(s.t)
        i, e, h, j = i[v], e[v], h[v], j[v]
        v = ~np.isnan(s.b[i, e]) & ~np.isnan(s.l[i, e]) & ~np.isnan(s.b[j, e]) & ~np.isnan(s.l[j, e])
        i, e, h, j = i[v], e[v], h[v], j[v]
        return i, e, h, s.b[j, e], s.l[j, e]


def probabilidades(logits, b, l):
    p = torch.softmax(logits, 1).numpy()
    c = np.arange(-K, K + 1)
    return (p * (c + b[:, None] >= 1)).sum(1), (p * (l[:, None] - c >= 1)).sum(1), b + p @ c


def entrenar(d, estaciones, pasos, az, pesos, usar_guardados):
    red = Red(estaciones)
    if usar_guardados and pesos.exists():
        red.load_state_dict(torch.load(pesos))
        return red
    opt = torch.optim.AdamW(red.parameters(), 3e-3, weight_decay=1e-4)
    plan = torch.optim.lr_scheduler.OneCycleLR(opt, 6e-3, total_steps=pasos, pct_start=.1)
    media = 0
    for n in range(pasos):
        i, e, h, fb, fl = d.lote(az, 6000, d.entreno)
        x, b0, l0 = d.rasgos(i, e, h)
        y = np.clip(fb - b0, np.maximum(-K, -b0), np.minimum(K, l0)) + K
        r = red(torch.from_numpy(x), torch.from_numpy(e), torch.from_numpy(b0), torch.from_numpy(l0))
        fallo = nn.functional.cross_entropy(r, torch.from_numpy(y).long())
        opt.zero_grad(); fallo.backward(); opt.step(); plan.step()
        media += (fallo.item() - media) / min(n + 1, 200)
        if (n + 1) % 1000 == 0: print(n + 1, f'{media:.4f}', flush=True)
    torch.save(red.state_dict(), pesos)
    return red


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('historico', type=Path); a.add_argument('estaciones', type=Path); a.add_argument('salida', type=Path)
    a.add_argument('--pasos', type=int, default=6000); a.add_argument('--hilos', type=int, default=4)
    a.add_argument('--medir', action='store_true', help='no entrena si hay pesos guardados de la última vez')
    o = a.parse_args()
    torch.set_num_threads(o.hilos); torch.manual_seed(0); az = np.random.default_rng(0)
    b, l, t, est, aforo = matrices(o.historico, Path('.tmp/matrices.npz'))
    coord = {int(f['estacion']): (float(f['lat']), float(f['lon'])) for f in csv.DictReader(o.estaciones.open(encoding='utf-8'))}
    d = Datos(b, l, t, est, coord)
    red = entrenar(d, len(est), o.pasos, az, Path('.tmp/red.pt'), o.medir)
    # Referencia justa: lo que pasó en el entrenamiento con esas bicis, a esa hora y tipo de día
    def cubo(v): return np.digitize(v, [1, 2, 3, 4, 6, 9])
    def media_por(clave, valor, n):
        return (np.bincount(clave, valor, n) + 1) / (np.bincount(clave, minlength=n) + 2)
    medidas, red = {}, red.eval()
    for h in HORIZONTES:
        i, e, hh, fb, fl = d.validos(*(v.astype(int) for v in (az.choice(d.entreno, 3_000_000), az.integers(0, len(est), 3_000_000), np.full(3_000_000, h))))
        cl = lambda i, e, v: (cubo(v[i, e]) * 3 + d.tipo[i]) * 48 + d.franja[i]
        tb, tl = media_por(cl(i, e, d.b), fb >= 1, 7 * 144), media_por(cl(i, e, d.l), fl >= 1, 7 * 144)
        i, e, hh, fb, fl = d.validos(*(v.astype(int) for v in (az.choice(d.prueba, 700_000), az.integers(0, len(est), 700_000), np.full(700_000, h))))
        x, b0, l0 = d.rasgos(i, e, hh)
        with torch.no_grad():
            pb, pl, m = probabilidades(red(torch.from_numpy(x), torch.from_numpy(e), torch.from_numpy(b0), torch.from_numpy(l0)), b0, l0)
        hb, hl = fb >= 1, fl >= 1
        br = lambda p, y: float(np.mean((np.asarray(p, float) - y) ** 2))
        caja = np.clip((pb * 10).astype(int), 0, 9)
        medidas[h] = {'casos': len(i), 'mae': [float(np.abs(fb - b0).mean()), float(np.abs(fb - m).mean())],
                      'brier_bici': [br(b0 >= 1, hb), br(tb[cl(i, e, d.b)], hb), br(pb, hb)], 'brier_hueco': [br(l0 >= 1, hl), br(tl[cl(i, e, d.l)], hl), br(pl, hl)],
                      'calibracion_bici': [[round(float(pb[caja == k].mean()), 3), round(float(hb[caja == k].mean()), 3), int((caja == k).sum())] for k in range(10) if (caja == k).any()]}
        z = medidas[h]
        print(f"{h} min · MAE igual {z['mae'][0]:.3f} red {z['mae'][1]:.3f} · Brier bici igual {z['brier_bici'][0]:.4f} frecuencia {z['brier_bici'][1]:.4f} red {z['brier_bici'][2]:.4f}"
              f" · hueco {z['brier_hueco'][0]:.4f} {z['brier_hueco'][1]:.4f} {z['brier_hueco'][2]:.4f}", flush=True)
    # Lo que se publica aprende además con 2025; las medidas de arriba son de la versión que no lo había visto
    d = Datos(b, l, t, est, coord, corte=t[-1] + pd.Timedelta('1D'))
    red = entrenar(d, len(est), o.pasos, az, Path('.tmp/red-final.pt'), o.medir).eval()
    red4 = lambda m: [[round(v, 4) for v in f] for f in m.tolist()]
    capas = [red.capas[k] for k in (0, 2, 4)]
    o.salida.write_text(json.dumps({'k': K, 'estaciones': est.tolist(), 'propias': red4(red.estacion.weight), 'capas': [{'w': red4(c.weight), 'b': [round(v, 4) for v in c.bias.tolist()]} for c in capas],
                                    'vecinas': d.vec.tolist(), 'habitual': np.round(d.hab * 999).astype(int).transpose(2, 0, 1).reshape(len(est), -1).tolist(), 'medidas': medidas}, separators=(',', ':')))
    # casos para comprobar que la web calcula lo mismo (tests/web.test.mjs)
    casos = []
    for m in ('2025-01-22 08:15', '2025-03-30 03:30', '2025-08-09 23:45', '2025-05-14 14:00'):
        n = t.get_loc(pd.Timestamp(m)); e = np.flatnonzero(~np.isnan(b[n]) & ~np.isnan(l[n])); q = e[::23]
        for h in HORIZONTES:
            x, b0, l0 = d.rasgos(np.full(len(q), n), q, np.full(len(q), h))
            with torch.no_grad():
                r = probabilidades(red(torch.from_numpy(x), torch.from_numpy(q), torch.from_numpy(b0), torch.from_numpy(l0)), b0, l0)
            casos.append({'ms': int(pd.Timestamp(m, tz='Europe/Madrid').timestamp() * 1000), 'h': h, 'ahora': [[int(est[k]), int(b[n, k]), int(l[n, k])] for k in e] if h == 15 else None,
                          'esperado': [[int(est[k]), *(round(float(v[j]), 5) for v in r)] for j, k in enumerate(q)]})
    Path('tests/casos_web.json').write_text(json.dumps(casos, separators=(',', ':')))
    print(o.salida, o.salida.stat().st_size // 1024, 'KB')


if __name__ == '__main__':
    main()
