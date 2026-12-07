"""Mini-Instanz-Tests je Einheit des Bausteins Bahn (ts_bahn.py, BAHN.md). Aufruf: python -B -m pytest -p no:cacheprovider test_ts_bahn.py
Die Tests stehen in der Quelle (kern_simpy/tests)."""

import dataclasses
import itertools
import math
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HIER.parent))

import pytest  # noqa: E402
import ts_bahn as vb  # noqa: E402
import ts_bahn_maass as vm  # noqa: E402
import ts_bahn_pruefer as vp  # noqa: E402

import tk_anlage as an  # noqa: E402
import tk_regeln as rg  # noqa: E402
import tk_zufall as zf  # noqa: E402
import ts_land  # noqa: E402
import ts_sim  # noqa: E402

VARIANTEN = ("ATT", "RAHMEN", "STRADDLE")
NAMEN = ("fertig", "zuteilungen", "kranstarts", "eingelagert", "saetze", "ende", "verklemmt")
LASTSTERN = {"laden": 4.0, "loeschen": 2.0}


def anlage(variante="RAHMEN", betrieb="laden", fz=3, nc=60, **kw):
    return an.Anlage(n_fahrzeuge=3 * fz, variante=variante, betrieb=betrieb, n_container=nc, **kw)


# ------------------------------------------------------------------ Eingaben

def test_eingaben_pruefung():
    with pytest.raises(ValueError):
        vb.Bahn(zuege=tuple(float(i) for i in range(16)))          # 16 Züge: Zugnummer 15 gibt es nicht
    vb.Bahn(zuege=tuple(float(i) for i in range(15)))              # 15 Züge (Nummern 0 bis 14) gehen
    with pytest.raises(ValueError):
        vb.Bahn(zuege=(2.0, 2.0))
    with pytest.raises(ValueError):
        vb.Bahn(zuege=(-1.0,))
    with pytest.raises(ValueError):
        vb.Bahn(regel="B4")
    with pytest.raises(ValueError):
        vb.Bahn(container=0)
    with pytest.raises(ValueError):
        vb.Bahn(abholung=1.5)
    with pytest.raises(ValueError):
        vb.BahnVerfahren(vb.Bahn(regel="Ä"))
    with pytest.raises(ValueError):                                 # mehr Blöcke je Zug als Blöcke
        vb.laufe(anlage(nc=10), 7000, vb.Land(), vb.Bahn(zuege=(1.0,), bloecke_je_zug=7))
    b = vb.Bahn(zuege=(1.5,), fahrt_min=4, spiel_s=120, frist_h=3, reserve_min=90)
    assert (b.ankunft_ms(0), b.fahrt_ms, b.spiel_ms, b.frist_ms, b.schwelle_ms) == (5_400_000, 240_000, 120_000, 10_800_000, 5_400_000)
    assert b.zubringer_ms(0, 53) == 5_400_000 + 240_000 + 53 * 120_000


def test_bloecke_je_zug():
    b = vb.Bahn(zuege=(1.0, 2.0, 3.0, 4.0), bloecke_je_zug=2)
    assert [b.bloecke(z, 6) for z in range(4)] == [(0, 1), (2, 3), (4, 5), (0, 1)]
    assert [b.block(1, k, 6) for k in range(5)] == [2, 3, 2, 3, 2]
    b3 = vb.Bahn(zuege=(1.0, 2.0), bloecke_je_zug=3)
    assert [b3.bloecke(z, 6) for z in range(2)] == [(0, 1, 2), (3, 4, 5)]


# ------------------------------------------------------------------ Abschaltung = Land bzw. Kern

@pytest.mark.parametrize("variante", VARIANTEN)
@pytest.mark.parametrize("betrieb", ("laden", "loeschen"))
def test_ohne_zug_ist_land_und_kern(variante, betrieb):
    a = anlage(variante, betrieb)
    for seed in (7000, 7001):
        kern = ts_sim.laufe(a, seed, rg.Einfach(), protokoll=True)
        land = ts_land.laufe(a, seed, ts_land.Land(last=LASTSTERN[betrieb]), "A", protokoll=True)
        for regel in vb.REGELN:
            neu0, t0 = vb.laufe(a, seed, vb.Land(last=0.0), vb.Bahn(regel=regel), protokoll=True)
            neu, t = vb.laufe(a, seed, vb.Land(last=LASTSTERN[betrieb]), vb.Bahn(regel=regel), protokoll=True)
            for name in NAMEN:
                assert getattr(neu0, name) == getattr(kern, name), (regel, name)
                assert getattr(neu, name) == getattr(land[0], name), (regel, name)
            assert neu.kopf == land[0].kopf
            assert t0.n_zub == 0 and t.n_zub == 0 and not t.zug


# ------------------------------------------------------------------ Zufall

def test_zugstrom():
    s = vb.zug_strom(7000, 0, 54, 0.5)
    assert len(s) == 54 and all(1 <= bay <= 40 and 0 <= r <= 9 and 1 <= l <= 4 for _, bay, r, l in s)
    assert s != vb.zug_strom(7000, 1, 54, 0.5) and s != vb.zug_strom(7001, 0, 54, 0.5)
    assert vb.zug_strom(7000, 0, 90, 0.5)[:54] == s                              # die ersten Werte hängen nicht von n ab
    assert [x[1:] for x in vb.zug_strom(7000, 0, 54, 0.2)] == [x[1:] for x in s]  # die Art hängt nur an der Schwelle
    assert sum(1 for x in vb.zug_strom(7000, 0, 54, 1.0) if x[0]) == 54 and sum(1 for x in vb.zug_strom(7000, 0, 54, 0.0) if x[0]) == 0
    zustaende = {zf.strom_zustand(sd, z, nr) for sd in range(7000, 7030) for z in range(1, 17) for nr in range(16)}
    neu = {zf.strom_zustand(sd, z, nr) for sd in range(7000, 7030) for z in range(17, 21) for nr in range(15)}
    assert not zustaende & neu and len(neu) == 30 * 4 * 15


def test_zugdaten_unabhaengig_von_regel_bauart_fahrzeugen_last_plaetzen():
    ref = None
    for var, fz, regel, last, plaetze in itertools.product(("ATT", "RAHMEN"), (3, 6), ("B0", "B2"), (0.0, 4.0), (2, 4)):
        erg, t = vb.laufe(anlage(var, "laden", fz, nc=100), 7000, vb.Land(last=last, plaetze=plaetze), vb.Bahn(zuege=(0.5,), regel=regel))
        daten = [tuple(t.zub[m][1:5]) for m in sorted(t.zub, key=lambda m: t.zub[m][9])]
        assert len(daten) == 54
        if ref is None:
            ref = daten
        assert daten == ref
    assert ref == [x for x in vb.zug_strom(7000, 0, 54, 0.5)]


# ------------------------------------------------------------------ Regeln (Handfall der Wahl)

def _wahl(regel, s_bereit, l_bereit, b_bereit, jetzt=300_000, zug_ankunft=0, frist_h=3, reserve_min=90):
    bahn = vb.Bahn(zuege=(0.0,), regel=regel, frist_h=frist_h, reserve_min=reserve_min)
    v = vb.BahnVerfahren(bahn)
    v.start(anlage())                                   # n_bruecken = 3
    v.zugankunft = lambda m: zug_ankunft
    s = rg.Auftrag(s_bereit, 0, 5)
    s2 = rg.Auftrag(s_bereit + 1000, 1, 2)
    l = rg.Auftrag(l_bereit, 3, 7)
    b = rg.Auftrag(b_bereit, 4, 9)
    return v.kran(rg.Lage(jetzt, (), (), ()), 0, (b, s2, l, s)), s, l, b


def test_regeln_alter_schiff_alt_lkw_mitte_bahn_jung():
    # bereit: Schiff 100 s, Lkw 200 s, Bahn 250 s: B0 der älteste (Schiff); B1 Schiff; B2 Bahn
    for regel, soll in (("B0", "s"), ("B1", "s"), ("B2", "b"), ("B3", "s")):
        wahl, s, l, b = _wahl(regel, 100_000, 200_000, 250_000)
        assert wahl == {"s": s, "l": l, "b": b}[soll], regel


def test_regeln_lkw_aelteste():
    # Lkw 100 s, Bahn 150 s, Schiff 200 s: B0 Lkw (der älteste); B1 Lkw (Ä zwischen Schiff und Lkw, die Bahn nie vor einem wählbaren Schiff); B2 Bahn
    for regel, soll in (("B0", "l"), ("B1", "l"), ("B2", "b")):
        wahl, s, l, b = _wahl(regel, 200_000, 100_000, 150_000)
        assert wahl == {"s": s, "l": l, "b": b}[soll], regel


def test_regeln_bahn_aelteste():
    # Bahn 100 s, Lkw 150 s, Schiff 200 s: B0 Bahn, B1 Lkw (älter als das Schiff; die Bahn nie vor einem wählbaren Schiff), B2 Bahn
    for regel, soll in (("B0", "b"), ("B1", "l"), ("B2", "b")):
        wahl, s, l, b = _wahl(regel, 200_000, 150_000, 100_000)
        assert wahl == {"s": s, "l": l, "b": b}[soll], regel
    # Bahn 100 s, Schiff 150 s, Lkw 200 s: B1 Schiff
    wahl, s, l, b = _wahl("B1", 150_000, 200_000, 100_000)
    assert wahl == s


def test_b1_ohne_schiff_lkw_gegen_bahn_nach_aeltestem():
    v = vb.BahnVerfahren(vb.Bahn(zuege=(0.0,), regel="B1"))
    v.start(anlage())
    l, b_alt, b_jung = rg.Auftrag(100_000, 3, 7), rg.Auftrag(50_000, 4, 9), rg.Auftrag(150_000, 4, 3)
    lage = rg.Lage(300_000, (), (), ())
    assert v.kran(lage, 0, (b_jung, l, b_alt)) == b_alt                        # Bahn älter als Lkw: Bahn
    l_alt = rg.Auftrag(10_000, 3, 7)
    assert v.kran(lage, 0, (b_jung, l_alt, b_alt)) == l_alt                    # Lkw älter: Lkw
    assert v.kran(lage, 0, (b_jung, b_alt)) == b_alt                           # nur Bahn: K1


def test_b3_dringend_nach_zugalter():
    # Zug kam bei 0; Schwelle = Frist − Reserve = 3 h − 90 min = 90 min
    for jetzt, soll in ((89 * 60_000, "s"), (90 * 60_000, "s"), (90 * 60_000 + 1, "b"), (170 * 60_000, "b")):
        wahl, s, l, b = _wahl("B3", 100_000, 200_000, 250_000, jetzt=jetzt)
        assert wahl == {"s": s, "b": b}[soll], jetzt
    # dieselbe Schwelle über Frist 1 h und Reserve 30 min
    wahl, s, l, b = _wahl("B3", 100_000, 200_000, 250_000, jetzt=31 * 60_000, frist_h=1, reserve_min=30)
    assert wahl == b
    wahl, s, l, b = _wahl("B3", 100_000, 200_000, 250_000, jetzt=29 * 60_000, frist_h=1, reserve_min=30)
    assert wahl == s


def test_ohne_bahnauftrag_ist_es_regel_a_wie_im_land():
    v = vb.BahnVerfahren(vb.Bahn(zuege=(0.0,), regel="B2"))
    v.start(anlage())
    s, l = rg.Auftrag(100, 0, 5), rg.Auftrag(50, 3, 7)
    assert v.kran(rg.Lage(1000, (), (), ()), 0, (s, l)) == l                  # der ältere (Ä)
    s2 = rg.Auftrag(40, 0, 5)
    assert v.kran(rg.Lage(1000, (), (), ()), 0, (s2, l)) == s2


# ------------------------------------------------------------------ Dauern eines Zugauftrags (Handrechnung mit eigenen Formeln)

def strecke(d, v, a):
    return 0.0 if d <= 0 else (d / v + v / a if d >= v * v / a else 2.0 * math.sqrt(d / a))


def ms(s):
    return int(math.floor(s * 1000.0 + 0.5))


def kfahrt(p, q):
    return ms(max(strecke(6.5 * abs(p[0] - q[0]), 4.0, 0.4), strecke(2.8 * abs(p[1] - q[1]), 1.0, 0.3)))


def greif(h):
    d = 13.0 - h
    return ms(strecke(d, 1.2, 0.5) + 2.0 + strecke(d, 0.6, 0.35))


ZONE = (41, 0)


def dauern(abholung, stand, bay, reihe, lage):
    """(Teil 1, Teil 2, Kranstand danach) eines Zubringer- oder Lkw-Auftrags nach LAND.md Abschnitt 4, mit eigenen Formeln."""
    if abholung:
        return kfahrt(stand, (bay, reihe)) + greif((lage - 1) * 2.6) + kfahrt((bay, reihe), ZONE), 30_000 + greif(1.5), ZONE
    return kfahrt(stand, ZONE) + 30_000 + greif(1.5), kfahrt(ZONE, (bay, reihe)) + greif((lage - 1) * 2.6), (bay, reihe)


def mini(betrieb="loeschen"):
    return an.Anlage(n_fahrzeuge=1, variante="RAHMEN", betrieb=betrieb, n_bruecken=1, n_bloecke=1, n_container=1)


def _fest_strom(monkeypatch, daten):
    monkeypatch.setattr(vb, "zug_strom", lambda seed, zug, n, abholung: tuple(daten))


# Handfall: Lkw 0 (Abholung ganz hinten) hält den Kran; währenddessen werden ein Lkw (Lkw 1), ein Zubringer und der Schiffsauftrag wählbar.
LKW0 = (0, True, 40, 9, 4)


def _handfall(monkeypatch, regel, lkw1_ms, frist_h=3.0, reserve_min=90.0):
    a = mini()
    _fest_strom(monkeypatch, [(False, 5, 8, 3)])                                  # der Zubringer: Anlieferung bei (5, 8), Lage 3
    land = vb.Land(last=1.0, fest=((LKW0, (lkw1_ms, False, 20, 4, 2)),), ende=3_000_000)
    bahn = vb.Bahn(zuege=(0.0,), container=1, bloecke_je_zug=1, fahrt_min=0.5, regel=regel, frist_h=frist_h, reserve_min=reserve_min)
    erg, t = vb.laufe(a, 7000, land, bahn, protokoll=True)
    assert not erg.verklemmt and not vp.pruefe(erg.kopf, erg.saetze)
    return erg, t


def _folge(t):
    """Die Klassen der Kranstarts: Lkw-Nummer → L, Zubringer → B, Schiff → S."""
    return [{0: "S", 1: "L", 2: "B"}[b] for _, _, b, k in t.kranstarts]


def _ende_lkw0():
    teil1, teil2, _ = dauern(True, (0, 0), 40, 9, 4)
    return teil1 + teil2


def test_handfall_vorbedingungen(monkeypatch):
    a = mini()
    erg, t = vb.laufe(a, 7000, vb.Land(last=0.0), vb.Bahn(), protokoll=True)
    t_schiff = t.kranlog[0][0][3]                                                   # wann der Schiffsauftrag bereit ist
    assert 30_000 < t_schiff < _lkw1("spaet") < _ende_lkw0()


def _t_schiff():
    erg, t = vb.laufe(mini(), 7000, vb.Land(last=0.0), vb.Bahn(), protokoll=True)
    return t.kranlog[0][0][3]                                                       # wann der Schiffsauftrag bereit ist


def _lkw1(wann):
    """Ankunft von Lkw 1: früh = 10 s (älter als der Zubringer, der bei 30 s kommt), spät = zwischen Schiffsauftrag und Ende von Lkw 0 (jünger als beide)."""
    return 10_000 if wann == "frueh" else (_t_schiff() + _ende_lkw0()) // 2


@pytest.mark.parametrize("regel, wann, folge", [
    # Lkw 1 früh (10 s), Zubringer 30 s, Schiff später: Älteste Lkw 1
    ("B0", "frueh", "LLBS"),           # Lkw 0; Lkw 1 (der älteste); Zubringer (älter als das Schiff); Schiff
    ("B1", "frueh", "LLSB"),           # Lkw 0; Lkw 1 (Ä gegen das Schiff); Schiff (Bahn nie vor einem wählbaren Schiff); Zubringer
    ("B2", "frueh", "LBLS"),           # Lkw 0; Bahn vor allem; Lkw 1 (Ä gegen das Schiff); Schiff
    ("B3", "frueh", "LLSB"),           # nicht dringend: wie B1
    # Zubringer 30 s, Schiff, Lkw 1 spät: Älteste der Zubringer
    ("B0", "spaet", "LBSL"),           # Lkw 0; Zubringer (der älteste); Schiff; Lkw 1
    ("B1", "spaet", "LSBL"),           # Lkw 0; Schiff (älter als Lkw 1); dann ohne Schiff Lkw 1 gegen Bahn nach Ä: der Zubringer ist älter
    ("B2", "spaet", "LBSL"),           # Lkw 0; Bahn vor allem; Schiff (älter als Lkw 1); Lkw 1
    ("B3", "spaet", "LSBL"),           # nicht dringend: wie B1
])
def test_handfall_drei_klassen(monkeypatch, regel, wann, folge):
    erg, t = _handfall(monkeypatch, regel, _lkw1(wann))
    assert "".join(_folge(t)) == folge
    # Beim ersten Kranbeginn nach Lkw 0 sind alle drei Klassen wählbar: genau diese Entscheidung steht im Protokoll
    wahlen = [s for s in erg.saetze if s[0] == "bahn_wahl"]
    assert wahlen and {x[0] for x in wahlen[0][4]} == {"S", "L", "B"}
    assert wahlen[0][1] == _ende_lkw0()
    zaehler, funde = vp.regelzaehler(erg.kopf, erg.saetze)
    assert not funde, funde


def test_handfall_b3_dringend_wie_b2(monkeypatch):
    erg, t = _handfall(monkeypatch, "B3", 10_000, frist_h=0.01, reserve_min=0.0)     # Schwelle 36 s, Zugalter beim Entscheiden etwa 200 s
    assert "".join(_folge(t)) == "LBLS"
    erg, t = _handfall(monkeypatch, "B3", 10_000, frist_h=3.0, reserve_min=0.0)      # Schwelle 3 h: nicht dringend
    assert "".join(_folge(t)) == "LLSB"


def test_handfall_dauern_des_zugauftrags(monkeypatch):
    erg, t = _handfall(monkeypatch, "B2", 10_000)
    # Folge L0, Zubringer, L1, Schiff. Kranstand vor dem Zubringer: Landzone (Lkw 0 war eine Abholung)
    e0 = _ende_lkw0()
    teil1, teil2, stand = dauern(False, ZONE, 5, 8, 3)
    a_zub = 30_000
    assert t.zub[0][5:] == [a_zub, a_zub, e0 + teil1, 0, 0]                          # a, p, Abfahrt (am Ende von Teil 1), Zug 0, Nummer 0
    log = [x for x in t.kranlog[0] if x[2] == "B"]
    assert log == [(e0, e0 + teil1 + teil2, "B", a_zub, 2, 0, ZONE)]
    assert t.kranstarts[1] == (e0, 0, 2, 0)                                           # „Brücke“ = n_bruecken + 1, Container = Zubringernummer
    # danach steht der Kran bei (5, 8): Lkw 1 (Anlieferung (20, 4) Lage 2) beginnt von dort
    l1_teil1, l1_teil2, _ = dauern(False, stand, 20, 4, 2)
    log_l = [x for x in t.kranlog[0] if x[2] == "L"]
    assert log_l[1][0] == e0 + teil1 + teil2 and log_l[1][1] == e0 + teil1 + teil2 + l1_teil1 + l1_teil2 and log_l[1][6] == (5, 8)
    # Zugdauer = Abfahrt des letzten (einzigen) Zubringers − Ankunft des Zuges
    z = vm.kennzahlen(t, erg)
    assert z["zugdauer_s"] == [(e0 + teil1) / 1000.0] and z["n_zuege"] == 1 and z["zub_fehlend"] == 0


def test_zubringer_und_lkw_teilen_die_landplaetze(monkeypatch):
    a = mini()
    _fest_strom(monkeypatch, [(True, 5, 8, 3)])
    land = vb.Land(last=1.0, fest=((LKW0, (10_000, False, 20, 4, 2)),), ende=3_000_000, plaetze=1)
    bahn = vb.Bahn(zuege=(0.0,), container=1, bloecke_je_zug=1, fahrt_min=0.5, regel="B0")
    erg, t = vb.laufe(a, 7000, land, bahn, protokoll=True)
    assert not vp.pruefe(erg.kopf, erg.saetze)
    # ein Platz: Lkw 0 (0 s), dann Lkw 1 (kam 10 s), dann der Zubringer (kam 30 s); jeder bekommt den Platz, wenn der davor abfährt
    assert t.lkw[1][6] == t.lkw[0][7] and t.zub[0][6] == t.lkw[1][7] and t.zub[0][6] > t.zub[0][5]


# ------------------------------------------------------------------ Ankünfte und Ablauf eines Zuges

@pytest.mark.parametrize("variante, betrieb", [("RAHMEN", "laden"), ("ATT", "loeschen"), ("STRADDLE", "laden")])
def test_ankuenfte_bloecke_und_ablauf_am_protokoll(variante, betrieb):
    a = anlage(variante, betrieb, nc=120)
    bahn = vb.Bahn(zuege=(0.5, 1.5), regel="B2", container=20)
    erg, t = vb.laufe(a, 7000, vb.Land(last=0.0), bahn, protokoll=True)
    assert not erg.verklemmt and not vp.pruefe(erg.kopf, erg.saetze)
    assert sorted(t.zug) == [0, 1] and all(len(ms_) == 20 for _, ms_ in t.zug.values())
    for m, (j, abholung, bay, reihe, lage, an_, p, w, z, k) in t.zub.items():
        assert an_ == bahn.zubringer_ms(z, k) and j == (2 * z + k % 2) % 6 and an_ <= p <= w
    je_m = {}
    for s_ in erg.saetze:
        if s_[0] in ("zub_an", "zub_platz", "bahn_a", "bahn_t1", "bahn_e", "bahn_weg"):
            je_m.setdefault(s_[3], []).append(s_[0])
    assert len(je_m) == 40
    for m, art in je_m.items():
        ab = t.zub[m][1]
        assert art == ["zub_an", "zub_platz", "bahn_a", "bahn_t1"] + (["bahn_e", "bahn_weg"] if ab else ["bahn_weg", "bahn_e"]), (m, art)


def test_zug_nach_dem_schiffsende_entfaellt():
    a = anlage("RAHMEN", "loeschen", nc=20)
    erg0, t0 = vb.laufe(a, 7000, vb.Land(last=0.0), vb.Bahn(), protokoll=True)
    schluss_h = max(s[1] for s in erg0.saetze if s[0] == "fertig") / 3.6e6
    bahn = vb.Bahn(zuege=(schluss_h / 2, schluss_h + 1.0), regel="B2", container=10)
    erg, t = vb.laufe(a, 7000, vb.Land(last=0.0), bahn, protokoll=True)
    assert not erg.verklemmt and not vp.pruefe(erg.kopf, erg.saetze)
    assert sorted(t.zug) == [0] and t.zug_entfallen == [1] and len(t.zub) == 10
    assert not any(s[0] == "zug_an" and s[2] == 1 for s in erg.saetze)
    assert erg.ende >= bahn.ankunft_ms(1)                                           # das Zugereignis nach dem Schiffsende ist ein abgearbeitetes Ereignis


def test_zug_kommt_voll_an_auch_wenn_das_schiff_waehrenddessen_fertig_wird():
    a = anlage("RAHMEN", "loeschen", nc=20)
    erg0, _ = vb.laufe(a, 7000, vb.Land(last=0.0), vb.Bahn(), protokoll=True)
    schluss = max(s[1] for s in erg0.saetze if s[0] == "fertig")
    bahn = vb.Bahn(zuege=((schluss - 100_000) / 3.6e6,), regel="B1", container=30)
    erg, t = vb.laufe(a, 7000, vb.Land(last=0.0), bahn, protokoll=True)
    assert not erg.verklemmt and not vp.pruefe(erg.kopf, erg.saetze)
    assert len(t.zub) == 30 and all(v[7] is not None for v in t.zub.values()) and erg.ende > schluss


# ------------------------------------------------------------------ Regelzähler an Zufallsströmen

@pytest.mark.parametrize("regel", vb.REGELN)
@pytest.mark.parametrize("variante, betrieb", [("ATT", "laden"), ("RAHMEN", "loeschen"), ("STRADDLE", "laden"), ("ATT", "loeschen")])
def test_regelzaehler_zufallsstrom(regel, variante, betrieb):
    a = anlage(variante, betrieb, nc=150)
    for seed in (7000, 7001):
        erg, t = vb.laufe(a, seed, vb.Land(last=LASTSTERN[betrieb]), vb.Bahn(zuege=(0.3, 0.8), regel=regel, container=30), protokoll=True)
        assert not erg.verklemmt and not vp.pruefe(erg.kopf, erg.saetze)
        zaehler, funde = vp.regelzaehler(erg.kopf, erg.saetze)
        assert not funde, funde
        assert sum(n for (art, _), n in zaehler.items() if art == "bahn_wahl") > 0


def test_regelzaehler_erkennt_falsche_wahl():
    a = anlage("RAHMEN", "laden", nc=150)
    erg, _ = vb.laufe(a, 7000, vb.Land(last=4.0), vb.Bahn(zuege=(0.3, 0.8), regel="B2", container=30), protokoll=True)
    erg_alt = list(erg.saetze)
    kopf = dict(erg.kopf)
    kopf["bahn"] = dict(kopf["bahn"], regel="B1")                                   # die Regel im Kopf passt nicht zu den Wahlen
    zaehler, funde = vp.regelzaehler(kopf, erg_alt)
    assert funde


# ------------------------------------------------------------------ Entkopplung, Little, Einzelzug

@pytest.mark.parametrize("variante, betrieb", [("RAHMEN", "laden"), ("ATT", "laden"), ("STRADDLE", "loeschen"), ("ATT", "loeschen")])
def test_ohne_kranzeit_aendert_der_zug_die_seeseite_nicht(variante, betrieb):
    a = anlage(variante, betrieb, nc=150, kranzeit_null=True)
    for seed in (7000, 7001):
        alt = ts_sim.laufe(a, seed, rg.Einfach())
        for regel in ("B1", "B2"):
            neu, t = vb.laufe(a, seed, vb.Land(last=8.0), vb.Bahn(zuege=(0.2, 0.6), regel=regel, container=30))
            assert t.n_zub == 60 and t.n_lkw > 0
            assert sorted(neu.fertig) == sorted(alt.fertig)


def test_little_fuer_zubringer():
    # Last 0, B2: ein Zug alle 4 h, Fenster [T1, T1 + 3 · 4 h]: im Fenster kommen 3 · 54 Zubringer an (Rate 54 je 4 h aus der Eingabe), und alle sind am Fensterende abgefertigt
    a = anlage("RAHMEN", "loeschen", nc=500)
    bahn = vb.Bahn(zuege=(2.0, 6.0, 10.0), regel="B2")
    erg, t = vb.laufe(a, 7000, vb.Land(last=0.0), bahn, protokoll=True)
    assert not erg.verklemmt and not vp.pruefe(erg.kopf, erg.saetze)
    von, bis = bahn.ankunft_ms(0), bahn.ankunft_ms(0) + 12 * 3_600_000
    assert all(v[7] <= bis for v in t.zub.values()) and all(v[5] >= von for v in t.zub.values())
    ereig = sorted([(v[5], 1) for v in t.zub.values()] + [(v[7], -1) for v in t.zub.values()])
    n, last, flaeche = 0, von, 0
    for zeit, d in ereig:
        flaeche += n * (zeit - last)
        n += d
        last = zeit
    n_quer = flaeche / (bis - von)
    rate = 54 / (4 * 3_600_000)                                                       # je Millisekunde, aus der Eingabe (54 je Zug, Zugabstand 4 h)
    w = sum(v[7] - v[5] for v in t.zub.values()) / len(t.zub)
    assert len(t.zub) == 162
    assert abs(n_quer - rate * w) / n_quer < 1e-9
    # je Block: Zug 1 an den Blöcken 0 und 1, Zug 2 an 2 und 3, Zug 3 an 4 und 5 (je 27 Zubringer)
    for j in range(6):
        eigene = [v for v in t.zub.values() if v[0] == j]
        assert len(eigene) == 27


def test_einzelner_zug_auf_leerem_block_zugdauer_ist_die_summe_der_dauern():
    # Ein Block ohne Schiff (alle Schiffscontainer an Block 1), der Zug an Block 0, Takt 600 s (länger als jeder Auftrag): kein Warten
    a = an.Anlage(n_fahrzeuge=3, variante="RAHMEN", betrieb="laden", n_bruecken=1, n_bloecke=2, n_container=300)
    daten = an.zieh_daten(a, 7000)
    daten = dataclasses.replace(daten, block=((1,) * 300,))
    n = 12
    bahn = vb.Bahn(zuege=(0.5,), container=n, bloecke_je_zug=1, spiel_s=600, regel="B1")
    erg, t = vb.laufe(a, 7000, vb.Land(last=0.0), bahn, protokoll=True, daten=daten)
    assert not erg.verklemmt and not vp.pruefe(erg.kopf, erg.saetze) and all(v[0] == 0 for v in t.zub.values())
    strom = vb.zug_strom(7000, 0, n, 0.5)
    stand, summe_ohne_letzten, letzte_abfahrt = (0, 0), 0, None
    for k, (abholung, bay, reihe, lage) in enumerate(strom):
        teil1, teil2, stand_neu = dauern(abholung, stand, bay, reihe, lage)
        ankunft = 1_800_000 + 240_000 + k * 600_000
        assert t.zub[k][5] == ankunft and t.zub[k][6] == ankunft                            # kein Warten auf den Platz
        weg = ankunft + (teil1 + teil2 if abholung else teil1)
        assert t.zub[k][7] == weg
        stand, letzte_abfahrt = stand_neu, weg
    z = vm.kennzahlen(t, erg)
    # Zugdauer = Fahrt + (n − 1) · Spiel + Dauer des letzten Auftrags bis zur Abfahrt
    assert z["zugdauer_s"] == [(letzte_abfahrt - 1_800_000) / 1000.0]
    assert z["zug_kranarbeit_min"] > 0 and z["zub_kran_s"] == 0.0 and z["zub_platz_s"] == 0.0


def test_einzelner_zug_ohne_takt_ist_summe_aller_dauern():
    # Spiel 0: alle Zubringer kommen gleichzeitig; der Kran ist durchgehend beschäftigt; Zugdauer = Fahrt + Summe aller Auftragsdauern (beim letzten bei Anlieferung nur Teil 1)
    a = an.Anlage(n_fahrzeuge=3, variante="RAHMEN", betrieb="laden", n_bruecken=1, n_bloecke=2, n_container=300)
    daten = dataclasses.replace(an.zieh_daten(a, 7000), block=((1,) * 300,))
    n = 12
    bahn = vb.Bahn(zuege=(0.5,), container=n, bloecke_je_zug=1, spiel_s=0, regel="B1")
    erg, t = vb.laufe(a, 7000, vb.Land(last=0.0), bahn, protokoll=True, daten=daten)
    assert not erg.verklemmt and not vp.pruefe(erg.kopf, erg.saetze)
    # Reihenfolge der Bedienung: K1 innerhalb der Bahnklasse nach (bereit, Nummer); die Plätze (4) werden in der Reihenfolge der Abfahrten frei
    log = sorted(x for x in t.kranlog[0] if x[2] == "B")
    stand, ende = (0, 0), None
    for beginn, e, art, bereit, b, m, stand_log in log:
        assert stand_log == stand
        abholung, bay, reihe, lage = t.zub[m][1:5]
        teil1, teil2, stand = dauern(abholung, stand, bay, reihe, lage)
        assert e - beginn == teil1 + teil2
        ende = (beginn, e, abholung, teil1)
    assert log[0][0] == 1_800_000 + 240_000 and all(x[1] == y[0] for x, y in zip(log, log[1:]))   # keine Pause
    z = vm.kennzahlen(t, erg)
    letzte = max(v[7] for v in t.zub.values())
    assert letzte == (ende[1] if ende[2] else ende[0] + ende[3])
    assert z["zugdauer_s"] == [(letzte - 1_800_000) / 1000.0]


# ------------------------------------------------------------------ Maße

def test_kennzahlen_summen():
    a = anlage("ATT", "laden", nc=200)
    erg, t = vb.laufe(a, 7000, vb.Land(last=4.0), vb.Bahn(zuege=(0.5, 1.0), container=40, regel="B1"))
    z = vm.kennzahlen(t, erg)
    assert not z["verklemmt"] and z["n_zub"] == t.n_zub == 80 and z["n_lkw"] == t.n_lkw and z["n_see"] == a.n_bruecken * a.n_container
    for m, n, w in (("matrix_see", z["n_see"], "see_warten_s"), ("matrix_lkw", z["n_lkw"], "lkw_kran_s"), ("matrix_zub", z["n_zub"], "zub_kran_s")):
        assert all(v >= 0 for v in z[m].values())
        assert abs(sum(z[m].values()) - z[w]) < 1e-6
    assert z["zub_verweil_s"] >= z["zub_platz_s"] + z["zub_kran_s"] - 1e-9
    assert 0 < z["ausl_see"] <= 1 and 0 < z["ausl_land"] <= 1 and 0 < z["ausl_bahn"] <= 1 and z["ausl_max"] <= 1.0000001
    assert z["n_zuege"] == 2 and len(z["zugdauer_s"]) == 2 and z["zub_fehlend"] == 0 and z["n_zuege_entfallen"] == 0


def test_kennzahlen_ohne_zug_wie_ts_land_maass():
    import ts_land_maass as tlm
    for betrieb in ("laden", "loeschen"):
        a = anlage("ATT", betrieb, nc=150)
        erg, t = vb.laufe(a, 7000, vb.Land(last=LASTSTERN[betrieb]), vb.Bahn())
        erg2, t2 = ts_land.laufe(a, 7000, ts_land.Land(last=LASTSTERN[betrieb]), "A")
        z, z2 = vm.kennzahlen(t, erg), tlm.kennzahlen(t2, erg2)
        for name in ("ganz", "g_ganz", "schluss_s", "ende_s", "ausl_see", "ausl_land", "see_warten_s", "n_see", "n_lkw", "lkw_platz_s", "lkw_kran_s", "lkw_kran_p95_s",
                     "lkw_kranzeit_s", "lkw_verweil_s"):
            assert z[name] == pytest.approx(z2[name], rel=1e-12, abs=1e-12), name
        for m in ("matrix_see", "matrix_lkw"):
            for k, v in z2[m].items():
                assert z[m][k] == pytest.approx(v, rel=1e-12, abs=1e-12), (m, k)
            assert z[m]["B"] == 0


# ------------------------------------------------------------------ Die Zahlenbeispiele aus BAHN.md Abschnitt 10 (mit Zufall, ohne Eingriff)

def _beispiel(regel, **kw):
    bahn = vb.Bahn(zuege=(0.0,), container=3, bloecke_je_zug=1, fahrt_min=1, spiel_s=100, regel=regel, **kw)
    erg, t = vb.laufe(mini(), 7000, vb.Land(), bahn, protokoll=True)
    assert not erg.verklemmt and not vp.pruefe(erg.kopf, erg.saetze) and not vp.regelzaehler(erg.kopf, erg.saetze)[1]
    return erg, t


def test_bahn_md_beispiel_zug_und_kranregel():
    assert vb.zug_strom(7000, 0, 3, 0.5) == ((False, 3, 3, 3), (True, 15, 5, 2), (False, 10, 8, 2))
    erg, t = _beispiel("B2")
    assert [t.zub[m][5] for m in range(3)] == [60_000, 160_000, 260_000] and erg.fertig == [(87_628, 0, 0)]
    assert [t.zub[m][7] for m in range(3)] == [201_489, 477_581, 542_445]
    assert erg.kranstarts == [(60_000, 0, 2, 0), (298_853, 0, 2, 1), (477_581, 0, 2, 2), (634_934, 0, 0, 0)] and erg.ende == 802_037
    assert vm.kennzahlen(t, erg)["zugdauer_s"] == [542.445]
    wahlen = [s[1:] for s in erg.saetze if s[0] == "bahn_wahl"]
    assert wahlen == [(298_853, 0, ("B", 160_000, 2, 1), (("S", 141_228, 0, 0), ("B", 160_000, 2, 1), ("B", 260_000, 2, 2))),
                      (477_581, 0, ("B", 260_000, 2, 2), (("S", 141_228, 0, 0), ("B", 260_000, 2, 2)))]
    for regel in ("B0", "B1", "B3"):
        erg, t = _beispiel(regel)
        assert erg.kranstarts == [(60_000, 0, 2, 0), (298_853, 0, 0, 0), (453_670, 0, 2, 1), (642_148, 0, 2, 2)] and erg.ende == 799_501, regel
        assert vm.kennzahlen(t, erg)["zugdauer_s"] == [707.012] and [t.zub[m][7] for m in range(3)] == [201_489, 642_148, 707_012]
    # B3 dringend: Schwelle 180 000 < Zugalter 298 853: wie B2; Schwelle 360 000: wie B1
    erg, _ = _beispiel("B3", frist_h=0.05, reserve_min=0.0)
    assert erg.kranstarts[1] == (298_853, 0, 2, 1)
    erg, _ = _beispiel("B3", frist_h=0.1, reserve_min=0.0)
    assert erg.kranstarts[1] == (298_853, 0, 0, 0)


def test_bahn_md_beispiel_zug_nach_dem_schiffsende():
    for h, kommt, ende, erste in ((0.02, True, 874_037, (132_000, 0, 2, 0)), (0.025, False, 282_081, (141_228, 0, 0, 0)), (1.0, False, 3_600_000, (141_228, 0, 0, 0))):
        bahn = vb.Bahn(zuege=(h,), container=3, bloecke_je_zug=1, fahrt_min=1, spiel_s=100, regel="B2")
        erg, t = vb.laufe(mini(), 7000, vb.Land(), bahn, protokoll=True)
        assert (sorted(t.zug) == [0]) == kommt and (t.zug_entfallen == []) == kommt
        assert erg.ende == ende and erg.kranstarts[0] == erste
