import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import recoger  # noqa: E402


def foto(marca=1797270987000, n=250):
    return {'features': [
        {'geometry': {'coordinates': [-0.37, 39.46]},
         'properties': {'number': i, 'name': f'E{i}', 'address': 'calle, 1', 'open': 'T',
                        'available': 3, 'free': 17, 'total': 20, 'update_jcd': marca}}
        for i in range(n, 0, -1)]}


class Recoger(unittest.TestCase):
    def test_guarda_y_no_duplica(self):
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            self.assertTrue(recoger.guardar(carpeta, foto()))
            self.assertFalse(recoger.guardar(carpeta, foto()))
            self.assertTrue(recoger.guardar(carpeta, foto(1797271587000)))
            dia, = carpeta.glob('2*.csv')
            lineas = dia.read_text().splitlines()
            self.assertEqual(len(lineas), 1 + 2 * 250)
            self.assertEqual(lineas[0], 'momento,estacion,bicis,huecos,abierta')
            self.assertTrue(lineas[1].endswith(',1,3,17,1'))

    def test_respuesta_incompleta_no_se_guarda(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                recoger.guardar(Path(tmp), foto(n=5))
            self.assertEqual(list(Path(tmp).iterdir()), [])


if __name__ == '__main__':
    unittest.main()
