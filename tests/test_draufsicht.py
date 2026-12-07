"""Jede Bauart, jeder Betrieb, jede Bahnregel: Der Protokollprüfer (mit den Sätzen der Landseite und des Zuges) findet nichts, und die Draufsicht baut aus dem Protokoll eine Seite mit Lkw, Zubringern
und Zug, deren Skript sich abspielen lässt. Die Draufsicht ist die Kernvorlage, zur Laufzeit um Land und Zug ergänzt (`zug_szene`); der Kern bleibt unverändert."""

import shutil
import subprocess
from pathlib import Path

import pytest
import streamlit

import tk_anlage as an
import tk_szene
import zug_constants as C
import zug_evaluation as ev
import zug_szene as zs

NODE = shutil.which("node")
NACHRICHT = "streamlit:iframe:setSize"
AB_MS, DAUER_S = 1_800_000, 600


@pytest.mark.parametrize("regel", [C.KEIN_ZUG, *C.REGELN])
@pytest.mark.parametrize("bauart", C.BAUARTEN)
@pytest.mark.parametrize("betrieb", C.BETRIEBE)
def test_protokoll_ohne_befund(betrieb, bauart, regel):
    a = an.Anlage(variante=bauart, betrieb=betrieb, n_fahrzeuge=6, n_container=250)
    lauf = ev.einzellauf(a, ev.land(betrieb), ev.bahn(regel), 31, pruefen=True)
    assert not lauf.verklemmt and lauf.funde == 0 and lauf.regel_funde == 0


def test_draufsicht_sendet_die_nachricht_die_streamlit_versteht():
    assert NACHRICHT in tk_szene.VORLAGE.read_text(encoding="utf-8")
    assert NACHRICHT in zs.seite([("x", _szene())], False)
    dateien = list((Path(streamlit.__file__).parent / "static" / "static" / "js").glob("IFrame*.js"))
    assert dateien and any(NACHRICHT in d.read_text(encoding="utf-8") for d in dateien)


def _kleiner_lauf(betrieb="laden", regel="B2", lkw=True, von=AB_MS, dauer=DAUER_S, vollstaendig=False):
    a = ev.anlage(an.RAHMEN, 6, betrieb)
    lauf = ev.einzellauf(a, ev.land(betrieb, lkw=lkw), ev.bahn(regel), 23)
    return (lauf.kopf, lauf.saetze, 0 if vollstaendig else von, 10 ** 6 if vollstaendig else dauer), lauf


def _szene(*args, **kw):
    return zs.szene(*_kleiner_lauf(*args, **kw)[0])


def _belegungen(sz):
    return [p for g in sz["plaetze_l"] for platz in g for p in platz]


def test_szene_hat_land_plaetze_und_schlange():
    sz = _szene(vollstaendig=True)
    assert sz["land"]["plaetze"] == C.PLAETZE and len(sz["plaetze_l"]) == 6 and len(sz["schlange"]) == 6 and all(len(g) == C.PLAETZE for g in sz["plaetze_l"])
    assert {p[5] for p in _belegungen(sz)} == {0, 1}                                     # Lkw und Zubringer des Zuges
    assert all(p[2] in (1, 2) for p in _belegungen(sz))
    assert all(q[2] in (0, 1) for liste in sz["schlange"] for q in liste)


def test_zug_und_lkw_setzen_die_kranphasen_der_landklassen():
    """Lkw-Aufträge tragen als Brücke n_bruecken, Zubringer n_bruecken + 1."""
    sz = _szene(vollstaendig=True)
    nb = sz["anlage"]["n_bruecken"]
    assert {p[7] for a in sz["asc"] for p in a if p[2] >= 2 and p[7] >= nb} == {nb, nb + 1}
    ohne_lkw = _szene(lkw=False, vollstaendig=True)
    assert {p[7] for a in ohne_lkw["asc"] for p in a if p[2] >= 2 and p[7] >= nb} == {nb + 1}


def test_ohne_zug_ohne_lkw_bleibt_es_die_szene_des_kerns():
    a = ev.anlage(an.RAHMEN, 6, "laden")
    lauf = ev.einzellauf(a, ev.land("laden", lkw=False), ev.bahn(C.KEIN_ZUG), 23)
    sz = zs.szene(lauf.kopf, lauf.saetze, AB_MS, DAUER_S)
    assert "land" not in sz and "plaetze_l" not in sz and "schlange" not in sz
    assert sz == tk_szene.szene(lauf.kopf, lauf.saetze, AB_MS, DAUER_S)                  # Zug um Zug dieselbe Szene wie im Kern


def test_ohne_zug_mit_lkw_hat_nur_lkw_auf_den_landplaetzen():
    sz = _szene(regel=C.KEIN_ZUG, vollstaendig=True)
    assert {p[5] for p in _belegungen(sz)} == {0}
    assert all(q[2] == 0 for liste in sz["schlange"] for q in liste)


def test_zug_ohne_lkw_hat_nur_zubringer_auf_den_landplaetzen():
    sz = _szene(lkw=False, vollstaendig=True)
    assert {p[5] for p in _belegungen(sz)} == {1}


def test_belegungen_der_szene_sind_die_des_protokolls():
    """Je Fahrzeug eine Nummer: so viele verschiedene wie `zub_platz`- und `lkw_platz`-Sätze des Protokolls (das ganze Protokoll als Ausschnitt)."""
    (kopf, saetze, von, dauer), _ = _kleiner_lauf(vollstaendig=True)
    sz = zs.szene(kopf, saetze, von, dauer)
    zub = sum(s[0] == "zub_platz" for s in saetze)
    lkw = sum(s[0] == "lkw_platz" for s in saetze)
    assert zub == len({p[4] for p in _belegungen(sz) if p[5] == 1}) == 162
    assert lkw == len({p[4] for p in _belegungen(sz) if p[5] == 0}) > 0


def test_seite_hat_die_ergaenzungen_fuer_land_und_zug():
    html = zs.seite([("Test", _szene())], False)
    for stelle in ("Draufsicht der Anlage mit Landseite und Zug", "pal.bahn", "z.zq", "Stapelkran bedient einen Zubringer des Zuges (gelb)", "Auf Landplätzen"):
        assert stelle in html, stelle
    assert "Draufsicht der Seeseite" not in html


def test_vorlage_aendert_sich_nicht_unbemerkt():
    """`zug_szene` ersetzt Stellen der Kernvorlage und prüft, dass jede genau einmal vorkommt; hier die Gegenprobe: eine geänderte Vorlage bricht den Import."""
    with pytest.raises(AssertionError):
        zs._ersetze("abc abc", "abc", "x")
    with pytest.raises(AssertionError):
        zs._ersetze("abc", "xyz", "x")


@pytest.mark.skipif(NODE is None, reason="Node ist nicht installiert")
@pytest.mark.parametrize("betrieb,regel,lkw", [("laden", "B2", True), ("laden", "B0", True), ("loeschen", "B3", True), ("loeschen", "B1", False), ("laden", C.KEIN_ZUG, True)])
def test_skript_der_draufsicht(tmp_path, betrieb, regel, lkw):
    seite = tmp_path / "seite.html"
    seite.write_text(zs.seite([("Test", _szene(betrieb, regel, lkw))], False), encoding="utf-8")
    lauf = subprocess.run([NODE, str(Path(__file__).with_name("draufsicht_pruefen.js")), str(seite)], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr


@pytest.mark.skipif(NODE is None, reason="Node ist nicht installiert")
def test_skript_zeichnet_landplaetze_mit_lkw_und_zubringern(tmp_path):
    """Das Skript der Seite gegen einen Ersatz-Zeichenkontext: Die Landplätze werden umrandet, die der Lkw türkis und die der Zubringer gelb."""
    seite = tmp_path / "seite.html"
    seite.write_text(zs.seite([("Test", _szene(von=7_500_000))], False), encoding="utf-8")       # kurz nach der Ankunft des ersten Zuges (2 h)
    skript = tmp_path / "zeichnen.js"
    skript.write_text(r"""
var fs = require("fs"), vm = require("vm");
var html = fs.readFileSync(process.argv[2], "utf-8");
function block(id) { return html.match(new RegExp('<script id="' + id + '"[^>]*>([\\s\\S]*?)</script>'))[1]; }
var daten = JSON.parse(block("daten")), modul = { exports: {} };
vm.runInNewContext(block("kern"), { module: modul, Math: Math });
var Kern = modul.exports, sz = daten.felder[0].szene;
var pal = Kern.palette(false);
var gesehen = { lkw: 0, zub: 0 };
function kontext() {
  var c = {};
  ["save", "restore", "beginPath", "rect", "clip", "moveTo", "lineTo", "stroke", "fillRect", "setLineDash", "setTransform", "fillText"].forEach(function (n) { c[n] = function () {}; });
  c.strokeRect = function () { if (c.strokeStyle === pal.land) { gesehen.lkw++; } if (c.strokeStyle === pal.bahn) { gesehen.zub++; } };
  c.measureText = function (t) { return { width: 6 * String(t).length }; };
  return c;
}
for (var t = 0; t < sz.dauer; t += 20) {
  Kern.zeichneFeld(kontext(), 560, Kern.hoehe(560, sz), sz, Kern.auswerten(sz, t), pal);
}
if (gesehen.lkw === 0) { throw new Error("kein Landplatz mit Lkw gezeichnet"); }
if (gesehen.zub === 0) { throw new Error("kein Landplatz mit Zubringer gezeichnet"); }
console.log("Landplätze umrandet: Lkw", gesehen.lkw, "Zubringer", gesehen.zub);
""", encoding="utf-8")
    lauf = subprocess.run([NODE, str(skript), str(seite)], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr
