import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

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

    def test_solo_falla_si_se_supera_el_margen(self):
        marca = datetime.fromtimestamp(1797270987, timezone.utc)
        poco, mucho = marca + timedelta(hours=1), marca + timedelta(hours=2, minutes=5)
        with tempfile.TemporaryDirectory() as tmp, mock.patch('builtins.print'):
            carpeta = Path(tmp)
            with mock.patch.object(recoger, 'descargar', return_value=foto(n=0)):
                self.assertEqual(recoger.ejecutar(carpeta, poco), 1)  # nunca ha habido datos
            with mock.patch.object(recoger, 'descargar', return_value=foto()):
                self.assertEqual(recoger.ejecutar(carpeta, poco), 0)
                self.assertEqual(recoger.ejecutar(carpeta, mucho), 1)  # fuente congelada
            for caida in ({'return_value': foto(n=0)}, {'side_effect': OSError('caída')}):
                with mock.patch.object(recoger, 'descargar', **caida):
                    self.assertEqual(recoger.ejecutar(carpeta, poco), 0)
                    self.assertEqual(recoger.ejecutar(carpeta, mucho), 1)

    def test_avisa_una_vez_al_dia(self):
        # Dos días de caída con una ejecución cada 15 minutos
        avisos = [m for m in range(0, 48 * 60, 15) if recoger.toca_avisar(timedelta(minutes=m, seconds=30))]
        self.assertEqual(avisos, [120, 135, 26 * 60, 26 * 60 + 15])


if __name__ == '__main__':
    unittest.main()
