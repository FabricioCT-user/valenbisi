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


def gbfs(marca, n=250):
    ids = [str(i) for i in range(1, n + 1)]
    return ({'data': {'stations': [{'station_id': i, 'name': f'R{i}', 'address': 'otra', 'lat': 39.46,
                                    'lon': -0.37, 'capacity': 20} for i in ids]}},
            {'data': {'stations': [{'station_id': i, 'num_bikes_available': 5, 'num_docks_available': 15,
                                    'is_installed': i != '1', 'is_renting': True,
                                    'last_reported': marca} for i in ids]}})


class Recoger(unittest.TestCase):
    def setUp(self):
        # Sin red: por defecto la reserva también está caída
        parche = mock.patch.object(recoger, 'descargar_reserva', side_effect=OSError('caída'))
        self.reserva = parche.start()
        self.addCleanup(parche.stop)

    def test_reserva(self):
        marca = 1797270987
        ahora = datetime.fromtimestamp(marca, timezone.utc) + timedelta(hours=3)
        with tempfile.TemporaryDirectory() as tmp, mock.patch('builtins.print'):
            carpeta = Path(tmp)
            recoger.guardar(carpeta, foto())
            catalogo = (carpeta / 'estaciones.csv').read_text()
            self.reserva.side_effect = None
            with mock.patch.object(recoger, 'descargar', return_value=foto(n=0)):
                self.reserva.return_value = gbfs(marca)  # JCDecaux congelado: no se guarda
                recoger.ejecutar(carpeta, ahora)
                self.assertFalse((carpeta / 'reserva.csv').exists())
                self.reserva.return_value = gbfs(marca + 3 * 3600 - 60)
                self.assertEqual(recoger.ejecutar(carpeta, ahora), 0)
            # Sigue en la reserva en la ejecución siguiente, también si el Ayuntamiento está congelado
            self.reserva.return_value = gbfs(marca + 3 * 3600 + 840)
            with mock.patch.object(recoger, 'descargar', return_value=foto()):
                self.assertEqual(recoger.ejecutar(carpeta, ahora + timedelta(minutes=15)), 0)
            self.assertEqual(len((carpeta / 'reserva.csv').read_text().splitlines()), 3)
            self.assertEqual((carpeta / 'estaciones.csv').read_text(), catalogo)
            lineas = [x for f in carpeta.glob('2*.csv') for x in f.read_text().splitlines()]
            self.assertEqual(sum(x.endswith(',5,15,1') for x in lineas), 2 * 249)

    def test_reserva_con_fecha_congelada(self):
        """Las bicis cambian aunque last_reported no: vale mientras se mueva, y nunca a la primera."""
        inicio = datetime(2026, 12, 22, tzinfo=timezone.utc)
        self.reserva.side_effect = None
        with tempfile.TemporaryDirectory() as tmp, mock.patch('builtins.print'), \
                mock.patch.object(recoger, 'descargar', side_effect=OSError('caída')):
            carpeta = Path(tmp)
            fotos = lambda: len((carpeta / 'reserva.csv').read_text().splitlines()) - 1 if (carpeta / 'reserva.csv').exists() else 0
            #        minuto, bicis de la estación 7, fotos guardadas
            for minuto, bicis, total in ((0, 5, 0), (15, 5, 0), (30, 6, 1), (45, 6, 2), (100, 6, 2), (115, 4, 3)):
                informacion, estado = gbfs(int(inicio.timestamp()) - 20 * 3600)
                estado['data']['stations'][6]['num_bikes_available'] = bicis
                self.reserva.return_value = (informacion, estado)
                recoger.ejecutar(carpeta, inicio + timedelta(minutes=minuto))
                self.assertEqual(fotos(), total, minuto)
            self.assertIn('2026-12-22T01:55:00Z,7,4,15,1', (carpeta / '2026-12-22.csv').read_text())

    def test_reserva_no_se_usa_si_hay_datos_recientes(self):
        ahora = datetime.fromtimestamp(1797270987, timezone.utc) + timedelta(minutes=10)
        with tempfile.TemporaryDirectory() as tmp, mock.patch('builtins.print'):
            with mock.patch.object(recoger, 'descargar', return_value=foto()):
                self.assertEqual(recoger.ejecutar(Path(tmp), ahora), 0)
        self.reserva.assert_not_called()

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
