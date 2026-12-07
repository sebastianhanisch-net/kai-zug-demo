"""Vorgerechnete Werte: vollständig, in sich stimmig, und eine Auswahl wird neu gerechnet."""

import math

import pytest

import generate_precomputed as gen
import zug_constants as C
import zug_evaluation as ev


def _spiel_container(fall: str):
    """(Spiel in Sekunden, Container je Zug, Zahl der Züge) eines Falls der Zellen."""
    container = 90 if fall.startswith("E1") else 30 if fall.startswith("E2") else C.ZUG_CONTAINER
    spiel = 60 if fall.startswith(("E5_60", "T60")) else 240 if fall.startswith(("E5_240", "T240")) else C.SPIEL_STANDARD
    return spiel, container, 5 if fall.startswith("E3") else 3


def test_raster_ist_vollstaendig(vorgerechnet):
    erwartet = {ev.schluessel_fall(*a) for a in gen.auftraege()}
    assert len(erwartet) == len(gen.auftraege()) == 138
    assert set(vorgerechnet["zellen"]) == erwartet
    assert vorgerechnet["seeds"] == list(C.MESS_SEEDS) and len(C.MESS_SEEDS) == 50 and (C.MESS_SEEDS[0], C.MESS_SEEDS[-1]) == (8000, 8049)
    assert len(erwartet) * len(C.MESS_SEEDS) == C.SOLL_LAEUFE == 6_900
    je_betrieb = {b: sum(a[0] == b for a in gen.auftraege()) for b in C.BETRIEBE}
    assert je_betrieb == {"laden": 69, "loeschen": 69}                              # 42 Raster, 18 Empfindlichkeit, 9 Taktmessung
    assert sum(1 for a in gen.auftraege() if a[3] in ev.FAELLE) == 84 and sum(1 for a in gen.auftraege() if a[3][0] == "T") == 18 and sum(1 for a in gen.auftraege() if a[3][0] == "E") == 36


def test_jede_einstellung_der_seite_mit_lkw_hat_eine_zelle(vorgerechnet):
    """Jede Auswahl der Seitenleiste bei Spiel 120 s mit Lkw bei Last* (Betrieb × Bauart × Fahrzeuge × Bahnregel, mit beiden Fristen) ist vorgerechnet."""
    for betrieb in C.BETRIEBE:
        for bauart, fz in C.EINST:
            for regel in (C.KEIN_ZUG, *C.REGELN):
                for frist in C.FRISTEN:
                    name = ev.fall(regel, "last", C.SPIEL_STANDARD, frist, bauart, fz)
                    assert name is not None and ev.schluessel_fall(betrieb, bauart, fz, name) in vorgerechnet["zellen"], (betrieb, bauart, fz, regel, frist)


def test_jede_einstellung_des_taktes_hat_eine_zelle(vorgerechnet):
    """Die Takte 60 und 240 s sind nur für Rahmen mit 6 Fahrzeugen und die Regeln B1 bis B3 vorgerechnet (mit beiden Fristen); für alles andere sagt `fall` None, und die Seite schreibt „nicht vorgerechnet“."""
    for betrieb in C.BETRIEBE:
        for spiel in (60, 240):
            for regel in C.REGELN:
                for frist in C.FRISTEN:
                    for bauart, fz in C.EINST:
                        name = ev.fall(regel, "last", spiel, frist, bauart, fz)
                        if (bauart, fz) == (C.EMP_BAUART, C.EMP_FLOTTE) and regel != "B0":
                            assert name is not None and ev.schluessel_fall(betrieb, bauart, fz, name) in vorgerechnet["zellen"], (betrieb, spiel, regel, frist)
                        else:
                            assert name is None, (spiel, regel, frist, bauart, fz)


def test_zug_ohne_lkw_ist_nur_bei_spiel_120_vorgerechnet(vorgerechnet):
    for bauart, fz in C.EINST:
        assert ev.fall("B1", "keine", C.SPIEL_STANDARD, "drei", bauart, fz) == "Z1" and ev.fall("B2", "keine", C.SPIEL_STANDARD, "passend", bauart, fz) == "Z2"
        assert ev.fall("B0", "keine", C.SPIEL_STANDARD, "drei", bauart, fz) is None and ev.fall(C.KEIN_ZUG, "keine", C.SPIEL_STANDARD, "drei", bauart, fz) is None
        assert ev.fall("B2", "keine", 240, "drei", bauart, fz) is None


def test_felder_und_plausibilitaet(vorgerechnet):
    for name, z in vorgerechnet["zellen"].items():
        assert set(z) == set(ev.ALLE_FELDER) | {"fehler"}, name
        assert all(len(z[f]) == 50 for f in ev.ALLE_FELDER), name
        assert z["fehler"] == [], name
        assert all(s == ev.STATUS_OK for s in z["status"]), name                       # kein Lauf verklemmt, keiner mit Fehler
        assert all(f == 0 for f in z["funde"]) and all(f == 0 for f in z["regel_funde"]), name       # Protokollprüfer und Regelzähler finden nichts
        assert all(0 < x < C.LAUFLAENGE_H for x in z["dauer_h"]), name                 # unter der Schranke der Lauflänge
        assert all(0 < x < 100 for x in z["ganz"]), name
        assert all(x == 0 for x in z["zub_fehlend"]), name                              # jeder Zubringer ist bedient
        betrieb, bauart, fz, fall = name.split("|")
        if fall == "R0":
            assert all(x == 0 for x in z["n_zuege"]) and all(x is None for x in z["frist_gehalten"]) and all(x == 0 for x in z["n_zub"]), name
            continue
        spiel, container, zuege = _spiel_container(fall)
        assert all(x + y == zuege for x, y in zip(z["n_zuege"], z["n_zuege_entfallen"], strict=True)) and all(x == 0 for x in z["n_zuege_entfallen"]), name
        assert all(x == zuege * container for x in z["n_zub"]), name
        assert all(0 <= x <= 1 for x in z["frist_gehalten"]), name
        untergrenze_s = (C.FAHRT_MIN + (container - 1) * spiel / 60) * 60
        assert all(untergrenze_s <= mittel <= maximum for mittel, maximum in zip(z["zugdauer_mittel_s"], z["zugdauer_max_s"], strict=True)), name     # keine Zugdauer unter der Untergrenze
        assert all(0 < x <= 1 for x in z["ausl_bahn"]) and all(0 < x <= 1 for x in z["ausl_see"]), name
        if fall in ("Z1", "Z2"):
            assert all(x is None for x in z["lkw_platz_s"]) and all(x is None for x in z["lkw_kran_s"]) and all(a == 0 for a in z["ausl_land"]), name    # ohne Lkw gibt es keine Lkw-Werte


def test_brueckengrenze_ist_obergrenze(vorgerechnet):
    """Kein Lauf ist schneller als die Brückengrenze desselben Zufalls-Seeds."""
    for name, z in vorgerechnet["zellen"].items():
        assert all(x <= g + 1e-5 for x, g in zip(z["ganz"], z["g"], strict=True)), name


def test_grenze_haengt_nicht_am_zug(vorgerechnet):
    """G folgt allein aus den gezogenen Dauern der Brücke: gleich für alle Fälle einer Anlage (Betrieb, Bauart, Fahrzeuge), auch für die Fälle der Empfindlichkeit und der Taktmessung."""
    je = {}
    for name, z in vorgerechnet["zellen"].items():
        betrieb, bauart, fz, fall = name.split("|")
        je.setdefault((betrieb, bauart, fz), []).append((fall, z["g"]))
    for schluessel, listen in je.items():
        assert all(g == listen[0][1] for _, g in listen), schluessel


def test_ohne_zug_ist_ein_lauf_ohne_zugwerte(vorgerechnet):
    """R0 hat keine Zubringerwerte; B0 bis B3 haben dieselbe Zahl Zubringer (162 je Lauf)."""
    for betrieb in C.BETRIEBE:
        for bauart, fz in C.EINST:
            assert all(x == 162 for x in vorgerechnet["zellen"]["%s|%s|%d|B2" % (betrieb, bauart, fz)]["n_zub"])


def _pruefe(auftrag, erwartet: dict, index):
    seeds = list(C.MESS_SEEDS)
    neu = gen.rechne(auftrag, seeds=[seeds[i] for i in index])
    for feld in ev.ALLE_FELDER:
        for i, x in zip(index, neu[feld], strict=True):
            e = erwartet[feld][i]
            assert (x is None) == (e is None), (auftrag, feld, i)
            if x is not None:
                assert math.isclose(x, e, rel_tol=1e-9, abs_tol=2e-6), (auftrag, feld, i)


@pytest.mark.parametrize("auftrag", [
    ("laden", "RAHMEN", 6, "R0"), ("laden", "ATT", 3, "B0"), ("laden", "STRADDLE", 6, "B3"), ("loeschen", "STRADDLE", 3, "B2"), ("loeschen", "ATT", 6, "B1"),
    ("laden", "RAHMEN", 3, "Z1"), ("loeschen", "ATT", 3, "Z2"), ("laden", "RAHMEN", 6, "E1_B2"), ("laden", "RAHMEN", 6, "E3_B3"), ("loeschen", "RAHMEN", 6, "E4_B3"),
    ("laden", "RAHMEN", 6, "E5_240_B2"), ("loeschen", "RAHMEN", 6, "T240_B1"), ("laden", "RAHMEN", 6, "T60_B2"),
])
def test_stichprobe_neu_gerechnet(vorgerechnet, auftrag):
    _pruefe(auftrag, vorgerechnet["zellen"][ev.schluessel_fall(*auftrag)], (0, 49))
