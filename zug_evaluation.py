"""Läufe auswerten: Einzellauf, Kennzahlen, vorgerechnete Werte und Zahlenformate (die Urteile stehen in `zug_urteile`).

Alles ohne Streamlit, damit App, Vorrechnen und Tests dieselben Funktionen benutzen.
Der Ablauf selbst ist der Baustein Bahn (`ts_bahn`) auf dem Land-Baustein (`ts_land`) und dem Kern der Reihe; hier steht nur, was die Seite daraus macht.
"""

import json
import math
from dataclasses import dataclass
from pathlib import Path

import tk_anlage as an
import tk_masse as tm
import ts_bahn as vb
import ts_bahn_maass as vm
import ts_bahn_pruefer as vp
import zug_constants as C

PRECOMPUTED = Path(__file__).resolve().parent / "precomputed.json"

# Felder der vorgerechneten Werte: Name → (Quelle in `ts_bahn_maass.kennzahlen`, Nachkommastellen beim Speichern; None = ungerundet)
FELDER = {
    "ganz": ("ganz", None),                          # Umschlag „ganz“: Container je Brücke und Stunde, bis die letzte Brücke fertig ist
    "g": ("g_ganz", 6),                              # Brückengrenze: dasselbe Maß, wenn keine Brücke je wartet
    "frist_gehalten": ("frist_gehalten", 6),         # Anteil der Züge des Laufs, die ihre Frist gehalten haben
    "zugdauer_mittel_s": ("zugdauer_mittel_s", 4),   # mittlere und größte Zugdauer des Laufs (Sekunden)
    "zugdauer_max_s": ("zugdauer_max_s", 4),
    "n_zuege": ("n_zuege", None),                    # bediente Züge und Züge, die nach dem Schiffsende entfallen
    "n_zuege_entfallen": ("n_zuege_entfallen", None),
    "n_zub": ("n_zub", None),                        # Zubringer (Container der Züge)
    "zub_fehlend": ("zub_fehlend", None),            # unbediente Zubringer
    "lkw_kran_s": ("lkw_kran_s", 4),                 # Lkw: Wartezeit vom Landplatz bis zum Kranbeginn (Sekunden)
    "lkw_platz_s": ("lkw_platz_s", 4),               # Lkw: Wartezeit vor dem Landplatz
    "lkw_verweil_s": ("lkw_verweil_s", 4),
    "zub_platz_s": ("zub_platz_s", 4),               # Zubringer: Wartezeit vor dem Landplatz, vor dem Kran, Verweilzeit
    "zub_kran_s": ("zub_kran_s", 4),
    "zub_verweil_s": ("zub_verweil_s", 4),
    "see_warten_s": ("see_warten_s", 4),             # Schiffsaufträge: Wartezeit bis zum Kranbeginn
    "ausl_see": ("ausl_see", 6),                     # Auslastung des Stapelkrans bis zum Schiffsende nach Klasse (Mittel der Blöcke)
    "ausl_land": ("ausl_land", 6),
    "ausl_bahn": ("ausl_bahn", 6),
    "zug_kranarbeit_min": ("zug_kranarbeit_min", 4),  # Kranarbeit eines Zuges je beteiligtem Block (Minuten)
}
ZUSATZ = ("bruecke_warten",)                         # Anteil der Zeit, in der Brücken warten (Messfenster)
ALLE_FELDER = (*FELDER, *ZUSATZ, "dauer_h", "funde", "regel_funde", "status")
STATUS_OK, STATUS_VERKLEMMT, STATUS_FEHLER = 0, 1, 2
UNGERUNDET = ("ganz", "dauer_h", "n_zuege", "n_zuege_entfallen", "n_zub", "zub_fehlend")


def anlage(bauart: str, fahrzeuge: int, betrieb: str) -> an.Anlage:
    """`fahrzeuge` zählt je Brücke; die Anlage bekommt die Summe über die drei Brücken als gemeinsamen Pool (alle übrigen Werte sind die Standardwerte des Kerns)."""
    return an.Anlage(variante=bauart, betrieb=betrieb, n_fahrzeuge=C.N_BRUECKEN * fahrzeuge)


def land(betrieb: str, lkw: bool = True) -> vb.Land:
    """Die Landseite: Lkw bei Last* (Laden 4, Löschen 2 je Stunde und Block) oder keine Lkw; die Landregel ist fest „älteste zuerst“."""
    return vb.Land(last=C.LASTSTERN[betrieb] if lkw else 0.0)


def bahn(regel: str, spiel_s: float = C.SPIEL_STANDARD, frist_min: float = C.FRIST_STANDARD_H * 60, **aenderung) -> vb.Bahn:
    """Der Zug der Demo; `regel` KEIN_ZUG: kein Zug. `frist_min` in Minuten (3 h = 180 min). `aenderung`: die Annahmen der Empfindlichkeit (container, bloecke_je_zug, zuege)."""
    if regel == C.KEIN_ZUG:
        return vb.Bahn()
    kw = dict(zuege=C.ZUEGE, container=C.ZUG_CONTAINER, bloecke_je_zug=C.ZUG_BLOECKE, abholung=C.ZUG_ABHOLUNG, fahrt_min=C.FAHRT_MIN, spiel_s=spiel_s, frist_h=frist_min / 60.0,
              reserve_min=C.RESERVE_MIN, regel=regel)
    kw.update(aenderung)
    return vb.Bahn(**kw)


def frist_min(frist: str, spiel_s: float) -> float:
    """Die Frist der Seite in Minuten: 3 Stunden oder passend zum Takt."""
    return C.frist_passend_min(spiel_s) if frist == "passend" else C.FRIST_STANDARD_H * 60.0


# ------------------------------------------------------------------ Kennzahlen eines Laufs

def felder_aus(z: dict, erg) -> dict:
    """Die Felder eines beendeten Laufs aus den Kennzahlen des Bausteins (`ts_bahn_maass.kennzahlen`)."""
    aus = {name: z.get(quelle) for name, (quelle, _) in FELDER.items()}
    aus.update(dauer_h=erg.ende / 3_600_000, status=STATUS_OK)
    return aus


@dataclass
class Einzellauf:
    anlage: object
    seed: int
    verklemmt: bool
    werte: dict | None              # ALLE_FELDER (Funde stehen in `funde`); bei einem verklemmten Lauf None
    kopf: dict
    saetze: list
    stand_ms: int = 0               # Zeitpunkt des letzten Ereignisses
    funde: int = 0
    regel_funde: int = 0
    zuege: list | None = None       # je Zug (Ankunft in Stunden, Zugdauer in Minuten, Frist gehalten) für die Seite
    szene: object = None


def einzellauf(a: an.Anlage, land_: vb.Land, bahn_: vb.Bahn, seed: int, pruefen: bool = False) -> Einzellauf:
    """Ein Lauf mit Protokoll. `pruefen`: den Protokollprüfer und den Regelzähler darüberlaufen lassen (zählt die Funde)."""
    erg, t = vb.laufe(a, seed, land_, bahn_, protokoll=True)
    funde = len(vp.pruefe(erg.kopf, erg.saetze)) if pruefen else 0
    regel_funde = len(vp.regelzaehler(erg.kopf, erg.saetze)[1]) if pruefen and bahn_.zuege else 0
    if erg.verklemmt:
        return Einzellauf(a, seed, True, None, erg.kopf, erg.saetze, erg.ende, funde=funde, regel_funde=regel_funde)
    z = vm.kennzahlen(t, erg)
    werte = felder_aus(z, erg)
    werte["funde"], werte["regel_funde"] = funde, regel_funde
    werte["bruecke_warten"] = tm.brueckenwartezeit(erg.kopf, erg.saetze)
    zuege = []
    for zn in sorted(t.zug):
        ank, ms = t.zug[zn]
        letzte = [t.zub[m][7] for m in ms]
        if any(x is None for x in letzte):
            continue
        dauer = max(letzte) - ank
        zuege.append((ank / 3_600_000, dauer / 60_000, dauer <= bahn_.frist_ms))
    return Einzellauf(a, seed, False, werte, erg.kopf, erg.saetze, erg.ende, funde=funde, regel_funde=regel_funde, zuege=zuege)


def lauf(betrieb: str, bauart: str, fahrzeuge: int, regel: str, lkw: str, spiel_s: float, frist: str, seed: int, pruefen: bool = False) -> Einzellauf:
    """Ein Lauf einer Einstellung der Seite."""
    return einzellauf(anlage(bauart, fahrzeuge, betrieb), land(betrieb, lkw == "last"), bahn(regel, spiel_s, frist_min(frist, spiel_s)), seed, pruefen)


# ------------------------------------------------------------------ die Zellen der vorgerechneten Werte (Namen wie in der Bestätigung)

FAELLE = {"R0": (True, None), "B0": (True, "B0"), "B1": (True, "B1"), "B2": (True, "B2"), "B3": (True, "B3"), "Z1": (False, "B1"), "Z2": (False, "B2")}
EMPFINDLICHKEIT = {
    "E1": {"container": 90, "bloecke_je_zug": 3},
    "E2": {"container": 30},
    "E3": {"zuege": (2.0, 4.0, 6.0, 8.0, 10.0)},
    "E4": {},
    "E5_60": {},
    "E5_240": {},
}


def konfig(betrieb: str, name: str):
    """(Landseite, Zug) eines Falls der Zellen: R0 bis Z2 (Raster), E1_B1 … E5_240_B3 (Empfindlichkeit), T60_B1 … T240_B3 (Taktmessung: Frist passend zum Takt)."""
    if name in FAELLE:
        lkw, regel = FAELLE[name]
        return land(betrieb, lkw), bahn(C.KEIN_ZUG if regel is None else regel)
    if name[0] == "T":
        spiel, regel = name[1:].split("_")
        spiel = int(spiel)
        return land(betrieb), bahn(regel, spiel, C.frist_passend_min(spiel))
    emp, regel = name.rsplit("_", 1)
    if emp == "E4":
        return land(betrieb), bahn(regel, frist_min=120)
    if emp in ("E5_60", "E5_240"):
        return land(betrieb), bahn(regel, spiel_s=int(emp.split("_")[1]))
    return land(betrieb), bahn(regel, **EMPFINDLICHKEIT[emp])


def fall(regel: str, lkw: str, spiel_s: float, frist: str, bauart: str = C.EMP_BAUART, fahrzeuge: int = C.EMP_FLOTTE) -> str | None:
    """Name der Zelle in den vorgerechneten Werten für eine Einstellung der Seite; None, wenn sie nicht vorgerechnet ist."""
    if lkw == "last" and regel == C.KEIN_ZUG:
        return "R0"                                                       # Takt und Frist spielen ohne Zug keine Rolle
    if spiel_s == C.SPIEL_STANDARD:
        if lkw == "last":
            return regel                                                  # die Frist 3 Stunden und passend (180 min) sind bei 120 s dasselbe
        return {"B1": "Z1", "B2": "Z2"}.get(regel)
    if lkw != "last" or regel == C.KEIN_ZUG or regel == "B0" or (bauart, fahrzeuge) != (C.EMP_BAUART, C.EMP_FLOTTE):
        return None
    return "T%d_%s" % (spiel_s, regel) if frist == "passend" else "E5_%d_%s" % (spiel_s, regel)


def schluessel_fall(betrieb: str, bauart: str, fahrzeuge: int, name: str) -> str:
    return "%s|%s|%d|%s" % (betrieb, bauart, fahrzeuge, name)


def lade_precomputed(pfad: Path = PRECOMPUTED) -> dict:
    return json.loads(pfad.read_text(encoding="utf-8"))


def zelle(daten: dict, betrieb: str, bauart: str, fahrzeuge: int, name: str, feld: str = "ganz") -> list:
    return daten["zellen"][schluessel_fall(betrieb, bauart, fahrzeuge, name)][feld]


def beendet(w: list) -> list:
    return [x for x in w if x is not None]


def mittel(w) -> float:
    return sum(w) / len(w)


def standardfehler(w) -> float:
    m = mittel(w)
    return math.sqrt(sum((x - m) ** 2 for x in w) / (len(w) - 1)) / math.sqrt(len(w))


@dataclass(frozen=True)
class Differenz:
    """Gepaarte Differenz a − b über die Zufalls-Seeds."""
    mittel: float
    se: float
    prozent: float          # mittel in Prozent des Mittels von b
    n: int

    def deutlich(self, anteil_prozent: float = C.DEUTLICH_PROZENT, se: float = C.DEUTLICH_SE) -> bool:
        return self.prozent >= anteil_prozent and self.mittel >= se * self.se


def differenz(a: list, b: list) -> Differenz:
    paare = [(x, y) for x, y in zip(a, b, strict=True) if x is not None and y is not None]
    d = [x - y for x, y in paare]
    return Differenz(mittel(d), standardfehler(d), 100 * mittel(d) / mittel([y for _, y in paare]), len(d))


# ------------------------------------------------------------------ Darstellung von Zahlen

def komma(x: float, stellen: int = 1) -> str:
    """Dezimalkomma; Negatives mit echtem Minus, was gerundet null ist, ohne Vorzeichen."""
    text = ("%.*f" % (stellen, x)).replace(".", ",")
    if text.startswith("-"):
        return text[1:] if float(text.replace(",", ".")) == 0 else "−" + text[1:]
    return text


def vorzeichen(x: float, stellen: int = 1) -> str:
    """Mit Vorzeichen und echtem Minus; was gerundet null ist, als ±0."""
    text = komma(abs(x), stellen)
    if float(text.replace(",", ".")) == 0:
        return "±" + text
    return ("+" if x > 0 else "−") + text


def tausend(x: float, stellen: int = 0) -> str:
    """Zahl mit Leerzeichen als Tausendertrenner (wie im Rest der Reihe: „7 020“) und Komma."""
    ganz, _, rest = komma(abs(x), stellen).partition(",")
    teile = []
    while len(ganz) > 3:
        teile.insert(0, ganz[-3:])
        ganz = ganz[:-3]
    teile.insert(0, ganz)
    return ("−" if x < 0 else "") + " ".join(teile) + ("," + rest if rest else "")
