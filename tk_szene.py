"""Szene für die Draufsicht: aus Kopf und Sätzen eines Ablaufprotokolls Zeitlinien je Gerät und je Platz bauen.

Die Szene rechnet am Modell nichts nach, sie ordnet das Protokoll nur um. Ausgegeben wird ein Zeitfenster; Zeiten darin in Sekunden
(eine Nachkommastelle) ab Fensterbeginn.

Codes
* Brücke  [t0, t1, code, x, k]: 0 Schiffsseite · 1 Übergabe (x = Fahrzeug oder −1) · 2 wartet (x = 1 Fahrzeug, 2 Platz, 3 Container) · 3 Stillstand
* Fahrzeug, fährt [t0, t1, 1, von, nach, beladen, b, k]; steht [t0, t1, 0, ort, modus, platz, beladen, b, k] mit modus 0 frei, 1 wartet, 2 wird bedient
* Stapelkran [t0, t1, code, bay0, reihe0, bay1, reihe1, b, k]: 0 frei · 1 wartet auf Platz · 2 fährt leer · 3 nimmt auf · 4 fährt beladen ·
  5 wartet mit Container aufs ATT · 6 setzt ab
* Platz   [t0, t1, s, v, b, k]: s = 0 vorgemerkt · 1 belegt · 2 in Arbeit · 3 Container liegt
"""

import json
from pathlib import Path

import tk_anlage as an

FENSTER_S = 1800
GRUND = {"fahrzeug": 1, "platz": 2, "container": 3}
ZONE = (0, 0)
VORLAGE = Path(__file__).resolve().parent / "tk_draufsicht.html"


def zehntel(ms: int) -> int:
    return (ms + 50) // 100


class Plaetze:
    """Nummerierte Plätze an einem Ort; je Platz eine Belegungsliste."""

    def __init__(self, n: int):
        self.offen = [None] * n                  # [t0, s, v, b, k]
        self.liste = [[] for _ in range(n)]
        self.wo = {}

    def neu(self, t, schluessel, s, v, b, k) -> int:
        for i, belegt in enumerate(self.offen):
            if belegt is None:
                self.offen[i] = [t, s, v, b, k]
                self.wo[schluessel] = i
                return i
        raise AssertionError("alle %d Plätze belegt" % len(self.offen))

    def _schreibe(self, i, t):
        c = self.offen[i]
        if t > c[0]:
            self.liste[i].append((c[0], t, c[1], c[2], c[3], c[4]))
            c[0] = t

    def zustand(self, schluessel, t, s) -> int:
        i = self.wo[schluessel]
        self._schreibe(i, t)
        self.offen[i][1] = s
        return i

    def frei(self, schluessel, t):
        i = self.wo.pop(schluessel)
        self._schreibe(i, t)
        self.offen[i] = None

    def schliesse(self, t):
        for i, c in enumerate(self.offen):
            if c is not None:
                self._schreibe(i, t)


class Fahrzeug:
    def __init__(self, ort: int):
        self.ort, self.modus, self.platz, self.last = ort, 0, -1, False
        self.auftrag = (-1, -1)
        self.seit = 0
        self.fahrt = None                        # (t0, von, nach, beladen, auftrag)
        self.dauer_fahrt = 0
        self.abschnitte = []

    def schreibe(self, t):
        """Den laufenden Stand bis t festhalten (nur im Stehen)."""
        if self.fahrt is None and t > self.seit:
            self.abschnitte.append((self.seit, t, 0, self.ort, self.modus, self.platz, int(self.last), self.auftrag[0], self.auftrag[1]))
            self.seit = t

    def setze(self, t, **neu):
        self.schreibe(t)
        for name, wert in neu.items():
            setattr(self, name, wert)

    def fahre(self, t, von, nach, beladen):
        self.schreibe(t)
        self.fahrt = (t, von, nach, beladen, self.auftrag)

    def komme_an(self, t):
        t0, von, nach, beladen, (b, k) = self.fahrt
        if t > t0:
            self.abschnitte.append((t0, t, 1, von, nach, int(beladen), b, k))
        self.fahrt = None
        self.ort, self.seit, self.modus, self.platz, self.last = nach, t, 1, -1, bool(beladen)

    def schliesse(self, t):
        if self.fahrt is not None:
            t0, von, nach, beladen, (b, k) = self.fahrt
            ende = t0 + self.dauer_fahrt
            if ende > t0:
                self.abschnitte.append((t0, ende, 1, von, nach, int(beladen), b, k))
            self.fahrt = None
        else:
            self.schreibe(t)


class Kran:
    def __init__(self):
        self.phasen = []
        self.pos = ZONE
        self.frei_seit = 0
        self.frei_code = 0
        self.offen = set()
        self.auftrag = None                      # (t0, b, k, pos0)
        self.marke = 0                           # Ende des zuletzt geschriebenen Abschnitts

    def phase(self, t0, t1, code, p0, p1, b=-1, k=-1):
        if t1 > t0:
            self.phasen.append((t0, t1, code, p0[0], p0[1], p1[0], p1[1], b, k))
        self.marke = max(self.marke, t1)

    def leerlauf_pruefen(self, t):
        """Ohne Auftrag in Arbeit: „frei“ oder „wartet auf Platz“ (es liegen Aufträge vor)."""
        if self.auftrag is not None:
            return
        code = 1 if self.offen else 0
        if code != self.frei_code:
            self.phase(self.frei_seit, t, self.frei_code, self.pos, self.pos)
            self.frei_seit, self.frei_code = t, code


class Bauer:
    def __init__(self, kopf: dict):
        self.k = kopf
        self.nb, self.ny = kopf["n_bruecken"], kopf["n_bloecke"]
        self.laden = kopf["betrieb"] == "laden"
        self.att_block = kopf["variante"] == "ATT"
        self.att_bruecke = kopf["variante"] != "STRADDLE"
        self.fz = [Fahrzeug(self.nb + v % self.ny) for v in range(kopf["n_fahrzeuge"])]
        self.kran = [Kran() for _ in range(self.ny)]
        self.k_platz = [Plaetze(kopf["plaetze_bruecke"]) for _ in range(self.nb)]
        self.b_platz = [Plaetze(kopf["plaetze_block"]) for _ in range(self.ny)]
        self.bruecke = [[] for _ in range(self.nb)]
        self.br_offen = [None] * self.nb         # (t0, code, x, k)
        self.fertig = [[] for _ in range(self.nb)]
        self.dt = an.fahrzeiten(self.nb, self.ny, kopf["behinderung"], kopf["fahrt_null"])

    def stapelort(self, b, k):
        return (self.k["bay"][b][k], self.k["reihe"][b][k])

    def plaetze(self, ort):
        return self.k_platz[ort] if ort < self.nb else self.b_platz[ort - self.nb]

    def offen_neu(self, block, b, k, t):
        self.kran[block].offen.add((b, k))
        self.kran[block].leerlauf_pruefen(t)

    # ------------------------------------------------------------------ Brücke
    def br_beginnt(self, b, t, code, x, k):
        self.br_offen[b] = (t, code, x, k)

    def br_endet(self, b, t):
        t0, code, x, k = self.br_offen[b]
        if t > t0:
            self.bruecke[b].append((t0, t, code, x, k))
        self.br_offen[b] = None

    def s_schiff_a(self, t, b, k):
        self.br_beginnt(b, t, 0, -1, k)

    def s_schiff_e(self, t, b, k, still):
        t0 = self.br_offen[b][0]
        if still > 0:
            self.br_offen[b] = (t0, 0, -1, k)
            self.br_endet(b, t - still)
            self.br_beginnt(b, t - still, 3, -1, k)
        self.br_endet(b, t)

    def s_warten_a(self, t, b, k, grund):
        self.br_beginnt(b, t, 2, GRUND[grund], k)

    def s_ueb_a(self, t, b, k, v):
        if self.br_offen[b] is not None:
            self.br_endet(b, t)
        self.br_beginnt(b, t, 1, -1 if v is None else v, k)
        if v is not None:
            self.k_platz[b].zustand(("v", v), t, 2)
            self.fz[v].setze(t, modus=2, auftrag=(b, k))
        elif self.laden:                         # der liegende Container wird geholt
            self.k_platz[b].zustand(("c", b, k), t, 2)

    def s_ueb_e(self, t, b, k, v):
        self.br_endet(b, t)
        if v is not None:
            if not self.laden:
                self.fz[v].setze(t, last=True, modus=1)
        elif not self.laden:
            self.k_platz[b].zustand(("c", b, k), t, 3)

    def s_fertig(self, t, b, k):
        self.fertig[b].append(t)

    # ------------------------------------------------------------------ Fahrzeuge
    def s_zuteilung(self, t, v, b, k):
        self.fz[v].setze(t, auftrag=(b, -1 if k is None else k), modus=1, last=False)
        if self.laden:
            self.offen_neu(self.k["block"][b][k], b, k, t)

    def s_fahrt(self, t, v, von, nach, beladen):
        self.fz[v].fahre(t, von, nach, beladen)
        self.fz[v].dauer_fahrt = self.dt[von][nach]

    def s_ankunft(self, t, v, ort):
        self.fz[v].komme_an(t)

    def s_frei(self, t, v):
        self.fz[v].setze(t, modus=0, auftrag=(-1, -1), last=False, platz=-1)

    def s_spur_ein(self, t, b, v):
        a = self.fz[v].auftrag if self.laden else (-1, -1)
        i = self.k_platz[b].neu(t, ("v", v), 1, v, a[0], a[1])
        self.fz[v].setze(t, platz=i, modus=1)

    def s_spur_aus(self, t, b, v):
        self.k_platz[b].frei(("v", v), t)
        self.fz[v].setze(t, platz=-1)

    def s_boden_ein(self, t, b, k):
        self.k_platz[b].neu(t, ("c", b, k), 2, -1, b, k)

    def s_boden_aus(self, t, b, k):
        self.k_platz[b].frei(("c", b, k), t)

    def s_fz_a(self, t, v, ort, b, k, was):
        gruppe = self.plaetze(ort)
        i = gruppe.zustand(("c", b, k), t, 2)
        self.fz[v].setze(t, modus=2, platz=i, auftrag=(b, k))

    def s_fz_e(self, t, v, ort, b, k, was):
        if was == "absetzen":
            self.plaetze(ort).zustand(("c", b, k), t, 3)
            self.fz[v].setze(t, platz=-1, modus=1, last=False)
            if ort >= self.nb and not self.laden:
                self.offen_neu(ort - self.nb, b, k, t)
        else:
            self.fz[v].setze(t, platz=-1, modus=1, last=True)

    def s_block_an(self, t, j, v):
        gruppe = self.b_platz[j]
        b, k = self.fz[v].auftrag
        if ("v", v) in gruppe.wo:                # vorgemerkt
            i = gruppe.zustand(("v", v), t, 1)
        else:
            i = gruppe.neu(t, ("v", v), 1, v, b, k)
        self.fz[v].setze(t, platz=i, modus=1)
        if not self.laden:
            self.offen_neu(j, b, k, t)

    def s_block_ab(self, t, j, v):
        self.b_platz[j].frei(("v", v), t)
        self.fz[v].setze(t, platz=-1, modus=1, last=self.laden)

    def s_vormerk(self, t, j, v):
        b, k = self.fz[v].auftrag
        self.b_platz[j].neu(t, ("v", v), 0, v, b, k)

    def s_platz_ein(self, t, j, b, k):
        self.b_platz[j].neu(t, ("c", b, k), 2, -1, b, k)

    def s_platz_aus(self, t, j, b, k):
        self.b_platz[j].frei(("c", b, k), t)

    # ------------------------------------------------------------------ Stapelkran
    def s_kran_a(self, t, j, b, k, bay, reihe):
        c = self.kran[j]
        assert (bay, reihe) == c.pos, "Kran %d steht anders als das Protokoll sagt" % j
        c.phase(c.frei_seit, t, c.frei_code, c.pos, c.pos)
        c.offen.discard((b, k))
        c.auftrag = (t, b, k, c.pos)
        c.marke = t

    def s_kran_auf(self, t, j, b, k):
        """Löschen: leer zur Übergabezone, dann positionieren und aufnehmen."""
        c = self.kran[j]
        t0, _, _, pos0 = c.auftrag
        da = t0 if self.k["kranzeit_null"] else t0 + an.kran_fahrt(pos0, ZONE)
        c.phase(t0, da, 2, pos0, ZONE, b, k)
        c.phase(da, t, 3, ZONE, ZONE, b, k)
        if self.att_block:                       # ab Ankunft des Krans wird das ATT bedient
            gruppe = self.b_platz[j]
            v = next(v for (art, v) in (s for s in gruppe.wo if s[0] == "v") if self.fz[v].auftrag == (b, k))
            gruppe.zustand(("v", v), da, 2)
            self.fz[v].setze(da, modus=2)
        else:
            self.b_platz[j].zustand(("c", b, k), da, 2)

    def s_kran_zone(self, t, j, b, k):
        """Laden: leer zum Stapel, aufnehmen, beladen zur Übergabezone."""
        c = self.kran[j]
        t0, _, _, pos0 = c.auftrag
        ziel = self.stapelort(b, k)
        if self.k["kranzeit_null"]:
            c.marke = t
            return
        t1 = t0 + an.kran_fahrt(pos0, ziel)
        t2 = t1 + an.greifzeit(an.stapelhoehe(self.k["lage"][b][k]))
        c.phase(t0, t1, 2, pos0, ziel, b, k)
        c.phase(t1, t2, 3, ziel, ziel, b, k)
        c.phase(t2, t, 4, ziel, ZONE, b, k)

    def s_kran_setz(self, t, j, b, k):
        c = self.kran[j]
        c.phase(c.marke, t, 5, ZONE, ZONE, b, k)
        c.marke = t
        if self.att_block:
            gruppe = self.b_platz[j]
            v = next(v for (art, v) in (s for s in gruppe.wo if s[0] == "v") if self.fz[v].auftrag == (b, k))
            gruppe.zustand(("v", v), t, 2)
            self.fz[v].setze(t, modus=2)

    def s_kran_e(self, t, j, b, k):
        c = self.kran[j]
        if self.laden:
            c.phase(c.marke, t, 6, ZONE, ZONE, b, k)
            c.pos = ZONE
            if not self.att_block:
                self.b_platz[j].zustand(("c", b, k), t, 3)
        else:
            ziel = self.stapelort(b, k)
            da = c.marke if self.k["kranzeit_null"] else c.marke + an.kran_fahrt(ZONE, ziel)
            c.phase(c.marke, da, 4, ZONE, ziel, b, k)
            c.phase(da, t, 6, ziel, ziel, b, k)
            c.pos = ziel
        c.auftrag = None
        c.frei_seit, c.frei_code = t, 1 if c.offen else 0

    # ------------------------------------------------------------------ Ablauf
    def lies(self, saetze):
        for satz in saetze:
            getattr(self, "s_" + satz[0])(satz[1], *satz[2:])

    def schliesse(self, t: int):
        """Alles Laufende bis t festhalten; laufende Fahrten und Phasen reichen mindestens bis t."""
        for fz in self.fz:
            fz.schliesse(t)
        for b in range(self.nb):
            if self.br_offen[b] is not None:
                self.br_endet(b, t)
        for gruppe in self.k_platz + self.b_platz:
            gruppe.schliesse(t)
        for c in self.kran:
            if c.auftrag is None:
                c.phase(c.frei_seit, t, c.frei_code, c.pos, c.pos)


def _fenster(abschnitte, von: int, bis: int):
    """Abschnitte (t0, t1, …) auf [von, bis] beschneiden, in Sekunden ab Fensterbeginn; leere fallen weg."""
    aus = []
    for a in abschnitte:
        t0, t1 = zehntel(max(a[0], von) - von), zehntel(min(a[1], bis) - von)
        if t1 > t0:
            aus.append([_s(t0), _s(t1)] + list(a[2:]))
    return aus


def _s(z: int):
    return z // 10 if z % 10 == 0 else z / 10


def _fahrten(abschnitte, von: int, bis: int):
    """Wie _fenster, behält aber bei angeschnittenen Fahrten den Anteil des Weges (Stützstellen als „teil“)."""
    aus = []
    for a in abschnitte:
        t0, t1 = zehntel(max(a[0], von) - von), zehntel(min(a[1], bis) - von)
        if t1 <= t0:
            continue
        zeile = [_s(t0), _s(t1)] + list(a[2:])
        if a[2] == 1 and (a[0] < von or a[1] > bis):
            dauer = a[1] - a[0]
            zeile.append(round((max(a[0], von) - a[0]) / dauer, 3))
            zeile.append(round((min(a[1], bis) - a[0]) / dauer, 3))
        aus.append(zeile)
    return aus


def _kranphasen(phasen, von: int, bis: int):
    """Angeschnittene Kranfahrten: Anfangs- und Endpunkt auf den sichtbaren Teil setzen (gleichmäßig)."""
    aus = []
    for t0, t1, code, bay0, reihe0, bay1, reihe1, b, k in phasen:
        z0, z1 = zehntel(max(t0, von) - von), zehntel(min(t1, bis) - von)
        if z1 <= z0:
            continue
        f0, f1 = (max(t0, von) - t0) / (t1 - t0), (min(t1, bis) - t0) / (t1 - t0)

        def zwischen(x0, x1, f):
            return x0 if x0 == x1 else round(x0 + (x1 - x0) * f, 2)

        aus.append([_s(z0), _s(z1), code, zwischen(bay0, bay1, f0), zwischen(reihe0, reihe1, f0), zwischen(bay0, bay1, f1),
                    zwischen(reihe0, reihe1, f1), b, k])
    return aus


def fensterbeginn(saetze, n_bruecken: int, vorlauf: int) -> int:
    """Erster Zeitpunkt, zu dem jede Brücke `vorlauf` Container fertig hat (0 bei vorlauf = 0)."""
    zahl = [0] * n_bruecken
    for satz in saetze:
        if satz[0] == "fertig":
            zahl[satz[2]] += 1
            if min(zahl) >= vorlauf:
                return satz[1]
    return 0


def szene(kopf: dict, saetze, von: int = None, dauer_s: int = FENSTER_S, vorlauf: int = 100) -> dict:
    """Szene des Zeitfensters [von, von + dauer_s]; ohne `von` beginnt es mit dem Messfenster. Endet der Lauf früher, ist es kürzer."""
    if von is None:
        von = fensterbeginn(saetze, kopf["n_bruecken"], vorlauf)
    ende_lauf = saetze[-1][1] if saetze else 0
    bis = min(von + dauer_s * 1000, ende_lauf)
    if bis <= von:
        von, bis = 0, max(1, min(dauer_s * 1000, ende_lauf))
    bauer = Bauer(kopf)
    bauer.lies(saetze)                           # das ganze Protokoll: Phasen am Fensterende sind sonst noch offen
    bauer.schliesse(max(ende_lauf, bis))
    nb, ny = bauer.nb, bauer.ny
    return {
        "anlage": {"n_bruecken": nb, "n_bloecke": ny, "bruecken_x": list(an.BRUECKEN_X[:nb]), "block_x": [20 + 40 * j for j in range(ny)],
                   "block_y": an.BLOCK_Y, "n_bay": an.N_BAY, "bay_m": an.BAY_M, "n_reihe": an.N_REIHE,
                   "p": kopf["plaetze_bruecke"], "z": kopf["plaetze_block"]},
        "kopf": {"betrieb": kopf["betrieb"], "variante": kopf["variante"], "n_fahrzeuge": kopf["n_fahrzeuge"]},
        "von_s": _s(zehntel(von)),
        "dauer": _s(zehntel(bis - von)),
        "fertig": [[_s(zehntel(t - von)) for t in zeiten if von < t <= bis] for zeiten in bauer.fertig],
        "bruecke": [_fenster(x, von, bis) for x in bauer.bruecke],
        "fz": [_fahrten(f.abschnitte, von, bis) for f in bauer.fz],
        "asc": [_kranphasen(c.phasen, von, bis) for c in bauer.kran],
        "plaetze_k": [[_fenster(platz, von, bis) for platz in gruppe.liste] for gruppe in bauer.k_platz],
        "plaetze_b": [[_fenster(platz, von, bis) for platz in gruppe.liste] for gruppe in bauer.b_platz],
    }


def seite(felder: list, dunkel: bool = False) -> str:
    """HTML der Draufsicht. `felder`: Liste von (Titel, Szene), höchstens zwei. Nur selbst erzeugte Daten übergeben (kein Escaping von HTML-Quellen)."""
    daten = {"dunkel": bool(dunkel), "felder": [{"titel": titel, "szene": s} for titel, s in felder]}
    # „<“ als JSON-Escape, damit kein Text den Datenblock beenden kann
    text = json.dumps(daten, separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c")
    return VORLAGE.read_text(encoding="utf-8").replace("__DATEN__", text)
