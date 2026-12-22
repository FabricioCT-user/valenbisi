import unittest

import numpy as np
import pandas as pd

from src.modelo import caracteristicas, calendario, franja, isotonia, nombres


class ModeloTest(unittest.TestCase):
    def test_rasgos_no_cambian_al_alterar_una_observacion_futura(self):
        indice = pd.date_range('2024-02-01', periods=16, freq='15min')
        t = pd.DataFrame({i: np.arange(16, dtype=float) + i for i in range(5)}, index=indice)
        media = t.groupby(franja(t.index)).mean()
        meteo = pd.DataFrame({'temperatura': 12., 'precipitacion': 0., 'viento': 5.}, index=indice)
        vecinos = {i: [j for j in range(5) if i != j] for i in range(5)}
        x1 = caracteristicas(t, media, 2, pd.Series(20., index=t.columns), meteo, vecinos, cada=1)
        alterado = t.copy()
        alterado.iloc[7, 0] += 1000
        x2 = caracteristicas(alterado, media, 2, pd.Series(20., index=t.columns), meteo, vecinos, cada=1)
        # La fila plana 25 es el mismo (momento 5, estación 0); el objetivo
        # apunta al momento 7, pero los rasgos solo pueden usar hasta el 5.
        fila = 25
        cols = nombres(('vecinas', 'tendencia', 'calendario', 'meteo'))
        np.testing.assert_allclose(x1.loc[fila, cols], x2.loc[fila, cols], equal_nan=True)
        self.assertNotEqual(x1.loc[fila, 'futuro'], x2.loc[fila, 'futuro'])
        meteo_futuro = meteo.copy()
        meteo_futuro.iloc[7, 0] = 99
        x3 = caracteristicas(t, media, 2, pd.Series(20., index=t.columns), meteo_futuro,
                             vecinos, cada=1)
        np.testing.assert_allclose(x1.loc[fila, cols], x3.loc[fila, cols], equal_nan=True)

    def test_seleccion_de_grupos(self):
        self.assertEqual(len(nombres(())), 11)
        self.assertIn('vecinas_ahora', nombres(('vecinas',)))
        self.assertIn('festivo', nombres(('calendario',)))
        self.assertIn('temperatura', nombres(('meteo',)))

    def test_festivos_de_valencia_incluyen_los_dias_indicados(self):
        fechas = pd.DatetimeIndex(['2023-01-01', '2023-01-22', '2023-03-19',
                                   '2024-01-01', '2024-01-22', '2025-01-01', '2025-01-22'])
        self.assertTrue((calendario(fechas).festivo == 1).all())

    def test_isotonia_produce_probabilidades_crecientes(self):
        x, y = isotonia(np.array([0, 1, 2, 3, 4, 5]), np.array([0, 1, 0, 1, 1, 1]), grupos=6)
        self.assertTrue(np.all(np.diff(x) >= 0))
        self.assertTrue(np.all(np.diff(y) >= 0))


if __name__ == '__main__':
    unittest.main()
