"""Anlage, Geometrie, Gerätezeiten und vorab gezogene Containerdaten (KERN.md, Abschnitte 1 bis 3)."""

import math
from dataclasses import dataclass, fields, replace
from functools import lru_cache

import numpy as np

import tk_zufall as zf

ATT, RAHMEN, STRADDLE = "ATT", "RAHMEN", "STRADDLE"
VARIANTEN = (ATT, RAHMEN, STRADDLE)
LOESCHEN, LADEN = "loeschen", "laden"
BETRIEBE = (LOESCHEN, LADEN)

BRUECKEN_X = (40, 120, 200)
BLOCK_Y = 60
V_FZ, A_FZ = 4.0, 0.5

BAY_M, REIHE_M, LAGE_M = 6.5, 2.8, 2.6
N_BAY, N_REIHE, N_LAGE = 40, 10, 4
KRAN_V_LANG, KRAN_A_LANG = 4.0, 0.4
KRAN_V_QUER, KRAN_A_QUER = 1.0, 0.3
HUB_OBEN = 13.0
HUB_V_LAST, HUB_A_LAST = 0.6, 0.35
HUB_V_LEER, HUB_A_LEER = 1.2, 0.5
HUB_TOT = 2.0
HOEHE_ATT = 1.5
HOEHE_BODEN = 0.0

ZWECK_BLOCK, ZWECK_BAY, ZWECK_REIHE, ZWECK_LAGE, ZWECK_SCHIFF, ZWECK_STILL_WANN, ZWECK_STILL_DAUER = range(1, 8)
STILLSTAND_ANTEIL = 0.01
STILLSTAND_MITTEL_S = 330.0
SCHIFF_VARIATION = 0.4


@dataclass(frozen=True, kw_only=True)
class Anlage:
    """Alle Eingaben eines Laufs außer dem Zufalls-Seed. Nur Schlüsselwort-Felder."""

    n_fahrzeuge: int
    variante: str = ATT
    betrieb: str = LOESCHEN
    stillstand: bool = False
    n_bruecken: int = 3
    n_bloecke: int = 6
    n_container: int = 500
    plaetze_bruecke: int = 4
    plaetze_block: int = 4
    fenster: int | None = 4
    reservierung: bool = True
    uebergabe_ms: int = 30_000
    fz_aufnehmen_ms: int = 20_000
    fz_absetzen_ms: int = 20_000
    positionieren_ms: int = 10_000
    schiff_fest_s: float = 10.0
    schiff_mittel_s: float = 50.0
    behinderung: float = 1.2
    kranzeit_null: bool = False
    fahrt_null: bool = False

    def __post_init__(self):
        if self.variante not in VARIANTEN:
            raise ValueError("unbekannte Variante %r" % (self.variante,))
        if self.betrieb not in BETRIEBE:
            raise ValueError("unbekannte Betriebsart %r" % (self.betrieb,))
        if not 1 <= self.n_bruecken <= len(BRUECKEN_X):
            raise ValueError("n_bruecken muss zwischen 1 und 3 liegen")
        for name in ("n_fahrzeuge", "n_bloecke", "n_container", "plaetze_bruecke", "plaetze_block"):
            if getattr(self, name) < 1:
                raise ValueError("%s muss mindestens 1 sein" % name)
        if self.fenster is not None and self.fenster < 1:
            raise ValueError("fenster muss mindestens 1 sein oder None")

    def mit(self, **kw):
        return replace(self, **kw)

    def als_dict(self):
        return {f.name: getattr(self, f.name) for f in fields(self)}

    @property
    def laden(self):
        return self.betrieb == LADEN

    @property
    def bruecke_wie_att(self):
        """An der Brücke verhält sich RAHMEN wie ATT."""
        return self.variante != STRADDLE

    @property
    def block_wie_att(self):
        """Am Block verhält sich nur ATT wie ATT; RAHMEN wie STRADDLE."""
        return self.variante == ATT


# ------------------------------------------------------------------ Zeiten

def runde(sekunden: float) -> int:
    """Sekunden auf ganze Ticks (bei genau der Hälfte aufwärts)."""
    return int(math.floor(sekunden * 1000.0 + 0.5))


def zeit_strecke(d: float, v: float, a: float) -> float:
    """Sekunden für d Meter mit Höchsttempo v und Beschleunigung a."""
    if d <= 0:
        return 0.0
    if d >= v * v / a:
        return d / v + v / a
    return 2.0 * math.sqrt(d / a)


def ort_xy(ort: int, n_bruecken: int):
    """Orte 0 … n_bruecken−1 sind Brücken, danach die Übergabezonen der Blöcke."""
    if ort < n_bruecken:
        return BRUECKEN_X[ort], 0
    return 20 + 40 * (ort - n_bruecken), BLOCK_Y


@lru_cache(maxsize=None)
def fahrzeiten(n_bruecken: int, n_bloecke: int, behinderung: float, null: bool):
    """Matrix der Fahrzeiten in Ticks zwischen allen Orten."""
    n = n_bruecken + n_bloecke
    zeilen = []
    for von in range(n):
        x1, y1 = ort_xy(von, n_bruecken)
        zeile = []
        for nach in range(n):
            x2, y2 = ort_xy(nach, n_bruecken)
            d = abs(x1 - x2) + abs(y1 - y2)
            zeile.append(0 if null else runde(zeit_strecke(d, V_FZ, A_FZ) * behinderung))
        zeilen.append(tuple(zeile))
    return tuple(zeilen)


def kran_fahrt(von, nach) -> int:
    """Ticks für den Stapelkran zwischen zwei Positionen (bay, reihe); beide Achsen gleichzeitig."""
    lang = zeit_strecke(abs(von[0] - nach[0]) * BAY_M, KRAN_V_LANG, KRAN_A_LANG)
    quer = zeit_strecke(abs(von[1] - nach[1]) * REIHE_M, KRAN_V_QUER, KRAN_A_QUER)
    return runde(max(lang, quer))


def greifzeit(hoehe: float) -> int:
    """Aufnehmen oder Absetzen in der Höhe `hoehe`."""
    d = HUB_OBEN - hoehe
    return runde(zeit_strecke(d, HUB_V_LEER, HUB_A_LEER) + HUB_TOT + zeit_strecke(d, HUB_V_LAST, HUB_A_LAST))


def stapelhoehe(lage: int) -> float:
    return (lage - 1) * LAGE_M


# ------------------------------------------------------------------ Containerdaten

@dataclass(frozen=True)
class Daten:
    """Je Brücke eine Folge von Containern. `schiff_ms` und `stillstand_ms` sind verborgen: Regeln dürfen sie nie sehen."""

    block: tuple
    bay: tuple
    reihe: tuple
    lage: tuple
    schiff_ms: tuple
    stillstand_ms: tuple


def blockfolge(seed: int, bruecke: int, n: int, n_bloecke: int):
    """Block je Container unabhängig und gleich wahrscheinlich; die ersten Werte hängen nicht von n ab."""
    u = zf.gleichverteilt(zf.strom_zustand(seed, ZWECK_BLOCK, bruecke), n).tolist()
    return tuple(int(math.floor(x * n_bloecke)) for x in u)


def schiffsseiten(seed: int, bruecke: int, n: int, fest_s: float, mittel_s: float, stillstand: bool):
    """(Dauern der Schiffsseite, darin enthaltene Stillstandsanteile), beides in Ticks."""
    u = zf.gleichverteilt(zf.strom_zustand(seed, ZWECK_SCHIFF, bruecke), 2 * n)
    normal = np.sqrt(-2.0 * zf.ln(np.maximum(u[0::2], 1e-12))) * zf.cos(2.0 * math.pi * u[1::2])
    s2 = float(zf.ln(1.0 + SCHIFF_VARIATION * SCHIFF_VARIATION))
    ohne = fest_s + mittel_s * zf.exp(math.sqrt(s2) * normal - 0.5 * s2)
    if stillstand:
        wann = zf.gleichverteilt(zf.strom_zustand(seed, ZWECK_STILL_WANN, bruecke), n)
        lang = zf.gleichverteilt(zf.strom_zustand(seed, ZWECK_STILL_DAUER, bruecke), n)
        mit = np.where(wann < STILLSTAND_ANTEIL, ohne + STILLSTAND_MITTEL_S * (-zf.ln(1.0 - lang)), ohne)
    else:
        mit = ohne
    dauer = tuple(runde(x) for x in mit.tolist())
    anteil = tuple(d - runde(x) for d, x in zip(dauer, ohne.tolist()))
    return dauer, anteil


@lru_cache(maxsize=4096)
def _daten(seed, n_bruecken, n_bloecke, n, fest_s, mittel_s, stillstand):
    block, bay, reihe, lage, schiff, still = [], [], [], [], [], []
    for b in range(n_bruecken):
        def u(zweck):
            return zf.gleichverteilt(zf.strom_zustand(seed, zweck, b), n).tolist()

        block.append(blockfolge(seed, b, n, n_bloecke))
        bay.append(tuple(int(math.floor(x * N_BAY)) + 1 for x in u(ZWECK_BAY)))
        reihe.append(tuple(int(math.floor(x * N_REIHE)) for x in u(ZWECK_REIHE)))
        lage.append(tuple(int(math.floor(x * N_LAGE)) + 1 for x in u(ZWECK_LAGE)))
        dauer, anteil = schiffsseiten(seed, b, n, fest_s, mittel_s, stillstand)
        schiff.append(dauer)
        still.append(anteil)
    return Daten(tuple(block), tuple(bay), tuple(reihe), tuple(lage), tuple(schiff), tuple(still))


def zieh_daten(a: Anlage, seed: int) -> Daten:
    """Alle Zufallsgrößen eines Laufs. Hängt nicht von Variante, Fahrzeugzahl oder Plätzen ab."""
    return _daten(seed, a.n_bruecken, a.n_bloecke, a.n_container, a.schiff_fest_s, a.schiff_mittel_s, a.stillstand)
