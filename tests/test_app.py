"""Die ganze Seite mit Streamlits AppTest: jeder Preset-Knopf, jede Auswahl, gleiche Wahl in A und B, Lauf ohne Zug, Adresszeile."""

import os

from streamlit.testing.v1 import AppTest

import zug_constants as C

APP_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")
TIMEOUT = int(os.environ.get("APPTEST_TIMEOUT", "300"))


def _fresh_app() -> AppTest:
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=TIMEOUT)
    assert not at.exception, [str(e) for e in at.exception]
    return at


def _ohne_fehler(at):
    assert not at.exception, [str(e) for e in at.exception]


def _zahl(at, name):
    return len([m for m in at.metric if m.label == name])


def _werte(at, name):
    return [m.value for m in at.metric if m.label == name]


def test_start_zeigt_zwei_laeufe_und_alle_abschnitte():
    at = _fresh_app()
    assert _zahl(at, "Umschlag je Brückenstunde") == 2                      # A: Zug mit Vorrang (B2), B: kein Zug
    ueberschriften = [s.value for s in at.subheader]
    assert len([x for x in ueberschriften if x.startswith("🔬")]) == 7
    assert any(x.startswith("🚧") for x in ueberschriften)
    assert len(at.get("plotly_chart")) == 5
    assert at.sidebar.radio(key="betrieb").value == "laden" and at.sidebar.radio(key="regel").value == "B2" and at.sidebar.radio(key="vergleich").value == "kein"
    verluste = _werte(at, "Verlust gegen den Lauf ohne Zug")
    assert verluste[0] != "–" and verluste[1] == "–"                         # der Lauf ohne Zug hat keinen Verlust gegen sich selbst
    assert _werte(at, "Züge, die ihre Frist halten")[1] == "–" and _werte(at, "Züge, die ihre Frist halten")[0].endswith(" von 3")


def test_jeder_knopf():
    for index, label in enumerate([b.label for b in _fresh_app().button]):
        at = _fresh_app()
        at.button[index].click().run(timeout=TIMEOUT)
        assert not at.exception, (label, [str(e) for e in at.exception])


def test_jede_auswahl_der_seitenleiste():
    at = _fresh_app()
    for betrieb in C.BETRIEBE:
        at.sidebar.radio(key="betrieb").set_value(betrieb).run(timeout=TIMEOUT)
        _ohne_fehler(at)
    for regel in (C.KEIN_ZUG, *C.REGELN):
        at.sidebar.radio(key="regel").set_value(regel).run(timeout=TIMEOUT)
        _ohne_fehler(at)
        for vergleich in C.VERGLEICHE:
            at.sidebar.radio(key="vergleich").set_value(vergleich).run(timeout=TIMEOUT)
            _ohne_fehler(at)
    at.sidebar.radio(key="regel").set_value("B2").run(timeout=TIMEOUT)
    for lkw in C.LKW:
        at.sidebar.radio(key="lkw").set_value(lkw).run(timeout=TIMEOUT)
        _ohne_fehler(at)
    for spiel in C.SPIELE:
        at.sidebar.select_slider(key="spiel").set_value(spiel).run(timeout=TIMEOUT)
        _ohne_fehler(at)
        for frist in C.FRISTEN:
            at.sidebar.radio(key="frist").set_value(frist).run(timeout=TIMEOUT)
            _ohne_fehler(at)
    for bauart in C.BAUARTEN:
        at.sidebar.radio(key="bauart").set_value(bauart).run(timeout=TIMEOUT)
        _ohne_fehler(at)
    for fz in C.FLOTTEN:
        at.sidebar.select_slider(key="fahrzeuge").set_value(fz).run(timeout=TIMEOUT)
        _ohne_fehler(at)


def test_gleiche_wahl_zeigt_ein_ergebnis_und_keinen_vergleich():
    at = _fresh_app()
    at.sidebar.radio(key="vergleich").set_value("B2").run(timeout=TIMEOUT)               # A und B haben dieselbe Regel
    _ohne_fehler(at)
    assert _zahl(at, "Umschlag je Brückenstunde") == 1
    assert not [r for r in at.radio if r.key == "draufsicht_lauf"]
    at.sidebar.radio(key="vergleich").set_value("keiner").run(timeout=TIMEOUT)
    _ohne_fehler(at)
    assert _zahl(at, "Umschlag je Brückenstunde") == 1


def test_ohne_zug_ohne_vergleich_sperrt_takt_und_frist():
    at = _fresh_app()
    assert not at.sidebar.select_slider(key="spiel").proto.disabled and not at.sidebar.radio(key="frist").proto.disabled
    at.sidebar.radio(key="regel").set_value(C.KEIN_ZUG).run(timeout=TIMEOUT)
    at.sidebar.radio(key="vergleich").set_value("keiner").run(timeout=TIMEOUT)
    _ohne_fehler(at)
    assert at.sidebar.select_slider(key="spiel").proto.disabled and at.sidebar.radio(key="frist").proto.disabled
    assert _werte(at, "Züge, die ihre Frist halten") == ["–"] and _werte(at, "Verlust gegen den Lauf ohne Zug") == ["–"]
    at.sidebar.radio(key="vergleich").set_value("B1").run(timeout=TIMEOUT)               # B hat einen Zug: Takt und Frist wirken wieder
    assert not at.sidebar.select_slider(key="spiel").proto.disabled


def test_andere_regel_als_vergleich():
    at = _fresh_app()
    at.sidebar.radio(key="vergleich").set_value("B1").run(timeout=TIMEOUT)
    _ohne_fehler(at)
    assert _zahl(at, "Umschlag je Brückenstunde") == 2
    assert all(v != "–" for v in _werte(at, "Verlust gegen den Lauf ohne Zug"))        # beide haben einen Zug
    assert all(v != "–" for v in _werte(at, "Züge, die ihre Frist halten"))
    assert any("deutlich" in x.value for x in (*at.success, *at.warning, *at.info))
    at.radio(key="draufsicht_lauf").set_value(at.radio(key="draufsicht_lauf").options[1]).run(timeout=TIMEOUT)
    _ohne_fehler(at)


def test_ohne_lkw_zeigt_keine_lkw_werte():
    at = _fresh_app()
    at.sidebar.radio(key="lkw").set_value("keine").run(timeout=TIMEOUT)
    _ohne_fehler(at)
    assert _werte(at, "Kranwartezeit der Lkw") == ["–", "–"]
    at.sidebar.radio(key="vergleich").set_value("B1").run(timeout=TIMEOUT)               # Zug ohne Lkw: Z2 gegen Z1 sind vorgerechnet
    _ohne_fehler(at)
    assert any(x.value.startswith("Im Mittel über 50 Zufalls-Seeds") for x in (*at.success, *at.warning, *at.info))


def test_takt_ohne_vorgerechnete_zelle_ist_kein_absturz():
    """ATT mit 3 Fahrzeugen bei Spiel 240 s: für diese Einstellung gibt es keine Mittel; die Seite sagt es und rechnet den einen Lauf."""
    at = _fresh_app()
    at.sidebar.radio(key="bauart").set_value("ATT").run(timeout=TIMEOUT)
    at.sidebar.select_slider(key="fahrzeuge").set_value(3).run(timeout=TIMEOUT)
    at.sidebar.select_slider(key="spiel").set_value(240).run(timeout=TIMEOUT)
    at.sidebar.radio(key="vergleich").set_value("B1").run(timeout=TIMEOUT)
    _ohne_fehler(at)
    assert any(c.value == "Für diesen Vergleich sind keine Mittel vorgerechnet." for c in at.caption)
    assert _zahl(at, "Umschlag je Brückenstunde") == 2


def test_draufsicht_umschalten():
    at = _fresh_app()
    at.radio(key="draufsicht_lauf").set_value(at.radio(key="draufsicht_lauf").options[0]).run(timeout=TIMEOUT)
    _ohne_fehler(at)


def test_adresszeile_setzt_die_regler_und_wird_begrenzt():
    at = AppTest.from_file(APP_PATH)
    for k, v in {"b": "loeschen", "bauart": "STRADDLE", "fz": "5", "regel": "B3", "lkw": "keine", "spiel": "240", "frist": "passend", "vgl": "B2", "seed": "7"}.items():
        at.query_params[k] = v
    at.run(timeout=TIMEOUT)
    _ohne_fehler(at)
    assert at.sidebar.radio(key="betrieb").value == "loeschen"
    assert at.sidebar.radio(key="bauart").value == "STRADDLE"
    assert at.sidebar.select_slider(key="fahrzeuge").value == 6          # 5 ist keine Auswahl: Standard
    assert at.sidebar.radio(key="regel").value == "B3" and at.sidebar.radio(key="lkw").value == "keine"
    assert at.sidebar.select_slider(key="spiel").value == 240 and at.sidebar.radio(key="frist").value == "passend"
    assert at.sidebar.radio(key="vergleich").value == "B2" and at.sidebar.number_input(key="seed").value == 7


def test_adresszeile_mit_unsinn_wird_begrenzt():
    at = AppTest.from_file(APP_PATH)
    for k, v in {"regel": "B9", "spiel": "100", "frist": "ewig", "seed": "-4"}.items():
        at.query_params[k] = v
    at.run(timeout=TIMEOUT)
    _ohne_fehler(at)
    assert at.sidebar.radio(key="regel").value == "B2" and at.sidebar.select_slider(key="spiel").value == 120 and at.sidebar.radio(key="frist").value == "drei"
    assert at.sidebar.number_input(key="seed").value == 0                # ein Seed unter null wird auf null begrenzt


def test_ein_verklemmter_lauf_ist_ein_befund_kein_absturz(monkeypatch):
    """Meldet der Lauf eine Verklemmung, zeigt die Seite sie als Fehler; kein Schlüssel- oder Formatfehler."""
    import zug_evaluation as ev

    echt = ev.lauf

    def verklemmt(betrieb, bauart, fahrzeuge, regel, lkw, spiel_s, frist, seed, pruefen=False):
        r = echt(betrieb, bauart, fahrzeuge, regel, lkw, spiel_s, frist, seed, pruefen)
        if regel != C.KEIN_ZUG:
            r.verklemmt, r.werte, r.stand_ms, r.zuege = True, None, 9_000_000, None
        return r

    monkeypatch.setattr(ev, "lauf", verklemmt)
    at = AppTest.from_file(APP_PATH)
    at.query_params["seed"] = "555"                      # ein Seed, der nicht im Zwischenspeicher der anderen Tests liegt
    at.run(timeout=TIMEOUT)
    _ohne_fehler(at)
    assert any("Verklemmt nach 2,5 h" in e.value for e in at.error)
    assert any("verklemmt: Nach 2,5 h" in x.value for x in at.error)


def _preset_erwartung(name):
    """Die Art der Vergleichsaussage eines Presets, aus den vorgerechneten Werten nach der Regel (nicht aus dem Text) abgeleitet."""
    import zug_evaluation as ev
    import zug_presets as pr
    import zug_urteile as u

    w = pr.preset_werte(name)
    daten = ev.lade_precomputed()
    za, zb = (daten["zellen"][ev.schluessel_fall(w["betrieb"], w["bauart"], w["fahrzeuge"], ev.fall(r, w["lkw"], w["spiel"] if r != C.KEIN_ZUG else C.SPIEL_STANDARD, w["frist"], w["bauart"], w["fahrzeuge"]))]["ganz"]
              for r in (w["regel"], w["vergleich"]))
    v = ev.differenz(za, zb)
    if abs(v.prozent) >= C.DEUTLICH_PROZENT and abs(v.mittel) >= C.DEUTLICH_SE * v.se:
        return "liegt im Umschlag deutlich vor"
    return "Der Unterschied ist klein (" if abs(v.mittel) >= u.KLAR_SE * v.se else "kein deutlicher Unterschied zu erkennen"


def test_jedes_preset_zeigt_genau_eine_vergleichsaussage_nach_der_regel():
    """Der Fazit-Satz jedes Presets (A gegen B über alle Zufalls-Seeds) trifft die Einteilung deutlich / klein aber klar / nicht erkennbar; die Zufalls-Seed-Sätze stehen daneben."""
    namen = list(C.PRESETS)
    assert len(namen) == 4
    for name in namen:
        at = _fresh_app()
        at.sidebar.button(key="preset_" + name).click().run(timeout=TIMEOUT)
        _ohne_fehler(at)
        texte = [x.value for x in (*at.success, *at.warning, *at.info, *at.error)]
        paar = [t for t in texte if t.startswith("Im Mittel über ")]
        assert len(paar) == 1, (name, texte)
        erwartet = _preset_erwartung(name)
        assert erwartet in paar[0], (name, paar[0])
        andere = [e for e in ("liegt im Umschlag deutlich vor", "Der Unterschied ist klein (", "kein deutlicher Unterschied zu erkennen") if e != erwartet]
        assert not any(e in paar[0] for e in andere), (name, paar[0])
        einzel = [t for t in texte if t.startswith("In diesem einen Lauf")]
        assert len(einzel) == 1 and einzel[0].endswith("Ein Lauf ist kein Mittel."), (name, texte)
