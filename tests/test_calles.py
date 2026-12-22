import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import calles  # noqa: E402


class Calles(unittest.TestCase):
    def test_unir_respeta_el_sentido(self):
        self.assertEqual(calles.unir([[(1, 0), (2, 0)], [(0, 0), (1, 0)], [(5, 5), (2, 0)]]),
                         [[(0, 0), (1, 0), (2, 0)], [(5, 5), (2, 0)]])

    def test_simplificar_quita_lo_que_no_se_ve(self):
        self.assertEqual(calles.simplificar([(0, 0), (50, 1), (100, 0), (100, 80)], 4), [(0, 0), (100, 0), (100, 80)])

    def test_deltas(self):
        self.assertEqual(calles.deltas([(10.2, 5), (12, 1)]), [10, 5, 2, -4])

    def test_anillo_con_trozos_del_reves(self):
        a = calles.anillos([[(0, 0), (1, 0)], [(0, 0), (1, 1)], [(1, 0), (1, 1)]])
        self.assertEqual((len(a), a[0][0] == a[0][-1], len(a[0])), (1, True, 4))


if __name__ == '__main__':
    unittest.main()
