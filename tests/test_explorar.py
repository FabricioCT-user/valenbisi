import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import explorar as exp  # noqa: E402


def _crear_meteo_sintetica(ruta, inicio, fin):
    horas = pd.date_range(inicio, fin, freq='1h')
    df = pd.DataFrame({
        'time': horas.strftime('%Y-%m-%dT%H:%M'),
        'temperature_2m (°C)': np.where(horas.hour.isin([8, 9]), 8.0, 20.0),
        'precipitation (mm)': np.where((horas.day == 2) & (horas.hour == 10), 1.0, 0.0),
        'wind_speed_10m (km/h)': 10.0,
    })
    with open(ruta, 'w', encoding='utf-8') as f:
        f.write('latitude,longitude,elevation,utc_offset_seconds,timezone,timezone_abbreviation\n')
        f.write('39.47,-0.37,23.0,3600,Europe/Madrid,GMT+1\n\n')
    df.to_csv(ruta, mode='a', index=False)


class Explorar(unittest.TestCase):
    def test_huecos_detecta_tramo_vacio(self):
        idx = pd.date_range('2024-01-01', '2024-01-05 23:45', freq='15min')
        t = pd.DataFrame({'1': 10.0, '2': 5.0}, index=idx)
        t.loc['2024-01-02':'2024-01-04'] = np.nan
        res = exp.analizar_huecos(t)
        self.assertEqual(res['dias_vacios'], 3)
        self.assertEqual(res['tramos_largos'], [('2024-01-02', '2024-01-04', 3)])

    def test_estaciones_vaciado_y_llenado(self):
        idx = pd.date_range('2024-01-08', '2024-01-09 23:45', freq='15min')
        t = pd.DataFrame(index=idx, dtype=float)
        # Estación 1: llena de madrugada (20), vacía a media mañana (0)
        t['1'] = np.where(idx.hour.isin([2, 3, 4]), 20.0, np.where(idx.hour.isin([9, 10, 11]), 0.0, 10.0))
        # Estación 2: vacía de madrugada (0), llena a media mañana (20)
        t['2'] = np.where(idx.hour.isin([2, 3, 4]), 0.0, np.where(idx.hour.isin([9, 10, 11]), 20.0, 10.0))
        aforo = pd.Series({'1': 20.0, '2': 20.0})
        dirs = pd.Series({'1': 'Residencial', '2': 'Centro'})
        res = exp.analizar_estaciones(t, aforo, dirs)
        self.assertEqual(res['top_llenan'].index[0], '2')
        self.assertEqual(res['top_vacian'].index[0], '1')
        self.assertAlmostEqual(res['top_llenan'].loc['2', 'delta_manana'], 1.0)
        self.assertAlmostEqual(res['top_vacian'].loc['1', 'delta_manana'], -1.0)

    def test_meteo_compara_misma_franja(self):
        # Dos lunes seguidos a las 10:00 (misma franja) + un domingo de madrugada sin movimiento
        idx = pd.date_range('2024-01-07 00:00', '2024-01-15 23:45', freq='15min')
        t = pd.DataFrame({'1': 10.0, '2': 10.0}, index=idx)
        # Lunes 8 (seco): cambia 4 bicis cada 15 min a las 10:00-10:45
        for i, m in enumerate([0, 15, 30, 45]):
            t.loc[f'2024-01-08 10:{m:02d}', '1'] = 10.0 + (4.0 if i % 2 == 1 else 0.0)
        # Lunes 15 (lluvia 1 mm): cambia 1 bici cada 15 min a las 10:00-10:45
        for i, m in enumerate([0, 15, 30, 45]):
            t.loc[f'2024-01-15 10:{m:02d}', '1'] = 10.0 + (1.0 if i % 2 == 1 else 0.0)

        horas = pd.date_range('2024-01-07 00:00', '2024-01-15 23:00', freq='1h')
        meteo = pd.DataFrame({
            'temperature_2m (°C)': 20.0,
            'precipitation (mm)': np.where((horas >= '2024-01-15 10:00') & (horas <= '2024-01-15 10:00'), 1.0, 0.0),
            'wind_speed_10m (km/h)': 5.0,
        }, index=horas)
        res = exp.analizar_meteo(t, meteo)
        # En 10:00-10:30 la transición a 10:45 también entra, media seco=4.0 -> 2.0, lluvia=1.0 -> 0.5 (-75%)
        ll = res['lluvia']['Lluvia >= 0,5 mm/h']
        self.assertGreater(ll['n'], 0)
        self.assertLess(ll['cambio15_pct'], -50.0)

    def test_pipeline_completo_y_cache(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            carpeta = tmp / 'hist'
            sub = carpeta / 'valenbici' / 'year=2024' / 'month=12'
            sub.mkdir(parents=True)

            # Tres semanas cubriendo antes y después de CORTE (2025-01-01)
            momentos = pd.date_range('2024-12-20 00:00', '2025-01-05 23:45', freq='15min')
            filas = []
            for st, amp, aforo, addr in [('1', 6, 20, 'Centro'), ('2', 4, 20, 'Barrio'), ('299', 0, 2, 'Pruebas')]:
                vals = (10 + amp * np.sin(2 * np.pi * momentos.hour / 24)).round().astype(int)
                if st == '299':
                    vals = np.full(len(momentos), 2)
                filas.append(pd.DataFrame({
                    'snapshot_datetime': momentos,
                    'station_updated_at': momentos,
                    'station_number': st,
                    'available_bikes': vals,
                    'total_docks': aforo,
                    'address': addr,
                }))
            pd.concat(filas, ignore_index=True).to_parquet(sub / 'valenbici_2024-12-20.parquet', index=False)

            ruta_meteo = tmp / 'meteo.csv'
            _crear_meteo_sintetica(ruta_meteo, '2024-12-20 00:00', '2025-01-05 23:00')

            cache_r = tmp / 'rejilla.parquet'
            cache_e = tmp / 'estaciones.parquet'
            dir_img = tmp / 'img'

            exp.main(carpeta, dir_salida=dir_img, ruta_meteo=ruta_meteo,
                     cache_rejilla=cache_r, cache_estaciones=cache_e)

            self.assertTrue(cache_r.exists())
            self.assertTrue(cache_e.exists())
            svgs = sorted(dir_img.glob('*.svg'))
            self.assertEqual(len(svgs), 6)
            for s in svgs:
                contenido = s.read_text(encoding='utf-8')
                self.assertIn('<svg', contenido)

            # Segunda llamada debe leer desde caché incluso sin releer parquets
            _, _, desde_cache = exp.obtener_datos(carpeta, cache_rejilla=cache_r, cache_estaciones=cache_e)
            self.assertTrue(desde_cache)


if __name__ == '__main__':
    unittest.main()
