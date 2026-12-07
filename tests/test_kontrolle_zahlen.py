"""Kontrolle gegen die Rohdaten der Bestätigungsmessung (derselbe Baustein, dieselben Zufalls-Seeds 8000 bis 8049, vor dem Bau der Demo gerechnet).

Die Demo hat die 6 900 Läufe der Bestätigung (6 000 im Raster mit Empfindlichkeit, 900 der Taktmessung) ein zweites Mal gerechnet (`generate_precomputed.py`, mit dem Kern der Demo statt
der Messbausteine `vm_bahn` und `vm_bahn_maass`). Hier werden die Rohdaten Lauf für Lauf mit den vorgerechneten Werten verglichen (Umschlag und Dauer auf 1e-9, die übrigen Felder
auf ihre Rundung) und die Aussagen F1 bis F7 aus den Rohdaten mit eigenem Code neu berechnet (ohne `zug_urteile`); jeder Unterschied ist ein Fehler im Bau.
Die Rohdaten liegen außerhalb dieses Ordners (`terminalsimulation-planung/stueck7/ergebnisse/`); fehlen sie, wird übersprungen."""

import json
import math
from pathlib import Path

import pytest

import zug_constants as C
import zug_evaluation as ev
import zug_urteile as u

ERG = Path(__file__).resolve().parents[2] / "terminalsimulation-planung" / "stueck7" / "ergebnisse"
ROH, ROH_TAKT = ERG / "roh_bestaetigung.json", ERG / "roh_takt_bestaetigung.json"
pytestmark = pytest.mark.skipif(not (ROH.exists() and ROH_TAKT.exists()), reason="die Rohdaten liegen nicht neben dem Demo-Ordner")
TOL = 1e-9
EINST = list(C.EINST)
EMP = u.EMP
QUELLE = {"g": "g_ganz"}                      # Feld der Demo → Feld der Rohdaten (alle übrigen heißen gleich)


@pytest.fixture(scope="module")
def roh():
    return json.loads(ROH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def roh_takt():
    return json.loads(ROH_TAKT.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def index(roh, roh_takt):
    """(Betrieb, Bauart, Fahrzeuge, Name) → {Seed: Lauf}; die Taktmessung als `T<Spiel>_<Regel>` (Rahmen, 6 Fahrzeuge)."""
    aus = {}
    for x in roh:
        betrieb, bauart, fz, name, seed = x["fall"]
        aus.setdefault((betrieb, bauart, fz, name), {})[seed] = x
    for x in roh_takt:
        betrieb, spiel, regel, seed = x["fall"]
        aus.setdefault((betrieb, *EMP, "T%d_%s" % (spiel, regel)), {})[seed] = x
    return aus


def _stellen(feld):
    """Genauigkeit, mit der die Demo ein Feld speichert."""
    if feld in ev.ZUSATZ:
        return 6
    return ev.FELDER[feld][1] if feld in ev.FELDER else None


def test_jeder_lauf_gleich(roh, roh_takt, index, vorgerechnet):
    """Alle 6 900 Zellenläufe: Umschlag und Dauer auf 1e-9, die übrigen Felder auf die Rundung, Status und Funde."""
    zahl = 0
    for key, z in vorgerechnet["zellen"].items():
        betrieb, bauart, fz, name = key.split("|")
        zeilen = index[(betrieb, bauart, int(fz), name)]
        assert sorted(zeilen) == list(vorgerechnet["seeds"]), key
        assert z["fehler"] == [], key
        for i, seed in enumerate(vorgerechnet["seeds"]):
            x = zeilen[seed]
            assert not x["verklemmt"] and z["status"][i] == ev.STATUS_OK, (key, seed)
            assert z["funde"][i] == x["funde"] == 0 and z["regel_funde"][i] == x["regel_funde"] == 0, (key, seed)
            assert abs(z["dauer_h"][i] - x["dauer_h"]) <= TOL, (key, seed)
            for feld in (*ev.FELDER, *ev.ZUSATZ):
                q = x.get(QUELLE.get(feld, feld))
                if q is None:
                    assert z[feld][i] is None, (key, seed, feld)
                    continue
                st = _stellen(feld)
                tol = TOL if st is None else 0.5 * 10 ** (-st) + TOL
                assert z[feld][i] is not None and abs(z[feld][i] - q) <= tol, (key, seed, feld, z[feld][i], q)
            zahl += 1
    assert zahl == C.SOLL_LAEUFE == 6_900 == len(roh) + len(roh_takt)


def _mittel(xs):
    return sum(xs) / len(xs)


def _se(xs):
    m = _mittel(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) / math.sqrt(len(xs))


def _w(index, betrieb, e, name, feld="ganz"):
    zeilen = index[(betrieb, e[0], e[1], name)]
    return [zeilen[s][feld] for s in sorted(zeilen)]


def _halten(index, betrieb, e, name):
    return _mittel(_w(index, betrieb, e, name, "frist_gehalten"))


def test_f1_bis_f5_aus_den_rohdaten(index, vorgerechnet):
    """F1 bis F5 mit eigenem Code aus den Rohdaten, gegen die Rechnungen der Seite und gegen die Zahlen der Bestätigung (`stueck7/auswertung_ausgabe_bestaetigung.txt`)."""
    f1, f2, f3, f4, f5 = u.f1(vorgerechnet), u.f2(vorgerechnet), u.f3(vorgerechnet), u.f4(vorgerechnet), u.f5(vorgerechnet)
    erg = {}
    for b in C.BETRIEBE:
        n1 = n2 = n3 = n4 = n5 = 0
        for i, e in enumerate(EINST):
            a1, a2, a3 = (_halten(index, b, e, r) for r in C.EMP_REGELN)
            assert abs(f1[b][i]["anteil"] - a1) <= 1e-6 and abs(f2[b][i]["anteil"] - a2) <= 1e-6
            n1 += a1 < 0.5
            n2 += a2 >= 0.9
            u0, u1, u2, u3 = (_w(index, b, e, n) for n in ("R0", "B1", "B2", "B3"))
            d = [p - q for p, q in zip(u1, u2, strict=True)]
            assert abs(f3[b][i]["diff"] - _mittel(d)) <= TOL and abs(f3[b][i]["se"] - _se(d)) <= TOL
            n3 += _mittel(d) >= 0.02 * _mittel(u1) and _mittel(d) >= 2 * _se(d)
            k1, k2 = _w(index, b, e, "B1", "lkw_kran_s"), _w(index, b, e, "B2", "lkw_kran_s")
            dk = [q - p for p, q in zip(k1, k2, strict=True)]
            assert abs(f4[b][i]["diff"] - _mittel(dk)) <= 1e-3
            n4 += _mittel(dk) >= 0.1 * _mittel(k1) and _mittel(dk) >= 2 * _se(dk)
            spar = [100 * (c - a) / z for z, a, c in zip(u0, u2, u3, strict=True)]
            assert abs(f5[b][i]["spar"] - _mittel(spar)) <= 1e-7
            n5 += a3 >= 0.9 and _mittel(spar) >= 1.0
        erg[b] = (n1, n2, n3, n4, n5)
    assert erg == {C.LADEN: (6, 6, 6, 6, 6), C.LOESCHEN: (6, 6, 6, 6, 4)}
    e = u.erfuellt(vorgerechnet)
    assert e["F1"] and e["F2"] and e["F3"] and e["F4"] and e["F5"] and e["F6b"] and e["F7"] and not e["F6"]


def test_f6_verfehlt_aus_den_rohdaten(index, vorgerechnet):
    """F6 (Frist fest 3 Stunden, Spiel 60 und 240 s): bei 240 s hält B2 keinen Zug seine Frist, weil sie unter der Untergrenze der Zugdauer liegt: verfehlt."""
    f6 = u.f6(vorgerechnet)
    for b in C.BETRIEBE:
        for spiel in (60, 240):
            a1, a2 = (_halten(index, b, EMP, "E5_%d_%s" % (spiel, r)) for r in ("B1", "B2"))
            x = f6["je"][(b, spiel)]
            assert abs(x["a1"] - a1) <= 1e-6 and abs(x["a2"] - a2) <= 1e-6
            assert x["ok"] == (a1 < 0.5 and a2 >= 0.9) == (spiel == 60)
        assert _halten(index, b, EMP, "E5_240_B2") == 0.0
    assert f6["ok"] is False
    assert [round(f6["untergrenze_h"][s], 2) for s in C.SPIELE] == [0.95, 1.83, 3.60]


def test_f6b_aus_den_rohdaten(index, vorgerechnet):
    """F6b: bei passender Frist (Untergrenze + 70 Minuten) gelten die Aussagen bei 60 und 240 s weiter: die Zahlen der Taktmessung."""
    f6b = u.f6b(vorgerechnet)
    soll = {(C.LADEN, 60): (0.0, 1.0, 12.9), (C.LADEN, 240): (0.38, 1.0, 11.1), (C.LOESCHEN, 60): (0.0, 1.0, 20.1), (C.LOESCHEN, 240): (0.247, 1.0, 19.8)}
    for (b, spiel), (h1, h2, prozent) in soll.items():
        a1, a2 = (_halten(index, b, EMP, "T%d_%s" % (spiel, r)) for r in ("B1", "B2"))
        assert abs(a1 - h1) <= 5e-4 and abs(a2 - h2) <= 5e-4, (b, spiel)
        u1, u2 = (_w(index, b, EMP, "T%d_%s" % (spiel, r)) for r in ("B1", "B2"))
        d = [p - q for p, q in zip(u1, u2, strict=True)]
        assert round(100 * _mittel(d) / _mittel(u1), 1) == prozent and _mittel(d) / _se(d) >= 30
        assert abs(f6b["je"][(b, spiel)]["diff"] - _mittel(d)) <= TOL
    assert f6b["ok"] is True


def test_f7_aus_den_rohdaten(roh, roh_takt, vorgerechnet):
    """F7: 6 900 Läufe, keiner verklemmt, keine Funde, jeder Zubringer bedient, längster Lauf 29,6 Stunden."""
    alle = roh + roh_takt
    r = u.f7(vorgerechnet)
    assert r["laeufe"] == len(alle) == 6_900 and r["verklemmt"] == sum(x["verklemmt"] for x in alle) == 0
    assert r["funde"] == sum(x["funde"] for x in alle) == 0 and r["regel_funde"] == sum(x["regel_funde"] for x in alle) == 0
    assert r["zub_fehlend"] == sum(x["zub_fehlend"] for x in alle) == 0 and r["ueber"] == 0
    assert abs(r["laengster"] - max(x["dauer_h"] for x in alle)) <= TOL and round(r["laengster"], 1) == 29.6
    assert r["ok"] is True
