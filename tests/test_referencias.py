import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import referencias as ref  # noqa: E402


def datos(momentos, bicis):
    return pd.DataFrame({'snapshot_datetime': momentos, 'station_updated_at': momentos,
                         'station_number': 1, 'available_bikes': bicis, 'total_docks': 20})


class Referencias(unittest.TestCase):
    def test_los_huecos_no_desplazan_el_futuro(self):
        momentos = pd.to_datetime(['2024-01-01 10:00', '2024-01-01 10:15', '2024-01-01 11:00'])
        t = ref.rejilla(datos(momentos, [1, 2, 3]))
        self.assertEqual(len(t), 5)
        self.assertTrue(np.isnan(t.iloc[2, 0]))
        x = ref.ejemplos(t, t.groupby(ref.franja(t.index)).mean().fillna(0), 4, pd.Series({1: 20.0}))
        self.assertEqual((list(x['ahora']), list(x['futuro'])), ([1.0], [3.0]))

    def test_un_dia_parado_se_descarta(self):
        momentos = pd.date_range('2024-01-01', periods=96, freq='15min')
        self.assertTrue(ref.rejilla(datos(momentos, 5)).isna().all().all())


if __name__ == '__main__':
    unittest.main()
