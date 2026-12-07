"""Kennzahlen, Schlüssel und Zahlenformate an von Hand nachrechenbaren Fällen; der Lauf ohne Zug ist der Land-Baustein und der Kern (Stufe 1 der Prüfleiter)."""

import math

import pytest

import tk_anlage as an
import ts_land
import ts_sim
import zug_constants as C
import zug_evaluation as ev


def test_anlage_zaehlt_den_pool_aus_drei_bruecken():
    a = ev.anlage(an.ATT, 6, "loeschen")
    assert (a.n_bruecken, a.n_fahrzeuge, a.plaetze_block, a.n_container, a.betrieb, a.variante) == (3, 18, 4, 500, "loeschen", an.ATT)


def test_feste_anlage_der_konstanten():
    assert (C.N_BRUECKEN, C.N_BLOECKE, C.N_CONTAINER, C.PLAETZE, C.FENSTER) == (3, 6, 500, 4, 4)
    a = ev.anlage(an.RAHMEN, 6, "laden")
    assert (a.n_bloecke, a.n_container, a.plaetze_block) == (C.N_BLOECKE, C.N_CONTAINER, C.PLAETZE)


def test_land_und_bahn_der_einstellung():
    assert ev.land("laden").last == 4.0 and ev.land("loeschen").last == 2.0 and ev.land("laden", lkw=False).last == 0.0
    b = ev.bahn("B3")
    assert (b.zuege, b.container, b.bloecke_je_zug, b.abholung, b.fahrt_min, b.spiel_s, b.frist_h, b.reserve_min, b.regel) == ((2.0, 6.0, 10.0), 54, 2, 0.5, 4, 120, 3.0, 90, "B3")
    assert ev.bahn(C.KEIN_ZUG).zuege == () and ev.bahn("B2", 240, 286).spiel_s == 240 and ev.bahn("B2", 240, 286).frist_h == pytest.approx(286 / 60)
    assert ev.bahn("B1", container=90, bloecke_je_zug=3).container == 90
    assert ev.frist_min("drei", 240) == 180 and ev.frist_min("passend", 60) == 127 and ev.frist_min("passend", 120) == 180 and ev.frist_min("passend", 240) == 286


def test_untergrenze_und_frist_passend():
    assert [C.untergrenze_min(s) for s in C.SPIELE] == [57.0, 110.0, 216.0]
    assert [C.frist_passend_min(s) for s in C.SPIELE] == [127.0, 180.0, 286.0]


def test_fall_der_seite():
    assert ev.fall(C.KEIN_ZUG, "last", 240, "passend") == "R0" and ev.fall("B2", "last", 120, "drei") == "B2" and ev.fall("B0", "last", 120, "passend") == "B0"
    assert ev.fall("B1", "keine", 120, "drei") == "Z1" and ev.fall("B2", "keine", 120, "drei") == "Z2" and ev.fall("B3", "keine", 120, "drei") is None
    assert ev.fall("B2", "last", 240, "drei") == "E5_240_B2" and ev.fall("B3", "last", 60, "passend") == "T60_B3" and ev.fall("B0", "last", 240, "drei") is None
    assert ev.fall("B2", "last", 240, "drei", an.ATT, 6) is None and ev.fall("B2", "last", 120, "drei", an.ATT, 6) == "B2"


def test_konfig_der_zellen():
    land, bahn = ev.konfig("laden", "R0")
    assert land.last == 4.0 and bahn.zuege == ()
    land, bahn = ev.konfig("loeschen", "Z2")
    assert land.last == 0.0 and bahn.regel == "B2" and bahn.zuege == (2.0, 6.0, 10.0)
    land, bahn = ev.konfig("laden", "E1_B1")
    assert (bahn.container, bahn.bloecke_je_zug, bahn.regel, bahn.spiel_s, bahn.frist_h) == (90, 3, "B1", 120, 3.0)
    assert ev.konfig("laden", "E2_B2")[1].container == 30 and ev.konfig("laden", "E3_B3")[1].zuege == (2.0, 4.0, 6.0, 8.0, 10.0)
    assert ev.konfig("laden", "E4_B3")[1].frist_h == 2.0 and ev.konfig("laden", "E5_60_B1")[1].spiel_s == 60 and ev.konfig("laden", "E5_240_B1")[1].frist_h == 3.0
    bahn = ev.konfig("laden", "T240_B2")[1]
    assert bahn.spiel_s == 240 and bahn.frist_h == pytest.approx(286 / 60) and bahn.regel == "B2"


def test_schluessel_und_zugriff():
    assert ev.schluessel_fall("laden", "RAHMEN", 6, "E2_B1") == "laden|RAHMEN|6|E2_B1"
    daten = {"zellen": {"laden|RAHMEN|6|B2": {"ganz": [1.0, None]}}}
    assert ev.zelle(daten, "laden", "RAHMEN", 6, "B2") == [1.0, None]
    assert ev.beendet([1.0, None, 3.0]) == [1.0, 3.0] and ev.mittel([1.0, 3.0]) == 2.0


def test_mittel_und_standardfehler():
    assert ev.standardfehler([1.0, 3.0]) == pytest.approx(1.0)                  # s = √2, durch √2
    assert ev.standardfehler([5.0, 5.0, 5.0]) == 0.0


def test_differenz_gepaart():
    v = ev.differenz([11.0, 13.0], [10.0, 10.0])
    assert (v.mittel, v.n) == (2.0, 2) and v.prozent == pytest.approx(20.0) and v.se == pytest.approx(math.sqrt(2) / math.sqrt(2) * 1.0)
    assert not ev.differenz([10.1, 10.1, 10.1], [10.0, 10.0, 10.0]).deutlich()          # 1 % < 2 %
    assert ev.differenz([10.5, 10.4, 10.6], [10.0, 10.0, 10.0]).deutlich()
    assert not ev.differenz([12.0, 8.0, 12.0, 8.0], [10.0] * 4).deutlich()               # Mittel 0 bei großer Streuung
    assert ev.differenz([11.0, 12.0, None], [10.0, 10.0, 10.0]).n == 2                                # ein verklemmter Lauf fällt aus beiden Seiten weg


def test_formate():
    assert ev.vorzeichen(5.25) == "+5,2" and ev.vorzeichen(-0.31) == "−0,3" and ev.vorzeichen(0.04) == "±0,0" and ev.vorzeichen(-0.04) == "±0,0"
    assert ev.komma(12.345) == "12,3" and ev.komma(0.987, 0) == "1"
    assert ev.tausend(3303.4) == "3 303" and ev.tausend(6900) == "6 900" and ev.tausend(999) == "999" and ev.tausend(-1234.56, 1) == "−1 234,6" and ev.tausend(1234567) == "1 234 567"


@pytest.mark.parametrize("betrieb", ["laden", "loeschen"])
def test_ohne_zug_und_ohne_lkw_ist_der_kern(betrieb):
    """Zug = (), Last 0: derselbe Lauf wie im Kern, Satz für Satz (Stufe 1 der Prüfleiter, in der Demo)."""
    a = an.Anlage(variante=an.RAHMEN, betrieb=betrieb, n_fahrzeuge=6, n_container=250)
    kern = ts_sim.laufe(a, 7, protokoll=True)
    neu = ev.einzellauf(a, ev.land(betrieb, lkw=False), ev.bahn(C.KEIN_ZUG), 7)
    assert neu.saetze == kern.saetze and not neu.verklemmt and neu.zuege == []


@pytest.mark.parametrize("betrieb", ["laden", "loeschen"])
def test_ohne_zug_mit_lkw_ist_der_land_baustein(betrieb):
    """Zug = (), Lkw bei Last*: derselbe Lauf wie im Land-Baustein mit der Landregel Ä (Stufe 1 der Prüfleiter, in der Demo)."""
    a = an.Anlage(variante=an.ATT, betrieb=betrieb, n_fahrzeuge=6, n_container=250)
    land = ev.land(betrieb)
    erg, _ = ts_land.laufe(a, 7, ts_land.Land(last=land.last), "A", protokoll=True)
    neu = ev.einzellauf(a, land, ev.bahn(C.KEIN_ZUG), 7)
    assert neu.saetze == erg.saetze and not neu.verklemmt


def test_einzellauf_felder_mit_zug():
    a = ev.anlage(an.RAHMEN, 6, "laden")
    lauf = ev.einzellauf(a, ev.land("laden"), ev.bahn("B2"), 8000, pruefen=True)
    assert set(lauf.werte) >= set(ev.ALLE_FELDER) and lauf.funde == 0 and lauf.regel_funde == 0 and lauf.werte["status"] == ev.STATUS_OK
    w = lauf.werte
    assert 0 < w["ganz"] <= w["g"] and w["n_zuege"] == 3 and w["n_zuege_entfallen"] == 0 and w["n_zub"] == 162 and w["zub_fehlend"] == 0
    assert len(lauf.zuege) == 3 and [round(x[0]) for x in lauf.zuege] == [2, 6, 10] and all(x[1] >= C.untergrenze_min(120) for x in lauf.zuege)
    assert w["frist_gehalten"] == pytest.approx(sum(x[2] for x in lauf.zuege) / 3)
    assert min(x[1] for x in lauf.zuege) * 60 <= w["zugdauer_mittel_s"] <= max(x[1] for x in lauf.zuege) * 60 + 1e-6 and w["zugdauer_max_s"] == pytest.approx(max(x[1] for x in lauf.zuege) * 60)
    assert 0 < w["ausl_bahn"] < 1 and 0 < w["bruecke_warten"] < 1


def test_frist_je_zug_folgt_aus_der_dauer():
    """Ein Zug hält seine Frist, wenn die Zugdauer sie nicht überschreitet: unter B1 und der Frist 3 Stunden hält ihn fast keiner, mit der Frist 8 Stunden jeder."""
    a = ev.anlage(an.RAHMEN, 6, "laden")
    knapp = ev.einzellauf(a, ev.land("laden"), ev.bahn("B1"), 8001)
    lang = ev.einzellauf(a, ev.land("laden"), ev.bahn("B1", frist_min=480), 8001)
    assert [x[1] for x in knapp.zuege] == [x[1] for x in lang.zuege]                       # die Frist ändert den Lauf nicht
    assert all(x[2] == (x[1] <= 180) for x in knapp.zuege) and all(x[2] for x in lang.zuege)


def test_laufe_ohne_zug_haben_keine_zuege():
    lauf = ev.lauf("laden", an.ATT, 3, C.KEIN_ZUG, "last", 120, "drei", 8002)
    assert lauf.zuege == [] and lauf.werte["n_zuege"] == 0 and lauf.werte["frist_gehalten"] is None
