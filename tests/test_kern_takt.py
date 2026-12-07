"""Kleine Tests der Zeitregeln und des Fehlerschutzes.

Aufruf:  python -B -m pytest -p no:cacheprovider tests
"""

import io
import pathlib
import sys
import tokenize

sys.dont_write_bytecode = True
ORDNER = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ORDNER))

import pytest  # noqa: E402

import ts_takt as tt  # noqa: E402


class Leer:
    """Modell ohne sofortige Übergänge und Entscheidungen."""

    def sofortige_uebergaenge(self):
        return False

    def beginne(self):
        return False

    def zeitpunkt_erledigt(self):
        pass


def test_gleichzeitiges_nach_klasse_dann_nummer_nicht_nach_anlegefolge():
    takt, folge = tt.Takt(), []

    def geraet(klasse, nr):
        yield takt.nach(10, klasse, nr)
        folge.append((klasse, nr))

    for g in ((tt.STAPELKRAN, 0), (tt.FAHRZEUG, 5), (tt.BRUECKE, 2), (tt.FAHRZEUG, 1)):
        takt.starte(geraet(*g))
    takt.laufe(Leer())
    assert folge == [(tt.BRUECKE, 2), (tt.FAHRZEUG, 1), (tt.FAHRZEUG, 5), (tt.STAPELKRAN, 0)]
    assert takt.jetzt == 10


def test_dauer_null_gehoert_noch_zum_selben_zeitpunkt():
    takt, folge = tt.Takt(), []

    class Merkt(Leer):
        def zeitpunkt_erledigt(self):
            folge.append("ende %d" % takt.jetzt)

    def geraet():
        yield takt.nach(5, tt.FAHRZEUG, 0)
        yield takt.nach(0, tt.FAHRZEUG, 0)
        folge.append("fertig %d" % takt.jetzt)

    takt.starte(geraet())
    takt.laufe(Merkt())
    assert folge == ["ende 0", "fertig 5", "ende 5"]


@pytest.mark.parametrize("dauer", (1.5, 10.0, -1, None))
def test_nur_ganze_dauern_ab_null(dauer):
    with pytest.raises(tt.Ablauffehler):
        tt.Takt().nach(dauer, tt.BRUECKE, 0)


def test_ein_geraet_tut_nur_eines_zugleich():
    takt = tt.Takt()
    takt.nach(10, tt.BRUECKE, 0)
    takt.nach(10, tt.BRUECKE, 1)
    with pytest.raises(tt.Ablauffehler):
        takt.nach(20, tt.BRUECKE, 0)


def test_plaetze_erst_beim_vergeben_und_nach_ankunft_dann_nummer():
    takt = tt.Takt()
    plaetze = tt.Plaetze(takt, 2)
    ereignisse = {v: plaetze.anstellen(v) for v in (7, 3, 5)}
    assert plaetze.frei == 2 and not any(e.triggered for e in ereignisse.values())
    assert plaetze.vergeben()
    assert [v for v, e in sorted(ereignisse.items()) if e.triggered] == [3, 5] and plaetze.frei == 0
    assert not plaetze.vergeben()


def test_doppelt_raeumen_und_ueberbelegen_fallen_auf():
    plaetze = tt.Plaetze(tt.Takt(), 1)
    with pytest.raises(tt.Ablauffehler):
        plaetze.raeumen()
    plaetze.belegen()
    with pytest.raises(tt.Ablauffehler):
        plaetze.belegen()


def namen(datei):
    quelle = (ORDNER / datei).read_text(encoding="utf-8")
    return [t.string for t in tokenize.generate_tokens(io.StringIO(quelle).readline) if t.type == tokenize.NAME]


def test_nur_ts_takt_benutzt_simpy():
    """Im Modellcode kein SimPy und kein Zugriff auf die Umgebung: sonst ließe sich Abschnitt 9 umgehen."""
    verboten = {"simpy", "umgebung", "env", "timeout", "Resource", "PriorityResource", "Store", "FilterStore", "PriorityStore"}
    for datei in sorted(p.name for p in ORDNER.glob("ts_*.py") if p.name != "ts_takt.py"):
        assert not verboten & set(namen(datei)), datei


def test_ts_takt_benutzt_von_simpy_nur_prozesse_ereignisse_uhr():
    assert not {"Resource", "PriorityResource", "Store", "FilterStore", "PriorityStore", "Container"} & set(namen("ts_takt.py"))
