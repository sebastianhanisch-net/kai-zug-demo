"""Die Zahlen der Befunde und Grenzen in README und Seite aus den vorgerechneten Werten neu gebildet (eigener Code, ohne `zug_urteile`; was nicht dazugehört, nennt die README als „Messung dieser README, nicht im Test“).

Was hier gebildet wird, muss wörtlich in der README stehen (Zeilenumbrüche egal) und, wo die Seite dieselbe Zahl nennt, im Text der Seite (Streamlit-AppTest).
Die beiden Tabellen „Ehrliche Grenzen“ („Wo die Annahmen enden“) und „verfehlte Erwartungen“ stehen Wort für Wort auf der Seite und in der README; hier werden ihre Zeilen verglichen und ihre Zahlen neu gebildet.
"""

import math
import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import zug_constants as C

ROOT = Path(__file__).resolve().parent.parent
ERGEBNIS_S2 = ROOT.parent / "terminalsimulation-planung" / "stueck7" / "ERGEBNIS-S2.md"
E6 = list(C.EINST)                                   # die sechs Einstellungen (Bauart, Fahrzeuge je Brücke)
RAHMEN6 = (C.EMP_BAUART, C.EMP_FLOTTE)
L, S = C.LADEN, C.LOESCHEN


# ------------------------------------------------------------------ eigene Hilfen (bewusst nicht aus zug_urteile)

def k(x, n=1):
    """Dezimalkomma, echtes Minus, gerundet null ohne Vorzeichen."""
    t = ("%.*f" % (n, x)).replace(".", ",")
    if t.startswith("-"):
        return t[1:] if float(t[1:].replace(",", ".")) == 0 else "−" + t[1:]
    return t


def pm(x, n=1):
    t = k(abs(x), n)
    return "±" + t if float(t.replace(",", ".")) == 0 else ("+" if x > 0 else "−") + t


def tausend(x, n=0):
    ganz, _, rest = k(abs(x), n).partition(",")
    return ("−" if x < 0 else "") + "{:,}".format(int(ganz)).replace(",", " ") + ("," + rest if rest else "")


def mittel(xs):
    return sum(xs) / len(xs)


def se(xs):
    mu = mittel(xs)
    return math.sqrt(sum((x - mu) ** 2 for x in xs) / (len(xs) - 1)) / math.sqrt(len(xs))


def bis(xs, n=1, f=k):
    lo, hi = f(min(xs), n), f(max(xs), n)
    return lo if lo == hi else "%s bis %s" % (lo, hi)


def zeile(d, betrieb, e, name, feld="ganz"):
    return d["zellen"]["%s|%s|%d|%s" % (betrieb, e[0], e[1], name)][feld]


def m(d, betrieb, e, name, feld="ganz"):
    return mittel(zeile(d, betrieb, e, name, feld))


def halten(d, betrieb, e, name):
    """Anteil der Züge mit gehaltener Frist in Prozent (Mittel der Anteile je Lauf)."""
    return 100 * m(d, betrieb, e, name, "frist_gehalten")


def verlust(d, betrieb, e, name):
    """Mittel der Verluste je Zufalls-Seed gegen den Lauf ohne Zug desselben Zufalls-Seeds, in Prozent."""
    return mittel([100 * (1 - x / y) for x, y in zip(zeile(d, betrieb, e, name), zeile(d, betrieb, e, "R0"), strict=True)])


def diff(d, betrieb, e, a, b, feld="ganz"):
    """Gepaarte Differenz a − b je Zufalls-Seed."""
    return [x - y for x, y in zip(zeile(d, betrieb, e, a, feld), zeile(d, betrieb, e, b, feld), strict=True)]


def anstieg(d, betrieb, e, a, b, feld):
    """Anstieg von b auf a in Prozent von b (Mittel gegen Mittel) und die Zahl der Standardfehler der gepaarten Differenz."""
    df = diff(d, betrieb, e, a, b, feld)
    return 100 * mittel(df) / m(d, betrieb, e, b, feld), mittel(df) / se(df)


def je_betrieb(f):
    return {b: [f(b, e) for e in E6] for b in C.BETRIEBE}


@pytest.fixture(scope="module")
def d():
    import zug_evaluation

    return zug_evaluation.lade_precomputed()


@pytest.fixture(scope="module")
def text():
    return " ".join((ROOT / "README.md").read_text(encoding="utf-8").replace("**", "").split())


@pytest.fixture(scope="module")
def seite():
    """Alle Texte der Seite (Markdown, Meldungen, Beschriftungen) beim Start, in einer Zeichenkette."""
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=300)
    at.run()
    assert not at.exception, [str(e) for e in at.exception]
    teile = [x.value for x in (*at.markdown, *at.caption, *at.info, *at.success, *at.warning, *at.error)]
    return " ".join(" ".join(teile).split())


def da(text, *teile):
    for t in teile:
        assert t in text, t


# ------------------------------------------------------------------ Raster und feste Größen

def test_raster(d, text):
    zellen = d["zellen"]
    assert len(zellen) == 138 and len(d["seeds"]) == 50 and d["seeds"][0] == 8000 and d["seeds"][-1] == 8049
    assert all(len(v["ganz"]) == 50 for v in zellen.values()) and sum(len(v["ganz"]) for v in zellen.values()) == 6_900
    namen = [kk.split("|")[3] for kk in zellen]
    assert sum(n in ("R0", "B0", "B1", "B2", "B3", "Z1", "Z2") for n in namen) == 84 and sum(n[0] == "E" for n in namen) == 36 and sum(n[0] == "T" for n in namen) == 18
    da(text, "138 Einstellungen (84 des Rasters", "36 der Empfindlichkeit E1 bis E5; 18 der Taktmessung), je 50 Zufalls-Seeds (8000 bis 8049), zusammen 6 900 Läufe (138 × 50)", "Raster: 138 Einstellungen × 50 Zufalls-Seeds = 6 900 Läufe (84 + 36 + 18)")


def test_anlage_und_zug_konstanten(text, seite):
    assert (C.N_BRUECKEN, C.N_BLOECKE, C.N_CONTAINER, C.PLAETZE, C.FENSTER) == (3, 6, 500, 4, 4)
    assert (C.ZUEGE, C.ZUG_CONTAINER, C.ZUG_BLOECKE, C.ZUG_ABHOLUNG, C.FAHRT_MIN, C.SPIEL_STANDARD, C.FRIST_STANDARD_H, C.RESERVE_MIN) == ((2.0, 6.0, 10.0), 54, 2, 0.5, 4, 120, 3, 90)
    assert [4 + 53 * s / 60 for s in (60, 120, 240)] == [57.0, 110.0, 216.0] and [4 + 53 * s / 60 + 70 for s in (60, 120, 240)] == [127.0, 180.0, 286.0]
    da(text, "57 / 110 / 216 Minuten bei 60 / 120 / 240 s", "127 / 180 / 286 Minuten", "zu den Stunden 2, 6 und 10 und bringt 54 Container auf zwei benachbarte Blöcke", "Reserve (90 Minuten)")
    da(seite, "127 min bei 60 s, 180 min bei 120 s und 286 min bei 240 s", "Fahrt 4 min + 53 · 240 s = 3,60 h")
    da(seite.replace("**", ""), "Der Zug kommt zu den Stunden 2, 6 und 10 und bringt 54 Container auf zwei benachbarten Blöcken")


# ------------------------------------------------------------------ F1, F2: Frist

def test_f1_f2_fristen(d, text, seite):
    b1 = je_betrieb(lambda b, e: halten(d, b, e, "B1"))
    b2 = je_betrieb(lambda b, e: halten(d, b, e, "B2"))
    assert all(x < 50 for xs in b1.values() for x in xs) and all(x >= 90 for xs in b2.values() for x in xs)
    assert bis(b1[L]) == "2,0 bis 8,0" and bis(b1[S]) == "0,0 bis 4,0" and bis(b2[L]) == "100,0" and bis(b2[S]) == "100,0"
    dauer2 = je_betrieb(lambda b, e: m(d, b, e, "B2", "zugdauer_mittel_s") / 3600)
    assert bis(dauer2[L], 2) == "1,98 bis 2,01" and bis(dauer2[S], 2) == "1,91"
    b0 = je_betrieb(lambda b, e: halten(d, b, e, "B0"))
    b3 = je_betrieb(lambda b, e: halten(d, b, e, "B3"))
    kurz = ("im Laden in %s %% der Züge, im Löschen in %s %% (in 6 von 6 bzw. 6 von 6 Einstellungen unter 50 %%)" % (bis(b1[L]), bis(b1[S])),
            "im Laden in %s %% und im Löschen in %s %% der Züge (in 6 von 6 bzw. 6 von 6 Einstellungen mindestens 90 %%)" % (bis(b2[L]), bis(b2[S])),
            "im Mittel bei %s h (Laden) bzw. %s h (Löschen)" % (bis(dauer2[L], 2), bis(dauer2[S], 2)),
            "(B0), hält er die Frist im Laden in %s %% und im Löschen in %s %% der Züge" % (bis(b0[L], 0), bis(b0[S], 0)),
            "hält sie in %s %% bzw. %s %%" % (bis(b3[L], 0), bis(b3[S], 0)))
    for q in (text, seite):
        da(q, "Steht der Zug hinter dem Schiff (B1: See vor Bahn), hält er seine Frist von 3 Stunden im Laden in %s %% der Züge, im Löschen in %s %%" % (bis(b1[L]), bis(b1[S])),
           "die Zugdauer liegt im Mittel bei %s h (Laden) bzw. %s h (Löschen)" % (bis(dauer2[L], 2), bis(dauer2[S], 2)), "hält er die Frist im Laden in %s %% und im Löschen in %s %% der Züge" % (bis(b0[L], 0), bis(b0[S], 0)),
           "hält sie in %s %% bzw. %s %%" % (bis(b3[L], 0), bis(b3[S], 0)))
    assert kurz
    for q in (text, seite):
        assert "Ohne Vorrang (B1" not in q and "hält der Zug die Frist nicht; F2" not in q               # B1 ist ein Nachrang, B0 (gleichberechtigt) hält die Frist oft


# ------------------------------------------------------------------ F3: Schiff

def test_f3_vorrang_kostet_das_schiff(d, text, seite):
    prozent, sez = {}, []
    for b in C.BETRIEBE:
        prozent[b] = []
        for e in E6:
            df = diff(d, b, e, "B1", "B2")                                                 # Umschlag B1 − B2: B2 ist niedriger
            prozent[b].append(100 * mittel(df) / m(d, b, e, "B1"))
            sez.append(mittel(df) / se(df))
            assert mittel(df) >= 0.02 * m(d, b, e, "B1") and mittel(df) / se(df) >= 2
    assert bis(prozent[L]) == "11,6 bis 13,4" and bis(prozent[S]) == "12,7 bis 21,0" and math.floor(min(sez)) == 29 and 29.4 < min(sez) < 29.6
    v = {b: {r: mittel([verlust(d, b, e, r) for e in E6]) for r in C.REGELN} for b in C.BETRIEBE}
    # B1 im Löschen: das Mittel „0,0“ ist ein Mittel aus Einzelwerten mit gemischtem Vorzeichen
    b1_einzeln = [verlust(d, S, e, "B1") for e in E6]
    assert bis(b1_einzeln, 1, pm) == "−2,2 bis +3,2" and min(b1_einzeln) < 0 < max(b1_einzeln) and k(v[S]["B1"]) == "0,0"
    teil = ("im Laden um %s %% niedriger" % bis(prozent[L]), "im Löschen um %s %%" % bis(prozent[S]), "jede Differenz beträgt mindestens 29 Standardfehler",
            "im Laden %s (B0), %s (B1), %s (B2) und %s Pp (B3) von U₀" % tuple(k(v[L][r]) for r in C.REGELN), "im Löschen %s, %s, %s und %s Pp" % tuple(k(v[S][r]) for r in C.REGELN),
            "Das Mittel von B1 im Löschen mischt Einstellungen mit Gewinn und mit Verlust (je Einstellung %s Pp)" % bis(b1_einzeln, 1, pm))
    da(seite, *teil)
    da(text, *teil)


# ------------------------------------------------------------------ F4: Lkw

def test_f4_vorrang_kostet_den_lkw(d, text, seite):
    ans = {b: [anstieg(d, b, e, "B2", "B1", "lkw_kran_s") for e in E6] for b in C.BETRIEBE}
    assert all(p >= 10 and z >= 2 for b in ans for p, z in ans[b])
    assert bis([p for p, _ in ans[L]], 1, pm) == "+13,8 bis +21,1" and bis([p for p, _ in ans[S]], 1, pm) == "+10,9 bis +29,1"
    kleinste = min(z for b in ans for _, z in ans[b])
    assert 5.19 < kleinste < 5.20 and k(kleinste) == "5,2" and k(math.floor(10 * kleinste) / 10) == "5,1"        # gerundet 5,2, aber „mindestens“ heißt abgerundet: 5,1
    # die Schwelle von 10 % innerhalb eines Standardfehlers der Prozentzahl (Standardfehler = Prozent / Zahl der Standardfehler): Löschen 3, Laden 0
    knapp = {b: sum(1 for p, z in ans[b] if p - 10 < p / z) for b in C.BETRIEBE}
    assert knapp == {L: 0, S: 3} and sorted(round(p, 1) for p, _ in ans[S])[:3] == [10.9, 11.3, 11.8]
    takt = {(b, s): anstieg(d, b, RAHMEN6, "T%d_B2" % s if s != 120 else "B2", "T%d_B1" % s if s != 120 else "B1", "lkw_kran_s")[0] for b in C.BETRIEBE for s in C.SPIELE}
    assert (pm(takt[L, 60]), pm(takt[S, 60]), pm(takt[L, 240]), pm(takt[S, 240])) == ("+13,2", "+12,5", "+2,5", "+6,2") and takt[L, 240] < 10 and takt[S, 240] < 10
    teil = ("im Laden um %s %% (6 von 6 Einstellungen mit mindestens 10 %% und 2 Standardfehlern)" % bis([p for p, _ in ans[L]], 1, pm), "im Löschen um %s %% (6 von 6)" % bis([p for p, _ in ans[S]], 1, pm),
            "jede Differenz beträgt mindestens 5,1 Standardfehler", "Die Schwelle von 10 % liegt in 3 Einstellungen (Laden 0, Löschen 3) innerhalb eines Standardfehlers der Schätzung",
            "(und 60 s: %s %% bzw. %s %%)" % (pm(takt[L, 60]), pm(takt[S, 60])),
            "bei einem Takt von 240 s steigt sie nur um %s %% (Laden) und %s %% (Löschen), unter der Schwelle von 10 %%" % (pm(takt[L, 240]), pm(takt[S, 240])))
    da(seite, *teil)
    da(text, *teil)
    for q in (seite, text):
        assert "jede Differenz beträgt mindestens 5,2 Standardfehler" not in q and "Der Vorrang kostet auch den Lkw" not in q


def test_wartezeit_vor_dem_landplatz_und_zug_ohne_lkw(d, text, seite):
    platz = {b: {r: mittel([m(d, b, e, r, "lkw_platz_s") for e in E6]) for r in ("R0", "B1", "B2")} for b in C.BETRIEBE}
    assert [tausend(platz[S][r]) for r in ("R0", "B1", "B2")] == ["0", "3 957", "2"] and [tausend(platz[L][r]) for r in ("R0", "B1", "B2")] == ["0", "375", "12"]
    z1 = {b: mittel([halten(d, b, e, "Z1") for e in E6]) for b in C.BETRIEBE}
    z2 = {b: mittel([halten(d, b, e, "Z2") for e in E6]) for b in C.BETRIEBE}
    b1 = {b: mittel([halten(d, b, e, "B1") for e in E6]) for b in C.BETRIEBE}
    b2 = {b: mittel([halten(d, b, e, "B2") for e in E6]) for b in C.BETRIEBE}
    assert (k(z1[L]), k(z1[S]), k(b1[L]), k(b1[S]), k(z2[L], 0), k(z2[S], 0), k(b2[L], 0), k(b2[S], 0)) == ("9,1", "0,3", "4,0", "0,7", "100", "100", "100", "100")
    teil = ("Vor dem Landplatz wartet der Lkw im Löschen im Mittel 0 s (ohne Zug), 3 957 s (B1) und 2 s (B2), im Laden 0, 375 und 12 s",
            "Ohne Lkw (Z1, Z2) hält B1 die Frist in 9,1 %% (Laden) und 0,3 %% (Löschen) der Züge statt 4,0 %% und 0,7 %%, B2 in 100 %% und 100 %%" % ())
    da(seite, *teil)
    da(text, *teil)
    da(seite, "Im Löschen wartet der Lkw vor dem Landplatz im Mittel 0 s ohne Zug und 3 957 s unter B1 (unter B2 2 s); im Laden 0, 375 und 12 s")
    # die Zubringer warten vor dem Landplatz in derselben Schlange (zählt zur Zugdauer); die Gesamtzeit der Lkw im Terminal sinkt unter B2 gegen B1 (nur die Kranwartezeit steigt)
    zub = {b: {r: mittel([m(d, b, e, r, "zub_platz_s") for e in E6]) for r in ("B1", "B2")} for b in C.BETRIEBE}
    assert (tausend(zub[L]["B1"]), tausend(zub[S]["B1"]), tausend(zub[L]["B2"]), tausend(zub[S]["B2"])) == ("1 786", "7 115", "103", "16")
    verweil = {b: {r: mittel([m(d, b, e, r, "lkw_verweil_s") for e in E6]) for r in ("R0", "B1", "B2")} for b in C.BETRIEBE}
    assert verweil[L]["B2"] < verweil[L]["B1"] and verweil[S]["B2"] < verweil[S]["B1"] and verweil[L]["B2"] > verweil[L]["R0"] and verweil[S]["B2"] > verweil[S]["R0"]
    assert [tausend(verweil[L][r]) for r in ("B1", "B2", "R0")] == ["760", "437", "336"] and [tausend(verweil[S][r]) for r in ("B1", "B2", "R0")] == ["4 515", "626", "491"]
    da(seite, "Die Zubringer warten dort unter B1 im Mittel 1 786 s (Laden) und 7 115 s (Löschen), unter B2 103 und 16 s; diese Zeit zählt zur Zugdauer",
       "Die Gesamtzeit der Lkw im Terminal (Ankunft bis Abfahrt) sinkt unter B2 gegen B1: im Laden im Mittel von 760 s auf 437 s, im Löschen von 4 515 s auf 626 s (ohne Zug 336 s und 491 s)")
    da(text, "Die Zubringer warten dort unter B1 im Mittel 1 786 s (Laden) und 7 115 s (Löschen), unter B2 103 und 16 s; diese Zeit zählt zur Zugdauer",
       "Die Gesamtzeit der Lkw im Terminal (Ankunft bis Abfahrt) sinkt unter B2 gegen B1: im Laden im Mittel von 760 s auf 437 s, im Löschen von 4 515 s auf 626 s (ohne Zug 336 s und 491 s)")
    for q in (seite, text):
        da(q, "Auch ohne Lkw reicht B1 gegen B2 nicht (ohne Lkw sind nur B1 und B2 gerechnet, B0 und B3 nicht)")
        assert "Der Vorrang ist auch ohne Lkw nötig" not in q and "Kein Zubringer wartet vor dem Terminal" not in q


# ------------------------------------------------------------------ F5: B3

def test_f5_dringend(d, text, seite):
    h = je_betrieb(lambda b, e: halten(d, b, e, "B3"))
    spar = je_betrieb(lambda b, e: verlust(d, b, e, "B2") - verlust(d, b, e, "B3"))
    ok = {b: sum(1 for x, y in zip(h[b], spar[b], strict=True) if x >= 90 and y >= 1) for b in C.BETRIEBE}
    assert ok == {L: 6, S: 4} and bis(h[L]) == "96,7 bis 98,7" and bis(h[S]) == "88,0 bis 100,0" and bis(spar[L], 2, pm) == "+3,31 bis +4,24" and bis(spar[S], 2, pm) == "+2,50 bis +3,66"
    unter = [(b, e) for b in C.BETRIEBE for e in E6 if halten(d, b, e, "B3") < 90]
    assert unter == [(S, ("RAHMEN", 6)), (S, ("STRADDLE", 6))] and [k(halten(d, b, e, "B3")) for b, e in unter] == ["88,0", "88,0"]
    # im Löschen sind es 4 von 6, und eine davon liegt gerade bei 90,0 % (Straddle, 3 Fahrzeuge): ohne sie wären es 3 von 6
    gerade = [(b, e) for b in C.BETRIEBE for e in E6 if 90 <= halten(d, b, e, "B3") < 90.05]
    assert gerade == [(S, ("STRADDLE", 3))] and k(halten(d, S, ("STRADDLE", 3), "B3")) == "90,0"
    v1 = {b: mittel([verlust(d, b, e, "B1") for e in E6]) for b in C.BETRIEBE}
    v3 = {b: mittel([verlust(d, b, e, "B3") for e in E6]) for b in C.BETRIEBE}
    assert (k(v3[L]), k(v3[S]), k(v1[L]), k(v1[S])) == ("11,5", "15,8", "3,3", "0,0") and v3[L] > v1[L] and v3[S] > v1[S]           # billiger ist B3 nur gegen B2
    for q in (seite, text):
        da(q, "Gerade eben erreicht B3 die Schwelle in Löschen, Straddle mit 3 Fahrzeugen je Brücke (90,0 %)",
           "Billiger ist B3 nur gegen B2: Gegen den Lauf ohne Zug verliert das Schiff unter B3 im Mittel der sechs Einstellungen im Laden 11,5 Pp und im Löschen 15,8 Pp, unter B1 3,3 und 0,0 Pp")
    for q in (seite, text):
        da(q, "Es hält die Frist im Laden in %s %% der Züge und spart gegen B2 %s Pp von U₀ (6 von 6 Einstellungen mit mindestens 90 %% und 1 Pp)" % (bis(h[L]), bis(spar[L], 2, pm)),
           "im Löschen in %s %% und %s Pp (4 von 6 Einstellungen)" % (bis(h[S]), bis(spar[S], 2, pm)), "Unter 90 % bleibt B3 in Löschen, Rahmen mit 6 Fahrzeugen je Brücke (88,0 %); Löschen, Straddle mit 6 Fahrzeugen je Brücke (88,0 %)")


# ------------------------------------------------------------------ F6, F6b, F6c: Takt

def test_f6_ist_verfehlt(d, text, seite):
    """Frist fest 3 Stunden: bei 240 s hält B2 nichts, weil die Untergrenze (3,60 h) über der Frist liegt; bei 60 s gilt die Aussage."""
    assert (4 + 53 * 240 / 60) / 60 == 3.6
    h240 = {b: halten(d, b, RAHMEN6, "E5_240_B2") for b in C.BETRIEBE}
    h60 = {b: halten(d, b, RAHMEN6, "E5_60_B2") for b in C.BETRIEBE}
    h60_b1 = {b: halten(d, b, RAHMEN6, "E5_60_B1") for b in C.BETRIEBE}
    h240_b1 = {b: halten(d, b, RAHMEN6, "E5_240_B1") for b in C.BETRIEBE}
    assert h240 == {L: 0.0, S: 0.0} and all(x == 100 for x in h60.values()) and all(x < 50 for x in h60_b1.values()) and all(x < 50 for x in h240_b1.values())
    dauer = {b: m(d, b, RAHMEN6, "E5_240_B2", "zugdauer_mittel_s") / 3600 for b in C.BETRIEBE}
    assert (k(dauer[L], 2), k(dauer[S], 2)) == ("3,67", "3,66") and min(dauer.values()) > 3.6
    teil = ("Bei 240 s hält B2 0 %% (Laden) und 0 %% (Löschen), die Zugdauer liegt bei %s h und %s h, die Frist von 3 Stunden unter der Untergrenze von 3,60 h (Fahrt + 53 · Spiel). Bei 60 s gilt die Aussage" % (k(dauer[L], 2), k(dauer[S], 2)),
            "hält B2 bei einem Takt von 240 s im Laden und im Löschen 0,0 % der Züge (bei 60 s: 100 % und 100 %)")
    da(seite, *teil)
    da(text, teil[0])


def test_f6b_frist_passend_zum_takt(d, text, seite):
    zeilen, v2b1, prozent_schiff, prozent_120 = [], {L: [], S: []}, [], []
    for b in C.BETRIEBE:
        for s in C.SPIELE:
            n = lambda r: "B%s" % r if s == 120 else "T%d_B%s" % (s, r)           # noqa: E731
            h1, h2, h3 = halten(d, b, RAHMEN6, n(1)), halten(d, b, RAHMEN6, n(2)), halten(d, b, RAHMEN6, n(3))
            assert h2 == 100 and h1 <= 38.0 + 1e-9
            preis = verlust(d, b, RAHMEN6, n(2)) - verlust(d, b, RAHMEN6, n(1))
            v2b1[b].append(preis)
            df = diff(d, b, RAHMEN6, n(1), n(2))
            if s != 120:                                                                   # die vier Fälle der Taktmessung (Laden/Löschen × 60/240 s)
                prozent_schiff.append(100 * mittel(df) / m(d, b, RAHMEN6, n(1)))
            else:                                                                          # 120 s steht im Satz davor und zählt nicht in die Spanne
                prozent_120 = prozent_120 + [100 * mittel(df) / m(d, b, RAHMEN6, n(1))]
            u_min = 4 + 53 * s / 60
            zeilen.append("| %s | %d s | %d min | %d min | %s %% | %s %% | %s Pp | %s %% | %s %% | %s Pp |" % (
                "Laden" if b == L else "Löschen", s, u_min + 70, u_min, k(h1), k(h2), k(preis), pm(anstieg(d, b, RAHMEN6, n(2), n(1), "lkw_kran_s")[0]), k(h3), pm(verlust(d, b, RAHMEN6, n(2)) - verlust(d, b, RAHMEN6, n(3)), 2)))
    assert k(max(halten(d, b, RAHMEN6, "T240_B1") for b in C.BETRIEBE)) == "38,0" and bis(prozent_schiff) == "11,1 bis 20,1"
    assert bis(v2b1[L]) == "10,9 bis 13,0" and bis(v2b1[S]) == "20,2 bis 21,0"
    # mit 120 s (steht im Satz davor) wäre die Obergrenze 20,6 %: die Spanne 11,1 bis 20,1 % gilt nur für die zwei gezählten Takte, und der Satz sagt das
    assert [k(x) for x in prozent_120] == ["13,4", "20,6"] and bis(prozent_schiff + prozent_120) == "11,1 bis 20,6"
    for zl in zeilen:
        da(seite, zl.replace(" | ", " | "))
    spanne = "gegen B1 bei 60 und 240 s %s %% Umschlag (bei 120 s %s und %s %%; F6b erfüllt, es betrifft F1 bis F3, Rahmen, 6 Fahrzeuge je Brücke)" % (bis(prozent_schiff), k(prozent_120[0]), k(prozent_120[1]))
    da(seite, "hält B2 in allen vier Fällen 100 %, B1 höchstens 38,0 % (Laden bei 240 s), und B2 kostet das Schiff " + spanne,
       "Der Preis des Vorrangs (B2 gegen B1) liegt bei %s Pp von U₀ (Laden) bzw. %s Pp (Löschen)" % (bis(v2b1[L]), bis(v2b1[S])))
    da(text, "Hängt es am Takt?", spanne)
    # F4 und F5 hängen am Takt (F6b betrifft nur F1 bis F3)
    t240_b3 = halten(d, S, RAHMEN6, "T240_B3")
    assert k(t240_b3) == "85,3" and t240_b3 < 90
    for q in (seite, text):
        da(q, "F4 und F5 hängen am Takt: Die Kranwartezeit der Lkw steigt bei 240 s nur um +2,5 % bzw. +6,2 %, und B3 hält bei passender Frist und 240 s im Löschen nur 85,3 % der Züge",
           "F6b F1 bis F3 hängen nicht am Takt, wenn die Frist zum Takt passt (F4 und F5 hängen am Takt)")
        assert "F6b Die Aussagen hängen nicht am Takt, wenn die Frist zum Takt passt" not in q


def test_f6_wird_als_verfehlt_ausgewiesen_und_nicht_umgedeutet(d, text, seite):
    import zug_urteile as u

    erf = u.erfuellt(d)
    assert erf["F6"] is False and all(erf[x] for x in ("F1", "F2", "F3", "F4", "F5", "F6b", "F7"))
    for q in (text, seite):
        da(q, "F6")
        assert "F6 erfüllt" not in q and "F6 ist erfüllt" not in q and "F6 bestanden" not in q
    da(text, "Nicht erfüllt hat F6", "ist verfehlt und steht unten und auf der Seite so, nicht umgedeutet")
    da(seite, "F6 in der ursprünglichen Fassung ist verfehlt", "Nicht erfüllt: F6 Die Aussagen hängen nicht am Takt (Frist fest 3 Stunden)")


# ------------------------------------------------------------------ F7: kein Stillstand

def test_f7_kein_stillstand(d, text, seite):
    for kk, c in d["zellen"].items():
        assert all(s == 0 for s in c["status"]) and all(x == 0 for x in c["funde"]) and all(x == 0 for x in c["regel_funde"]) and c["fehler"] == [], kk
        assert all(x == 0 for x in c["zub_fehlend"]), kk
    langster = max(x for c in d["zellen"].values() for x in c["dauer_h"])
    assert k(langster) == "29,6"
    da(text, "keiner verklemmt, keiner mit Fehler, kein Fund des Prüfers, kein Zubringer unbedient; der längste Lauf dauert 29,6 h", "0 Funde")
    da(seite, "In den vorgerechneten 6 900 Läufen kam keine vor (längster Lauf 29,6 h)")


# ------------------------------------------------------------------ E1 bis E5, Überschlag, alle Einstellungen

def test_empfindlichkeit_und_ueberschlag(d, text, seite):
    namen = [("Standard (54 Container auf 2 Blöcken, Fahrplan 2 / 6 / 10 h, Frist 3 h, Spiel 120 s)", "%s"), ("E1: 90 Container auf 3 Blöcken", "E1_B%d"), ("E2: 30 Container auf 2 Blöcken", "E2_B%d"),
             ("E3: Fahrplan alle 2 Stunden (Stunde 2, 4, 6, 8, 10)", "E3_B%d"), ("E4: Frist 2 Stunden", "E4_B%d"), ("E5: Spiel 60 s (Frist 3 Stunden)", "E5_60_B%d"), ("E5: Spiel 240 s (Frist 3 Stunden)", "E5_240_B%d")]
    reihen = {}
    for bez, muster in namen:
        def n(r):
            return "B%d" % r if muster == "%s" else muster % r
        zellen = []
        for b in (L, S):
            zellen.append("%s / %s / %s %%" % tuple(k(halten(d, b, RAHMEN6, n(r)), 0) for r in (1, 2, 3)))
        zeile_ = "| %s | %s | %s | %s Pp | %s Pp |" % (bez, zellen[0], zellen[1], k(verlust(d, L, RAHMEN6, n(2))), k(verlust(d, S, RAHMEN6, n(2))))
        reihen[bez[:2]] = zeile_
        da(seite, zeile_)
    assert reihen["E1"].startswith("| E1: 90 Container auf 3 Blöcken | 0 / 0 / 0 % | 0 / 0 / 0 % |") and reihen["E4"].startswith("| E4: Frist 2 Stunden | 0 / 61 / 45 % | 0 / 95 / 75 %")
    assert k(4 / 60 + 89 * 120 / 3600, 2) == "3,03"
    e1 = {b: m(d, b, RAHMEN6, "E1_B2", "zugdauer_mittel_s") / 3600 for b in (L, S)}
    assert (k(e1[L], 2), k(e1[S], 2)) == ("3,11", "3,10")
    da(seite, "E1 (90 Container auf 3 Blöcken): B2 hält die Frist von 3 Stunden nicht (0 % im Laden, 0 % im Löschen; Zugdauer 3,11 h bzw. 3,10 h), weil schon die Untergrenze der Zugdauer bei 3,03 h liegt")
    da(text, "E1 (90 Container auf 3 Blöcken): B2 hält die Frist von 3 Stunden nicht (0 % im Laden, 0 % im Löschen; Zugdauer 3,11 h bzw. 3,10 h)")
    # Überschlag gegen Messung (Mittel der sechs Einstellungen)
    def six(b, name, feld):
        return mittel([m(d, b, e, name, feld) for e in E6])

    kran_b2 = {b: six(b, "B2", "zug_kranarbeit_min") for b in (L, S)}
    kran_b1 = {b: six(b, "B1", "zug_kranarbeit_min") for b in (L, S)}
    dauer_b1 = {b: six(b, "B1", "zugdauer_mittel_s") / 3600 for b in (L, S)}
    dmax_b1 = {b: six(b, "B1", "zugdauer_max_s") / 3600 for b in (L, S)}
    verh = {b: six(b, "B2", "ausl_bahn") / six(b, "B2", "ausl_see") for b in (L, S)}
    assert (k(kran_b2[L]), k(kran_b2[S]), k(kran_b1[L]), k(kran_b1[S])) == ("78,4", "76,5", "81,7", "77,0")
    assert (k(dauer_b1[L]), k(dauer_b1[S]), k(dmax_b1[L]), k(dmax_b1[S])) == ("4,2", "7,4", "4,9", "10,2") and (k(100 * verh[L], 0), k(100 * verh[S], 0)) == ("12", "12")
    # „4,9 h und 10,2 h“ sind die Mittel der je Lauf größten Zugdauer, nicht die größte beobachtete Zugdauer: die liegt über allen Einstellungen und Zufalls-Seeds bei 7,5 h und 13,9 h
    groesste = {b: max(x for e in E6 for x in zeile(d, b, e, "B1", "zugdauer_max_s")) / 3600 for b in (L, S)}
    assert (k(groesste[L]), k(groesste[S])) == ("7,5", "13,9") and groesste[L] > dmax_b1[L] and groesste[S] > dmax_b1[S]
    assert (C.UEBERSCHLAG_KRANARBEIT_MIN, C.UEBERSCHLAG_FREI) == (82, {L: 8, S: 23})
    for q in (seite, text):
        da(q, "Gemessen sind 78,4 min (B2, Laden) und 76,5 min (B2, Löschen) je Block, unter B1 81,7 und 77,0 min",
           "Gemessen sind 4,2 h (Laden) und 7,4 h (Löschen) im Mittel unter B1; im Mittel der größten Zugdauer je Lauf 4,9 h und 10,2 h (größte beobachtete Zugdauer 7,5 h und 13,9 h)",
           "Ohne Vorrang braucht der Zug bei freier Kranleistung 8 Stunden (Laden) und 23 Stunden (Löschen)", "Die Kranarbeit eines Zuges liegt bei 82 min je Block")
    da(seite, "| Kranzeit der Bahn im Verhältnis zur Seekranzeit (B2) | 13 % | 12 % | 12 % |")


def test_alle_einstellungen(d, seite):
    for b in (L, S):
        for e in E6:
            teile = ["%s Pp, %s %%" % (k(verlust(d, b, e, r)), k(halten(d, b, e, r), 0)) for r in C.REGELN]
            da(seite, "| %s | %s |" % (k(m(d, b, e, "R0")), " | ".join(teile)))
    assert len(d["zellen"]) == 138


# ------------------------------------------------------------------ Tabellen: Seite = README

def zeilen_ab(quelle, ueberschrift_ende):
    """Die Zeilen der Tabelle, die vor `ueberschrift_ende` endet (letzte zusammenhängende Gruppe von „| …“-Zeilen davor), ohne Kopf und Trennzeile."""
    teil = quelle.split(ueberschrift_ende)[0].rstrip().splitlines()
    zs = []
    for zl in reversed(teil):
        if not zl.startswith("|"):
            break
        zs.append(zl)
    zs.reverse()
    return [" ".join(z.split()) for z in zs[2:]]


def test_grenzen_stehen_wort_fuer_wort_auf_seite_und_in_readme(d, seite):
    import zug_urteile as u

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    r = zeilen_ab(readme, "\n\n**Nicht validiert.**")
    assert len(r) == 7 == len(u.grenzen(d))
    for zl in r:
        assert zl in seite or zl.strip("| ") in seite, zl[:60]
    for kopf in ("Alle Bahnwerte sind Annahmen ohne Beleg", "Der Bahnkran ist ein fester Takt", "F6 in der ursprünglichen Fassung ist verfehlt", "Die Frist gilt für die Abfahrt des letzten Zubringers vom Landplatz", "Das Auftragsfenster W = 4 ist Voraussetzung",
                 "Die Landregel ist fest", "Keine Verklemmung gefunden, bewiesen ist nichts"):
        assert any(kopf in zl for zl in r), kopf
    da(" ".join(readme.split()), "6 442 von 20 736 Läufen mit Zug", "196 von 648 Läufen ohne Zug", "62 208 Läufe mit Zug und Fenster", "In den vorgerechneten 6 900 Läufen kam keine vor")
    da(seite, "6 442 von 20 736 Läufen mit Zug", "196 von 648 Läufen ohne Zug", "62 208 Läufe mit Zug und Fenster")
    # der Bahnkran: F6b trägt den Satz über den Takt nur so weit, wie F1 bis F3 bei anderem Takt bestehen; ein Bahnkran als Server ist nicht gemessen
    for q in (" ".join(readme.split()), seite):
        da(q, "Ein Bahnkran als Server ist nicht gemessen; F6b zeigt nur, dass F1 bis F3 bei anderem Takt (60 und 240 s, Frist passend zum Takt, Rahmen mit 6 Fahrzeugen je Brücke) bestehen bleiben. "
              "Der Takt allein liefert in diesen Messungen keinen Grund, einen Bahnkran als Server zu modellieren.",
           "ein Warten vor dem Tor ist nicht modelliert")
        assert "begründet, zeigt F6b" not in q and "Kein Zubringer wartet" not in q


def test_verfehlte_erwartungen_stehen_auf_seite_und_in_readme(d, seite):
    import zug_urteile as u

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    r = zeilen_ab(readme, "\n\n## Modell")
    assert len(r) == 6 == len(u.verfehlt(d)) and [zl.rsplit("|", 2)[1].strip() for zl in r] == ["F6", "E1", "F4", "F5", "Überschlag Zugdauer", "Überschlag Kranarbeit"]
    for zl in r:
        assert zl in seite or zl.strip("| ") in seite, zl[:60]
    assert r[0].split("|")[1].lstrip().startswith("Die Aussagen hängen nicht am Takt") and "**Verfehlt.**" in r[0].split("|")[2]


def test_befunde_der_readme_sind_die_texte_der_seite(d, text, seite):
    """Die Zeilen „Befunde“ der README tragen die Urteile der Seite (ohne Fettdruck): Was die Seite sagt, sagt die README."""
    import zug_urteile as u

    ohne = lambda s: " ".join(s.replace("**", "").split())            # noqa: E731
    urteile = [u.verdict_fristen(u.fristen(d)), u.verdict_preis(u.preis(d)), u.verdict_lkw(u.lkw(d)), u.verdict_dringend(u.dringend(d)), u.verdict_takt(u.takt(d)), u.verdict_annahmen(u.emp_alle(d), u.ueberschlag(d)), u.verdict_alle(u.erfuellt(d))]
    for art, t in urteile:
        assert ohne(t) in ohne(text), t[:60]
        assert ohne(t) in ohne(seite), t[:60]


def test_suchlaeufe_stehen_in_ergebnis_s2():
    if not ERGEBNIS_S2.exists():
        pytest.skip("ERGEBNIS-S2.md liegt nicht neben dem Demo-Ordner")
    t = ERGEBNIS_S2.read_text(encoding="utf-8")
    t = t.replace(" ", " ").replace("\xa0", " ")
    for zahl in ("62 208", "6 442", "20 736", "196", "648"):
        assert zahl in t or zahl.replace(" ", "") in t, zahl


# ------------------------------------------------------------------ Texte, die eingeschränkt wurden

def test_readme_nennt_das_repository_ohne_link_und_ohne_live_adresse(text):
    da(text, "`github.com/sebastianhanisch-net/kai-zug-demo` ist noch nicht angelegt")
    assert "https://github.com/sebastianhanisch-net/kai-zug-demo" not in text
    assert "sebastianhanisch-kai-zug-demo.streamlit.app" not in text and "Live ausprobieren" not in text
    for name in ("entkopplung", "zuteilung", "vorab", "ladefolge", "schiff-lkw", "lager"):
        assert "https://sebastianhanisch-kai-%s-demo.streamlit.app/" % name in text, name
    for name in ("bahnladeplan-demo", "gleise-durchgaenge-demo", "zugmenge-demo", "zugwahl-lernen-demo"):
        assert name in text, name


def test_nach_der_aussagenpruefung_stehen_die_alten_saetze_nirgends_mehr(text, seite):
    """Die Aussagenprüfung (2026-12-07) hat Sätze beanstandet; sie stehen weder in der README noch auf der Seite noch im Code (zug_urteile, zug_constants, app)."""
    quellen = " ".join(" ".join((ROOT / n).read_text(encoding="utf-8").split()) for n in ("app.py", "zug_urteile.py", "zug_constants.py"))
    alt = ("die größte Zugdauer 4,9 h und 10,2 h", "Der Vorrang ist auch ohne Lkw nötig", "Kein Zubringer wartet vor dem Terminal", "Dass der Takt allein einen Bahnkran als eigenen Server nicht begründet",
           "jede Differenz beträgt mindestens 5,2 Standardfehler", "Der Zug hält seine Frist nur mit Vorrang", "nimmt die Zeit dem Schiff und dem Lkw", "für das Schiff, das den Terminal bezahlt",
           "nimmt die Bahn nie vor einem wartenden", "bis zum Ende des letzten Zubringers", "bis zum Ende des Zubringers", "F4 (er kostet auch den Lkw)", "kein Zubringer wartet vor dem Terminal")
    for satz in alt:
        for q in (text, seite, quellen):
            assert satz not in q, satz
    # die Ersatzsätze stehen in README und Code
    da(text, "bis zur Abfahrt des letzten Zubringers vom Landplatz (bei Anlieferungen vor dem Einlagern)", "die Gesamtzeit der Lkw im Terminal ist unter B2 allerdings kürzer als unter B1 (F4)",
       "ist ein Schiffsauftrag wählbar, den ältesten von Schiff und Lkw", "verkürzter Lauf mit 250 Containern, 6 Fahrzeugen je Brücke und einem Zufalls-Seed",
       "bekannt ist eine Abweichung bei einer Zahl")
    da(seite, "bis zur Abfahrt des letzten Zubringers vom Landplatz (bei Anlieferungen vor dem Einlagern)", "nimmt die Bahn nur, wenn kein Schiffsauftrag wählbar ist (dann den älteren von Lkw und Bahn; sonst den ältesten von Schiff und Lkw)")
    da(quellen, "Hinter dem Schiff (B1) hält der Zug seine Frist kaum; mit Vorrang (B2) hält er sie in diesen Messungen, und das Schiff zahlt dafür.")


def test_aussagen_ueber_den_zufall_gepaart_und_pruefer(text, seite):
    da(text, "Die Vergleiche sind gepaart", "dieselben Dauern der Brücke, dieselben Zufallszahlen der Lkw und dieselben Container des Zuges",
       "Jeder der 6 900 Läufe wurde mit Protokoll gerechnet und vom Protokollprüfer mit den Sätzen der Landseite und des Zuges geprüft (0 Funde)", "unabhängig im Vorgehen, nicht im Urheber",
       "(6 012 Läufe, keiner wich ab)", "die Rohdaten liegen nicht in diesem Repo")
    da(seite, "derselbe Zufalls-Seed", "Zufalls-Seed legt die Dauern der Brücke, die Zufallszahlen der Lkw und die Container des Zuges fest und ist für A und B derselbe")


def test_pdf_hinweis_nennt_den_zuschlag_der_fahrzeuge():
    import tk_anlage as an
    import zug_pdf_export as pdf

    assert "nur über einen festen Zuschlag von 20 % auf die Fahrzeit" in pdf.HINWEIS and "Fahrzeuge behindern sich nicht." not in pdf.HINWEIS
    assert an.Anlage(n_fahrzeuge=3).behinderung == 1.2                                  # der Zuschlag: alle Fahrzeiten mal 1,2


def test_abgrenzung_nennt_die_vier_bahn_demos_und_die_nachbarn(text):
    da(text, "## Abgrenzung zu anderen Demos des Portfolios", "plant die Beladung eines Containerzuges", "Suchzug", "behandelt Gleise als Warteschlangen am Ablaufberg")


def test_tabelle_zahl_und_test_nennt_nur_vorhandene_tests(text):
    """Jede in der README genannte Prüfung (`test_…`) gibt es, und die Tabelle steht in der README."""
    assert "@@" not in text
    tabelle = text.split("## Tests", 1)[1].split("## Dateistruktur", 1)[0]
    namen = set(re.findall(r"`(test_[a-z0-9_]+)`", tabelle))
    assert len(namen) >= 12
    quelle = " ".join(p_.read_text(encoding="utf-8") for p_ in (ROOT / "tests").glob("test_*.py"))
    for n in namen:
        assert "def %s(" % n in quelle, n
    da(tabelle, "Messung dieser README, nicht im Test")
