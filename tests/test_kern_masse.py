"""Maße an von Hand nachrechenbaren Zeiten (KERN.md, Abschnitt 10)."""

import pytest

import tk_masse as tm

H = tm.STUNDE_MS


def test_umschlag_zaehlt_nur_die_gemessenen_container():
    # eine Brücke, fertig nach 1, 2, 4, 8, 16 Stunden-Hundertsteln; gemessen Container 1 und 2: von T(0) bis T(2)
    z = [[H // 100 * x for x in (1, 2, 4, 8, 16)]]
    assert tm.fenster(z[0], 1, 3) == (H // 100, 4 * H // 100)
    assert tm.umschlag_abschnitt(z, 1, 3) == pytest.approx(2 / 0.03)


def test_ohne_vorlauf_beginnt_das_fenster_bei_null():
    z = [[H, 2 * H, 3 * H]]
    assert tm.umschlag_abschnitt(z, 0, 3) == pytest.approx(1.0)


def test_mittel_ueber_die_bruecken_nicht_ueber_die_zeiten():
    # Brücke 0: 2 Container in 2 h = 1/h; Brücke 1: 2 Container in 1 h = 2/h; Mittel 1,5/h
    z = [[H, 2 * H, 3 * H], [H, H + H // 2, 2 * H]]
    assert tm.umschlag_abschnitt(z, 1, 3) == pytest.approx(1.5)


def test_kein_wert_ohne_container_oder_dauer():
    assert tm.umschlag_abschnitt([[5, 6, 7]], 2, 2) is None
    assert tm.umschlag_abschnitt([[5, 6, 7]], 3, 1) is None
    assert tm.umschlag_abschnitt([[5, 5, 5]], 1, 3) is None
    assert tm.umschlag_abschnitt([[1, 2, 3], [4, 4, 4]], 1, 3) is None


def test_zeiten_je_bruecke_ordnet_nach_containernummer():
    assert tm.zeiten_je_bruecke([(7, 1, 0), (3, 0, 0), (9, 0, 1)], 2) == [[3, 9], [7]]


def test_wartezeit_wird_auf_das_fenster_beschnitten():
    # Fenster der Brücke: Fertigzeit Container 0 (100) bis Container 2 (300); Wartezeiten 90–120 und 250–260 → 20 + 10 von 200
    kopf = {"n_bruecken": 1, "n_container": 4}
    saetze = [("warten_a", 90, 0), ("fertig", 100, 0, 0), ("ueb_a", 120, 0, 1), ("fertig", 200, 0, 1),
              ("warten_a", 250, 0), ("ueb_a", 260, 0, 2), ("fertig", 300, 0, 2), ("fertig", 400, 0, 3)]
    assert tm.brueckenwartezeit(kopf, saetze, 1, 1) == pytest.approx(30 / 200)
