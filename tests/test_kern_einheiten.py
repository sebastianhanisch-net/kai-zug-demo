"""Kleine Einheiten: Zeiten von Hand, Zufallsbausteine, Regeln."""

import math

import numpy as np
import pytest

import tk_anlage as an
import tk_regeln as rg
import tk_zufall as zf


def test_runde_halb_aufwaerts():
    assert an.runde(0.0005) == 1
    assert an.runde(0.00049) == 0
    assert an.runde(33.6) == 33_600


def test_zeit_strecke_beide_aeste():
    # 80 m bei 4 m/s und 0,5 m/s²: ab 32 m wird das Höchsttempo erreicht → 20 s + 8 s
    assert an.zeit_strecke(80, 4.0, 0.5) == pytest.approx(28.0)
    # 8 m: Dreiecksprofil → 2·sqrt(16) = 8 s
    assert an.zeit_strecke(8, 4.0, 0.5) == pytest.approx(8.0)
    assert an.zeit_strecke(0, 4.0, 0.5) == 0.0


def test_fahrzeit_bruecke0_block0():
    # Brücke 0 (40, 0), Block 0 (20, 60): 80 m → 28 s · 1,2 = 33,6 s
    m = an.fahrzeiten(3, 6, 1.2, False)
    assert m[0][3] == m[3][0] == 33_600
    assert m[3][3] == 0
    assert an.fahrzeiten(3, 6, 1.2, True)[0][3] == 0


def test_kran_fahrt_dreiecksprofil():
    # 1 Bay = 6,5 m: 2·sqrt(6,5/0,4) = 8,062258 s
    assert an.kran_fahrt((0, 0), (1, 0)) == 8_062
    # beide Achsen gleichzeitig: die längere zählt
    assert an.kran_fahrt((0, 0), (1, 9)) == max(8_062, an.runde(2.8 * 9 / 1.0 + 1.0 / 0.3))


def test_greifzeit_von_hand():
    # Höhe 1,5: d = 11,5 → leer 11,983333 s + 2 s + beladen 20,880952 s
    assert an.greifzeit(an.HOEHE_ATT) == 34_864
    # Boden: d = 13 → 13,233333 + 2 + 23,380952
    assert an.greifzeit(an.HOEHE_BODEN) == 38_614


def test_splitmix_bekannter_wert():
    assert zf.splitmix_erste(0) == 0xE220A8397B1DCDAF


def test_rechenfunktionen_nah_an_math():
    x = zf.gleichverteilt(12345, 4000)
    positiv = np.maximum(x, 1e-12)
    for eigene, vorlage, werte in ((zf.ln, math.log, positiv), (zf.exp, math.exp, 6.0 * x - 3.0),
                                   (zf.cos, math.cos, 2.0 * math.pi * x)):
        soll = np.array([vorlage(v) for v in werte.tolist()])
        assert np.max(np.abs(eigene(werte) - soll)) < 3e-15 * max(1.0, np.max(np.abs(soll)))


def test_blockfolge_ist_je_container_unabhaengig_von_der_laenge():
    for b in range(3):
        lang = an.blockfolge(1, b, 3000, 6)
        assert an.blockfolge(1, b, 100, 6) == lang[:100]
        u = zf.gleichverteilt(zf.strom_zustand(1, 1, b), 3000)
        assert list(lang) == [int(x * 6) for x in u.tolist()]
        assert set(lang) == set(range(6))
        assert all(400 < lang.count(j) < 600 for j in range(6))      # 500 erwartet, 4,9 Standardabweichungen
        assert len({lang[:600].count(j) for j in range(6)}) > 1      # keine feste Anzahl je Block


def test_alle_containerdaten_eines_kurzen_laufs_stehen_vorn_im_langen():
    kurz, lang = (an.zieh_daten(an.Anlage(n_fahrzeuge=1, n_container=n, stillstand=True), 7) for n in (50, 400))
    for name in ("block", "bay", "reihe", "lage", "schiff_ms", "stillstand_ms"):
        assert getattr(kurz, name) == tuple(x[:50] for x in getattr(lang, name)), name


def test_daten_unabhaengig_von_variante_und_plaetzen():
    a = an.Anlage(n_fahrzeuge=3)
    b = a.mit(variante=an.STRADDLE, n_fahrzeuge=30, plaetze_bruecke=12, betrieb=an.LADEN)
    assert an.zieh_daten(a, 4) == an.zieh_daten(b, 4)
    assert an.zieh_daten(a, 4) != an.zieh_daten(a, 5)


def test_schiffsseite_mittel_und_stillstand():
    ohne, anteil = an.schiffsseiten(3, 0, 20_000, 10.0, 50.0, False)
    assert set(anteil) == {0}
    assert sum(ohne) / len(ohne) == pytest.approx(60_000, rel=0.01)
    mit, anteil = an.schiffsseiten(3, 0, 20_000, 10.0, 50.0, True)
    assert all(m - s == o for m, s, o in zip(mit, anteil, ohne))
    zahl = sum(1 for s in anteil if s)
    assert 140 <= zahl <= 260                       # erwartet 1 % von 20 000


def test_anlage_weist_unsinn_ab():
    with pytest.raises(ValueError):
        an.Anlage(n_fahrzeuge=3, variante="AGV")
    with pytest.raises(ValueError):
        an.Anlage(n_fahrzeuge=0)
    with pytest.raises(TypeError):
        an.Anlage(3)                                # nur Schlüsselwörter


def _lage(freie, bruecken):
    dt = an.fahrzeiten(3, 6, 1.2, False)
    return rg.Lage(0, tuple(freie), tuple(bruecken), dt)


def test_f1_laengst_freies_fahrzeug():
    lage = _lage([rg.FreiesFahrzeug(0, 50, 3), rg.FreiesFahrzeug(1, 20, 3), rg.FreiesFahrzeug(2, 20, 3)],
                 [rg.BrueckenLage(0, 0, True, 0)])
    assert rg.f1(lage) == (1, 0)


def test_f1_bruecke_reihenfolge_der_merkmale():
    fz = [rg.FreiesFahrzeug(0, 0, 3)]                # steht an Block 0, näher an Brücke 0 als an Brücke 2
    assert rg.f1(_lage(fz, [rg.BrueckenLage(0, 2, True, 0), rg.BrueckenLage(2, 1, True, 2)])) == (0, 2)
    assert rg.f1(_lage(fz, [rg.BrueckenLage(0, 1, True, 0), rg.BrueckenLage(2, 1, True, 2)])) == (0, 0)
    assert rg.f1(_lage(fz, [rg.BrueckenLage(1, 1, True, 0), rg.BrueckenLage(2, 1, True, 0)])) == (0, 1)
    assert rg.f1(_lage(fz, [rg.BrueckenLage(0, 0, False, None), rg.BrueckenLage(2, 5, True, 2)])) == (0, 2)
    assert rg.f1(_lage(fz, [rg.BrueckenLage(0, 0, False, None)])) is None


def test_k1_laengste_wartezeit_dann_bruecke():
    a = (rg.Auftrag(30, 0, 1), rg.Auftrag(10, 2, 9), rg.Auftrag(10, 1, 4))
    assert rg.k1(a) == rg.Auftrag(10, 1, 4)
