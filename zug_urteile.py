"""Die Aussagen der Vormessung (F1 bis F7, dazu F6b und F6c der Taktmessung) mit denselben Schwellen auf den vorgerechneten Werten, und die Urteils-Texte der Seite.

Die Rechnungen stehen hier als reine Funktionen auf den vorgerechneten Werten (`precomputed.json`), die Urteile (`verdict_*`) als reine Funktionen
`-> (Art, Text)` auf deren Ergebnissen; `tests/test_verdicts.py` prüft sie an handgesetzten Werten, `tests/test_kontrolle_zahlen.py` die Rechnungen gegen
die Rohdaten der Bestätigungsmessung. Die Vergleiche sind gepaart über die Zufalls-Seeds. Pp heißt Prozentpunkte von U₀, dem Umschlag desselben Zufalls-Seeds ohne Zug (Fall R0:
Lkw bei Last*, kein Zug).
"""

import math

import zug_constants as C
import zug_evaluation as ev

EINST = C.EINST                                        # die sechs Einstellungen: 3 Bauarten × 3 und 6 Fahrzeuge je Brücke
BETRIEBE = C.BETRIEBE
EMP = (C.EMP_BAUART, C.EMP_FLOTTE)                     # die Einstellung der Empfindlichkeit und der Taktmessung
KLAR_SE = 3                                            # ab so vielen Standardfehlern gilt ein Unterschied unterhalb der Schwelle „deutlich“ als klein, aber klar von null verschieden
SUCHE_LAEUFE = 62_208                                  # Suche nach Verklemmung vor dem Bau (stueck7/ERGEBNIS-S2.md): Läufe mit Zug und Auftragsfenster, keiner verklemmt
K = ev.komma


def zz(d, betrieb, e, name, feld="ganz") -> list:
    """Die Werte aller Zufalls-Seeds einer Zelle (Betrieb, (Bauart, Fahrzeuge), Name des Falls)."""
    return d["zellen"]["%s|%s|%d|%s" % (betrieb, e[0], e[1], name)][feld]


def paar(a, b, f) -> list:
    """f(a_i, b_i) über die Zufalls-Seeds; Läufe, die verklemmt oder fehlgeschlagen sind (None), fallen aus beiden Seiten weg."""
    return [f(x, y) for x, y in zip(a, b, strict=True) if x is not None and y is not None]


def m(xs) -> float:
    return ev.mittel(ev.beendet(xs))


def verlust_je_seed(d, betrieb, e, name) -> list:
    """100 · (1 − U / U₀) je Zufalls-Seed, U₀ der Lauf ohne Zug (R0) desselben Zufalls-Seeds."""
    return paar(zz(d, betrieb, e, name), zz(d, betrieb, e, "R0"), lambda u, u0: 100 * (1 - u / u0))


def verlust(d, betrieb, e, name) -> float:
    return m(verlust_je_seed(d, betrieb, e, name))


def anteil(d, betrieb, e, name) -> float:
    """Anteil der Züge, die ihre Frist gehalten haben: Mittel der Anteile je Lauf."""
    return m(zz(d, betrieb, e, name, "frist_gehalten"))


def stunden(d, betrieb, e, name, feld="zugdauer_mittel_s") -> float:
    return m(zz(d, betrieb, e, name, feld)) / 3600


def bis(xs, stellen=1, einheit="", mit_vorzeichen=False) -> str:
    """„a bis b“ (kleinster bis größter Wert); sind beide gerundet gleich, steht nur ein Wert."""
    f = ev.vorzeichen if mit_vorzeichen else ev.tausend
    lo, hi = f(min(xs), stellen), f(max(xs), stellen)
    return "%s%s" % (lo if lo == hi else "%s bis %s" % (lo, hi), (" " + einheit) if einheit else "")


def n_von(n: int, von: int = len(EINST)) -> str:
    return "%d von %d" % (n, von)


def e_lang(e) -> str:
    return "%s mit %d Fahrzeugen je Brücke" % (C.BAUART_KURZ[e[0]], e[1])


def gepaart(d, betrieb, e, a, b, feld="ganz") -> dict:
    """Mittel und Standardfehler von x_a − x_b (gepaart über die Zufalls-Seeds), dazu das Mittel von a und von b."""
    diff = paar(zz(d, betrieb, e, a, feld), zz(d, betrieb, e, b, feld), lambda x, y: x - y)
    return {"mittel": ev.mittel(diff), "se": ev.standardfehler(diff), "a": m(zz(d, betrieb, e, a, feld)), "b": m(zz(d, betrieb, e, b, feld))}


# ------------------------------------------------------------------ die Aussagen (je Betrieb eine Liste über die sechs Einstellungen)

def f1(d) -> dict:
    """Ohne Vorrang hält der Zug seine Frist nicht: Anteil gehaltener Fristen unter B1 unter 50 %."""
    return {b: [{"e": e, "anteil": anteil(d, b, e, "B1"), "dauer": stunden(d, b, e, "B1"), "dauer_max": stunden(d, b, e, "B1", "zugdauer_max_s"),
                 "ok": anteil(d, b, e, "B1") < C.SCHWELLE_F1} for e in EINST] for b in BETRIEBE}


def f2(d) -> dict:
    """Mit Vorrang hält er sie: Anteil gehaltener Fristen unter B2 mindestens 90 %."""
    return {b: [{"e": e, "anteil": anteil(d, b, e, "B2"), "dauer": stunden(d, b, e, "B2"), "dauer_max": stunden(d, b, e, "B2", "zugdauer_max_s"),
                 "ok": anteil(d, b, e, "B2") >= C.SCHWELLE_F2} for e in EINST] for b in BETRIEBE}


def f3(d) -> dict:
    """Der Zugvorrang kostet das Schiff: U(B2) deutlich kleiner als U(B1), wenn die gepaarte Differenz mindestens 2 % von U(B1) und mindestens 2 Standardfehler beträgt."""
    aus = {}
    for b in BETRIEBE:
        aus[b] = []
        for e in EINST:
            g = gepaart(d, b, e, "B1", "B2")
            aus[b].append({"e": e, "u1": g["a"], "u2": g["b"], "diff": g["mittel"], "se": g["se"], "prozent": 100 * g["mittel"] / g["a"], "se_zahl": g["mittel"] / g["se"],
                           "v1": verlust(d, b, e, "B1"), "v2": verlust(d, b, e, "B2"),
                           "ok": g["mittel"] >= C.DEUTLICH_PROZENT / 100 * g["a"] and g["mittel"] >= C.DEUTLICH_SE * g["se"]})
    return aus


def f4(d) -> dict:
    """Der Zugvorrang kostet auch den Lkw: Kranwartezeit der Lkw unter B2 deutlich länger als unter B1 (mindestens 10 % von B1 und mindestens 2 Standardfehler)."""
    aus = {}
    for b in BETRIEBE:
        aus[b] = []
        for e in EINST:
            g = gepaart(d, b, e, "B2", "B1", "lkw_kran_s")
            aus[b].append({"e": e, "w1": g["b"], "w2": g["a"], "diff": g["mittel"], "se": g["se"], "prozent": 100 * g["mittel"] / g["b"], "se_zahl": g["mittel"] / g["se"],
                           "ok": g["mittel"] >= C.DEUTLICH_WARTEN_PROZENT / 100 * g["b"] and g["mittel"] >= C.DEUTLICH_SE * g["se"]})
    return aus


def f5(d) -> dict:
    """Es gibt einen billigeren Weg: B3 hält mindestens 90 % der Fristen und spart gegen B2 mindestens 1 Pp Umschlag (Pp von U₀, gepaart)."""
    aus = {}
    for b in BETRIEBE:
        aus[b] = []
        for e in EINST:
            u0, u2, u3 = zz(d, b, e, "R0"), zz(d, b, e, "B2"), zz(d, b, e, "B3")
            spar = [100 * (c - a) / z for z, a, c in zip(u0, u2, u3, strict=True) if None not in (z, a, c)]
            a3 = anteil(d, b, e, "B3")
            aus[b].append({"e": e, "anteil": a3, "v1": verlust(d, b, e, "B1"), "v2": verlust(d, b, e, "B2"), "v3": verlust(d, b, e, "B3"), "spar": ev.mittel(spar), "se": ev.standardfehler(spar),
                           "ok": a3 >= C.F5_HALTEN and ev.mittel(spar) >= C.F5_PP})
    return aus


def untergrenze_h(spiel_s: float) -> float:
    return C.untergrenze_min(spiel_s) / 60.0


def f6(d) -> dict:
    """F6 in der ursprünglichen Fassung (Frist fest 3 Stunden, Spiel 60 und 240 s, Rahmen, 6 Fahrzeuge): B1 hält unter 50 %, B2 mindestens 90 %. **Verfehlt** bei 240 s."""
    je = {}
    for b in BETRIEBE:
        for spiel in (60, 240):
            a1, a2, a3 = (anteil(d, b, EMP, "E5_%d_%s" % (spiel, r)) for r in C.EMP_REGELN)
            je[(b, spiel)] = {"a1": a1, "a2": a2, "a3": a3, "dauer2": stunden(d, b, EMP, "E5_%d_B2" % spiel), "dauer2_max": stunden(d, b, EMP, "E5_%d_B2" % spiel, "zugdauer_max_s"),
                              "ok": a1 < C.SCHWELLE_F1 and a2 >= C.SCHWELLE_F2}
    return {"je": je, "ok": all(x["ok"] for x in je.values()), "untergrenze_h": {s: untergrenze_h(s) for s in C.SPIELE}}


def f6b(d) -> dict:
    """F6b: Passt die Frist zum Takt (Untergrenze + 70 Minuten), gelten die Aussagen bei 60 und 240 s weiter (120 s wird berichtet, zählt nicht): B1 unter 50 %, B2 mindestens 90 %,
    U(B1) − U(B2) mindestens 2 % von U(B1) und 2 Standardfehler."""
    je = {}
    for b in BETRIEBE:
        for spiel in C.SPIELE:
            a1, a2 = (anteil(d, b, EMP, "T%d_%s" % (spiel, r)) for r in ("B1", "B2"))
            g = gepaart(d, b, EMP, "T%d_B1" % spiel, "T%d_B2" % spiel)
            ok_u = g["mittel"] >= C.DEUTLICH_PROZENT / 100 * g["a"] and g["mittel"] >= C.DEUTLICH_SE * g["se"]
            je[(b, spiel)] = {"frist_min": C.frist_passend_min(spiel), "a1": a1, "a2": a2, "diff": g["mittel"], "prozent": 100 * g["mittel"] / g["a"], "se": g["se"], "se_zahl": g["mittel"] / g["se"],
                              "ok": a1 < C.SCHWELLE_F1 and a2 >= C.SCHWELLE_F2 and ok_u, "zaehlt": spiel in (60, 240)}
    return {"je": je, "ok": all(x["ok"] for x in je.values() if x["zaehlt"])}


def f6c(d) -> dict:
    """F6c (nur berichtet): Preis und Takt bei passender Frist: Verlust von B2 gegen B1 in Pp, Anstieg der Lkw-Kranwartezeit, B3 und die Ersparnis gegen B2, Zugdauer über der Untergrenze (min)."""
    je = {}
    for b in BETRIEBE:
        for spiel in C.SPIELE:
            n = "T%d_" % spiel
            v1, v2, v3 = (verlust_je_seed(d, b, EMP, n + r) for r in C.EMP_REGELN)
            dpp = [y - x for x, y in zip(v1, v2, strict=True)]
            ers = [y - x for x, y in zip(v3, v2, strict=True)]
            w = gepaart(d, b, EMP, n + "B2", n + "B1", "lkw_kran_s")
            je[(b, spiel)] = {"pp": ev.mittel(dpp), "pp_se": ev.standardfehler(dpp), "lkw_prozent": 100 * w["mittel"] / w["b"], "b3_halt": anteil(d, b, EMP, n + "B3"),
                              "b3_spar": ev.mittel(ers), "b3_verlust": ev.mittel(v3),
                              "ueber": {r: m(zz(d, b, EMP, n + r, "zugdauer_mittel_s")) / 60 - C.untergrenze_min(spiel) for r in C.EMP_REGELN}}
    return je


def zaehle(d) -> dict:
    """Die Läufe der vorgerechneten Werte, soweit sie F7 betreffen: Anzahl, verklemmt, Fehler, Funde, unbediente Zubringer, Züge ohne Bilanz, längster Lauf."""
    zellen = d["zellen"]
    aus = {"laeufe": 0, "verklemmt": 0, "fehler": 0, "funde": 0, "regel_funde": 0, "zub_fehlend": 0, "zuege_unstimmig": 0, "ueber": 0, "laengster": 0.0, "zuege": 0, "zub": 0, "entfallen": 0}
    for key, z in zellen.items():
        name = key.split("|")[3]
        soll = 0 if name == "R0" else 5 if name.startswith("E3") else 3
        aus["laeufe"] += len(z["status"])
        aus["verklemmt"] += sum(s == ev.STATUS_VERKLEMMT for s in z["status"])
        aus["fehler"] += sum(s == ev.STATUS_FEHLER for s in z["status"]) + len(z["fehler"])
        aus["funde"] += sum(f or 0 for f in z["funde"])
        aus["regel_funde"] += sum(f or 0 for f in z["regel_funde"])
        aus["zub_fehlend"] += sum(f or 0 for f in z["zub_fehlend"])
        aus["zuege_unstimmig"] += sum(1 for a, b in zip(z["n_zuege"], z["n_zuege_entfallen"], strict=True) if (a or 0) + (b or 0) != soll)
        aus["zuege"] += sum(x or 0 for x in z["n_zuege"])
        aus["entfallen"] += sum(x or 0 for x in z["n_zuege_entfallen"])
        aus["zub"] += sum(x or 0 for x in z["n_zub"])
        laenge = [x for x in z["dauer_h"] if x is not None]
        aus["ueber"] += sum(x >= C.LAUFLAENGE_H for x in laenge)
        aus["laengster"] = max(aus["laengster"], max(laenge))
    return aus


def f7(d) -> dict:
    """Kein Stillstand, kein verlorener Zug: keiner der Läufe verklemmt oder fehlgeschlagen, kein Fund des Protokollprüfers oder des Regelzählers, jeder Zubringer bedient, jeder Zug
    kam oder entfiel, kein Lauf über 100 h."""
    r = zaehle(d)
    r["ok"] = not (r["verklemmt"] or r["fehler"] or r["funde"] or r["regel_funde"] or r["zub_fehlend"] or r["zuege_unstimmig"] or r["ueber"]) and r["laeufe"] == C.SOLL_LAEUFE
    return r


def erfuellt(d) -> dict:
    """Die Aussagen mit ihren Schwellen: wahr, wenn erfüllt (F6 in der ursprünglichen Fassung ist nicht erfüllt, F6b ist es)."""
    r1, r2, r3, r4, r5 = f1(d), f2(d), f3(d), f4(d), f5(d)

    def je_betrieb(r, n):
        return all(sum(x["ok"] for x in r[b]) >= n for b in BETRIEBE)

    return {"F1": je_betrieb(r1, C.MEHRHEIT), "F2": je_betrieb(r2, C.MEHRHEIT), "F3": je_betrieb(r3, C.MEHRHEIT), "F4": je_betrieb(r4, C.MEHRHEIT), "F5": je_betrieb(r5, C.MEHRHEIT_F5),
            "F6": f6(d)["ok"], "F6b": f6b(d)["ok"], "F7": f7(d)["ok"]}


# ------------------------------------------------------------------ die Ergebnisse der Experimente (Tabellen und Abbildungen der Seite)

def e_text(e) -> str:
    return "%s, %d Fahrzeuge je Brücke" % (C.BAUART_KURZ[e[0]], e[1])


def _je_einst(f) -> float:
    """Mittel über die sechs Einstellungen."""
    return ev.mittel([f(e) for e in EINST])


def fristen(d) -> dict:
    """Experiment 1 (F1, F2): Anteil gehaltener Fristen und mittlere Zugdauer je Betrieb und Regel B0 bis B3 (`je`, `dauer`: eine Liste über die sechs Einstellungen; `mittel`, `dauer_mittel`: ihr Mittel)."""
    r1, r2 = f1(d), f2(d)
    je = {b: {r: [anteil(d, b, e, r) for e in EINST] for r in C.REGELN} for b in BETRIEBE}
    dauer = {b: {r: [stunden(d, b, e, r) for e in EINST] for r in C.REGELN} for b in BETRIEBE}
    return {"je": je, "dauer": dauer, "mittel": {b: {r: ev.mittel(x) for r, x in je[b].items()} for b in BETRIEBE},
            "dauer_mittel": {b: {r: ev.mittel(x) for r, x in dauer[b].items()} for b in BETRIEBE},
            "n1": {b: sum(x["ok"] for x in r1[b]) for b in BETRIEBE}, "n2": {b: sum(x["ok"] for x in r2[b]) for b in BETRIEBE}}


def preis(d) -> dict:
    """Experiment 2 (F3): Umschlag von B2 gegen B1 je Einstellung (`f3`) und der Verlust gegen den Lauf ohne Zug je Betrieb und Regel (Pp von U₀, Mittel der sechs Einstellungen)."""
    return {"f3": f3(d), "verlust": {b: {r: _je_einst(lambda e: verlust(d, b, e, r)) for r in C.REGELN} for b in BETRIEBE},
            "b1_einzeln": {b: [verlust(d, b, e, "B1") for e in EINST] for b in BETRIEBE}}


def lkw(d) -> dict:
    """Experiment 3 (F4): Anstieg der Kranwartezeit der Lkw unter B2 gegen B1 je Einstellung und je Takt, die Wartezeit der Lkw vor dem Landplatz (R0, B1, B2) und der Zug ohne Lkw (Z1, Z2) gegen den mit Lkw (B1, B2)."""
    r4, c = f4(d), f6c(d)
    ohne = {b: {n: {"anteil": _je_einst(lambda e: anteil(d, b, e, n)), "dauer": _je_einst(lambda e: stunden(d, b, e, n)), "u": _je_einst(lambda e: m(zz(d, b, e, n))),
                    "zub_platz": _je_einst(lambda e: m(zz(d, b, e, n, "zub_platz_s")))} for n in ("B1", "Z1", "B2", "Z2")} for b in BETRIEBE}
    return {"f4": r4, "je_einstellung": {b: {e_text(x["e"]): x["prozent"] for x in r4[b]} for b in BETRIEBE},
            "je_takt": {b: {s: c[(b, s)]["lkw_prozent"] for s in C.SPIELE} for b in BETRIEBE},
            "platz": {b: {n: _je_einst(lambda e: m(zz(d, b, e, n, "lkw_platz_s"))) for n in ("R0", "B1", "B2")} for b in BETRIEBE},
            "verweil": {b: {n: _je_einst(lambda e: m(zz(d, b, e, n, "lkw_verweil_s"))) for n in ("R0", "B1", "B2")} for b in BETRIEBE}, "ohne": ohne}


def dringend(d) -> dict:
    """Experiment 4 (F5): B3 je Einstellung: Anteil gehaltener Fristen (%) und Ersparnis gegen B2 (Pp von U₀)."""
    r5 = f5(d)
    return {"f5": r5, "halten": {b: {e_text(x["e"]): 100 * x["anteil"] for x in r5[b]} for b in BETRIEBE}, "spar": {b: {e_text(x["e"]): x["spar"] for x in r5[b]} for b in BETRIEBE}}


def _takt_namen(spiel: int, regel: str, passend: bool) -> str:
    if passend:
        return "T%d_%s" % (spiel, regel)
    return regel if spiel == C.SPIEL_STANDARD else "E5_%d_%s" % (spiel, regel)


def _takt_halten(d, passend: bool) -> dict:
    return {r: {"%s %d s" % (C.BETRIEB_NAME[b], s): 100 * anteil(d, b, EMP, _takt_namen(s, r, passend)) for b in BETRIEBE for s in C.SPIELE} for r in C.EMP_REGELN}


def takt(d) -> dict:
    """Experiment 5 (F6, F6b, F6c): Anteil gehaltener Fristen (%) bei Spiel 60 / 120 / 240 s mit der Frist 3 Stunden (`drei`) und der Frist passend zum Takt (`passend`), je Regel und (Betrieb, Spiel)."""
    return {"f6": f6(d), "f6b": f6b(d), "f6c": f6c(d), "drei": _takt_halten(d, False), "passend": _takt_halten(d, True)}


def emp_alle(d) -> dict:
    """E1 bis E4 und E5 (Spiel 60 und 240 s) gegen den Standard (Rahmen, 6 Fahrzeuge je Brücke), beide Betriebe: {(Betrieb, Änderung): {Regel: Anteil, Zugdauer, Umschlag, Verlust gegen R0}}."""
    aus = {}
    for b in BETRIEBE:
        for emp in ("", *C.EMPFINDLICHKEIT):
            aus[(b, emp)] = {}
            for r in C.EMP_REGELN:
                name = "%s_%s" % (emp, r) if emp else r
                aus[(b, emp)][r] = {"anteil": anteil(d, b, EMP, name), "dauer": stunden(d, b, EMP, name), "dauer_max": stunden(d, b, EMP, name, "zugdauer_max_s"),
                                    "u": m(zz(d, b, EMP, name)), "verlust": verlust(d, b, EMP, name)}
    return aus


def ueberschlag(d) -> dict:
    """Der Überschlag vor der Messung gegen die Messung (Mittel der sechs Einstellungen): Kranarbeit eines Zuges je Block (B1, B2), Zugdauer unter B1, Kranzeit der Bahn im Verhältnis zur Seekranzeit (B2)."""
    aus = {}
    for b in BETRIEBE:
        def mw(name, feld):
            return _je_einst(lambda e: m(zz(d, b, e, name, feld)))   # noqa: B023
        aus[b] = {"kran_b1": mw("B1", "zug_kranarbeit_min"), "kran_b2": mw("B2", "zug_kranarbeit_min"), "dauer_b1": mw("B1", "zugdauer_mittel_s") / 3600,
                  "dauer_b1_max": mw("B1", "zugdauer_max_s") / 3600, "verhaeltnis": mw("B2", "ausl_bahn") / mw("B2", "ausl_see"), "frei": C.UEBERSCHLAG_FREI[b],
                  "dauer_b1_groesste": max(x for e in EINST for x in zz(d, b, e, "B1", "zugdauer_max_s") if x is not None) / 3600}
    return aus


def untergrenze_e1_h() -> float:
    """Untergrenze der Zugdauer bei E1 (90 Container, Spiel 120 s) in Stunden."""
    return (C.FAHRT_MIN + 89 * C.SPIEL_STANDARD / 60.0) / 60.0


def tabelle_alle(d) -> list:
    """Experiment 7: je Betrieb und Einstellung: Umschlag ohne Zug, Verlust und gehaltene Fristen der Regeln B0 bis B3 (Mittel über die Zufalls-Seeds)."""
    return [{"betrieb": b, "e": e, "u0": m(zz(d, b, e, "R0")), "verlust": {r: verlust(d, b, e, r) for r in C.REGELN}, "halten": {r: anteil(d, b, e, r) for r in C.REGELN}}
            for b in BETRIEBE for e in EINST]


# ------------------------------------------------------------------ Urteile der Seite: reine Funktionen auf den Ergebnissen oben, jede gibt (Art, Text) zurück

def _p(xs, stellen=1) -> str:
    """Anteile (0 bis 1) als Prozent: „a bis b“."""
    return bis([100 * x for x in xs], stellen)


def verdict_fristen(r: dict):
    """Experiment 1. `r`: Ergebnis von `fristen`."""
    je, dauer, n1, n2 = r["je"], r["dauer"], r["n1"], r["n2"]
    L, S = C.LADEN, C.LOESCHEN
    text = ("Steht der Zug hinter dem Schiff (B1: See vor Bahn), hält er seine Frist von %d Stunden im Laden in %s %% der Züge, im Löschen in %s %% (in %s bzw. %s Einstellungen unter %d %%). "
            "Mit Vorrang (B2: Bahn vor allem) hält er sie im Laden in %s %% und im Löschen in %s %% der Züge (in %s bzw. %s Einstellungen mindestens %d %%); die Zugdauer liegt im Mittel bei %s h (Laden) bzw. %s h (Löschen). "
            "Behandelt der Kran den Zug wie einen Lkw (B0), hält er die Frist im Laden in %s %% und im Löschen in %s %% der Züge; B3 (Vorrang erst, wenn der Zug dringend wird) hält sie in %s %% bzw. %s %%."
            % (C.FRIST_STANDARD_H, _p(je[L]["B1"]), _p(je[S]["B1"]), n_von(n1[L]), n_von(n1[S]), 100 * C.SCHWELLE_F1,
               _p(je[L]["B2"]), _p(je[S]["B2"]), n_von(n2[L]), n_von(n2[S]), 100 * C.SCHWELLE_F2, bis(dauer[L]["B2"], 2), bis(dauer[S]["B2"], 2),
               _p(je[L]["B0"], 0), _p(je[S]["B0"], 0), _p(je[L]["B3"], 0), _p(je[S]["B3"], 0)))
    ok = all(n1[b] >= C.MEHRHEIT and n2[b] >= C.MEHRHEIT for b in BETRIEBE)
    return ("success" if ok else "info"), text


def verdict_preis(r: dict):
    """Experiment 2. `r`: Ergebnis von `preis`."""
    f3_, v = r["f3"], r["verlust"]
    L, S = C.LADEN, C.LOESCHEN
    n = {b: sum(x["ok"] for x in f3_[b]) for b in BETRIEBE}
    kleinste = min(x["se_zahl"] for b in BETRIEBE for x in f3_[b])
    text = ("Der Vorrang kostet das Schiff: Unter B2 liegt der Umschlag gegen B1 im Laden um %s %% niedriger (%s Einstellungen deutlich: mindestens %d %% und %d Standardfehler), im Löschen um %s %% (%s); "
            "jede Differenz beträgt mindestens %d Standardfehler. Gegen den Lauf ohne Zug (derselbe Zufalls-Seed) verliert das Schiff im Mittel der sechs Einstellungen im Laden %s (B0), %s (B1), %s (B2) und %s Pp (B3) von U₀, "
            "im Löschen %s, %s, %s und %s Pp (negativ: mehr Umschlag als ohne Zug). "
            "Das Mittel von B1 im Löschen mischt Einstellungen mit Gewinn und mit Verlust (je Einstellung %s Pp); dort warten die Lkw lange vor dem Landplatz (siehe F4), "
            "das Schiff ist also nicht getrennt von den Lkw gemessen."
            % (bis([x["prozent"] for x in f3_[L]]), n_von(n[L]), C.DEUTLICH_PROZENT, C.DEUTLICH_SE, bis([x["prozent"] for x in f3_[S]]), n_von(n[S]), int(kleinste),
               *[ev.tausend(v[L][x], 1) for x in C.REGELN], *[ev.tausend(v[S][x], 1) for x in C.REGELN], bis(r["b1_einzeln"][S], 1, mit_vorzeichen=True)))
    return ("success" if all(n[b] >= C.MEHRHEIT for b in BETRIEBE) else "info"), text


def verdict_lkw(r: dict):
    """Experiment 3. `r`: Ergebnis von `lkw`."""
    f4_, takt_, platz, ohne, verweil = r["f4"], r["je_takt"], r["platz"], r["ohne"], r["verweil"]
    L, S = C.LADEN, C.LOESCHEN
    n = {b: sum(x["ok"] for x in f4_[b]) for b in BETRIEBE}
    kleinste = min(x["se_zahl"] for b in BETRIEBE for x in f4_[b])
    kleinste_unten = math.floor(10 * kleinste) / 10                       # eine Untergrenze wird abgerundet, nicht gerundet
    knapp = {b: sum(1 for x in f4_[b] if (x["prozent"] - C.DEUTLICH_WARTEN_PROZENT) < x["prozent"] / x["se_zahl"]) for b in BETRIEBE}   # Schwelle innerhalb eines Standardfehlers
    text = ("Der Vorrang verlängert die Kranwartezeit der Lkw: Sie steigt unter B2 gegen B1 im Laden um %s %% (%s Einstellungen mit mindestens %d %% und %d Standardfehlern), im Löschen um %s %% (%s); jede Differenz beträgt mindestens %s Standardfehler. "
            "Die Schwelle von %d %% liegt in %d Einstellungen (Laden %d, Löschen %d) innerhalb eines Standardfehlers der Schätzung. "
            "Das gilt für den Takt von 120 s (und 60 s: %s %% bzw. %s %%); bei einem Takt von 240 s steigt sie nur um %s %% (Laden) und %s %% (Löschen), unter der Schwelle von %d %%. "
            "Vor dem Landplatz wartet der Lkw im Löschen im Mittel %s s (ohne Zug), %s s (B1) und %s s (B2), im Laden %s, %s und %s s: Das ist ein anderer Preis als die Kranwartezeit, und B2 senkt ihn (naheliegende Deutung, nicht isoliert: Die Zubringer belegen den Landplatz kürzer). "
            "Die Gesamtzeit der Lkw im Terminal (Ankunft bis Abfahrt) sinkt unter B2 gegen B1: im Laden im Mittel von %s s auf %s s, im Löschen von %s s auf %s s (ohne Zug %s s und %s s). "
            "Ohne Lkw (Z1, Z2) hält B1 die Frist in %s %% (Laden) und %s %% (Löschen) der Züge statt %s %% und %s %%, B2 in %s %% und %s %%: Auch ohne Lkw reicht B1 gegen B2 nicht (ohne Lkw sind nur B1 und B2 gerechnet, B0 und B3 nicht)."
            % (bis([x["prozent"] for x in f4_[L]], 1, mit_vorzeichen=True), n_von(n[L]), C.DEUTLICH_WARTEN_PROZENT, C.DEUTLICH_SE, bis([x["prozent"] for x in f4_[S]], 1, mit_vorzeichen=True), n_von(n[S]), K(kleinste_unten),
               C.DEUTLICH_WARTEN_PROZENT, knapp[L] + knapp[S], knapp[L], knapp[S],
               ev.vorzeichen(takt_[L][60]), ev.vorzeichen(takt_[S][60]), ev.vorzeichen(takt_[L][240]), ev.vorzeichen(takt_[S][240]), C.DEUTLICH_WARTEN_PROZENT,
               ev.tausend(platz[S]["R0"]), ev.tausend(platz[S]["B1"]), ev.tausend(platz[S]["B2"]), ev.tausend(platz[L]["R0"]), ev.tausend(platz[L]["B1"]), ev.tausend(platz[L]["B2"]),
               ev.tausend(verweil[L]["B1"]), ev.tausend(verweil[L]["B2"]), ev.tausend(verweil[S]["B1"]), ev.tausend(verweil[S]["B2"]), ev.tausend(verweil[L]["R0"]), ev.tausend(verweil[S]["R0"]),
               K(100 * ohne[L]["Z1"]["anteil"]), K(100 * ohne[S]["Z1"]["anteil"]), K(100 * ohne[L]["B1"]["anteil"]), K(100 * ohne[S]["B1"]["anteil"]),
               K(100 * ohne[L]["Z2"]["anteil"], 0), K(100 * ohne[S]["Z2"]["anteil"], 0)))
    return ("success" if all(n[b] >= C.MEHRHEIT for b in BETRIEBE) else "info"), text


def verdict_dringend(r: dict):
    """Experiment 4. `r`: Ergebnis von `dringend`."""
    f5_ = r["f5"]
    L, S = C.LADEN, C.LOESCHEN
    n = {b: sum(x["ok"] for x in f5_[b]) for b in BETRIEBE}
    unter = [(b, x) for b in BETRIEBE for x in f5_[b] if x["anteil"] < C.F5_HALTEN]
    text = ("B3 gibt dem Zug erst Vorrang, wenn er älter ist als Frist minus Reserve (%d Minuten). Es hält die Frist im Laden in %s %% der Züge und spart gegen B2 %s Pp von U₀ (%s Einstellungen mit mindestens %d %% und %d Pp), "
            "im Löschen in %s %% und %s Pp (%s Einstellungen)."
            % (C.RESERVE_MIN, _p([x["anteil"] for x in f5_[L]]), bis([x["spar"] for x in f5_[L]], 2, mit_vorzeichen=True), n_von(n[L]), 100 * C.F5_HALTEN, C.F5_PP,
               _p([x["anteil"] for x in f5_[S]]), bis([x["spar"] for x in f5_[S]], 2, mit_vorzeichen=True), n_von(n[S])))
    if unter:
        text += " Unter %d %% bleibt B3 in %s." % (100 * C.F5_HALTEN, "; ".join("%s, %s (%s %%)" % (C.BETRIEB_NAME[b], e_lang(x["e"]), K(100 * x["anteil"])) for b, x in unter))
    knapp = [(b, x) for b in BETRIEBE for x in f5_[b] if C.F5_HALTEN <= x["anteil"] and K(100 * x["anteil"]) == K(100 * C.F5_HALTEN)]   # die Schwelle gerade erreicht
    if knapp:
        text += " Gerade eben erreicht B3 die Schwelle in %s (%s %%)." % ("; ".join("%s, %s" % (C.BETRIEB_NAME[b], e_lang(x["e"])) for b, x in knapp), K(100 * C.F5_HALTEN))
    v1, v3 = {b: ev.mittel([x["v1"] for x in f5_[b]]) for b in BETRIEBE}, {b: ev.mittel([x["v3"] for x in f5_[b]]) for b in BETRIEBE}
    text += (" Billiger ist B3 nur gegen B2: Gegen den Lauf ohne Zug verliert das Schiff unter B3 im Mittel der sechs Einstellungen im Laden %s Pp und im Löschen %s Pp, unter B1 %s und %s Pp."
             % (ev.tausend(v3[L], 1), ev.tausend(v3[S], 1), ev.tausend(v1[L], 1), ev.tausend(v1[S], 1)))
    return ("success" if all(n[b] >= C.MEHRHEIT_F5 for b in BETRIEBE) else "info"), text


def verdict_takt(r: dict):
    """Experiment 5. `r`: Ergebnis von `takt`."""
    f6_, f6b_, f6c_ = r["f6"], r["f6b"], r["f6c"]
    L, S = C.LADEN, C.LOESCHEN
    ug = f6_["untergrenze_h"]
    zaehlt = {k: x for k, x in f6b_["je"].items() if x["zaehlt"]}
    text = ("**F6 in der ursprünglichen Fassung ist verfehlt.** Mit der festen Frist von %d Stunden hält B2 bei einem Takt von 240 s im Laden und im Löschen %s %% der Züge (bei 60 s: %s %% und %s %%), "
            "weil die Frist unter der Untergrenze der Zugdauer liegt (Fahrt %d min + %d · 240 s = %s h, der letzte Zubringer kommt erst dann an): Das ist keine Eigenschaft der Regel, sondern der Rechnung. "
            "**Passt die Frist zum Takt** (Untergrenze + 70 min: %s min bei 60 s, %s min bei 120 s und %s min bei 240 s), hält B2 in allen vier Fällen %s %%, B1 höchstens %s %% (Laden bei 240 s), und B2 kostet das Schiff gegen B1 bei 60 und 240 s %s %% Umschlag (bei 120 s %s und %s %%; F6b erfüllt, es betrifft F1 bis F3, Rahmen, 6 Fahrzeuge je Brücke). "
            "Der Preis des Vorrangs (B2 gegen B1) liegt bei %s Pp von U₀ (Laden) bzw. %s Pp (Löschen). F4 und F5 hängen am Takt: Die Kranwartezeit der Lkw steigt bei 240 s nur um %s %% bzw. %s %%, und B3 hält bei passender Frist und 240 s im Löschen nur %s %% der Züge."
            % (C.FRIST_STANDARD_H, K(100 * f6_["je"][(L, 240)]["a2"]), K(100 * f6_["je"][(L, 60)]["a2"], 0), K(100 * f6_["je"][(S, 60)]["a2"], 0),
               C.FAHRT_MIN, C.ZUG_CONTAINER - 1, K(ug[240], 2), *[ev.tausend(C.frist_passend_min(s)) for s in C.SPIELE], bis([x["a2"] * 100 for x in zaehlt.values()], 0),
               K(100 * max(x["a1"] for x in zaehlt.values())), bis([x["prozent"] for x in zaehlt.values()]), K(f6b_["je"][(L, 120)]["prozent"]), K(f6b_["je"][(S, 120)]["prozent"]),
               bis([f6c_[(L, s)]["pp"] for s in C.SPIELE]), bis([f6c_[(S, s)]["pp"] for s in C.SPIELE]), ev.vorzeichen(f6c_[(L, 240)]["lkw_prozent"]), ev.vorzeichen(f6c_[(S, 240)]["lkw_prozent"]),
               K(100 * f6c_[(S, 240)]["b3_halt"])))
    return ("warning" if not f6_["ok"] else "success"), text


def verdict_annahmen(emp: dict, ue: dict):
    """Experiment 6. `emp`: Ergebnis von `emp_alle`; `ue`: von `ueberschlag`."""
    L, S = C.LADEN, C.LOESCHEN
    text = ("E1 (90 Container auf 3 Blöcken): B2 hält die Frist von 3 Stunden nicht (%s %% im Laden, %s %% im Löschen; Zugdauer %s h bzw. %s h), weil schon die Untergrenze der Zugdauer bei %s h liegt. "
            "E2 (30 Container): B1 hält sie im Laden in %s %% der Züge, im Löschen in %s %%. E3 (Fahrplan alle 2 Stunden, fünf Züge): B2 hält sie weiter in %s %% und %s %%, der Verlust des Schiffs steigt auf %s bzw. %s Pp. "
            "E4 (Frist 2 Stunden): B2 hält sie in %s %% (Laden) und %s %% (Löschen), B3 in %s %% und %s %%. "
            "Der Überschlag vor der Messung gegen die Messung: Die Kranarbeit eines Zuges je Block lag bei %d min, gemessen sind %s min (B2, Laden) und %s min (B2, Löschen); die Zugdauer ohne Vorrang lag bei %d h (Laden) und %d h (Löschen), gemessen sind %s h und %s h; "
            "die Kranzeit der Bahn im Verhältnis zur Seekranzeit lag bei %d %%, gemessen sind %s %% und %s %%."
            % (K(100 * emp[(L, "E1")]["B2"]["anteil"], 0), K(100 * emp[(S, "E1")]["B2"]["anteil"], 0), K(emp[(L, "E1")]["B2"]["dauer"], 2), K(emp[(S, "E1")]["B2"]["dauer"], 2), K(untergrenze_e1_h(), 2),
               K(100 * emp[(L, "E2")]["B1"]["anteil"], 0), K(100 * emp[(S, "E2")]["B1"]["anteil"], 0), K(100 * emp[(L, "E3")]["B2"]["anteil"], 0), K(100 * emp[(S, "E3")]["B2"]["anteil"], 0),
               K(emp[(L, "E3")]["B2"]["verlust"]), K(emp[(S, "E3")]["B2"]["verlust"]),
               K(100 * emp[(L, "E4")]["B2"]["anteil"], 0), K(100 * emp[(S, "E4")]["B2"]["anteil"], 0), K(100 * emp[(L, "E4")]["B3"]["anteil"], 0), K(100 * emp[(S, "E4")]["B3"]["anteil"], 0),
               C.UEBERSCHLAG_KRANARBEIT_MIN, K(ue[L]["kran_b2"]), K(ue[S]["kran_b2"]), C.UEBERSCHLAG_FREI[L], C.UEBERSCHLAG_FREI[S], K(ue[L]["dauer_b1"]), K(ue[S]["dauer_b1"]),
               C.UEBERSCHLAG_BAHN_ZU_SEE, K(100 * ue[L]["verhaeltnis"], 0), K(100 * ue[S]["verhaeltnis"], 0)))
    return "info", text


AUSSAGE = {"F1": "Steht der Zug hinter dem Schiff (B1), hält er die Frist nicht", "F2": "Mit Vorrang (B2) hält er sie", "F3": "Der Vorrang kostet das Schiff Umschlag",
           "F4": "Der Vorrang verlängert die Kranwartezeit der Lkw (nicht ihre Gesamtzeit im Terminal)",
           "F5": "Es gibt gegenüber B2 einen billigeren Weg (B3)", "F6": "Die Aussagen hängen nicht am Takt (Frist fest 3 Stunden)",
           "F6b": "F1 bis F3 hängen nicht am Takt, wenn die Frist zum Takt passt (F4 und F5 hängen am Takt)",
           "F7": "In den 6 900 Läufen kein Stillstand, kein verlorener Zug (Fenster W = 4)"}


def verdict_alle(erf: dict):
    """Experiment 7. `erf`: `erfuellt`."""
    gut = [k for k in AUSSAGE if erf[k]]
    nicht = [k for k in AUSSAGE if not erf[k]]
    text = "Erfüllt (nach den Schwellen der Vormessung): %s." % "; ".join("%s %s" % (k, AUSSAGE[k]) for k in gut)
    if nicht:
        text += " **Nicht erfüllt: %s.**" % "; ".join("%s %s" % (k, AUSSAGE[k]) for k in nicht)
    return ("success" if not nicht else "warning"), text


# ------------------------------------------------------------------ was die Messung nicht getragen hat (steht auf der Seite und in der README, Wort für Wort)

def verfehlt(d) -> list:
    """Die Erwartungen, die vor der Messung festgelegt waren (oder im Überschlag standen) und die Messung nicht oder nur zum Teil bestanden haben: (Kürzel, Erwartung, Befund)."""
    L, S = C.LADEN, C.LOESCHEN
    f6_, f5_, ue, emp = f6(d), f5(d), ueberschlag(d), emp_alle(d)
    unter = [x for x in f5_[S] if x["anteil"] < C.F5_HALTEN]
    gerade = [x for x in f5_[S] if C.F5_HALTEN <= x["anteil"] and K(100 * x["anteil"]) == K(100 * C.F5_HALTEN)]          # die Schwelle gerade eben erreicht
    knapp_f5 = "; gerade eben erreicht die Schwelle %s (%s %%)" % (" und ".join(e_lang(x["e"]) for x in gerade), K(100 * C.F5_HALTEN)) if gerade else ""
    c = f6c(d)
    return [
        ("F6", "Die Aussagen hängen nicht am Takt: Bei Spiel 60 s und 240 s (Frist fest 3 Stunden) hält B1 unter 50 % und B2 mindestens 90 % der Fristen, im Laden und im Löschen.",
         "**Verfehlt.** Bei 240 s hält B2 %s %% (Laden) und %s %% (Löschen), die Zugdauer liegt bei %s h und %s h, die Frist von 3 Stunden unter der Untergrenze von %s h (Fahrt + 53 · Spiel). Bei 60 s gilt die Aussage."
         % (K(100 * f6_["je"][(L, 240)]["a2"], 0), K(100 * f6_["je"][(S, 240)]["a2"], 0), K(f6_["je"][(L, 240)]["dauer2"], 2), K(f6_["je"][(S, 240)]["dauer2"], 2), K(f6_["untergrenze_h"][240], 2))),
        ("E1", "Auch mit mehr Containern je Zug hält B2 die Frist von 3 Stunden.",
         "Bei 90 Containern auf 3 Blöcken (E1) hält B2 sie nicht (%s %% und %s %%): Die Untergrenze der Zugdauer liegt bei %s h." % (K(100 * emp[(L, "E1")]["B2"]["anteil"], 0), K(100 * emp[(S, "E1")]["B2"]["anteil"], 0), K(untergrenze_e1_h(), 2))),
        ("F4", "Der Preis am Lkw gilt bei jedem Takt: Die Kranwartezeit der Lkw steigt unter B2 gegen B1 um mindestens 10 %.",
         "Nur für die Takte von 60 und 120 s (Laden %s %% und %s %%, Löschen %s %% und %s %%); bei 240 s sind es %s %% (Laden) und %s %% (Löschen)."
         % (*[ev.vorzeichen(c[(L, s)]["lkw_prozent"]) for s in (60, 120)], *[ev.vorzeichen(c[(S, s)]["lkw_prozent"]) for s in (60, 120)], ev.vorzeichen(c[(L, 240)]["lkw_prozent"]), ev.vorzeichen(c[(S, 240)]["lkw_prozent"]))),
        ("F5", "B3 hält die Frist in mindestens 90 % der Züge und spart gegen B2 mindestens 1 Pp (in mindestens 4 von 6 Einstellungen, durfte ausbleiben).",
         "Erfüllt, im Löschen aber nur in %s Einstellungen: %s halten weniger als 90 %% der Fristen (%s %%)%s." % (n_von(sum(x["ok"] for x in f5_[S])), " und ".join(e_lang(x["e"]) for x in unter),
                                                                                                                  bis([100 * x["anteil"] for x in unter]), knapp_f5)),
        ("Überschlag Zugdauer", "Ohne Vorrang braucht der Zug bei freier Kranleistung %d Stunden (Laden) und %d Stunden (Löschen)." % (C.UEBERSCHLAG_FREI[L], C.UEBERSCHLAG_FREI[S]),
         "Gemessen sind %s h (Laden) und %s h (Löschen) im Mittel unter B1; im Mittel der größten Zugdauer je Lauf %s h und %s h (größte beobachtete Zugdauer %s h und %s h): Der Überschlag war zu pessimistisch."
         % (K(ue[L]["dauer_b1"]), K(ue[S]["dauer_b1"]), K(ue[L]["dauer_b1_max"]), K(ue[S]["dauer_b1_max"]), K(ue[L]["dauer_b1_groesste"]), K(ue[S]["dauer_b1_groesste"]))),
        ("Überschlag Kranarbeit", "Die Kranarbeit eines Zuges liegt bei %d min je Block." % C.UEBERSCHLAG_KRANARBEIT_MIN,
         "Gemessen sind %s min (B2, Laden) und %s min (B2, Löschen) je Block, unter B1 %s und %s min." % (K(ue[L]["kran_b2"]), K(ue[S]["kran_b2"]), K(ue[L]["kran_b1"]), K(ue[S]["kran_b1"]))),
    ]


# ------------------------------------------------------------------ der eine Lauf und das Paar A gegen B

def _zug_satz(w) -> str:
    """Satz über die Züge eines Laufs (leer, wenn der Lauf keinen Zug hat)."""
    if w is None or not w.get("n_zuege") or w.get("frist_gehalten") is None:
        return ""
    return " Von %d Zügen halten %s ihre Frist (Zugdauer im Mittel %s h, größte %s h)." % (w["n_zuege"], K(100 * w["frist_gehalten"], 0) + " %", K(w["zugdauer_mittel_s"] / 3600, 2), K(w["zugdauer_max_s"] / 3600, 2))


def verdict_einzel(name_a: str, a, name_b: str | None, b, verlust_a: float | None = None):
    """Satz zu dem einen Lauf der Seite; `a`, `b`: Lauf mit `verklemmt`, `stand_ms`, `werte`; `verlust_a`: Verlust von A gegen den Lauf ohne Zug desselben Zufalls-Seeds (in %), falls A einen Zug hat."""
    for lauf, name in ((a, name_a), (b, name_b)):
        if lauf is not None and lauf.verklemmt:
            return "error", "„%s“ ist in diesem Lauf verklemmt: Nach %s h geschieht nichts mehr, obwohl noch Aufträge offen sind." % (name, K(lauf.stand_ms / 3_600_000))
    if b is None:
        zusatz = "" if verlust_a is None or verlust_a <= 0 else " Das sind %s %% weniger als ohne Zug mit demselben Zufalls-Seed." % K(verlust_a)
        return "info", "In diesem einen Lauf schafft „%s“ %s Container je Brückenstunde.%s%s Ein Lauf ist kein Mittel." % (name_a, K(a.werte["ganz"]), zusatz, _zug_satz(a.werte))
    diff = a.werte["ganz"] - b.werte["ganz"]
    if abs(diff) < 0.05:
        kern = "liegen „%s“ und „%s“ im Umschlag gleichauf" % (name_a, name_b)
    else:
        vorn, hinten = (name_a, name_b) if diff > 0 else (name_b, name_a)
        kern = "schafft „%s“ %s Container je Brückenstunde mehr als „%s“" % (vorn, K(abs(diff)), hinten)
    return "info", "In diesem einen Lauf %s (derselbe Zufalls-Seed: dieselben Dauern der Brücke).%s Ein Lauf ist kein Mittel." % (kern, _zug_satz(a.werte))


def verdict_paar(name_a: str, name_b: str, ua: list, ub: list):
    """Mittel über die vorgerechneten Zufalls-Seeds: Umschlag `ua`, `ub` (gepaart)."""
    n = len(ua)
    kopf = "Im Mittel über %d Zufalls-Seeds: " % n
    v = ev.differenz(ua, ub)
    if v.mittel == 0 and v.se == 0:
        return "info", kopf + "„%s“ und „%s“ ergeben in allen Läufen denselben Umschlag." % (name_a, name_b)
    zahl = "%s %% gegenüber „%s“ (Standardfehler %s Prozentpunkte)" % (ev.vorzeichen(v.prozent), name_b, K(100 * v.se / ev.mittel(ub)))
    deutlich = abs(v.prozent) >= C.DEUTLICH_PROZENT and abs(v.mittel) >= C.DEUTLICH_SE * v.se
    if not deutlich and abs(v.mittel) >= KLAR_SE * v.se:
        groesse = "%s %% = %d Standardfehler" % (ev.vorzeichen(v.prozent), int(abs(v.mittel) / v.se)) if v.se > 0 else "%s %%, in allen Läufen gleich groß" % ev.vorzeichen(v.prozent)
        return "info", kopf + "„%s“ liegt bei %s. Der Unterschied ist klein (%s), liegt aber unter der Schwelle „deutlich“ (%d %% und %d Standardfehler, die Prozent bezogen auf den Umschlag von „%s“)." % (
            name_a, zahl, groesse, C.DEUTLICH_PROZENT, C.DEUTLICH_SE, name_b)
    if not deutlich:
        return "info", kopf + "zwischen „%s“ und „%s“ ist im Umschlag kein deutlicher Unterschied zu erkennen (mindestens %d %% und %d Standardfehler wären nötig, die Prozent bezogen auf den Umschlag von „%s“): „%s“ liegt bei %s." % (
            name_a, name_b, C.DEUTLICH_PROZENT, C.DEUTLICH_SE, name_b, name_a, zahl)
    vorn, hinten = (name_a, name_b) if v.mittel > 0 else (name_b, name_a)
    return ("success" if v.mittel > 0 else "warning"), kopf + "„%s“ liegt im Umschlag deutlich vor „%s“; „%s“ liegt bei %s." % (vorn, hinten, name_a, zahl)


# ------------------------------------------------------------------ Wo die Annahmen enden

def grenzen(d) -> list:
    """Die Zeilen der Tabelle „Wo die Annahmen enden“: (Was das Modell annimmt oder weglässt, Was daraus folgt). Diese Zeilen stehen Wort für Wort auf der Seite und in der README."""
    L, S = C.LADEN, C.LOESCHEN
    f5_, f6_, r7, lkw_ = f5(d), f6(d), f7(d), lkw(d)
    p, zp = lkw_["platz"], lkw_["ohne"]
    n_s = sum(x["ok"] for x in f5_[S])
    schwach = [x for x in f5_[S] if x["anteil"] < C.F5_HALTEN]
    o, mz = C.NEBEN_OHNE_FENSTER, C.NEBEN_FENSTER_LAEUFE
    return [
        ("**Alle Bahnwerte sind Annahmen ohne Beleg:** %d Container je Zug auf %d Blöcken, Fahrplan (Stunde 2, 6, 10), Fahrt %d min, Spiel %d s, Frist %d Stunden, Anteil Abholungen %s, Position gleichverteilt"
         % (C.ZUG_CONTAINER, C.ZUG_BLOECKE, C.FAHRT_MIN, C.SPIEL_STANDARD, C.FRIST_STANDARD_H, K(C.ZUG_ABHOLUNG)),
         "Die Zahlen gelten für diese Annahmen, nicht für einen wirklichen Bahnhof. Wie sich ein Zug mit anderen Werten verhält, zeigen nur E1 bis E4 (Experiment 6) und der Takt (Experiment 5)."),
        ("**Der Bahnkran ist ein fester Takt** (ein Container je Spiel), kein Server",
         "Kein Warten des Bahnkrans, keine Gleise, kein Rangieren, keine Verspätungen, nur ein Zug zur Zeit. Ein Bahnkran als Server ist nicht gemessen; F6b zeigt nur, dass F1 bis F3 bei anderem Takt (60 und 240 s, Frist passend zum Takt, Rahmen mit 6 Fahrzeugen je Brücke) bestehen bleiben. "
         "Der Takt allein liefert in diesen Messungen keinen Grund, einen Bahnkran als Server zu modellieren."),
        ("**F6 in der ursprünglichen Fassung ist verfehlt** (Frist fest 3 Stunden)",
         "Bei 240 s liegt die Untergrenze der Zugdauer bei %s h, über der Frist; auch E1 (90 Container auf 3 Blöcken) hält B2 die Frist von 3 Stunden nicht (Untergrenze %s h). Mit der Frist passend zum Takt gilt die Aussage (F6b)."
         % (K(f6_["untergrenze_h"][240], 2), K(untergrenze_e1_h(), 2))),
        ("**Die Frist gilt für die Abfahrt des letzten Zubringers vom Landplatz.** Die Zubringer warten vor dem Landplatz in derselben Schlange wie die Lkw; ein Warten vor dem Tor ist nicht modelliert",
         "Das ist ein anderer Preis als die Kranwartezeit: Im Löschen wartet der Lkw vor dem Landplatz im Mittel %s s ohne Zug und %s s unter B1 (unter B2 %s s); im Laden %s, %s und %s s. "
         "Die Zubringer warten dort unter B1 im Mittel %s s (Laden) und %s s (Löschen), unter B2 %s und %s s; diese Zeit zählt zur Zugdauer."
         % (ev.tausend(p[S]["R0"]), ev.tausend(p[S]["B1"]), ev.tausend(p[S]["B2"]), ev.tausend(p[L]["R0"]), ev.tausend(p[L]["B1"]), ev.tausend(p[L]["B2"]),
            ev.tausend(zp[L]["B1"]["zub_platz"]), ev.tausend(zp[S]["B1"]["zub_platz"]), ev.tausend(zp[L]["B2"]["zub_platz"]), ev.tausend(zp[S]["B2"]["zub_platz"]))),
        ("**Das Auftragsfenster W = %d ist Voraussetzung**" % C.FENSTER,
         "Ohne Fenster endeten in der Suche vor dem Bau (%s) %s von %s Läufen mit Zug in einer Verklemmung oder einem Fehler, und beim Laden verklemmte schon der Kern: %s von %s Läufen ohne Zug; mit Fenster verklemmte keiner der %s Läufe mit Zug. "
         "Fenster W > 4 und mehr als 15 Züge je Lauf sind nicht gemessen."
         % (C.NEBEN_KENNZ, ev.tausend(o["mit_zug"][0]), ev.tausend(o["mit_zug"][1]), ev.tausend(o["ohne_zug"][0]), ev.tausend(o["ohne_zug"][1]), ev.tausend(mz))),
        ("**Die Landregel ist fest „älteste zuerst“, ohne Lager mit Gedächtnis, ohne Vorab, ohne Ladefolge**",
         "Ob sie den Preis ändern, ist nicht gemessen. B3 hält im Löschen nur in %s Einstellungen mindestens 90 %% der Fristen (darunter %s: %s %%); bei Spiel 120 s sind es (Rahmen, 6 Fahrzeuge je Brücke) %s %% und bei 240 s %s %%; die Reserve von %d min wurde nicht variiert."
         % (n_von(n_s), " und ".join(e_lang(x["e"]) for x in schwach), bis([100 * x["anteil"] for x in schwach]), K(100 * f6c(d)[(S, 120)]["b3_halt"]), K(100 * f6c(d)[(S, 240)]["b3_halt"]), C.RESERVE_MIN)),
        ("**Keine Verklemmung gefunden, bewiesen ist nichts; nicht validiert**",
         "In den vorgerechneten %s Läufen kam keine vor (längster Lauf %s h); eine gezielte Suche vor dem Bau (%s Läufe mit Zug und Fenster, andere Zufalls-Seeds; %s) fand auch keine. "
         "Bestätigt ist nur die Reproduzierbarkeit auf anderen Zufalls-Seeds, nicht die Wirklichkeit."
         % (ev.tausend(r7["laeufe"]), K(r7["laengster"]), ev.tausend(mz), C.NEBEN_KENNZ)),
    ]
