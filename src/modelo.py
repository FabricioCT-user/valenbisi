#!/usr/bin/env python3
"""Modelo Valenbisi con validación temporal 2023-24 y evaluación final 2025.

Uso: modelo.py historico [historico/]
     modelo.py validar [historico/]
     modelo.py evaluar [historico/]
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
try:
    from .referencias import HORIZONTES, cargar, error, ejemplos, franja, rejilla
except ImportError:  # ejecución directa: python src/modelo.py
    from referencias import HORIZONTES, cargar, error, ejemplos, franja, rejilla

GRUPOS = ('vecinas', 'tendencia', 'calendario', 'meteo')
SEMILLA = 17
NUM_ROUNDS = 120
ROUNDS_CANDIDATE = 60
CADA = 16

# Festivos nacionales, autonómicos y locales de València (incluye festivos
# trasladados cuando se celebran entre semana).
FESTIVOS = {
    '2022-12-06', '2022-12-08', '2022-12-26',
    '2023-01-01', '2023-01-06', '2023-01-22', '2023-03-19', '2023-04-07', '2023-04-10', '2023-04-17', '2023-05-01',
    '2023-06-24', '2023-08-15', '2023-10-09', '2023-10-12', '2023-11-01',
    '2023-12-06', '2023-12-08', '2023-12-25',
    '2024-01-01', '2024-01-06', '2024-01-22', '2024-03-19', '2024-03-29', '2024-04-01', '2024-04-08',
    '2024-05-01', '2024-06-24', '2024-08-15', '2024-10-09', '2024-10-12',
    '2024-11-01', '2024-12-06', '2024-12-08', '2024-12-25',
    '2025-01-01', '2025-01-06', '2025-01-22', '2025-03-19', '2025-04-18', '2025-04-21', '2025-04-28',
    '2025-05-01', '2025-06-24', '2025-08-15', '2025-10-09', '2025-10-12',
    '2025-11-01', '2025-12-06', '2025-12-08', '2025-12-25',
}


def cargar_meteo(ruta):
    m = pd.read_csv(ruta, skiprows=2, parse_dates=['time'])
    m = m.set_index('time').sort_index()
    m.columns = ['temperatura', 'precipitacion', 'viento']
    # La hora observada solo se une al momento actual. No se usa el tiempo
    # meteorológico de la hora objetivo: el CSV contiene observaciones, no una previsión.
    return m


def calendario(indice):
    dia = indice.day_of_week.to_numpy()
    minuto = indice.hour.to_numpy() * 60 + indice.minute.to_numpy()
    fecha = indice.strftime('%Y-%m-%d')
    return pd.DataFrame({
        'hora_sin': np.sin(2 * np.pi * minuto / 1440),
        'hora_cos': np.cos(2 * np.pi * minuto / 1440),
        'semana_sin': np.sin(2 * np.pi * dia / 7),
        'semana_cos': np.cos(2 * np.pi * dia / 7),
        'festivo': np.isin(fecha, list(FESTIVOS)).astype('float32'),
    }, index=indice)


def vecinas_cercanas(estaciones, ruta):
    coords = pd.read_csv(ruta).set_index('estacion')[['lat', 'lon']]
    coords.index = coords.index.map(str)
    coords = coords.reindex(estaciones.astype(str))
    rad = np.radians(coords.to_numpy(dtype=float))
    # Distancia de círculo máximo, suficiente para ordenar estaciones de la ciudad.
    dif_lat = rad[:, None, 0] - rad[None, :, 0]
    dif_lon = rad[:, None, 1] - rad[None, :, 1]
    a = np.sin(dif_lat / 2) ** 2 + np.cos(rad[:, None, 0]) * np.cos(rad[None, :, 0]) * np.sin(dif_lon / 2) ** 2
    km = 6371 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
    np.fill_diagonal(km, np.inf)
    return {i: np.argsort(km[i])[:5] for i in range(len(estaciones))}


def valores_vecinas(t, vecinas):
    valores = t.to_numpy()
    vec = np.full(valores.shape, np.nan, dtype='float32')
    for col, cercanas in (vecinas or {}).items():
        vec[:, col] = np.nanmedian(valores[:, cercanas], axis=1)
    return pd.DataFrame(vec, index=t.index, columns=t.columns)


def caracteristicas(t, media, pasos, aforo, meteo, vecinas=None, grupos=GRUPOS, cada=1,
                    vec_t=None):
    """Construye rasgos usando datos disponibles como máximo en el momento t."""
    x = ejemplos(t, media, pasos, aforo, cada=cada)
    momentos = t.index[::cada]
    n = len(t.columns)
    estaciones = t.columns
    extras = {}
    if 'tendencia' in grupos:
        for lag in (1, 2, 4):
            v = t - t.shift(lag)
            extras[f'tendencia_{lag}'] = v.to_numpy()[::cada].ravel()
        extras['aceleracion'] = (t - 2 * t.shift(1) + t.shift(2)).to_numpy()[::cada].ravel()
    if 'vecinas' in grupos:
        vec = (vec_t.reindex(t.index).to_numpy() if vec_t is not None
               else valores_vecinas(t, vecinas).to_numpy())
        extras['vecinas_ahora'] = vec[::cada].ravel()
        extras['vecinas_cambio'] = (vec - np.vstack([np.full((1, vec.shape[1]), np.nan), vec[:-1]]))[::cada].ravel()
    if 'calendario' in grupos:
        c = calendario(momentos)
        for nombre in c:
            extras[nombre] = np.repeat(c[nombre].to_numpy(), n)
    if 'meteo' in grupos:
        w = meteo.reindex(momentos, method='ffill', tolerance=pd.Timedelta('60min'))
        for nombre in w:
            extras[nombre] = np.repeat(w[nombre].to_numpy(), n)
    indices = x.index.to_numpy()
    for nombre, valores in extras.items():
        x[nombre] = np.asarray(valores)[indices]
    return x.dropna(subset=['ahora', 'futuro', 'habitual'])


def nombres(grupos):
    base = ['ahora', 'hace15', 'hace30', 'hace60', 'habitual', 'habitual_ahora',
            'cuarto', 'dia', 'mes', 'estacion', 'anclajes']
    por_grupo = {
        'vecinas': ('vecinas_ahora', 'vecinas_cambio'),
        'tendencia': ('tendencia_1', 'tendencia_2', 'tendencia_4', 'aceleracion'),
        'calendario': ('hora_sin', 'hora_cos', 'semana_sin', 'semana_cos', 'festivo'),
        'meteo': ('temperatura', 'precipitacion', 'viento'),
    }
    return base + [c for g in grupos for c in por_grupo[g]]


def entrenar(a, columnas, objetivo='futuro', rounds=NUM_ROUNDS):
    import lightgbm as lgb
    modelo = lgb.train({'objective': 'regression_l1', 'learning_rate': .05,
                        'num_leaves': 63, 'min_data_in_leaf': 150,
                        'verbosity': -1, 'seed': SEMILLA, 'num_threads': 4},
                       lgb.Dataset(a[columnas], a[objetivo] - a['ahora']),
                       num_boost_round=rounds)
    return modelo


def predecir(modelo, b, columnas):
    return np.clip(b['ahora'].to_numpy() + modelo.predict(b[columnas]), 0, None)


def ece(y, p):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    total = 0.
    for i in range(10):
        mask = (p >= i / 10) & (p < (i + 1) / 10 if i < 9 else p <= 1)
        if mask.any():
            total += mask.mean() * abs(y[mask].mean() - p[mask].mean())
    return float(total)


def grupo_bicis(valor):
    valor = np.asarray(valor)
    return np.select([valor <= 0, valor == 1, valor == 2, valor <= 5],
                     ['0', '1', '2', '3-5'], default='6+')


def frecuencia_historica(a, b, hueco=False):
    """P(evento | grupo de bicis actuales, hora), estimada en entrenamiento."""
    evento = (a.anclajes - a.futuro >= 1 if hueco else a.futuro >= 1).astype(float)
    tabla = pd.DataFrame({'grupo': grupo_bicis(a.ahora), 'hora': a.cuarto // 4,
                          'evento': evento})
    freq = tabla.groupby(['grupo', 'hora'], observed=True).evento.mean()
    global_ = tabla.evento.mean()
    claves = pd.MultiIndex.from_arrays([grupo_bicis(b.ahora), b.cuarto // 4])
    return freq.reindex(claves).fillna(global_).to_numpy()


def calibrador(cal_b, cal_pred, eval_b, eval_pred, hueco=False):
    cap_cal = cal_b.anclajes.to_numpy()
    cap_eval = eval_b.anclajes.to_numpy()
    score_cal = cap_cal - cal_pred if hueco else cal_pred
    score_eval = cap_eval - eval_pred if hueco else eval_pred
    y = (cap_cal - cal_b.futuro.to_numpy() >= 1 if hueco else
         cal_b.futuro.to_numpy() >= 1).astype('int8')
    xs, ys = isotonia(score_cal, y)
    y_eval = (cap_eval - eval_b.futuro.to_numpy() >= 1 if hueco else
              eval_b.futuro.to_numpy() >= 1).astype('int8')
    return y_eval, np.interp(score_eval, xs, ys, left=ys[0], right=ys[-1])


def isotonia(x, y, grupos=200):
    """Ajuste isotónico PAVA en grupos equipoblados, sin dependencias opcionales."""
    orden = np.argsort(x)
    trozos = np.array_split(orden, min(grupos, len(orden)))
    bloques = []
    for trozo in trozos:
        sx = float(np.mean(x[trozo]))
        sy = float(np.mean(y[trozo]))
        peso = len(trozo)
        bloques.append([sx, sy, peso])
        while len(bloques) > 1 and bloques[-2][1] > bloques[-1][1]:
            b = bloques.pop()
            a = bloques.pop()
            peso = a[2] + b[2]
            bloques.append([(a[0] * a[2] + b[0] * b[2]) / peso,
                            (a[1] * a[2] + b[1] * b[2]) / peso, peso])
    return np.array([b[0] for b in bloques]), np.array([b[1] for b in bloques])


def preparar(carpeta):
    d = cargar(carpeta)
    aforo = d.groupby('station_number')['total_docks'].max().astype('float32')
    t = rejilla(d)
    meteo = cargar_meteo(Path(__file__).resolve().parents[1] / 'datos_ext' / 'meteo.csv')
    vecinas = vecinas_cercanas(t.columns, Path(__file__).resolve().parents[1] / 'datos_ext' / 'estaciones.csv')
    print(f'Datos: {t.shape[1]} estaciones; {t.index.min():%Y-%m-%d} a {t.index.max():%Y-%m-%d}; '
          f'{t.notna().any(axis=1).mean():.1%} de cuartos con datos')
    vec_t = valores_vecinas(t, vecinas)
    return d, t, aforo, meteo, vec_t


def validar(carpeta):
    _, t, aforo, meteo, vec_t = preparar(carpeta)
    limites = (pd.Timestamp('2023-01-01'), pd.Timestamp('2024-01-01'), pd.Timestamp('2025-01-01'))
    seleccionadas = set()
    rondas = {ROUNDS_CANDIDATE: [], NUM_ROUNDS: []}
    for minutos, pasos in HORIZONTES.items():
        print(f'Validación temporal {minutos} min (entrena antes de cada bloque; 2023 y 2024)')
        resultados = {g: [] for g in ('base',) + GRUPOS + ('todos',)}
        for ini, fin in zip(limites[:-1], limites[1:]):
            train_t = t[t.index < ini - pasos * pd.Timedelta('15min')]
            val_t = t[(t.index >= ini) & (t.index < fin)]
            if len(train_t) == 0 or len(val_t) == 0:
                continue
            media = train_t.groupby(franja(train_t.index)).mean()
            a = caracteristicas(train_t, media, pasos, aforo, meteo, cada=CADA,
                                vec_t=vec_t.reindex(train_t.index))
            b = caracteristicas(val_t, media, pasos, aforo, meteo, cada=4,
                                vec_t=vec_t.reindex(val_t.index))
            for grupo in resultados:
                gs = () if grupo == 'base' else (GRUPOS if grupo == 'todos' else (grupo,))
                cols = nombres(gs)
                modelo = entrenar(a, cols, rounds=ROUNDS_CANDIDATE)
                resultados[grupo].append(error(b.futuro, predecir(modelo, b, cols)))
            cols_todos = nombres(GRUPOS)
            modelo_largo = entrenar(a, cols_todos, rounds=NUM_ROUNDS)
            rondas[ROUNDS_CANDIDATE].append(resultados['todos'][-1])
            rondas[NUM_ROUNDS].append(error(b.futuro, predecir(modelo_largo, b, cols_todos)))
        for grupo, vals in resultados.items():
            print(f'  {grupo}: MAE medio de bloques {np.mean(vals):.4f}; bloques={len(vals)}; por bloque='
                  + ','.join(f'{v:.4f}' for v in vals))
        ganan = [g for g in GRUPOS if np.mean(resultados[g]) < np.mean(resultados['base'])]
        seleccionadas.update(ganan)
        print(f'  grupos seleccionados para {minutos} min: {", ".join(ganan) if ganan else "ninguno"}')
    for rounds, vals in rondas.items():
        print(f'  rondas {rounds}: MAE medio de validación {np.mean(vals):.4f}')
    rondas_elegidas = min(rondas, key=lambda r: np.mean(rondas[r]))
    print(f'Configuración elegida en 2023-24: {rondas_elegidas} rondas')
    grupos_elegidos = tuple(g for g in GRUPOS if g in seleccionadas)
    pesos = {}
    for minutos, pasos in HORIZONTES.items():
        errores = {w: [] for w in (0., .25, .5, .75, 1.)}
        for ini, fin in zip(limites[:-1], limites[1:]):
            train_t = t[t.index < ini - pasos * pd.Timedelta('15min')]
            val_t = t[(t.index >= ini) & (t.index < fin)]
            media = train_t.groupby(franja(train_t.index)).mean()
            a = caracteristicas(train_t, media, pasos, aforo, meteo, grupos=grupos_elegidos,
                                cada=CADA, vec_t=vec_t.reindex(train_t.index))
            b = caracteristicas(val_t, media, pasos, aforo, meteo, grupos=grupos_elegidos,
                                cada=4, vec_t=vec_t.reindex(val_t.index))
            cols = nombres(grupos_elegidos)
            modelo = entrenar(a, cols, rounds=rondas_elegidas)
            pred_modelo = predecir(modelo, b, cols)
            ref_a = ejemplos(train_t, media, pasos, aforo, cada=CADA)
            ref_b = ejemplos(val_t, media, pasos, aforo, cada=4)
            ref_cols = ['ahora', 'hace15', 'hace30', 'hace60', 'habitual', 'habitual_ahora',
                        'cuarto', 'dia', 'mes', 'estacion', 'anclajes']
            ref = entrenar_referencia(ref_a, ref_cols)
            pred_ref = pd.Series(np.clip(ref_b.ahora + ref.predict(ref_b[ref_cols]), 0, None),
                                 index=ref_b.index).reindex(b.index).to_numpy()
            for w in errores:
                errores[w].append(error(b.futuro, (1 - w) * pred_ref + w * pred_modelo))
        pesos[minutos] = min(errores, key=lambda w: np.mean(errores[w]))
        print(f'  mezcla {minutos} min (peso modelo nuevo): '
              + ', '.join(f'{w:.2f}→{np.mean(v):.4f}' for w, v in errores.items())
              + f'; elegido={pesos[minutos]:.2f}')
    return grupos_elegidos, rondas_elegidas, pesos


def entrenar_referencia(a, columnas):
    import lightgbm as lgb
    return lgb.train({'objective': 'mae', 'learning_rate': .05, 'num_leaves': 127,
                      'min_data_in_leaf': 200, 'verbosity': -1, 'seed': 1,
                      'num_threads': 4},
                     lgb.Dataset(a[columnas], a.futuro - a.ahora), num_boost_round=300)


def informe(carpeta, grupos, rounds, pesos):
    _, t, aforo, meteo, vec_t = preparar(carpeta)
    actividad_t = t[t.index < '2025-01-01']
    for minutos, pasos in HORIZONTES.items():
        train_t = t[t.index < pd.Timestamp('2025-01-01') - pasos * pd.Timedelta('15min')]
        test_t = t[t.index >= '2025-01-01']
        media = train_t.groupby(franja(train_t.index)).mean()
        a = caracteristicas(train_t, media, pasos, aforo, meteo, grupos=grupos, cada=CADA,
                            vec_t=vec_t.reindex(train_t.index))
        b = caracteristicas(test_t, media, pasos, aforo, meteo, grupos=grupos, cada=4,
                            vec_t=vec_t.reindex(test_t.index))
        cols = nombres(grupos)
        model = entrenar(a, cols, rounds=rounds)
        previsto = predecir(model, b, cols)
        # Contraste directo con el regresor residual de referencias.py, usando
        # las mismas observaciones horarias que el modelo nuevo.
        ref_a = ejemplos(train_t, media, pasos, aforo, cada=CADA)
        ref_b = ejemplos(test_t, media, pasos, aforo, cada=4)
        ref_cols = ['ahora', 'hace15', 'hace30', 'hace60', 'habitual', 'habitual_ahora',
                    'cuarto', 'dia', 'mes', 'estacion', 'anclajes']
        ref_model = entrenar_referencia(ref_a, ref_cols)
        ref_pred = pd.Series(np.clip(ref_b.ahora + ref_model.predict(ref_b[ref_cols]), 0, None),
                             index=ref_b.index).reindex(b.index).to_numpy()
        pred_rasgos = previsto
        previsto = (1 - pesos[minutos]) * ref_pred + pesos[minutos] * pred_rasgos
        # La web dispone de la foto actual, pero no de los lags de 15 a 60 min.
        web_cols = [c for c in cols if c not in ('hace15', 'hace30', 'hace60', 'tendencia_1',
                                                  'tendencia_2', 'tendencia_4', 'aceleracion',
                                                  'vecinas_cambio')]
        web_model = entrenar(a, web_cols, rounds=rounds)
        web_previsto = predecir(web_model, b, web_cols)
        print(f'\n{minutos} min, prueba 2025 (muestreo cada hora): casos={len(b):,}; '
              f'MAE igual-ahora={error(b.futuro,b.ahora):.4f}; MAE habitual={error(b.futuro,b.habitual):.4f}; '
              f'MAE referencias.py={error(b.futuro,ref_pred):.4f}; MAE modelo={error(b.futuro,previsto):.4f}; '
              f'MAE web-solo-ahora={error(b.futuro,web_previsto):.4f}')
        for nombre, mascara in [('madrugada', b.cuarto < 24), ('mañana', (b.cuarto >= 24) & (b.cuarto < 48)),
                                 ('tarde', (b.cuarto >= 48) & (b.cuarto < 72)), ('noche', b.cuarto >= 72)]:
            if mascara.any():
                print(f'  franja {nombre}: casos={mascara.sum():,}; MAE ahora={error(b.futuro[mascara],b.ahora[mascara]):.4f}; '
                      f'MAE modelo={error(b.futuro[mascara],previsto[mascara]):.4f}')
        actividad = actividad_t.diff().abs().mean().rank(pct=True)
        tipo_estacion = np.select([actividad.to_numpy() <= 1 / 3, actividad.to_numpy() <= 2 / 3],
                                  ['poca actividad', 'actividad media'], default='mucha actividad')
        tipos = pd.Series(tipo_estacion, index=np.arange(len(tipo_estacion)))
        tipo_fila = tipos.reindex(b.estacion.astype(int).to_numpy()).to_numpy()
        for tipo in ('poca actividad', 'actividad media', 'mucha actividad'):
            mask = tipo_fila == tipo
            if mask.any():
                print(f'  tipo estación {tipo}: casos={mask.sum():,}; MAE ahora={error(b.futuro[mask],b.ahora[mask]):.4f}; '
                      f'MAE modelo={error(b.futuro[mask],previsto[mask]):.4f}')
        # Calibradores temporales: modelo de calibración entrenado hasta 2023,
        # calibración sobre 2024 y evaluación final sobre 2025.
        cal_train = t[t.index < pd.Timestamp('2024-01-01') - pasos * pd.Timedelta('15min')]
        cal_t = t[(t.index >= '2024-01-01') & (t.index < '2025-01-01')]
        cal_media = cal_train.groupby(franja(cal_train.index)).mean()
        cal_a = caracteristicas(cal_train, cal_media, pasos, aforo, meteo, grupos=grupos, cada=CADA,
                                vec_t=vec_t.reindex(cal_train.index))
        cal_b = caracteristicas(cal_t, cal_media, pasos, aforo, meteo, grupos=grupos, cada=4,
                                vec_t=vec_t.reindex(cal_t.index))
        cal_model = entrenar(cal_a, cols, rounds=rounds)
        cal_forecast = predecir(cal_model, cal_b, cols)
        cal_web_model = entrenar(cal_a, web_cols, rounds=rounds)
        cal_web_forecast = predecir(cal_web_model, cal_b, web_cols)
        dock = b.anclajes.to_numpy()
        for evento, hueco in (('bicis', False), ('huecos', True)):
            y, p_model = calibrador(cal_b, cal_forecast, b, pred_rasgos, hueco)
            _, p_web = calibrador(cal_b, cal_web_forecast, b, web_previsto, hueco)
            actual = dock - b.ahora.to_numpy() if hueco else b.ahora.to_numpy()
            p_now = (actual >= 1).astype(float)
            p_hist = frecuencia_historica(a, b, hueco)
            print(f'  P({evento}>=1): Brier igual-ahora={np.mean((p_now-y)**2):.4f}; '
                  f'frecuencia histórica={np.mean((p_hist-y)**2):.4f}; '
                  f'modelo calibrado={np.mean((p_model-y)**2):.4f} (ECE={ece(y,p_model):.4f}); '
                  f'web calibrado={np.mean((p_web-y)**2):.4f} (ECE={ece(y,p_web):.4f}); '
                  f'prob media={p_model.mean():.4f}; frecuencia real={y.mean():.4f}')


def main(argv):
    if len(argv) < 2 or argv[1] not in ('historico', 'validar', 'evaluar'):
        raise SystemExit('uso: modelo.py {historico|validar|evaluar} [carpeta_historico]')
    modo = argv[1]
    carpeta = Path(argv[2]) if len(argv) > 2 else Path('historico')
    grupos, rounds, pesos = GRUPOS, NUM_ROUNDS, {m: 1. for m in HORIZONTES}
    if modo in ('historico', 'validar'):
        grupos, rounds, pesos = validar(carpeta)
    elif modo == 'evaluar':
        grupos, rounds, pesos = validar(carpeta)
    if modo in ('historico', 'evaluar'):
        informe(carpeta, grupos, rounds, pesos)


if __name__ == '__main__':
    main(sys.argv)
