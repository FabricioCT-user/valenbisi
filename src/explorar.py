#!/usr/bin/env python3
"""Exploración del histórico de Valenbisi (dic 2022 - sep 2025) y meteorología.

Uso:
    .venv/bin/python src/explorar.py CARPETA_HISTORICO [--recalcular]
"""
import os

os.environ.setdefault('OMP_NUM_THREADS', '4')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '4')
os.environ.setdefault('MKL_NUM_THREADS', '4')
os.environ.setdefault('MPLCONFIGDIR', '/tmp/matplotlib-valenbisi')

import argparse
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import referencias as ref  # noqa: E402

# Paleta Okabe-Ito apta para daltonismo
AZUL = '#0072B2'
NARANJA = '#D55E00'
VERDE = '#009E73'
CELESTE = '#56B4E9'
AMBAR = '#E69F00'
MORADO = '#CC79A7'
GRIS = '#555555'
NEGRO = '#222222'

ESTACION_PRUEBAS = '299'  # "Borna pruebas laboratorio madrid"

# Festivos nacionales, autonómicos (CV) y locales de València ciudad en dic 2022 - sep 2025
FESTIVOS_FECHAS = pd.to_datetime([
    '2022-12-06', '2022-12-08', '2022-12-25', '2022-12-26',
    '2023-01-01', '2023-01-06', '2023-03-19', '2023-04-07', '2023-04-10',
    '2023-04-17', '2023-05-01', '2023-08-15', '2023-10-09', '2023-10-12',
    '2023-11-01', '2023-12-06', '2023-12-08', '2023-12-25',
    '2024-01-01', '2024-01-06', '2024-01-22', '2024-03-19', '2024-03-29',
    '2024-04-01', '2024-04-08', '2024-05-01', '2024-08-15', '2024-10-09',
    '2024-10-12', '2024-11-01', '2024-12-06', '2024-12-08', '2024-12-25',
    '2025-01-01', '2025-01-06', '2025-01-22', '2025-03-19', '2025-04-18',
    '2025-04-21', '2025-04-28', '2025-05-01', '2025-08-15',
])

ABREVIATURAS_ESTACION = {
    '8': 'Pl. de la Reina - Mar',
    '11': 'Pl. Ayto. - Cotanda',
    '15': 'Ribera - Pl. Ayto.',
    '16': 'Colón, 60',
    '17': 'Xàtiva (Est. del Norte)',
    '18': 'Colón, 20-22',
    '28': 'Navarro Reverter',
    '36': 'Pl. de los Fueros',
    '38': 'Peris y Valero - Cabo Jubi',
    '40': 'Barcas, 11',
    '41': 'General Urrutia - Granada',
    '61': 'Vicent Vidal - P. Maella',
    '65': 'Av. Puerto - M. Candela',
    '66': 'Guillem de Anglesola',
    '70': 'Colón, 44',
    '72': 'Ramiro de Maeztu',
    '73': 'Jerónimo Monsoriu',
    '76': 'Campoamor - Músico Ginés',
    '80': 'Amadeo de Saboya',
    '84': 'Serrería, 67',
    '85': 'Blasco Ibáñez - J. Roig',
    '87': 'Blasco Ibáñez (Clínico)',
    '88': 'Blasco Ibáñez, 28',
    '93': 'Blasco Ibáñez - Durán',
    '96': 'Blasco Ibáñez - Yecla',
    '98': 'Justo y Pastor - Gaeta',
    '99': 'Blasco Ibáñez, 166',
    '101': 'Cabañal Adif',
    '102': 'Ramón Llull - Serpis',
    '111': 'UPV Galileo',
    '113': 'UPV Caminos',
    '116': 'V. Zaragozá - R. Asensio',
    '142': 'Gregorio Gea',
    '148': 'Xàtiva, 30-32',
    '150': 'M. Candela - R. de Cepeda',
    '160': 'J. M. de Haro - J. y Pastor',
    '171': 'Gran Canaria - M. Maese',
    '188': 'Hosp. La Fe (Consultas)',
    '272': 'Vicente la Roda',
}


def configurar_estilo():
    """Configura Matplotlib con letra legible, rejilla detrás de las barras y SVG ligero."""
    plt.rcParams.update({
        'font.family': 'DejaVu Sans',
        'font.size': 10,
        'axes.titlesize': 11,
        'axes.titleweight': 'bold',
        'axes.labelsize': 10.5,
        'xtick.labelsize': 9.5,
        'ytick.labelsize': 9.5,
        'legend.fontsize': 9,
        'figure.titlesize': 12.2,
        'figure.titleweight': 'bold',
        'axes.edgecolor': '#CCCCCC',
        'axes.axisbelow': True,
        'axes.grid': True,
        'grid.color': '#E5E7EB',
        'grid.linewidth': 0.7,
        'axes.spines.top': False,
        'axes.spines.right': False,
        'svg.fonttype': 'none',
    })


def extraer_estaciones(carpeta, d_base=None):
    """Extrae metadatos de estación (aforo y dirección si existe en los parquets)."""
    ficheros = sorted((carpeta / 'valenbici').rglob('*.parquet'))
    paso = max(1, len(ficheros) // 30)
    partes = []
    for f in ficheros[::paso]:
        try:
            df = pd.read_parquet(f)
            cols = [c for c in ['station_number', 'address', 'station_name', 'total_docks'] if c in df.columns]
            if 'station_number' in cols and 'total_docks' in cols:
                partes.append(df[cols].drop_duplicates('station_number', keep='last'))
        except (OSError, ValueError):
            continue
    if partes:
        todo = pd.concat(partes, ignore_index=True)
        agg = {'total_docks': 'median'}
        if 'address' in todo.columns:
            agg['address'] = 'last'
        if 'station_name' in todo.columns:
            agg['station_name'] = 'last'
        est = todo.groupby('station_number', as_index=False).agg(agg)
    elif d_base is not None:
        est = (d_base.groupby('station_number', as_index=False)['total_docks']
               .median())
    else:
        return pd.DataFrame(columns=['station_number', 'total_docks', 'address'])
    if 'address' not in est.columns:
        est['address'] = est['station_number'].astype(str)
    return est


def obtener_datos(carpeta, cache_rejilla=Path('.tmp/rejilla.parquet'),
                  cache_estaciones=Path('.tmp/estaciones.parquet'), recalcular=False):
    """Carga rejilla y estaciones desde caché si existen, o los calcula con referencias."""
    if not recalcular and cache_rejilla is not None and cache_rejilla.exists():
        t = pd.read_parquet(cache_rejilla)
        if cache_estaciones is not None and cache_estaciones.exists():
            est = pd.read_parquet(cache_estaciones)
        else:
            est = extraer_estaciones(carpeta)
            if cache_estaciones is not None and not est.empty:
                cache_estaciones.parent.mkdir(parents=True, exist_ok=True)
                est.to_parquet(cache_estaciones, index=False)
        return t, est, True

    d = ref.cargar(carpeta)
    t = ref.rejilla(d)
    est = extraer_estaciones(carpeta, d_base=d)
    if cache_rejilla is not None:
        cache_rejilla.parent.mkdir(parents=True, exist_ok=True)
        t.to_parquet(cache_rejilla)
    if cache_estaciones is not None and not est.empty:
        cache_estaciones.parent.mkdir(parents=True, exist_ok=True)
        est.to_parquet(cache_estaciones, index=False)
    return t, est, False


def cargar_meteo(ruta=Path('datos_ext/meteo.csv')):
    """Lee la serie horaria de Open-Meteo saltando la cabecera de metadatos."""
    m = pd.read_csv(ruta, skiprows=3)
    m['time'] = pd.to_datetime(m['time'])
    return m.set_index('time').sort_index()


def filtrar_estaciones_reales(t, est):
    """Separa la estación de pruebas (299) y devuelve rejilla y serie de aforo real."""
    cols = [c for c in t.columns if c != ESTACION_PRUEBAS]
    t_real = t[cols]
    if est.empty:
        aforo = pd.Series(np.nan, index=cols)
        direcciones = pd.Series(cols, index=cols)
    else:
        est_idx = est.set_index('station_number')
        aforo = est_idx['total_docks'].reindex(cols).astype('float32')
        direcciones = est_idx['address'].reindex(cols).fillna(pd.Series(cols, index=cols))
    return t_real, aforo, direcciones


def analizar_huecos(t):
    """Mide cobertura, días vacíos, tramos continuos sin datos y tramos congelados parciales."""
    valid_row = t.notna().any(axis=1)
    daily_valid = valid_row.groupby(t.index.normalize()).sum()
    empty_flag = daily_valid == 0
    grp = (empty_flag != empty_flag.shift()).cumsum()
    tramos = []
    for _, s in empty_flag[empty_flag].groupby(grp):
        tramos.append((s.index.min().strftime('%Y-%m-%d'),
                       s.index.max().strftime('%Y-%m-%d'),
                       int(len(s))))
    tramos_largos = [tr for tr in tramos if tr[2] >= 2]

    d15 = t.shift(-1) - t
    valid_d15 = d15.notna().any(axis=1)
    pct_sin_cambio = (d15[valid_d15] == 0).mean(axis=1)
    congelado_parcial = pct_sin_cambio[pct_sin_cambio > 0.98]
    congelado_diurno = congelado_parcial[(congelado_parcial.index.hour >= 7) & (congelado_parcial.index.hour <= 22)]

    cobertura_est = t[valid_row].notna().mean()
    est_estables = int((cobertura_est >= 0.95).sum())

    return {
        'n_slots': int(len(t)),
        'n_validos': int(valid_row.sum()),
        'cobertura_pct': float(valid_row.mean() * 100),
        'inicio': t.index.min().strftime('%Y-%m-%d %H:%M'),
        'fin': t.index.max().strftime('%Y-%m-%d %H:%M'),
        'n_estaciones_tot': int(t.shape[1]),
        'n_estaciones_estables': est_estables,
        'n_dias': int(len(daily_valid)),
        'dias_vacios': int(empty_flag.sum()),
        'dias_parciales': int(((daily_valid > 0) & (daily_valid < 96)).sum()),
        'tramos_largos': tramos_largos,
        'slots_congelados_98': int(len(congelado_parcial)),
        'slots_congelados_diurnos': int(len(congelado_diurno)),
        'mensual': valid_row.groupby(t.index.to_period('M')).mean(),
    }


def mascaras_calendario(indice):
    """Devuelve máscaras booleanas para laborables, festivos, fin de semana, agosto y Fallas."""
    wd = indice.day_of_week < 5
    sat = indice.day_of_week == 5
    sun = indice.day_of_week == 6
    fest = indice.normalize().isin(FESTIVOS_FECHAS)
    lab = wd & (~fest)
    fest_lv = wd & fest
    agosto_lv = lab & (indice.month == 8)
    resto_lv = lab & (indice.month != 8)
    fallas_lv = wd & (indice.month == 3) & (indice.day.isin([15, 16, 17, 18, 19]))
    return {
        'lab': lab,
        'fest_lv': fest_lv,
        'sab': sat,
        'dom': sun,
        'finde': sat | sun,
        'agosto_lv': agosto_lv,
        'resto_lv': resto_lv,
        'fallas_lv': fallas_lv,
    }


def analizar_ritmo(t_real):
    """Calcula perfiles horarios de actividad (|Δ15 min|) y bicis totales aparcadas."""
    valid_row = t_real.notna().any(axis=1)
    estables = t_real.columns[t_real[valid_row].notna().mean() >= 0.95]
    total_bicis = t_real[estables].sum(axis=1, min_count=max(1, int(len(estables) * 0.95)))
    abs15 = (t_real.shift(-1) - t_real).abs().mean(axis=1)
    m = mascaras_calendario(t_real.index)
    hr = t_real.index.hour

    perfiles_abs15 = pd.DataFrame({
        'Laborable (L-V)': abs15[m['lab']].groupby(hr[m['lab']]).mean(),
        'Festivo (L-V)': abs15[m['fest_lv']].groupby(hr[m['fest_lv']]).mean(),
        'Sábado': abs15[m['sab']].groupby(hr[m['sab']]).mean(),
        'Domingo': abs15[m['dom']].groupby(hr[m['dom']]).mean(),
        'Agosto (L-V)': abs15[m['agosto_lv']].groupby(hr[m['agosto_lv']]).mean(),
        'Resto año (L-V)': abs15[m['resto_lv']].groupby(hr[m['resto_lv']]).mean(),
        'Fallas 15-19 mar (L-V)': abs15[m['fallas_lv']].groupby(hr[m['fallas_lv']]).mean(),
    })

    perfiles_flota = pd.DataFrame({
        'Laborable (L-V)': total_bicis[m['lab']].groupby(hr[m['lab']]).mean(),
        'Sábado': total_bicis[m['sab']].groupby(hr[m['sab']]).mean(),
        'Domingo': total_bicis[m['dom']].groupby(hr[m['dom']]).mean(),
    })

    dias_fest_lv = sorted(
        pd.Series(t_real.index[m['fest_lv'] & valid_row].normalize().unique()).dt.strftime('%Y-%m-%d').tolist()
    )

    resumen_dias = {}
    for nombre, clave in [('Laborable (L-V)', 'lab'), ('Festivo (L-V)', 'fest_lv'),
                          ('Sábado', 'sab'), ('Domingo', 'dom'),
                          ('Fallas 15-19 mar (L-V)', 'fallas_lv'),
                          ('Agosto (L-V)', 'agosto_lv'), ('Resto año (L-V)', 'resto_lv')]:
        msk = m[clave]
        resumen_dias[nombre] = {
            'abs15_medio': float(abs15[msk].mean()),
            'abs15_4h': float(abs15[msk & (hr == 4)].mean()),
            'abs15_8h': float(abs15[msk & (hr == 8)].mean()),
            'abs15_14h': float(abs15[msk & (hr == 14)].mean()),
            'abs15_19h': float(abs15[msk & (hr == 19)].mean()),
            'abs15_0h': float(abs15[msk & (hr == 0)].mean()),
            'slots': int(valid_row[msk].sum()),
        }

    return {
        'perfiles_abs15': perfiles_abs15,
        'perfiles_flota': perfiles_flota,
        'resumen_dias': resumen_dias,
        'dias_fest_lv': dias_fest_lv,
        'n_estables': int(len(estables)),
    }


def analizar_estaciones(t_real, aforo, direcciones):
    """Identifica estaciones que se vacían o llenan por la mañana y tasas de saturación."""
    m = mascaras_calendario(t_real.index)
    lab = m['lab']
    hr = t_real.index.hour
    occ = t_real.div(aforo, axis=1)
    occ_h = occ[lab].groupby(hr[lab]).mean()
    abs15_st = (t_real.shift(-1) - t_real).abs()[lab].mean()

    tabla = pd.DataFrame({
        'direccion': direcciones,
        'anclajes': aforo,
        'occ_03h': occ_h.loc[2:4].mean(),
        'occ_10h': occ_h.loc[9:11].mean(),
        'occ_19h': occ_h.loc[18:20].mean(),
        'delta_manana': occ_h.loc[9:11].mean() - occ_h.loc[2:4].mean(),
        'abs15_lv': abs15_st,
        'pct_vacia': (t_real[lab] == 0).mean() * 100,
        'pct_llena': (t_real[lab].ge(aforo, axis=1)).mean() * 100,
    }).dropna()

    # Saturación global en toda la rejilla real
    valid_cells = t_real.notna()
    total_valid = int(valid_cells.sum().sum())
    pct_zero_global = float((t_real == 0).sum().sum() / total_valid * 100) if total_valid else 0.0
    pct_full_global = float((t_real.ge(aforo, axis=1)).sum().sum() / total_valid * 100) if total_valid else 0.0

    persistencia_sat = {}
    is_zero = t_real == 0
    is_full = t_real.ge(aforo, axis=1)
    for mins, steps in ref.HORIZONTES.items():
        fut = t_real.shift(-steps)
        zm = is_zero & fut.notna()
        fm = is_full & fut.notna()
        n_z = int(zm.sum().sum())
        n_f = int(fm.sum().sum())
        persistencia_sat[mins] = {
            'sigue_vacia_pct': float((fut[zm] == 0).sum().sum() / n_z * 100) if n_z else float('nan'),
            'sigue_llena_pct': float((fut[fm].ge(aforo, axis=1)).sum().sum() / n_f * 100) if n_f else float('nan'),
        }

    return {
        'tabla': tabla,
        'occ_h': occ_h,
        'top_llenan': tabla.nlargest(8, 'delta_manana'),
        'top_vacian': tabla.nsmallest(8, 'delta_manana'),
        'top_vacias_pct': tabla.nlargest(6, 'pct_vacia'),
        'top_llenas_pct': tabla.nlargest(6, 'pct_full' if 'pct_full' in tabla else 'pct_llena'),
        'top_rotacion': tabla.nlargest(6, 'abs15_lv'),
        'pct_zero_global': pct_zero_global,
        'pct_full_global': pct_full_global,
        'persistencia_sat': persistencia_sat,
    }


def _comparar_por_franja(df, mascara_objetivo, mascara_ref):
    """Compara actividad |Δ15| y |Δ60| entre un subconjunto y su referencia en la misma franja."""
    ref_fr = df.loc[mascara_ref].groupby('franja')[['abs15', 'abs60']].mean().add_suffix('_ref')
    sub = df.loc[mascara_objetivo].join(ref_fr, on='franja').dropna(subset=['abs15_ref'])
    if sub.empty:
        return {'n': 0, 'abs15': float('nan'), 'abs15_ref': float('nan'), 'cambio15_pct': float('nan'),
                'abs60': float('nan'), 'abs60_ref': float('nan'), 'cambio60_pct': float('nan')}
    v15 = float(sub['abs15'].mean())
    r15 = float(sub['abs15_ref'].mean())
    v60 = float(sub['abs60'].mean())
    r60 = float(sub['abs60_ref'].mean())
    return {
        'n': int(len(sub)),
        'abs15': v15,
        'abs15_ref': r15,
        'cambio15_pct': float((v15 / r15 - 1) * 100) if r15 > 0 else float('nan'),
        'abs60': v60,
        'abs60_ref': r60,
        'cambio60_pct': float((v60 / r60 - 1) * 100) if r60 > 0 else float('nan'),
    }


def analizar_meteo(t_real, meteo):
    """Evalúa lluvia y frío comparando cada registro con su misma franja y día de la semana."""
    abs15 = (t_real.shift(-1) - t_real).abs().mean(axis=1)
    abs60 = (t_real.shift(-4) - t_real).abs().mean(axis=1)
    horas = t_real.index.floor('h')
    m_al = meteo.reindex(horas)
    m_al.index = t_real.index

    df = pd.DataFrame({
        'abs15': abs15,
        'abs60': abs60,
        'rain': m_al['precipitation (mm)'],
        'temp': m_al['temperature_2m (°C)'],
        'franja': ref.franja(t_real.index),
        'hr': t_real.index.hour,
        'month': t_real.index.month,
    }).dropna()

    seco = df['rain'] == 0
    tramos_lluvia = [
        ('Lluvia débil (0-0,5 mm/h)', (df['rain'] > 0) & (df['rain'] < 0.5)),
        ('Lluvia >= 0,5 mm/h', df['rain'] >= 0.5),
        ('Lluvia >= 1,0 mm/h', df['rain'] >= 1.0),
    ]
    lluvia_res = {lbl: _comparar_por_franja(df, cond, seco) for lbl, cond in tramos_lluvia}

    diurno_seco = seco & (df['hr'] >= 7) & (df['hr'] <= 22)
    templado = diurno_seco & (df['temp'] >= 15) & (df['temp'] <= 25)
    tramos_temp = [
        ('Frío (< 10 °C)', diurno_seco & (df['temp'] < 10)),
        ('Fresco (10-15 °C)', diurno_seco & (df['temp'] >= 10) & (df['temp'] < 15)),
        ('Templado (15-25 °C)', templado),
        ('Cálido (25-30 °C)', diurno_seco & (df['temp'] > 25) & (df['temp'] <= 30)),
        ('Calor (> 30 °C)', diurno_seco & (df['temp'] > 30)),
    ]
    temp_res = {lbl: _comparar_por_franja(df, cond, templado) for lbl, cond in tramos_temp}

    invierno = diurno_seco & df['month'].isin([12, 1, 2])
    frio_inv = _comparar_por_franja(df, invierno & (df['temp'] < 10), invierno & (df['temp'] >= 15))

    # Sensibilidad si se desplaza -1 h en horario de verano (por cabecera GMT+1 en meteo.csv)
    es_verano_dst = (
        ((t_real.index >= '2023-03-26 02:00') & (t_real.index < '2023-10-29 02:00')) |
        ((t_real.index >= '2024-03-31 02:00') & (t_real.index < '2024-10-27 02:00')) |
        ((t_real.index >= '2025-03-30 02:00') & (t_real.index < '2025-10-26 02:00'))
    )
    horas_gmt1 = horas.where(~es_verano_dst, horas - pd.Timedelta(hours=1))
    m_desp = meteo.reindex(horas_gmt1)
    m_desp.index = t_real.index
    df_desp = df.copy()
    df_desp['rain'] = m_desp['precipitation (mm)']
    df_desp['temp'] = m_desp['temperature_2m (°C)']
    seco_d = df_desp['rain'] == 0
    diurno_d = seco_d & (df_desp['hr'] >= 7) & (df_desp['hr'] <= 22)
    lluvia_desp = _comparar_por_franja(df_desp, df_desp['rain'] >= 0.5, seco_d)
    frio_desp = _comparar_por_franja(df_desp, diurno_d & (df_desp['temp'] < 10),
                                     diurno_d & (df_desp['temp'] >= 15) & (df_desp['temp'] <= 25))

    return {
        'lluvia': lluvia_res,
        'temp': temp_res,
        'frio_invierno': frio_inv,
        'sensibilidad_gmt1': {'lluvia_05': lluvia_desp, 'frio_10': frio_desp},
        'pct_horas_secas': float(seco.mean() * 100),
        'pct_lluvia_05': float((df['rain'] >= 0.5).mean() * 100),
    }


def analizar_estacionalidad(t_real):
    """Mide evolución mensual, crecimiento 2023-2025 y comportamiento de agosto."""
    m = mascaras_calendario(t_real.index)
    abs15 = (t_real.shift(-1) - t_real).abs().mean(axis=1)

    mensual_lab = abs15[m['lab']].groupby(t_real.index[m['lab']].to_period('M')).agg(['count', 'mean'])
    mensual_lab = mensual_lab.reindex(pd.period_range('2022-12', '2025-09', freq='M'))

    anual = {}
    for yr in [2023, 2024, 2025]:
        msk = t_real.index.year == yr
        anual[yr] = {
            'abs15': float(abs15[msk].mean()),
            'mae30': float((t_real.shift(-2) - t_real).abs()[msk].mean().mean()),
            'mae60': float((t_real.shift(-4) - t_real).abs()[msk].mean().mean()),
            'sep_1_23': float(abs15[msk & (t_real.index.month == 9) & (t_real.index.day <= 23)].mean()),
        }

    # Agosto frente a primavera/otoño (mayo-junio y sep-oct) para aislar de invierno
    prim_otono_lv = m['lab'] & t_real.index.month.isin([5, 6, 9, 10])
    return {
        'mensual_lab': mensual_lab,
        'anual': anual,
        'crecimiento_23_25_pct': float((anual[2025]['abs15'] / anual[2023]['abs15'] - 1) * 100),
        'agosto_abs15': float(abs15[m['agosto_lv']].mean()),
        'resto_abs15': float(abs15[m['resto_lv']].mean()),
        'prim_otono_abs15': float(abs15[prim_otono_lv].mean()),
    }


def analizar_horizontes(t_real):
    """Mide cuánto tarda en cambiar una estación y qué implica para 30 y 60 min."""
    horizontes_min = [15, 30, 60, 120, 180, 360]
    filas = []
    for mins in horizontes_min:
        steps = mins // 15
        diff = (t_real.shift(-steps) - t_real).to_numpy().ravel()
        adiff = np.abs(diff[~np.isnan(diff)])
        filas.append({
            'min': mins,
            'n': int(len(adiff)),
            'mae': float(adiff.mean()),
            'mediana': float(np.median(adiff)),
            'p90': float(np.percentile(adiff, 90)),
            'p95': float(np.percentile(adiff, 95)),
            'pct_0': float((adiff == 0).mean() * 100),
            'pct_ge3': float((adiff >= 3).mean() * 100),
            'pct_ge5': float((adiff >= 5).mean() * 100),
        })
    tabla_h = pd.DataFrame(filas).set_index('min')

    m = mascaras_calendario(t_real.index)
    hr = t_real.index.hour
    d30 = (t_real.shift(-2) - t_real).abs().mean(axis=1)
    d60 = (t_real.shift(-4) - t_real).abs().mean(axis=1)
    mae_hora = pd.DataFrame({
        '30 min · Laborable': d30[m['lab']].groupby(hr[m['lab']]).mean(),
        '30 min · Fin de semana': d30[m['finde']].groupby(hr[m['finde']]).mean(),
        '60 min · Laborable': d60[m['lab']].groupby(hr[m['lab']]).mean(),
        '60 min · Fin de semana': d60[m['finde']].groupby(hr[m['finde']]).mean(),
    })

    # Autocorrelación por retardo
    autocorr = {}
    a = t_real.to_numpy()
    for lbl, steps in [('15m', 1), ('30m', 2), ('1h', 4), ('2h', 8), ('3h', 12), ('6h', 24), ('12h', 48), ('24h', 96)]:
        b = t_real.shift(-steps).to_numpy()
        ok = (~np.isnan(a)) & (~np.isnan(b))
        autocorr[lbl] = float(np.corrcoef(a[ok], b[ok])[0, 1])

    # Diagnóstico en prueba 2025 (mismo corte que src/referencias.py)
    train = t_real[t_real.index < ref.CORTE]
    test = t_real[t_real.index >= ref.CORTE]
    media = train.groupby(ref.franja(train.index)).mean()
    diag_2025 = {}
    for mins, steps in ref.HORIZONTES.items():
        fut = test.shift(-steps)
        obj = test.index + steps * pd.Timedelta(ref.PASO)
        hab = media.reindex(ref.franja(obj))
        hab.index = test.index
        hab_now = media.reindex(ref.franja(test.index))
        hab_now.index = test.index

        err_pers = (fut - test).abs()
        err_hab = (fut - hab[test.columns]).abs()

        regimenes = {}
        lv_test = (test.index.day_of_week < 5) & (~test.index.normalize().isin(FESTIVOS_FECHAS))
        for rlbl, rmask in [
            ('Global 2025', pd.Series(True, index=test.index)),
            ('Punta mañana L-V 7-9h', lv_test & test.index.hour.isin([7, 8, 9])),
            ('Madrugada 1-5h', test.index.hour.isin([1, 2, 3, 4, 5])),
            ('Agosto 2025', test.index.month == 8),
        ]:
            ep = err_pers.loc[rmask].to_numpy().ravel()
            eh = err_hab.loc[rmask].to_numpy().ravel()
            ok = (~np.isnan(ep)) & (~np.isnan(eh))
            regimenes[rlbl] = {
                'mae_igual': float(ep[ok].mean()) if ok.any() else float('nan'),
                'mae_habitual': float(eh[ok].mean()) if ok.any() else float('nan'),
            }

        df_c = pd.DataFrame({
            'ahora': test.to_numpy().ravel(),
            'hace15': test.shift(1).to_numpy().ravel(),
            'hab': hab[test.columns].to_numpy().ravel(),
            'hab_now': hab_now[test.columns].to_numpy().ravel(),
            'fut': fut.to_numpy().ravel(),
        }).dropna()
        df_c['d_fut'] = df_c['fut'] - df_c['ahora']
        diag_2025[mins] = {
            'regimenes': regimenes,
            'corr_pasado15': float(df_c['d_fut'].corr(df_c['ahora'] - df_c['hace15'])),
            'corr_reversion_hab': float(df_c['d_fut'].corr(df_c['hab'] - df_c['ahora'])),
            'corr_pendiente_hab': float(df_c['d_fut'].corr(df_c['hab'] - df_c['hab_now'])),
        }

    return {
        'tabla_h': tabla_h,
        'mae_hora': mae_hora,
        'autocorr': autocorr,
        'diag_2025': diag_2025,
    }


def _guardar_svg(fig, ruta, fuente='', rect_top=0.92):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    if fuente:
        fig.text(0.01, 0.005, fuente, fontsize=8, color=GRIS)
        fig.tight_layout(rect=[0, 0.035, 1, rect_top])
    else:
        fig.tight_layout(rect=[0, 0, 1, rect_top])
    fig.savefig(ruta, format='svg', bbox_inches='tight', pad_inches=0.03)
    plt.close(fig)


def graficar_ritmo(ritmo, dir_salida):
    """Gráfico 1: ritmo horario de movimiento y flota aparcada (L-V vs sábado y domingo)."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.3), sharex=True)
    horas = ritmo['perfiles_abs15'].index

    series = [
        ('Laborable (L-V)', AZUL, '-', 'o'),
        ('Sábado', NARANJA, '--', 's'),
        ('Domingo', VERDE, '-.', '^'),
    ]
    for col, color, ls, mk in series:
        ax1.plot(horas, ritmo['perfiles_abs15'][col], label=col, color=color, linestyle=ls, marker=mk, markersize=4, linewidth=2)
        ax2.plot(horas, ritmo['perfiles_flota'][col], label=col, color=color, linestyle=ls, marker=mk, markersize=4, linewidth=2)

    ax1.set_title('Movimiento medio por estación cada 15 min')
    ax1.set_xlabel('Hora local (0-23 h)')
    ax1.set_ylabel('Cambio absoluto medio |Δ15 min| (bicis / estación)')
    ax1.set_xticks(range(0, 24, 3))
    ax1.set_ylim(0, 1.2)
    ax1.legend(frameon=False, loc='upper left')
    ax1.annotate('Punta 8 h\n(1,06)', xy=(8, ritmo['perfiles_abs15'].loc[8, 'Laborable (L-V)']),
                 xytext=(9.8, 1.08), arrowprops=dict(arrowstyle='->', color=AZUL, lw=1), fontsize=8.5, color=AZUL)

    ax2.set_title(f'Bicis aparcadas en {ritmo["n_estables"]} estaciones estables')
    ax2.set_xlabel('Hora local (0-23 h)')
    ax2.set_ylabel('Bicis disponibles totales (bicis)')
    ax2.set_xticks(range(0, 24, 3))
    ax2.legend(frameon=False, loc='lower left')

    fig.suptitle('Los laborables tienen tres picos (8 h, 14 h y 18-19 h); el fin de semana arranca tarde y mueve más de noche')
    _guardar_svg(fig, dir_salida / '01_ritmo_hora_dia.svg',
                 'Fuente: histórico Valenbisi (dic 2022 - sep 2025), excluidos festivos y estación de pruebas 299.')


def graficar_festivos(ritmo, dir_salida):
    """Gráfico 2: laborable común frente a festivo entre semana, sábado, domingo y Fallas."""
    fig, ax = plt.subplots(figsize=(9.8, 4.7))
    p = ritmo['perfiles_abs15']
    horas = p.index

    curvas = [
        ('Laborable (L-V)', AZUL, '-', 2.3, 'o'),
        ('Sábado', NARANJA, '--', 2.0, 's'),
        ('Domingo', VERDE, '-.', 2.0, '^'),
        ('Festivo (L-V)', MORADO, ':', 2.3, 'D'),
        ('Fallas 15-19 mar (L-V)', AMBAR, '-', 1.8, None),
    ]
    for col, color, ls, lw, mk in curvas:
        ax.plot(horas, p[col], label=col, color=color, linestyle=ls, linewidth=lw,
                marker=mk, markersize=4 if mk else 0)

    if pd.notna(p.loc[8, 'Festivo (L-V)']):
        ax.annotate('Sin pico de 8 h en festivo\n(0,24 frente a 1,06 bicis/15 min)',
                    xy=(8, p.loc[8, 'Festivo (L-V)']), xytext=(9.6, 0.11),
                    arrowprops=dict(arrowstyle='->', color=MORADO, lw=1.2),
                    fontsize=9, fontweight='bold', color=MORADO)

    ax.set_xlabel('Hora local (0-23 h)')
    ax.set_ylabel('Cambio absoluto medio |Δ15 min| (bicis / estación)')
    ax.set_xticks(range(0, 24, 2))
    ax.set_ylim(0, 1.18)
    ax.legend(frameon=False, loc='lower center', bbox_to_anchor=(0.5, 1.01), ncol=3, fontsize=9)
    fig.suptitle('En festivo entre semana desaparece la punta de las 8 h y el ritmo calca al del domingo')
    _guardar_svg(fig, dir_salida / '02_laborable_festivo_finde.svg',
                 'Fuente: histórico Valenbisi (dic 2022 - sep 2025). Festivos nacionales, CV y València ciudad en L-V.',
                 rect_top=0.86)


def _nombre_corto(st, direccion):
    clave = str(st)
    if clave in ABREVIATURAS_ESTACION:
        return f'{clave} · {ABREVIATURAS_ESTACION[clave]}'
    txt = str(direccion).split('(')[0].split(' - ')[0].strip()
    return f'{clave} · {txt}'


def graficar_estaciones(est_res, dir_salida):
    """Gráfico 3: estaciones que se llenan o vacían por la mañana y saturación en 0 o lleno."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6))
    occ_h = est_res['occ_h']
    tabla = est_res['tabla']

    # Selección de hasta 2 que se llenan, 2 que se vacían y 1 de mayor rotación sin duplicar
    estilos = [(NARANJA, '--', '^'), (AMBAR, '-.', 'v'), (AZUL, '-', 'o'), (CELESTE, '-', 's'), (VERDE, ':', 'D')]
    elegidas = []
    for grupo in (est_res['top_vacian'].index[:2], est_res['top_llenan'].index[:2], est_res['top_rotacion'].index):
        for st in grupo:
            if st not in elegidas and st in occ_h.columns and len(elegidas) < 5:
                elegidas.append(st)
    for st, (color, ls, mk) in zip(elegidas, estilos):
        lbl = _nombre_corto(st, tabla.loc[st, 'direccion'])
        ax1.plot(occ_h.index, occ_h[st] * 100, label=lbl, color=color, linestyle=ls, marker=mk, markersize=3.8, linewidth=2)

    ax1.set_title('Ocupación media en laborables (L-V)')
    ax1.set_xlabel('Hora local (0-23 h)')
    ax1.set_ylabel('Ocupación media (% de anclajes)')
    ax1.set_xticks(range(0, 24, 3))
    ax1.set_yticks([0, 20, 40, 60, 80, 100])
    ax1.set_ylim(0, 126)
    ax1.legend(frameon=False, loc='upper center', ncol=2, fontsize=8.2)

    # Panel derecho: top 5 vacías y top 4 llenas (barras horizontales comparando % tiempo en extremo)
    top_v = est_res['top_vacias_pct'].head(5)
    top_l = est_res['top_llenas_pct'].head(4)
    colores = [AZUL] * len(top_l) + [NARANJA] * len(top_v)
    etiquetas = ([_nombre_corto(i, r['direccion']) + ' (llena)' for i, r in top_l.iloc[::-1].iterrows()] +
                 [_nombre_corto(i, r['direccion']) + ' (0 bicis)' for i, r in top_v.iloc[::-1].iterrows()])
    valores = list(top_l['pct_llena'].iloc[::-1]) + list(top_v['pct_vacia'].iloc[::-1])

    y = np.arange(len(etiquetas))
    ax2.set_axisbelow(True)
    ax2.barh(y, valores, color=colores, height=0.68)
    ax2.set_yticks(y)
    ax2.set_yticklabels(etiquetas, fontsize=8.6)
    ax2.set_xlabel('Tiempo saturada en laborables (% de cuartos de hora)')
    ax2.set_title('Estaciones más veces vacías o llenas')
    ax2.set_xlim(0, max(valores, default=1.0) * 1.18 + 1.0)
    for yi, val in zip(y, valores):
        ax2.text(val + 0.5, yi, f'{val:.1f}%', va='center', fontsize=8.5, color=NEGRO)

    fig.suptitle('Las estaciones residenciales se vacían antes de las 10 h mientras centro, hospitales y UPV se llenan')
    _guardar_svg(fig, dir_salida / '03_estaciones_vaciado_llenado.svg',
                 'Fuente: histórico Valenbisi (dic 2022 - sep 2025), laborables no festivos (excluye estación de pruebas 299).')


def graficar_meteo(meteo_res, dir_salida):
    """Gráfico 4: asociación de lluvia y frío con la actividad comparando misma franja semanal."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.4))

    # Panel 1: Lluvia
    lluvia_items = list(meteo_res['lluvia'].items())
    lbls_l = [k.replace(' (', '\n(') for k, _ in lluvia_items]
    vals_l = [0.0 if np.isnan(v['cambio15_pct']) else v['cambio15_pct'] for _, v in lluvia_items]
    ns_l = [v['n'] for _, v in lluvia_items]
    x1 = np.arange(len(lbls_l))
    ax1.set_axisbelow(True)
    bars1 = ax1.bar(x1, vals_l, color=[CELESTE, AZUL, NEGRO], width=0.55)
    ax1.axhline(0, color=GRIS, linewidth=1)
    ax1.set_xticks(x1)
    ax1.set_xticklabels(lbls_l, fontsize=9)
    ax1.set_ylabel('Diferencia en |Δ15 min| frente a seco (%)')
    ax1.set_title('Movimiento con lluvia frente a 0 mm/h (misma franja)')
    ax1.set_ylim(min(min(vals_l) * 1.25, -5), max(max(vals_l) * 1.2, 5))
    for bar, val, n in zip(bars1, vals_l, ns_l):
        ax1.text(bar.get_x() + bar.get_width() / 2, val - 2.3, f'{val:+.1f}%\n(n={n:,})'.replace(',', '.'),
                 ha='center', va='top', fontsize=8.5, fontweight='bold', color=NEGRO)

    # Panel 2: Temperatura (seco, 07-22h)
    temp_items = [(k, v) for k, v in meteo_res['temp'].items() if 'Templado' not in k]
    lbls_t = [k.replace(' (', '\n(') for k, _ in temp_items]
    vals_t = [0.0 if np.isnan(v['cambio15_pct']) else v['cambio15_pct'] for _, v in temp_items]
    ns_t = [v['n'] for _, v in temp_items]
    x2 = np.arange(len(lbls_t))
    col_t = [AZUL, CELESTE, AMBAR, NARANJA]
    ax2.set_axisbelow(True)
    bars2 = ax2.bar(x2, vals_t, color=col_t, width=0.55)
    ax2.axhline(0, color=GRIS, linewidth=1)
    ax2.set_xticks(x2)
    ax2.set_xticklabels(lbls_t, fontsize=8.8)
    ax2.set_ylabel('Diferencia en |Δ15 min| frente a 15-25 °C (%)')
    ax2.set_title('Movimiento en horas secas 7-22 h frente a 15-25 °C')
    ax2.set_ylim(min(min(vals_t) * 1.28, -5), max(max(vals_t) * 1.2, 5))
    for bar, val, n in zip(bars2, vals_t, ns_t):
        ax2.text(bar.get_x() + bar.get_width() / 2, val - 1.5, f'{val:+.1f}%\n(n={n:,})'.replace(',', '.'),
                 ha='center', va='top', fontsize=8.2, fontweight='bold', color=NEGRO)

    ll05 = meteo_res['lluvia']['Lluvia >= 0,5 mm/h']
    fr10 = meteo_res['temp']['Frío (< 10 °C)']
    n_ll = f'{ll05["n"]:,}'.replace(',', '.')
    n_fr = f'{fr10["n"]:,}'.replace(',', '.')
    fig.suptitle(f'La lluvia (>=0,5 mm/h, n={n_ll}) se asocia con un {abs(ll05["cambio15_pct"]):.0f} % menos de uso '
                 f'y el frío (<10 °C, n={n_fr}) con un {abs(fr10["cambio15_pct"]):.0f} %',
                 fontsize=11.5)
    _guardar_svg(fig, dir_salida / '04_meteo_lluvia_frio.svg',
                 'Fuente: histórico Valenbisi y datos_ext/meteo.csv (Open-Meteo, dic 2022 - sep 2025). Emparejado por franja semanal (n = cuartos de hora).')


def graficar_estacionalidad(estac_res, ritmo_res, dir_salida):
    """Gráfico 5: serie mensual 2022-2025 (con tramos sin datos) y perfil horario de agosto."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.4), gridspec_kw={'width_ratios': [1.35, 1]})

    mensual = estac_res['mensual_lab']
    etiquetas = [p.strftime('%Y-%m') for p in mensual.index]
    x = np.arange(len(etiquetas))
    vals = mensual['mean'].to_numpy()
    colores = [NARANJA if p.month == 8 else AZUL for p in mensual.index]

    ax1.set_axisbelow(True)
    ax1.bar(x, np.nan_to_num(vals, nan=0.0), color=colores, width=0.72)
    for idx in range(len(mensual.index)):
        if np.isnan(vals[idx]):
            ax1.axvspan(idx - 0.45, idx + 0.45, color='#E5E7EB', alpha=0.85, zorder=0)
    ax1.annotate('Fuente congelada\nfeb-may 2024\n(sin datos)', xy=(15.5, 0.72), ha='center', fontsize=8.5, color=GRIS,
                 bbox=dict(boxstyle='round,pad=0.3', facecolor='white', edgecolor='#CCCCCC'))

    ticks = list(range(0, len(etiquetas), 4))
    ax1.set_xticks(ticks)
    ax1.set_xticklabels([etiquetas[i] for i in ticks], rotation=30, ha='right', fontsize=8.5)
    ax1.set_xlabel('Mes (dic 2022 - sep 2025)')
    ax1.set_ylabel('Cambio medio |Δ15 min| en L-V (bicis / estación)')
    ax1.set_title('Evolución mensual (agosto en naranja)')
    ax1.set_ylim(0, 0.9)

    p = ritmo_res['perfiles_abs15']
    ax2.plot(p.index, p['Resto año (L-V)'], label='Resto del año (L-V)', color=AZUL, linewidth=2.2, marker='o', markersize=3.8)
    ax2.plot(p.index, p['Agosto (L-V)'], label='Agosto (L-V)', color=NARANJA, linestyle='--', linewidth=2.2, marker='s', markersize=3.8)
    if pd.notna(p.loc[8, 'Agosto (L-V)']):
        ax2.annotate('Agosto 8 h: -36%', xy=(8, p.loc[8, 'Agosto (L-V)']), xytext=(10.5, 0.30),
                     arrowprops=dict(arrowstyle='->', color=NARANJA, lw=1.2), fontsize=9, fontweight='bold', color=NARANJA)
    ax2.set_title('Perfil horario en laborables: agosto vs resto')
    ax2.set_xlabel('Hora local (0-23 h)')
    ax2.set_ylabel('Cambio medio |Δ15 min| (bicis / estación)')
    ax2.set_xticks(range(0, 24, 3))
    ax2.set_ylim(0, 1.2)
    ax2.legend(frameon=False, loc='upper left')

    crec = estac_res['crecimiento_23_25_pct']
    titulo_crec = f' y la actividad sube un {crec:.0f} % de 2023 a 2025' if pd.notna(crec) else ''
    fig.suptitle(f'Agosto recorta el pico de las 8 h un 36 %{titulo_crec}')
    _guardar_svg(fig, dir_salida / '05_estacionalidad_agosto.svg',
                 'Fuente: histórico Valenbisi (dic 2022 - sep 2025), laborables no festivos. Ago 2024 solo conserva un 25 % de los tramos.')


def graficar_horizontes(hor_res, dir_salida):
    """Gráfico 6: cambio por horizonte, proporción sin cambio y error por hora (tres paneles sin doble eje)."""
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(14.4, 4.4))

    th = hor_res['tabla_h']
    ticks_h = [15, 30, 60, 120, 180, 360]

    ax1.plot(th.index, th['mae'], label='Error medio MAE', color=AZUL, marker='o', linewidth=2.2)
    ax1.plot(th.index, th['p90'], label='Percentil 90 de |Δ|', color=NARANJA, linestyle='--', marker='s', linewidth=2)
    ax1.set_xlabel('Horizonte (min)')
    ax1.set_ylabel('Cambio de bicicletas |Δ| (bicis / estación)')
    ax1.set_xticks(ticks_h)
    ax1.set_xticklabels(['15', '30', '60', '120', '180', '360'], fontsize=8.5)
    ax1.set_ylim(0, 11.2)
    ax1.set_title('Magnitud del cambio por horizonte')
    ax1.legend(frameon=False, loc='upper left', fontsize=8.5)

    ax2.plot(th.index, th['pct_0'], label='Sin cambio (Δ = 0)', color=VERDE, marker='^', linewidth=2.2)
    ax2.plot(th.index, th['pct_ge3'], label='Cambio >= 3 bicis', color=MORADO, linestyle='--', marker='D', linewidth=2)
    ax2.set_xlabel('Horizonte (min)')
    ax2.set_ylabel('Casos estación-momento (%)')
    ax2.set_xticks(ticks_h)
    ax2.set_xticklabels(['15', '30', '60', '120', '180', '360'], fontsize=8.5)
    ax2.set_ylim(0, 88)
    ax2.set_title('Frecuencia de estaciones inmóviles')
    ax2.legend(frameon=False, loc='upper right', fontsize=8.5)
    ax2.annotate('30 min: 51 % igual', xy=(30, th.loc[30, 'pct_0']), xytext=(85, 62),
                 arrowprops=dict(arrowstyle='->', color=VERDE, lw=1.1), fontsize=8.5, fontweight='bold', color=VERDE)

    mh = hor_res['mae_hora']
    ax3.plot(mh.index, mh['60 min · Laborable'], label='60 min · Laborable', color=NARANJA, linewidth=2.2, marker='o', markersize=3.5)
    ax3.plot(mh.index, mh['60 min · Fin de semana'], label='60 min · Finde', color=AMBAR, linestyle='--', linewidth=2)
    ax3.plot(mh.index, mh['30 min · Laborable'], label='30 min · Laborable', color=AZUL, linewidth=2.2, marker='s', markersize=3.5)
    ax3.plot(mh.index, mh['30 min · Fin de semana'], label='30 min · Finde', color=CELESTE, linestyle='--', linewidth=2)
    ax3.set_xlabel('Hora local (0-23 h)')
    ax3.set_ylabel('MAE de «igual que ahora» (bicis)')
    ax3.set_xticks(range(0, 24, 3))
    ax3.set_ylim(0, 3.25)
    ax3.set_title('Error de persistencia por hora')
    ax3.legend(frameon=False, loc='upper right', fontsize=8.2)

    fig.suptitle('A 30 min el 51 % de estaciones no cambia; a las 7-8 h el error de persistencia llega a 2,7 bicis en 60 min')
    _guardar_svg(fig, dir_salida / '06_cambio_estacion_horizontes.svg',
                 'Fuente: histórico Valenbisi (dic 2022 - sep 2025). MAE de «igual que ahora» sobre 20,6 millones de pares.')


def imprimir_resumen(huecos, ritmo, est_res, meteo_res, estac_res, hor_res, desde_cache, duracion):
    """Imprime todas las cifras verificadas para que el informe cite exactamente estos valores."""
    print(f'=== RESUMEN EXPLORACIÓN ({("caché" if desde_cache else "cálculo completo")} en {duracion:.2f}s) ===')
    print(f'Rango rejilla: {huecos["inicio"]} a {huecos["fin"]} | {huecos["n_estaciones_tot"]} estaciones '
          f'({huecos["n_estaciones_estables"]} estables >=95%, excluye prueba {ESTACION_PRUEBAS})')
    print(f'Cobertura: {huecos["n_validos"]:,} / {huecos["n_slots"]:,} cuartos de hora válidos ({huecos["cobertura_pct"]:.2f}%)')
    print(f'Días calendario: {huecos["n_dias"]} | vacíos completos: {huecos["dias_vacios"]} | parciales (<96): {huecos["dias_parciales"]}')
    print(f'Tramos vacíos >=2 días: {huecos["tramos_largos"]}')
    print(f'Slots con >98% estaciones sin cambio en 15 min: {huecos["slots_congelados_98"]} '
          f'(diurnos 7-22h: {huecos["slots_congelados_diurnos"]})')

    print('\n--- Cobertura mensual ---')
    for per, val in huecos['mensual'].items():
        print(f'  {per}: {val * 100:.1f}%')

    print('\n--- Ritmo por tipo de día (|Δ15 min| en bicis/estación) ---')
    for nombre, d in ritmo['resumen_dias'].items():
        print(f'  {nombre:22s}: media={d["abs15_medio"]:.3f} | 0h={d["abs15_0h"]:.3f} | 4h={d["abs15_4h"]:.3f} | '
              f'8h={d["abs15_8h"]:.3f} | 14h={d["abs15_14h"]:.3f} | 19h={d["abs15_19h"]:.3f} | slots={d["slots"]}')
    print(f'  Festivos L-V evaluados ({len(ritmo["dias_fest_lv"])}): {ritmo["dias_fest_lv"]}')
    flota = ritmo['perfiles_flota']
    print(f'  Flota aparcada (L-V, {ritmo["n_estables"]} estables): max={flota["Laborable (L-V)"].max():.0f} (4h), '
          f'min={flota["Laborable (L-V)"].min():.0f} (19h), caída punta={flota["Laborable (L-V)"].max() - flota["Laborable (L-V)"].min():.0f} bicis')

    print('\n--- Estaciones: llenado, vaciado y saturación (L-V) ---')
    print(f'  Saturación global ({len(est_res["tabla"])} estaciones reales, aforo min/med/max={est_res["tabla"]["anclajes"].min():.0f}/{est_res["tabla"]["anclajes"].median():.0f}/{est_res["tabla"]["anclajes"].max():.0f}): '
          f'{est_res["pct_zero_global"]:.2f}% vacías (0 bicis) | {est_res["pct_full_global"]:.2f}% llenas (>=aforo)')
    for mins, ps in est_res['persistencia_sat'].items():
        print(f'  Persistencia saturación a {mins} min: vacía->vacía {ps["sigue_vacia_pct"]:.1f}% | llena->llena {ps["sigue_llena_pct"]:.1f}%')
    for titulo, df_top in [
        ('Top llenan por la mañana (9-11h vs 2-4h)', est_res['top_llenan'].head(5)),
        ('Top vacían por la mañana (9-11h vs 2-4h)', est_res['top_vacian'].head(5)),
        ('Top % tiempo vacías (0 bicis)', est_res['top_vacias_pct'].head(5)),
        ('Top % tiempo llenas (>= aforo)', est_res['top_llenas_pct'].head(5)),
        ('Top rotación (|Δ15 min|)', est_res['top_rotacion'].head(5)),
    ]:
        print(f'  {titulo}:')
        for st, r in df_top.iterrows():
            print(f'    {st:>3s} ({r["direccion"]}): aforo={r["anclajes"]:.0f}, occ3h={r["occ_03h"]*100:.1f}%, '
                  f'occ10h={r["occ_10h"]*100:.1f}%, occ19h={r["occ_19h"]*100:.1f}%, '
                  f'delta={r["delta_manana"]*100:+.1f} pp, vacia={r["pct_vacia"]:.1f}%, llena={r["pct_llena"]:.1f}%, abs15={r["abs15_lv"]:.3f}')

    print('\n--- Meteorología (comparación misma franja semanal) ---')
    print(f'  Horas secas (0 mm/h): {meteo_res["pct_horas_secas"]:.1f}% | lluvia >=0,5 mm/h: {meteo_res["pct_lluvia_05"]:.2f}%')
    for lbl, r in meteo_res['lluvia'].items():
        print(f'  {lbl:26s}: n={r["n"]:5d} | abs15={r["abs15"]:.3f} vs {r["abs15_ref"]:.3f} ({r["cambio15_pct"]:+.1f}%) | '
              f'abs60={r["abs60"]:.3f} vs {r["abs60_ref"]:.3f} ({r["cambio60_pct"]:+.1f}%)')
    for lbl, r in meteo_res['temp'].items():
        print(f'  {lbl:22s}: n={r["n"]:5d} | abs15={r["abs15"]:.3f} vs {r["abs15_ref"]:.3f} ({r["cambio15_pct"]:+.1f}%)')
    fi = meteo_res['frio_invierno']
    print(f'  Control solo invierno (dic-feb, <10 °C vs >=15 °C): n={fi["n"]} | {fi["abs15"]:.3f} vs {fi["abs15_ref"]:.3f} ({fi["cambio15_pct"]:+.1f}%)')
    sg = meteo_res['sensibilidad_gmt1']
    print(f'  Sensibilidad GMT+1 verano: lluvia>=0,5 ({sg["lluvia_05"]["cambio15_pct"]:+.1f}%) | frío<10°C ({sg["frio_10"]["cambio15_pct"]:+.1f}%)')

    print('\n--- Estacionalidad y agosto ---')
    for yr, d in estac_res['anual'].items():
        print(f'  Año {yr}: abs15={d["abs15"]:.3f} | MAE30={d["mae30"]:.3f} | MAE60={d["mae60"]:.3f} | Sep 1-23={d["sep_1_23"]:.3f}')
    print(f'  Crecimiento 2023->2025 en |Δ15|: {estac_res["crecimiento_23_25_pct"]:+.1f}%')
    ag8 = ritmo['resumen_dias']['Agosto (L-V)']['abs15_8h']
    re8 = ritmo['resumen_dias']['Resto año (L-V)']['abs15_8h']
    print(f'  Agosto L-V: abs15={estac_res["agosto_abs15"]:.3f} vs resto año={estac_res["resto_abs15"]:.3f} '
          f'({(estac_res["agosto_abs15"]/estac_res["resto_abs15"]-1)*100:+.1f}%) | vs may-jun/sep-oct={estac_res["prim_otono_abs15"]:.3f} '
          f'({(estac_res["agosto_abs15"]/estac_res["prim_otono_abs15"]-1)*100:+.1f}%) | 8h: {ag8:.3f} vs {re8:.3f} ({(ag8/re8-1)*100:+.1f}%)')

    print('\n--- Horizontes y predictibilidad (30 y 60 min) ---')
    for mins, r in hor_res['tabla_h'].iterrows():
        print(f'  {mins:3d} min: n={int(r["n"]):,} | MAE={r["mae"]:.3f} | med={r["mediana"]:.1f} | p90={r["p90"]:.1f} | p95={r["p95"]:.1f} | '
              f'sin_cambio={r["pct_0"]:.1f}% | >=3={r["pct_ge3"]:.1f}% | >=5={r["pct_ge5"]:.1f}%')
    print('  Autocorrelación nivel estación:', {k: round(v, 4) for k, v in hor_res['autocorr'].items()})
    for mins, d in hor_res['diag_2025'].items():
        mh_col = f'{mins} min · Laborable'
        mh_fs = f'{mins} min · Fin de semana'
        print(f'  MAE persistencia {mins}m L-V: 4h={hor_res["mae_hora"].loc[4, mh_col]:.3f}, '
              f'8h={hor_res["mae_hora"].loc[8, mh_col]:.3f}, 14h={hor_res["mae_hora"].loc[14, mh_col]:.3f}, '
              f'19h={hor_res["mae_hora"].loc[19, mh_col]:.3f} | Finde 4h={hor_res["mae_hora"].loc[4, mh_fs]:.3f}, 19h={hor_res["mae_hora"].loc[19, mh_fs]:.3f}')
        print(f'  Prueba 2025 ({mins} min): corr(Δfut, Δpas15)={d["corr_pasado15"]:.3f} | '
              f'corr(Δfut, hab-ahora)={d["corr_reversion_hab"]:.3f} | corr(Δfut, Δhab)={d["corr_pendiente_hab"]:.3f}')
        for rlbl, rv in d['regimenes'].items():
            print(f'    {rlbl:22s}: igual={rv["mae_igual"]:.3f} | habitual={rv["mae_habitual"]:.3f}')


def main(carpeta, dir_salida=Path('docs/img'), ruta_meteo=Path('datos_ext/meteo.csv'),
         cache_rejilla=Path('.tmp/rejilla.parquet'), cache_estaciones=Path('.tmp/estaciones.parquet'),
         recalcular=False):
    t0 = time.perf_counter()
    configurar_estilo()

    t, est, desde_cache = obtener_datos(carpeta, cache_rejilla=cache_rejilla,
                                        cache_estaciones=cache_estaciones, recalcular=recalcular)
    meteo = cargar_meteo(ruta_meteo)
    t_real, aforo, direcciones = filtrar_estaciones_reales(t, est)

    huecos = analizar_huecos(t)
    ritmo = analizar_ritmo(t_real)
    est_res = analizar_estaciones(t_real, aforo, direcciones)
    meteo_res = analizar_meteo(t_real, meteo)
    estac_res = analizar_estacionalidad(t_real)
    hor_res = analizar_horizontes(t_real)

    graficar_ritmo(ritmo, dir_salida)
    graficar_festivos(ritmo, dir_salida)
    graficar_estaciones(est_res, dir_salida)
    graficar_meteo(meteo_res, dir_salida)
    graficar_estacionalidad(estac_res, ritmo, dir_salida)
    graficar_horizontes(hor_res, dir_salida)

    duracion = time.perf_counter() - t0
    imprimir_resumen(huecos, ritmo, est_res, meteo_res, estac_res, hor_res, desde_cache, duracion)
    return {
        'huecos': huecos,
        'ritmo': ritmo,
        'estaciones': est_res,
        'meteo': meteo_res,
        'estacionalidad': estac_res,
        'horizontes': hor_res,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Exploración del histórico de Valenbisi.')
    parser.add_argument('carpeta', type=Path, help='Carpeta raíz del histórico (contiene valenbici/)')
    parser.add_argument('--recalcular', action='store_true', help='Ignora la caché .tmp/rejilla.parquet')
    args = parser.parse_args()
    main(args.carpeta, recalcular=args.recalcular)
