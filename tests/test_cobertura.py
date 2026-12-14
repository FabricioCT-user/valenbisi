import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import cobertura  # noqa: E402

INICIO = datetime(2026, 12, 14, 18, 0)


class Cobertura(unittest.TestCase):
    def test_sin_huecos(self):
        r = cobertura.resumen([INICIO + timedelta(minutes=15 * i) for i in range(9)])
        self.assertEqual((r['fotos'], r['faltan_pct'], r['horas']), (9, 0.0, 2.0))

    def test_con_hueco(self):
        r = cobertura.resumen([INICIO + timedelta(minutes=15 * i) for i in range(9) if i not in (3, 4)])
        self.assertEqual(r['faltan_pct'], 22.2)
        self.assertEqual(r['mayor_hueco'], timedelta(minutes=45))


if __name__ == '__main__':
    unittest.main()
