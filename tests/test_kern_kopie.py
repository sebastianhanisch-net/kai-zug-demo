"""Der Kern ist eine unveränderte Kopie: Prüfsummen der kopierten Dateien (Quelle und Abgleich: tools/kern_abgleich.py)."""

import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SUMMEN = json.loads((ROOT / "tests" / "kern_pruefsummen.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", sorted(SUMMEN))
def test_kopierte_datei_ist_unveraendert(name):
    inhalt = (ROOT / name).read_bytes().decode("utf-8").replace("\r\n", "\n")
    assert hashlib.sha256(inhalt.encode("utf-8")).hexdigest() == SUMMEN[name]


def test_jedes_kernmodul_ist_erfasst():
    kern = {p.name for muster in ("tk_*", "ts_*") for p in ROOT.glob(muster)}
    assert kern == {n for n in SUMMEN if not n.startswith("tests/")}
