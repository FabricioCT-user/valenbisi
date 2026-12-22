import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from calendario import pascua, tipo_de_dia  # noqa: E402
from nombres import legible  # noqa: E402


class Calendario(unittest.TestCase):
    def test_pascua(self):
        self.assertEqual([pascua(a) for a in (2023, 2024, 2025)], [date(2023, 4, 9), date(2024, 3, 31), date(2025, 4, 20)])

    def test_tipos(self):
        dias = [date(2025, 4, 28), date(2025, 1, 22), date(2025, 4, 29), date(2025, 5, 3), date(2025, 5, 4)]
        self.assertEqual([tipo_de_dia(d) for d in dias], [2, 2, 0, 1, 2])

    def test_nombres(self):
        self.assertEqual(legible('C/GUILLEM DE CASTRO esquina con C/NA JORDANA'), 'Guillem de Castro · Na Jordana')
        self.assertEqual(legible('Germanías - Ruzafa'), 'Germanías · Ruzafa')


if __name__ == '__main__':
    unittest.main()
