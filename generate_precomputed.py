"""Rechnet die Werte der Experimente vor und schreibt precomputed.json (mit Wiederaufnahme: was schon in der Datei steht, wird nicht noch einmal gerechnet).

    python generate_precomputed.py [Prozesse]

Raster (die 6 900 Läufe der Bestätigung von Stück 7a, Zufalls-Seeds 8000 bis 8049; Namen der Zellen wie in den Rohdaten):
* Raster: 12 Einstellungen (2 Betriebe × 3 Bauarten × 3 und 6 Fahrzeuge je Brücke) × 7 Fälle (R0 ohne Zug; B0 bis B3 mit Zug und Lkw bei Last*; Z1 und Z2 mit Zug ohne Lkw, Regel B1 und B2) = 84 Zellen,
* Empfindlichkeit (Rahmen, 6 Fahrzeuge, beide Betriebe): E1 bis E4, E5 bei Spiel 60 s und 240 s (Frist 3 Stunden), je Regel B1, B2, B3 = 2 × 6 × 3 = 36 Zellen,
* Taktmessung (Rahmen, 6 Fahrzeuge, beide Betriebe): Spiel 60, 120, 240 s, die Frist passend zum Takt (Untergrenze + 70 Minuten), je Regel B1, B2, B3 = 2 × 3 × 3 = 18 Zellen.
Zusammen 138 Zellen × 50 Zufalls-Seeds = 6 900 Zellenläufe. Jeder Zellenlauf wird mit Protokoll gerechnet und vom Protokollprüfer und vom Regelzähler geprüft (Funde stehen in der Datei).
"""

import itertools
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import zug_constants as C
import zug_evaluation as ev


def auftraege() -> list:
    """(Betrieb, Bauart, Fahrzeuge je Brücke, Zellenname) in fester Reihenfolge."""
    aus = []
    for betrieb, (bauart, fz), name in itertools.product(C.BETRIEBE, C.EINST, ev.FAELLE):
        aus.append((betrieb, bauart, fz, name))
    for betrieb, emp, regel in itertools.product(C.BETRIEBE, C.EMPFINDLICHKEIT, C.EMP_REGELN):
        aus.append((betrieb, C.EMP_BAUART, C.EMP_FLOTTE, "%s_%s" % (emp, regel)))
    for betrieb, spiel, regel in itertools.product(C.BETRIEBE, C.SPIELE, C.EMP_REGELN):
        aus.append((betrieb, C.EMP_BAUART, C.EMP_FLOTTE, "T%d_%s" % (spiel, regel)))
    return aus


def einen_lauf(betrieb: str, bauart: str, fz: int, name: str, seed: int):
    """Ein Lauf der Zelle (mit Protokollprüfer und Regelzähler)."""
    land_, bahn_ = ev.konfig(betrieb, name)
    return ev.einzellauf(ev.anlage(bauart, fz, betrieb), land_, bahn_, seed, pruefen=True)


def rechne(auftrag, seeds=None) -> dict:
    """Alle Zufalls-Seeds einer Zelle (`seeds`: nur diese, für Stichproben)."""
    betrieb, bauart, fz, name = auftrag
    aus = {f: [] for f in ev.ALLE_FELDER}
    fehler = []
    for seed in (C.MESS_SEEDS if seeds is None else seeds):
        try:
            lauf = einen_lauf(betrieb, bauart, fz, name, seed)
        except Exception as e:                         # ein Fehler ist ein Befund, kein Messwert
            fehler.append("%d: %r" % (seed, e))
            lauf = None
        if lauf is None:
            werte = {f: None for f in ev.ALLE_FELDER}
            werte["status"] = ev.STATUS_FEHLER
        elif lauf.verklemmt:
            werte = {f: None for f in ev.ALLE_FELDER}
            werte.update(status=ev.STATUS_VERKLEMMT, funde=lauf.funde, regel_funde=lauf.regel_funde, dauer_h=lauf.stand_ms / 3_600_000)
        else:
            werte = {f: lauf.werte.get(f) for f in ev.ALLE_FELDER}
        for f in ev.ALLE_FELDER:
            aus[f].append(werte[f])
    stellen = {f: s for f, (_, s) in ev.FELDER.items()}
    stellen.update({f: 6 for f in ev.ZUSATZ}, dauer_h=None, funde=None, regel_funde=None, status=None)
    zelle = {f: [None if x is None else (x if stellen[f] is None else round(x, stellen[f])) for x in aus[f]] for f in ev.ALLE_FELDER}
    zelle["fehler"] = fehler
    return zelle


def main(prozesse: int):
    daten = {"seeds": list(C.MESS_SEEDS), "zellen": {}}
    if ev.PRECOMPUTED.exists():
        daten = ev.lade_precomputed()
    alle = [a for a in auftraege() if ev.schluessel_fall(*a) not in daten["zellen"]]
    print("%d Zellen zu rechnen" % len(alle), flush=True)
    t0 = time.perf_counter()

    def speichern():
        daten["zellen"] = {k: daten["zellen"][k] for k in sorted(daten["zellen"])}
        ev.PRECOMPUTED.write_bytes((json.dumps(daten, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8"))

    with ProcessPoolExecutor(max_workers=prozesse) as pool:
        for i, (auftrag, ergebnis) in enumerate(zip(alle, pool.map(rechne, alle)), 1):
            daten["zellen"][ev.schluessel_fall(*auftrag)] = ergebnis
            if i % 10 == 0:
                speichern()
                print("%d von %d Zellen, %.0f s" % (i, len(alle), time.perf_counter() - t0), flush=True)
    speichern()
    print("fertig: %d Läufe, %.0f s" % (len(alle) * len(C.MESS_SEEDS), time.perf_counter() - t0), flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 12)
