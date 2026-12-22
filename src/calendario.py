"""Festivos de València calculados, no copiados: sirve para cualquier año. La web lleva la misma cuenta en JavaScript."""
from datetime import date, timedelta

FIJOS = ((1, 1), (1, 6), (1, 22), (3, 19), (5, 1), (6, 24), (8, 15), (10, 9), (10, 12), (11, 1), (12, 6), (12, 8), (12, 25))


def pascua(a):
    """Domingo de Pascua (algoritmo gregoriano anónimo)."""
    g, s = a % 19, a // 100
    h = (s - s // 4 - (8 * s + 13) // 25 + 19 * g + 15) % 30
    i = h - (h // 28) * (1 - (h // 28) * (29 // (h + 1)) * ((21 - g) // 11))
    j = (a + a // 4 + i + 2 - s + s // 4) % 7
    m = 3 + (i - j + 40) // 44
    return date(a, m, i - j + 28 - 31 * (m // 4))


def festivos(a):
    # Viernes Santo, Lunes de Pascua y San Vicente Ferrer (el lunes siguiente al de Pascua)
    return {date(a, m, d) for m, d in FIJOS} | {pascua(a) + timedelta(days=n) for n in (-2, 1, 8)}


def tipo_de_dia(d, _cache={}):
    """0 laborable, 1 sábado, 2 domingo o festivo."""
    if d.year not in _cache:
        _cache[d.year] = festivos(d.year)
    return 2 if d.weekday() == 6 or d in _cache[d.year] else int(d.weekday() == 5)
