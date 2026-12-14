#!/usr/bin/env python3
"""Referencias y primer modelo sobre el histórico 2022-2025. Uso: referencias.py CARPETA_HISTORICO

Partición temporal: entrenamiento hasta 2024, prueba de enero a septiembre de 2025.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PASO = '15min'
CORTE = pd.Timestamp('2025-01-01')
HORIZONTES = {30: 2, 60: 4}  # minutos -> pasos de 15 min
CADUCIDAD = pd.Timedelta('30min')


def cargar(carpeta):
    columnas = ['snapshot_datetime', 'station_updated_at', 'station_number', 'available_bikes', 'total_docks']
    ficheros = sorted((carpeta / 'valenbici').rglob('*.parquet'))
    partes = []
    for f in ficheros:
        try:
            partes.append(pd.read_parquet(f, columns=columnas))
        except (OSError, ValueError) as e:  # algún día viene truncado en origen
            print(f'aviso: se omite {f.name}: {str(e).splitlines()[0][:60]}', file=sys.stderr)
    d = pd.concat(partes, ignore_index=True)
    return d.dropna(subset=['snapshot_datetime', 'station_number', 'available_bikes'])


def rejilla(d):
    """Tabla momento x estación cada 15 min. Lo caducado o congelado queda vacío."""
    vigente = d['station_updated_at'].isna() | (d['snapshot_datetime'] - d['station_updated_at'] <= CADUCIDAD)
    d = d[vigente].assign(momento=lambda x: x['snapshot_datetime'].dt.floor(PASO))
    t = d.pivot_table(index='momento', columns='station_number', values='available_bikes', aggfunc='last')
    t = t.astype('float32')
    # Un día en el que casi ninguna estación cambia es una fuente parada.
    dias = t.index.normalize()
    cambios = t.groupby(dias).nunique()
    congelados = cambios.index[(cambios <= 1).mean(axis=1) > 0.9]
    t.loc[dias.isin(congelados)] = np.nan
    return t.reindex(pd.date_range(t.index.min(), t.index.max(), freq=PASO))


def franja(indice):
    """Posición dentro de la semana, en cuartos de hora."""
    return indice.day_of_week * 96 + indice.hour * 4 + indice.minute // 15


def ejemplos(t, media, pasos, aforo, cada=1):
    """Una fila por (momento, estación) con lo que se sabe en ese momento y el valor futuro."""
    futuro = t.shift(-pasos)
    objetivo = t.index + pasos * pd.Timedelta(PASO)
    habitual = media.reindex(franja(objetivo))
    habitual.index = t.index
    habitual_ahora = media.reindex(franja(t.index))
    habitual_ahora.index = t.index
    columnas = {'ahora': t, 'hace15': t.shift(1), 'hace30': t.shift(2), 'hace60': t.shift(4),
                'habitual': habitual[t.columns], 'habitual_ahora': habitual_ahora[t.columns], 'futuro': futuro}
    x = pd.DataFrame({n: v.to_numpy()[::cada].ravel() for n, v in columnas.items()})
    momentos = t.index[::cada]
    n = t.shape[1]
    x['cuarto'] = np.repeat(momentos.hour * 4 + momentos.minute // 15, n)
    x['dia'] = np.repeat(momentos.day_of_week, n)
    x['mes'] = np.repeat(momentos.month, n)
    x['estacion'] = np.tile(np.arange(n), len(momentos))
    x['anclajes'] = np.tile(aforo.reindex(t.columns).to_numpy(), len(momentos))
    return x.dropna(subset=['ahora', 'futuro', 'habitual'])


def error(real, estimado):
    return float(np.mean(np.abs(real - estimado)))


def main(carpeta):
    import lightgbm as lgb

    d = cargar(carpeta)
    aforo = d.groupby('station_number')['total_docks'].max().astype('float32')
    t = rejilla(d)
    entrenamiento, prueba = t[t.index < CORTE], t[t.index >= CORTE]
    media = entrenamiento.groupby(franja(entrenamiento.index)).mean()
    print(f'{t.shape[1]} estaciones, {t.index.min():%Y-%m-%d} a {t.index.max():%Y-%m-%d}, '
          f'{t.notna().any(axis=1).mean():.0%} de los cuartos de hora con datos')
    print('error medio en bicis (prueba: 2025)')
    for minutos, pasos in HORIZONTES.items():
        a = ejemplos(entrenamiento, media, pasos, aforo, cada=5)
        b = ejemplos(prueba, media, pasos, aforo)
        rasgos = [c for c in a.columns if c != 'futuro']
        modelo = lgb.train({'objective': 'mae', 'learning_rate': 0.05, 'num_leaves': 127,
                            'min_data_in_leaf': 200, 'verbosity': -1, 'seed': 1},
                           lgb.Dataset(a[rasgos], a['futuro'] - a['ahora']), num_boost_round=300)
        previsto = np.clip(b['ahora'] + modelo.predict(b[rasgos]), 0, None)
        print(f"  {minutos} min · igual que ahora {error(b['futuro'], b['ahora']):.3f}"
              f" · media habitual {error(b['futuro'], b['habitual']):.3f}"
              f" · LightGBM {error(b['futuro'], previsto):.3f} ({len(b):,} casos)")


if __name__ == '__main__':
    main(Path(sys.argv[1]))
