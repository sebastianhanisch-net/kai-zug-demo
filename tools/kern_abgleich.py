"""Kern der Reihe in diese Demo kopieren und die Prüfsummen festhalten (nur lokal; in der CI gibt es die Quelle nicht).

    python tools/kern_abgleich.py            vergleicht die Kopie mit ../terminalsimulation-planung/
    python tools/kern_abgleich.py --kopieren kopiert die Dateien neu und schreibt tests/kern_pruefsummen.json

Zwei Quellordner: `kern/` (Anlage, Regeln, Protokoll, Prüfer, Draufsicht) und `kern_simpy/` (Ablauf, die Landseite und der Baustein Bahn).
Die Prüfsumme gilt für den Quelltext mit LF-Zeilenenden, damit sie unter Windows und Linux gleich ist.
"""

import hashlib
import json
import sys
from pathlib import Path

DEMO = Path(__file__).resolve().parent.parent
QUELLE = DEMO.parent / "terminalsimulation-planung"
SUMMEN = DEMO / "tests" / "kern_pruefsummen.json"
MODULE = {
    "kern": ("tk_zufall.py", "tk_anlage.py", "tk_regeln.py", "tk_protokoll.py", "tk_masse.py", "tk_pruefer.py", "tk_szene.py",
             "tk_draufsicht.html"),
    "kern_simpy": ("ts_takt.py", "ts_sim.py", "ts_land.py", "ts_land_maass.py", "ts_land_pruefer.py", "ts_bahn.py", "ts_bahn_pruefer.py", "ts_bahn_maass.py"),
}
# Tests des Kerns: Ziel in der Demo → Datei in der Quelle
TESTS = {"tests/test_kern_einheiten.py": "kern/tests/test_einheiten.py", "tests/test_kern_masse.py": "kern/tests/test_masse.py",
         "tests/test_kern_takt.py": "kern_simpy/tests/test_ts_takt.py",
         "tests/test_kern_bahn.py": "kern_simpy/tests/test_ts_bahn.py", "tests/draufsicht_pruefen.js": "kern/tests/draufsicht_pruefen.js"}
DATEIEN = {**{name: "%s/%s" % (ordner, name) for ordner, namen in MODULE.items() for name in namen}, **TESTS}


def text(pfad: Path) -> str:
    return pfad.read_bytes().decode("utf-8").replace("\r\n", "\n")


def pruefsumme(pfad: Path) -> str:
    return hashlib.sha256(text(pfad).encode("utf-8")).hexdigest()


def kopieren() -> None:
    for ziel, quelle in DATEIEN.items():
        (DEMO / ziel).write_bytes(text(QUELLE / quelle).encode("utf-8"))
    SUMMEN.write_bytes((json.dumps({z: pruefsumme(DEMO / z) for z in DATEIEN}, indent=1) + "\n").encode("utf-8"))
    print("kopiert: %d Dateien, Prüfsummen in %s" % (len(DATEIEN), SUMMEN.relative_to(DEMO)))


def vergleichen() -> int:
    if not QUELLE.is_dir():
        print("Quelle %s gibt es hier nicht." % QUELLE)
        return 1
    anders = [z for z, q in DATEIEN.items() if pruefsumme(DEMO / z) != pruefsumme(QUELLE / q)]
    print("gleich: %d von %d%s" % (len(DATEIEN) - len(anders), len(DATEIEN), (", abweichend: " + ", ".join(anders)) if anders else ""))
    return 1 if anders else 0


if __name__ == "__main__":
    if "--kopieren" in sys.argv[1:]:
        kopieren()
    else:
        sys.exit(vergleichen())
