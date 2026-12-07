"""Presets und Permalink: jeder Preset-Wert liegt im Reglerbereich, jedes Preset hat einen Hilfetext, Unsinn aus der Adresszeile wird begrenzt."""

import zug_constants as C
import zug_evaluation as ev
import zug_presets as pr


def test_jedes_preset_ist_zulaessig_und_erklaert():
    assert list(C.PRESETS) == list(C.PRESET_HELP)
    for name in C.PRESETS:
        for key, wert in pr.preset_werte(name).items():
            assert pr.begrenzt(key, wert) == wert, (name, key)
        assert set(C.PRESETS[name]) <= set(pr.SETTING_SPECS), name
        assert C.PRESET_HELP[name], name


def test_vier_presets_in_der_reihenfolge_des_bauplans():
    assert list(C.PRESETS) == ["Ohne Zug gegen mit Zug", "Ohne Vorrang gegen Vorrang", "Vorrang, wenn dringend", "Langsamer Takt, falsche Frist"]


def test_presets_sind_verschieden():
    werte = [tuple(sorted(pr.preset_werte(n).items())) for n in C.PRESETS]
    assert len(set(werte)) == len(werte)


def test_standard_ist_laden_mit_rahmen_und_vorrang():
    s = {k: spec.default for k, spec in pr.SETTING_SPECS.items()}
    assert (s["betrieb"], s["bauart"], s["fahrzeuge"], s["regel"], s["lkw"], s["spiel"], s["frist"], s["vergleich"], s["seed"]) == ("laden", "RAHMEN", 6, "B2", "last", 120, "drei", "kein", C.DEFAULT_SEED)
    assert pr.preset_werte("Ohne Zug gegen mit Zug") == s                         # das erste Preset ist der Standard der Seite


def test_begrenzen():
    assert pr.begrenzt("fahrzeuge", 5) is None
    assert pr.begrenzt("spiel", 100) is None and pr.begrenzt("spiel", 240) == 240
    assert pr.begrenzt("regel", "B4") is None and pr.begrenzt("regel", "kein") == "kein" and pr.begrenzt("regel", "B3") == "B3"
    assert pr.begrenzt("lkw", "viele") is None and pr.begrenzt("lkw", "keine") == "keine"
    assert pr.begrenzt("frist", "zwei") is None and pr.begrenzt("frist", "passend") == "passend"
    assert pr.begrenzt("vergleich", "xy") is None and pr.begrenzt("vergleich", "keiner") == "keiner" and pr.begrenzt("vergleich", "B0") == "B0"
    assert pr.begrenzt("bauart", "XY") is None
    assert pr.begrenzt("betrieb", "umstapeln") is None
    assert pr.begrenzt("seed", -3) == 0
    assert pr.begrenzt("seed", 10**9) == C.SEED_MAX


def test_jedes_preset_liegt_im_vorgerechneten_raster(vorgerechnet):
    """Sonst zeigte die Seite für das Beispiel keine Mittel: A und B haben eine vorgerechnete Zelle."""
    for name in C.PRESETS:
        w = pr.preset_werte(name)
        for regel in (w["regel"], w["vergleich"]):
            if regel == "keiner":
                continue
            zelle = ev.fall(regel, w["lkw"], w["spiel"] if regel != C.KEIN_ZUG else C.SPIEL_STANDARD, w["frist"], w["bauart"], w["fahrzeuge"])
            assert zelle is not None and ev.schluessel_fall(w["betrieb"], w["bauart"], w["fahrzeuge"], zelle) in vorgerechnet["zellen"], (name, regel)
