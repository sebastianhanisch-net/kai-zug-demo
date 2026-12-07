"""Plattformfester Zufall: SplitMix64 sowie ln, exp und cos nur aus Grundrechenarten (KERN.md, Abschnitt 3).

Die Rechenfunktionen stammen aus puffer-entkopplung-demo (pfe_zufall.py, Verfahren nach fdlibm). math.log, math.exp, math.cos und
numpy.random werden nicht benutzt, weil sie je nach Plattform in der letzten Stelle abweichen können.
"""

import numpy as np

MASKE = (1 << 64) - 1

_GAMMA = np.uint64(0x9E3779B97F4A7C15)
_M1 = np.uint64(0xBF58476D1CE4E5B9)
_M2 = np.uint64(0x94D049BB133111EB)


def splitmix_erste(zustand: int) -> int:
    """Erste Ausgabe von SplitMix64 mit diesem Anfangszustand."""
    z = (zustand + 0x9E3779B97F4A7C15) & MASKE
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASKE
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASKE
    return z ^ (z >> 31)


def strom_zustand(seed: int, zweck: int, bruecke: int) -> int:
    """Anfangszustand des Stroms (seed, Zweck, Brücke)."""
    return splitmix_erste(((seed * 64 + zweck) * 16 + bruecke) & MASKE)


def gleichverteilt(zustand: int, n: int) -> np.ndarray:
    """Die ersten n Gleichverteilten in [0, 1) des Stroms mit diesem Anfangszustand."""
    with np.errstate(over="ignore"):
        z = np.uint64(zustand) + _GAMMA * np.arange(1, n + 1, dtype=np.uint64)
        z = (z ^ (z >> np.uint64(30))) * _M1
        z = (z ^ (z >> np.uint64(27))) * _M2
        z = z ^ (z >> np.uint64(31))
    return (z >> np.uint64(11)).astype(np.float64) / float(1 << 53)


_LN2_HI = 6.93147180369123816490e-01
_LN2_LO = 1.90821492927058770002e-10
_LG = (6.666666666666735130e-01, 3.999999999940941908e-01, 2.857142874366239149e-01, 2.222219843214978396e-01,
       1.818357216161805012e-01, 1.531383769920937332e-01, 1.479819860511658591e-01)
_WURZEL_HALB = 0.7071067811865476


def ln(x) -> np.ndarray:
    m, e = np.frexp(np.asarray(x, dtype=np.float64))
    klein = m < _WURZEL_HALB
    m = np.where(klein, 2.0 * m, m)
    k = (e - klein).astype(np.float64)
    f = m - 1.0
    s = f / (2.0 + f)
    z = s * s
    w = z * z
    t1 = w * (_LG[1] + w * (_LG[3] + w * _LG[5]))
    t2 = z * (_LG[0] + w * (_LG[2] + w * (_LG[4] + w * _LG[6])))
    r = t2 + t1
    hfsq = 0.5 * f * f
    return k * _LN2_HI - ((hfsq - (s * (hfsq + r) + k * _LN2_LO)) - f)


_INV_LN2 = 1.44269504088896338700e+00
_P = (1.66666666666666019037e-01, -2.77777777770154933936e-03, 6.61375632143793436117e-05, -1.65339022054652515390e-06,
      4.13813679705723846039e-08)


def exp(x) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    k = np.floor(_INV_LN2 * x + 0.5)
    hi = x - k * _LN2_HI
    lo = k * _LN2_LO
    r = hi - lo
    t = r * r
    c = r - t * (_P[0] + t * (_P[1] + t * (_P[2] + t * (_P[3] + t * _P[4]))))
    y = 1.0 - ((lo - (r * c) / (2.0 - c)) - hi)
    return np.ldexp(y, k.astype(np.int32))


_PIO2_1 = 1.57079632673412561417e+00
_PIO2_2 = 6.07710050630396597660e-11
_PIO2_2T = 2.02226624879595063154e-21
_INV_PIO2 = 6.36619772367581382433e-01
_C = (4.16666666666666019037e-02, -1.38888888888741095749e-03, 2.48015872894767294178e-05, -2.75573143513906633035e-07,
      2.08757232129817482790e-09, -1.13596475577881948265e-11)
_S = (-1.66666666666666324348e-01, 8.33333333332248946124e-03, -1.98412698298579493134e-04, 2.75573137070700676789e-06,
      -2.50507602534068634195e-08, 1.58969099521155010221e-10)


def cos(x) -> np.ndarray:
    """Kosinus für 0 <= x < 7."""
    x = np.asarray(x, dtype=np.float64)
    n = np.floor(x * _INV_PIO2 + 0.5)
    t = x - n * _PIO2_1
    w = n * _PIO2_2
    r = t - w
    w = n * _PIO2_2T - ((t - r) - w)
    y0 = r - w
    y1 = (r - y0) - w
    z = y0 * y0
    rc = z * (_C[0] + z * (_C[1] + z * (_C[2] + z * (_C[3] + z * (_C[4] + z * _C[5])))))
    hz = 0.5 * z
    eins = 1.0 - hz
    kos = eins + (((1.0 - eins) - hz) + (z * rc - y0 * y1))
    v = z * y0
    rs = _S[1] + z * (_S[2] + z * (_S[3] + z * (_S[4] + z * _S[5])))
    sin = y0 - ((z * (0.5 * y1 - v * rs) - y1) - v * _S[0])
    q = n.astype(np.int64) % 4
    return np.where(q == 0, kos, np.where(q == 1, -sin, np.where(q == 2, -kos, sin)))
