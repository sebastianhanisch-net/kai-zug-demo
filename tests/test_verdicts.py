"""Urteils-Texte an handgesetzten Werten: Schwellen, Art der Aussage und die im Test genannten Zahlen des Textes."""

from types import SimpleNamespace

import zug_constants as C
import zug_urteile as u

E6 = [("RAHMEN", 3), ("RAHMEN", 6), ("ATT", 3), ("ATT", 6), ("STRADDLE", 3), ("STRADDLE", 6)]
L, S = C.LADEN, C.LOESCHEN


def lauf(ganz, frist=None, n=3, mittel_s=7200.0, maximum_s=7500.0, verklemmt=False, stand_ms=0):
    werte = None if verklemmt else {"ganz": ganz, "n_zuege": n, "frist_gehalten": frist, "zugdauer_mittel_s": mittel_s, "zugdauer_max_s": maximum_s}
    return SimpleNamespace(verklemmt=verklemmt, stand_ms=stand_ms, werte=werte)


def test_einzel():
    art, text = u.verdict_einzel("X", lauf(23.0, 1.0), None, None, 20.0)
    assert art == "info" and "schafft „X“ 23,0 Container je Brückenstunde." in text and "Das sind 20,0 % weniger als ohne Zug mit demselben Zufalls-Seed." in text
    assert "Von 3 Zügen halten 100 % ihre Frist (Zugdauer im Mittel 2,00 h, größte 2,08 h)." in text and text.endswith("Ein Lauf ist kein Mittel.")
    ohne = u.verdict_einzel("Kein Zug", lauf(30.0, None, n=0), None, None, None)[1]
    assert "weniger als ohne Zug" not in ohne and "Von" not in ohne                  # ohne Zug weder Verlust noch Züge
    assert "weniger als ohne Zug" not in u.verdict_einzel("X", lauf(31.0, 1.0), None, None, -3.0)[1]       # kein Verlust, kein Satz darüber
    text = u.verdict_einzel("X", lauf(21.0, 1.0), "Y", lauf(22.5, 0.0))[1]
    assert "schafft „Y“ 1,5 Container je Brückenstunde mehr als „X“" in text and "derselbe Zufalls-Seed" in text and "halten 100 % ihre Frist" in text
    assert "gleichauf" in u.verdict_einzel("X", lauf(22.01), "Y", lauf(22.0))[1]
    art, text = u.verdict_einzel("X", lauf(0, verklemmt=True, stand_ms=9_000_000), "Y", lauf(22.0))
    assert art == "error" and "„X“ ist in diesem Lauf verklemmt: Nach 2,5 h" in text
    assert u.verdict_einzel("X", lauf(22.0), "Y", lauf(0, verklemmt=True, stand_ms=3_600_000))[0] == "error"


def test_paar():
    gleich = [30.0] * 4
    art, text = u.verdict_paar("X", "Y", [31.0, 32.0, 31.0, 32.0], gleich)
    assert art == "success" and "„X“ liegt im Umschlag deutlich vor „Y“; „X“ liegt bei +5,0 % gegenüber „Y“ (Standardfehler 1,0 Prozentpunkte)." in text and "4 Zufalls-Seeds" in text
    art, text = u.verdict_paar("X", "Y", [29.0, 28.0, 29.0, 28.0], gleich)
    assert art == "warning" and "„Y“ liegt im Umschlag deutlich vor „X“; „X“ liegt bei −5,0 %" in text
    # klein, aber klar: unter der Schwelle „deutlich“ (2 %), aber mindestens 3 Standardfehler
    art, text = u.verdict_paar("X", "Y", [30.3, 30.4, 30.3, 30.4], gleich)
    assert art == "info" and "kein deutlicher Unterschied" not in text and "Der Unterschied ist klein (+1,2 % = 12 Standardfehler), liegt aber unter der Schwelle „deutlich“ (2 % und 2 Standardfehler" in text
    assert "die Prozent bezogen auf den Umschlag von „Y“" in text          # die 2 % beziehen sich auf B
    # nicht erkennbar: weniger als 3 Standardfehler, ob klein oder rauschend
    for a in ([34.0, 26.0, 34.0, 26.4], [30.2, 30.0, 30.2, 30.0]):
        art, text = u.verdict_paar("X", "Y", a, gleich)
        assert art == "info" and "kein deutlicher Unterschied" in text and "mindestens 2 % und 2 Standardfehler wären nötig, die Prozent bezogen auf den Umschlag von „Y“" in text and "klein" not in text
    assert u.KLAR_SE == 3 and C.DEUTLICH_PROZENT == 2.0 and C.DEUTLICH_SE == 2.0
    art, text = u.verdict_paar("X", "Y", gleich, gleich)
    assert art == "info" and "in allen Läufen denselben Umschlag" in text


def sechs(lo, hi):
    return [lo, hi, lo, hi, lo, hi]


def r1(n1=6, n2=6):
    je = {b: {"B0": sechs(0.73, 0.96), "B1": sechs(0.02, 0.08), "B2": sechs(1.0, 1.0), "B3": sechs(0.97, 0.99)} for b in C.BETRIEBE}
    je[S]["B1"] = sechs(0.0, 0.04)
    je[S]["B0"] = sechs(0.28, 0.93)
    dauer = {b: {"B0": sechs(2.7, 3.0), "B1": sechs(4.0, 8.0), "B2": sechs(1.98, 2.01), "B3": sechs(2.4, 2.8)} for b in C.BETRIEBE}
    dauer[S]["B2"] = sechs(1.91, 1.91)
    return {"je": je, "dauer": dauer, "n1": {b: n1 for b in C.BETRIEBE}, "n2": {b: n2 for b in C.BETRIEBE}}


def test_fristen():
    art, text = u.verdict_fristen(r1())
    assert art == "success"
    assert "Steht der Zug hinter dem Schiff (B1: See vor Bahn), hält er seine Frist von 3 Stunden im Laden in 2,0 bis 8,0 % der Züge, im Löschen in 0,0 bis 4,0 % (in 6 von 6 bzw. 6 von 6 Einstellungen unter 50 %)" in text
    assert "Ohne Vorrang (B1" not in text                                              # B1 ist ein Nachrang des Zuges, nicht „kein Vorrang“ (B0 stellt ihn gleich)
    assert "(B2: Bahn vor allem) hält er sie im Laden in 100,0 % und im Löschen in 100,0 % der Züge (in 6 von 6 bzw. 6 von 6 Einstellungen mindestens 90 %); die Zugdauer liegt im Mittel bei 1,98 bis 2,01 h (Laden) bzw. 1,91 h (Löschen)" in text
    assert "wie einen Lkw (B0), hält er die Frist im Laden in 73 bis 96 % und im Löschen in 28 bis 93 % der Züge; B3" in text and "in 97 bis 99 % bzw. 97 bis 99 %" in text
    assert u.verdict_fristen(r1(5, 5))[0] == "success"                                     # Schwelle: 5 von 6
    assert u.verdict_fristen(r1(4, 6))[0] == "info" and u.verdict_fristen(r1(6, 4))[0] == "info"


def f3_werte(n=6, lo=11.6, hi=13.4):
    return [{"e": e, "prozent": lo if i % 2 == 0 else hi, "se_zahl": 30.0 + i, "ok": i < n} for i, e in enumerate(E6)]


def test_preis():
    verlust = {L: {"B0": 12.3, "B1": 3.3, "B2": 15.3, "B3": 11.5}, S: {"B0": 17.5, "B1": -0.04, "B2": 18.8, "B3": 15.8}}
    b1 = {L: [3.2, 3.3, 3.4, 3.3, 3.3, 3.3], S: [3.2, -2.2, 0.4, 1.0, -1.1, -0.2]}
    art, text = u.verdict_preis({"f3": {L: f3_werte(), S: f3_werte(6, 12.7, 21.0)}, "verlust": verlust, "b1_einzeln": b1})
    assert "Das Mittel von B1 im Löschen mischt Einstellungen mit Gewinn und mit Verlust (je Einstellung −2,2 bis +3,2 Pp)" in text and "nicht getrennt von den Lkw gemessen" in text
    assert art == "success" and "im Laden um 11,6 bis 13,4 % niedriger (6 von 6 Einstellungen deutlich: mindestens 2 % und 2 Standardfehler), im Löschen um 12,7 bis 21,0 % (6 von 6)" in text
    assert "jede Differenz beträgt mindestens 30 Standardfehler" in text
    assert "im Laden 12,3 (B0), 3,3 (B1), 15,3 (B2) und 11,5 Pp (B3) von U₀, im Löschen 17,5, −0,0, 18,8 und 15,8 Pp (negativ: mehr Umschlag als ohne Zug)" in text
    assert u.verdict_preis({"f3": {L: f3_werte(4), S: f3_werte()}, "verlust": verlust, "b1_einzeln": b1})[0] == "info"
    # eine Untergrenze wird abgerundet: 29,9 Standardfehler heißen „mindestens 29“
    knapp = [{"e": e, "prozent": 12.0, "se_zahl": 29.9 + i, "ok": True} for i, e in enumerate(E6)]
    assert "jede Differenz beträgt mindestens 29 Standardfehler" in u.verdict_preis({"f3": {L: knapp, S: knapp}, "verlust": verlust, "b1_einzeln": b1})[1]


def f4_werte(n=6, lo=13.8, hi=21.1):
    return [{"e": e, "prozent": lo if i % 2 == 0 else hi, "se_zahl": 5.19 + i, "ok": i < n} for i, e in enumerate(E6)]


def lkw_werte(n=6):
    ohne = {b: {"B1": {"anteil": 0.04}, "Z1": {"anteil": 0.09}, "B2": {"anteil": 1.0}, "Z2": {"anteil": 1.0}} for b in C.BETRIEBE}
    return {"f4": {L: f4_werte(n), S: f4_werte(6, 10.9, 29.1)}, "je_takt": {L: {60: 13.2, 120: 14.1, 240: 2.5}, S: {60: 12.5, 120: 16.1, 240: 6.2}},
            "platz": {L: {"R0": 0.0, "B1": 375.0, "B2": 12.0}, S: {"R0": 0.0, "B1": 3957.0, "B2": 2.0}},
            "verweil": {L: {"R0": 336.4, "B1": 760.1, "B2": 437.0}, S: {"R0": 491.4, "B1": 4514.9, "B2": 625.8}}, "ohne": ohne}


def test_lkw():
    art, text = u.verdict_lkw(lkw_werte())
    assert art == "success"
    # kleinster Wert 5,19 Standardfehler: eine Untergrenze wird abgerundet („mindestens 5,1“), nicht aufgerundet
    assert "im Laden um +13,8 bis +21,1 % (6 von 6 Einstellungen mit mindestens 10 % und 2 Standardfehlern), im Löschen um +10,9 bis +29,1 % (6 von 6); jede Differenz beträgt mindestens 5,1 Standardfehler" in text
    assert "5,2 Standardfehler" not in text and text.startswith("Der Vorrang verlängert die Kranwartezeit der Lkw: Sie steigt unter B2 gegen B1")
    assert "Die Gesamtzeit der Lkw im Terminal (Ankunft bis Abfahrt) sinkt unter B2 gegen B1: im Laden im Mittel von 760 s auf 437 s, im Löschen von 4 515 s auf 626 s (ohne Zug 336 s und 491 s)" in text
    assert "Auch ohne Lkw reicht B1 gegen B2 nicht (ohne Lkw sind nur B1 und B2 gerechnet, B0 und B3 nicht)" in text and "nötig" not in text
    # Standardfehler der Prozentzahl = Prozent / Zahl der Standardfehler: bei 10,9 % und 5,19 bis 9,19 liegen 0,9 Pp unter einem Standardfehler (2,1 bis 1,2 Pp)
    assert "Die Schwelle von 10 % liegt in 3 Einstellungen (Laden 0, Löschen 3) innerhalb eines Standardfehlers der Schätzung" in text
    assert "(und 60 s: +13,2 % bzw. +12,5 %); bei einem Takt von 240 s steigt sie nur um +2,5 % (Laden) und +6,2 % (Löschen), unter der Schwelle von 10 %" in text
    assert "im Löschen im Mittel 0 s (ohne Zug), 3 957 s (B1) und 2 s (B2), im Laden 0, 375 und 12 s" in text and "naheliegende Deutung, nicht isoliert" in text
    assert "hält B1 die Frist in 9,0 % (Laden) und 9,0 % (Löschen) der Züge statt 4,0 % und 4,0 %, B2 in 100 % und 100 %" in text
    assert u.verdict_lkw(lkw_werte(4))[0] == "info"


def f5_werte(n, anteil_unten=0.88):
    return [{"e": e, "anteil": 0.97 if i < n else anteil_unten, "v1": 3.0, "v3": 12.0, "spar": 3.0 + i / 10, "ok": i < n} for i, e in enumerate(E6)]


def test_dringend():
    art, text = u.verdict_dringend({"f5": {L: f5_werte(6), S: f5_werte(4)}})
    assert art == "success" and "Frist minus Reserve (90 Minuten)" in text
    assert "im Laden in 97,0 % der Züge und spart gegen B2 +3,00 bis +3,50 Pp von U₀ (6 von 6 Einstellungen mit mindestens 90 % und 1 Pp)" in text
    assert "im Löschen in 88,0 bis 97,0 % und +3,00 bis +3,50 Pp (4 von 6 Einstellungen)" in text
    assert "Unter 90 % bleibt B3 in Löschen, Straddle mit 3 Fahrzeugen je Brücke (88,0 %); Löschen, Straddle mit 6 Fahrzeugen je Brücke (88,0 %)." in text
    assert "Billiger ist B3 nur gegen B2: Gegen den Lauf ohne Zug verliert das Schiff unter B3 im Mittel der sechs Einstellungen im Laden 12,0 Pp und im Löschen 12,0 Pp, unter B1 3,0 und 3,0 Pp." in text
    assert "Gerade eben" not in text                                                       # keine Einstellung liegt bei 90,0 %
    knapp = f5_werte(4)
    knapp[0]["anteil"] = 0.9                                                               # eine Einstellung erreicht die Schwelle gerade eben
    text = u.verdict_dringend({"f5": {L: f5_werte(6), S: knapp}})[1]
    assert "Gerade eben erreicht B3 die Schwelle in Löschen, Rahmen mit 3 Fahrzeugen je Brücke (90,0 %)." in text
    assert u.verdict_dringend({"f5": {L: f5_werte(6), S: f5_werte(3)}})[0] == "info"          # Schwelle: 4 von 6


def takt_werte(ok_f6=False):
    f6 = {"je": {(b, s): {"a1": 0.08, "a2": 0.0 if s == 240 else 1.0, "a3": 0.0, "dauer2": 3.67, "ok": s != 240} for b in C.BETRIEBE for s in (60, 240)}, "ok": ok_f6,
          "untergrenze_h": {60: 0.95, 120: 1.83, 240: 3.6}}
    f6b = {"je": {(b, s): {"a1": 0.38 if (b, s) == (L, 240) else 0.0, "a2": 1.0, "prozent": 11.1 + 9 * (b == S), "zaehlt": s != 120} for b in C.BETRIEBE for s in C.SPIELE}, "ok": True}
    f6c = {(b, s): {"pp": 12.0 + s / 100, "lkw_prozent": 2.5 if s == 240 else 14.0, "b3_halt": 0.853} for b in C.BETRIEBE for s in C.SPIELE}
    for b in C.BETRIEBE:
        f6b["je"][(b, 120)]["prozent"] = 13.4 + 7.2 * (b == S)                                # 120 s zählt nicht und wird getrennt genannt
    return {"f6": f6, "f6b": f6b, "f6c": f6c}


def test_takt():
    art, text = u.verdict_takt(takt_werte())
    assert art == "warning" and text.startswith("**F6 in der ursprünglichen Fassung ist verfehlt.**")
    assert "hält B2 bei einem Takt von 240 s im Laden und im Löschen 0,0 % der Züge (bei 60 s: 100 % und 100 %)" in text and "Fahrt 4 min + 53 · 240 s = 3,60 h" in text
    assert "(Untergrenze + 70 min: 127 min bei 60 s, 180 min bei 120 s und 286 min bei 240 s), hält B2 in allen vier Fällen 100 %, B1 höchstens 38,0 % (Laden bei 240 s)" in text
    # die Spanne gilt für die vier gezählten Fälle (60 und 240 s); 120 s steht gesondert daneben (nicht in der Spanne)
    assert "gegen B1 bei 60 und 240 s 11,1 bis 20,1 % Umschlag (bei 120 s 13,4 und 20,6 %; F6b erfüllt, es betrifft F1 bis F3, Rahmen, 6 Fahrzeuge je Brücke)" in text
    assert ("(B2 gegen B1) liegt bei 12,6 bis 14,4 Pp von U₀ (Laden) bzw. 12,6 bis 14,4 Pp (Löschen). F4 und F5 hängen am Takt: Die Kranwartezeit der Lkw steigt bei 240 s nur um +2,5 % bzw. +2,5 %, "
            "und B3 hält bei passender Frist und 240 s im Löschen nur 85,3 % der Züge.") in text
    assert u.verdict_takt(takt_werte(True))[0] == "success"                                  # nur wenn F6 selbst erfüllt wäre


def test_annahmen():
    def regeln(anteil, dauer=3.1, verlust=16.0):
        return {r: {"anteil": anteil, "dauer": dauer, "verlust": verlust} for r in C.EMP_REGELN}

    emp = {(b, name): regeln(1.0) for b in C.BETRIEBE for name in ("", *C.EMPFINDLICHKEIT)}
    for b in C.BETRIEBE:
        emp[(b, "E1")] = regeln(0.0, 3.11)
        emp[(b, "E3")] = regeln(1.0, 2.0, 22.3)
    emp[(L, "E2")]["B1"]["anteil"] = 0.67
    emp[(S, "E4")]["B3"]["anteil"] = 0.75
    ue = {b: {"kran_b2": 78.4 if b == L else 76.5, "kran_b1": 81.7, "dauer_b1": 4.2, "dauer_b1_max": 4.9, "dauer_b1_groesste": 7.46, "verhaeltnis": 0.12, "frei": C.UEBERSCHLAG_FREI[b]} for b in C.BETRIEBE}
    art, text = u.verdict_annahmen(emp, ue)
    assert art == "info" and "B2 hält die Frist von 3 Stunden nicht (0 % im Laden, 0 % im Löschen; Zugdauer 3,11 h bzw. 3,11 h), weil schon die Untergrenze der Zugdauer bei 3,03 h liegt" in text
    assert "B1 hält sie im Laden in 67 % der Züge" in text and "der Verlust des Schiffs steigt auf 22,3 bzw. 22,3 Pp" in text and "B3 in 100 % und 75 %" in text
    assert "lag bei 82 min, gemessen sind 78,4 min (B2, Laden) und 76,5 min (B2, Löschen); die Zugdauer ohne Vorrang lag bei 8 h (Laden) und 23 h (Löschen), gemessen sind 4,2 h und 4,2 h" in text
    assert "lag bei 13 %, gemessen sind 12 % und 12 %" in text


def test_alle():
    erf = {k: True for k in u.AUSSAGE}
    art, text = u.verdict_alle(erf)
    assert art == "success" and "Erfüllt (nach den Schwellen der Vormessung)" in text and "Nicht erfüllt" not in text
    erf["F6"] = False
    art, text = u.verdict_alle(erf)
    assert art == "warning" and "**Nicht erfüllt: F6 Die Aussagen hängen nicht am Takt (Frist fest 3 Stunden).**" in text
    gut = text.split("Nicht erfüllt")[0]
    assert "F6b F1 bis F3 hängen nicht am Takt, wenn die Frist zum Takt passt (F4 und F5 hängen am Takt)" in gut                 # F6b gilt nicht für F4 und F5
    assert "F1 Steht der Zug hinter dem Schiff (B1), hält er die Frist nicht" in gut and "F4 Der Vorrang verlängert die Kranwartezeit der Lkw (nicht ihre Gesamtzeit im Terminal)" in gut
    assert "F7 In den 6 900 Läufen kein Stillstand, kein verlorener Zug (Fenster W = 4)" in gut


def test_aussagen_und_untergrenze_von_e1():
    assert set(u.AUSSAGE) == {"F1", "F2", "F3", "F4", "F5", "F6", "F6b", "F7"}
    assert abs(u.untergrenze_e1_h() - (4 + 89 * 2) / 60) < 1e-12 and round(u.untergrenze_e1_h(), 2) == 3.03          # 4 min + 89 · 120 s
