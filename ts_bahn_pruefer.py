"""Protokollprüfer des Kerns, um die Landsätze und die Bahnsätze erweitert (BAHN.md, Abschnitt 9).

Unterklasse des Land-Prüfers ``ts_land_pruefer``. Er rechnet die Dauern der Zubringer-Kranaufträge und den Kranstandort durchgängig mit eigenen Formeln aus ``tk_pruefer`` nach, prüft die
Ankunftszeit jedes Zubringers gegen ``T_Zug + Fahrt + k · Spiel`` (aus dem Kopf), die Verteilung auf die Blöcke, die gemeinsame Schlange vor den Landplätzen (Lkw und Zubringer, Folge
(Ankunftszeit, Nummer)), die Zahl der Landplätze und dass ein Zug nur kommt, solange nicht alle Container fertig sind (und dass er fehlt, wenn schon alle fertig waren).
Ohne ``bahn`` im Kopf prüft er wie der Land-Prüfer. Die Wahl (Regel) prüft er nicht, nur dass sie unter den Wählbaren liegt.
"""
import ts_sim  # noqa: E402,F401  (zuerst: Suchpfad der tk_-Module)
import ts_land_pruefer as lp  # noqa: E402

import tk_pruefer as tpr  # noqa: E402


class _BahnPruefung(lp._LandPruefung):
    def __init__(self, kopf, fordere):
        super().__init__(kopf, fordere)
        self.b = kopf.get("bahn")
        self.zub = {}                         # m → dict
        self.zug = {}                         # z → {"ankunft", "n": Zahl der bisherigen Zubringer, "ms": [Nummern]}
        self.schluss = 0                      # Zeit des letzten Satzes „fertig“
        self.naechste_m = 0

    # ---- Soll-Dauern aus eigenen Formeln
    def _soll_zub(self, teil, j, m):
        if self.k["kranzeit_null"]:
            return 0
        d = self.zub[m]
        pos, quelle = self.kran_pos[j], (d["bay"], d["reihe"])
        stapel = tpr.greifen((d["lage"] - 1) * 2.6)
        if d["abholung"]:
            return (tpr.kranfahrt(pos, quelle) + stapel + tpr.kranfahrt(quelle, self.zone)) if teil == 1 \
                else self.land["positionieren_ms"] + tpr.greifen(1.5)
        return (tpr.kranfahrt(pos, self.zone) + self.land["positionieren_ms"] + tpr.greifen(1.5)) if teil == 1 \
            else tpr.kranfahrt(self.zone, quelle) + stapel

    # ---- gemeinsame Schlange und Plätze
    def _wartende(self, j):
        w = [(x["a"], n) for n, x in self.lkw.items() if x["j"] == j and x["platz"] is None]
        if self.b:
            w += [(x["a"], self.b["zub_offset"] + m) for m, x in self.zub.items() if x["j"] == j and x["platz"] is None]
        return w

    def _lkw_platz(self, j, n):
        d = self.lkw.get(n)
        self.f(d is not None and d["platz"] is None and d["j"] == j, "Lkw %d bekommt einen Platz ohne Ankunft" % n)
        self.f(min(self._wartende(j)) == (d["a"], n), "Lkw %d überholt in der Schlange vor den Landplätzen" % n)
        d["platz"] = self.t
        self.platz[j].add(n)
        self.f(len(self.platz[j]) <= self.land["plaetze"], "zu viele Lkw und Zubringer auf den Landplätzen, Block %d" % j)

    def _fertig(self, b, k):
        super()._fertig(b, k)
        self.schluss = self.t

    # ---- Zug
    def _zug_an(self, z, n):
        self.f(self.b is not None and 0 <= z < len(self.b["zuege_ms"]) and z not in self.zug, "Zug %r unbekannt oder zweimal" % (z,))
        self.f(self.t == self.b["zuege_ms"][z], "Zug %d kommt zur falschen Zeit" % z)
        self.f(n == self.b["container"], "Zug %d: falsche Zahl Container" % z)
        self.f(len(self.fertig) < self.nb * self.nc, "Zug %d kommt, obwohl schon alle Container fertig sind" % z)
        self.zug[z] = {"ankunft": self.t, "n": 0, "ms": []}

    def _zub_an(self, j, m, z, k, art, bay, reihe, lage):
        self.f(m == self.naechste_m and m not in self.zub, "Zubringer %d außer der Folge" % m)
        self.naechste_m = m + 1
        zg = self.zug.get(z)
        self.f(zg is not None, "Zubringer %d eines Zuges, der nicht angekommen ist" % m)
        self.f(k == zg["n"] and k < self.b["container"], "Zubringer %d: Nummer im Zug außer der Folge" % m)
        zg["n"] = k + 1
        zg["ms"].append(m)
        z_bl = [(z * self.b["bloecke_je_zug"] + i) % self.k["n_bloecke"] for i in range(self.b["bloecke_je_zug"])]
        self.f(j == z_bl[k % self.b["bloecke_je_zug"]], "Zubringer %d am falschen Block (abwechselnd auf die Blöcke des Zuges)" % m)
        self.f(self.t == self.b["zuege_ms"][z] + self.b["fahrt_ms"] + k * self.b["spiel_ms"], "Zubringer %d kommt zur falschen Zeit" % m)
        self.f(art in ("abholung", "anlieferung") and 1 <= bay <= 40 and 0 <= reihe <= 9 and 1 <= lage <= 4, "Zubringer %d: ungültige Daten" % m)
        self.zub[m] = {"j": j, "z": z, "k": k, "abholung": art == "abholung", "bay": bay, "reihe": reihe, "lage": lage, "a": self.t,
                       "platz": None, "t1": None, "e": None, "weg": None, "beginn": None}

    def _zub_platz(self, j, m):
        d = self.zub.get(m)
        self.f(d is not None and d["platz"] is None and d["j"] == j, "Zubringer %d bekommt einen Platz ohne Ankunft" % m)
        self.f(min(self._wartende(j)) == (d["a"], self.b["zub_offset"] + m), "Zubringer %d überholt in der Schlange vor den Landplätzen" % m)
        d["platz"] = self.t
        self.platz[j].add(("Z", m))
        self.f(len(self.platz[j]) <= self.land["plaetze"], "zu viele Lkw und Zubringer auf den Landplätzen, Block %d" % j)

    def _bahn_a(self, j, m, bay, reihe):
        d = self.zub.get(m)
        self.f(d is not None and d["platz"] is not None and d["beginn"] is None, "Bahnauftrag %d ohne Platz oder doppelt" % m)
        self.f(self.kran[j] is None, "Kran %d hat schon einen Auftrag (Zubringer %d)" % (j, m))
        self.f((bay, reihe) == self.kran_pos[j], "Kran %d beginnt Zubringer %d an falscher Position" % (j, m))
        d["beginn"] = self.t
        self.kran[j] = {"bahn": m, "beginn": self.t, "teil2": None}

    def _bahn_t1(self, j, m):
        auf = self.kran[j]
        self.f(auf is not None and auf.get("bahn") == m, "Kran %d: anderer Auftrag bei Teil 1 von Zubringer %d" % (j, m))
        self.f(self.t - auf["beginn"] == self._soll_zub(1, j, m), "Zubringer %d: Dauer von Teil 1 falsch" % m)
        auf["teil2"] = self.t
        self.zub[m]["t1"] = self.t

    def _bahn_e(self, j, m):
        auf = self.kran[j]
        self.f(auf is not None and auf.get("bahn") == m and auf["teil2"] is not None, "Kran %d: Ende von Zubringer %d ohne Auftrag" % (j, m))
        self.f(self.t - auf["teil2"] == self._soll_zub(2, j, m), "Zubringer %d: Dauer von Teil 2 falsch" % m)
        d = self.zub[m]
        d["e"] = self.t
        self.kran_pos[j] = self.zone if d["abholung"] else (d["bay"], d["reihe"])
        self.kran[j] = None

    def _bahn_weg(self, j, m):
        d = self.zub.get(m)
        self.f(d is not None and ("Z", m) in self.platz[j] and d["weg"] is None, "Zubringer %d fährt ab, ohne auf einem Platz zu sein" % m)
        soll = d["e"] if d["abholung"] else d["t1"]
        self.f(soll is not None and soll == self.t, "Zubringer %d fährt zur falschen Zeit ab" % m)
        d["weg"] = self.t
        self.platz[j].discard(("Z", m))

    def _bahn_wahl(self, j, wahl, wahlbar):
        self.f(wahl in wahlbar, "Wahl nicht unter den Wählbaren")

    def _ende(self):
        super()._ende()
        if self.b is None:
            return
        for z, t in enumerate(self.b["zuege_ms"]):
            if z not in self.zug:
                self.f(self.schluss <= t, "Zug %d fehlt, obwohl beim Eintreffen nicht alle Container fertig waren" % z)
        self.f(all(zg["n"] == self.b["container"] for zg in self.zug.values()), "nicht alle Zubringer eines Zuges sind gekommen")
        self.f(all(d["weg"] is not None and d["e"] is not None for d in self.zub.values()), "nicht alle Zubringer bedient")


def pruefe(kopf, saetze, vollstaendig=True, hoechstens=5):
    """Liste der Verletzungen (leer = in Ordnung)."""
    funde = []

    def fordere(bedingung, text):
        if not bedingung:
            funde.append(text)
            if len(funde) >= hoechstens:
                raise tpr._Abbruch()

    try:
        _BahnPruefung(kopf, fordere).laufe(saetze, vollstaendig)
    except tpr._Abbruch:
        pass
    except Exception as e:
        funde.append("Prüfer abgebrochen: %r" % (e,))
    return funde


# ------------------------------------------------------------------ Regelzähler (kein Teil des Prüfers: er liest die Wahl und die Regel)

def _schl(x):
    return (x[1], x[2], x[3])


def soll_wahl(regel, wahlbar, jetzt, alter_ms, schwelle_ms):
    """Die Wahl, die die Bahnregel verlangt, aus der Wählbarenliste (art, bereit, brücke, container), mit eigenem Code. ``alter_ms(container)``: Alter des Zuges des Bahnauftrags."""
    s = [x for x in wahlbar if x[0] == "S"]
    l = [x for x in wahlbar if x[0] == "L"]
    b = [x for x in wahlbar if x[0] == "B"]
    if regel == "B3":
        regel = "B2" if any(alter_ms(x[3]) > schwelle_ms for x in b) else "B1"
    if regel == "B0":
        return min(wahlbar, key=_schl)
    if regel == "B2":
        return min(b, key=_schl)
    return min(s + l, key=_schl) if s else min(l + b, key=_schl)           # B1


def regelzaehler(kopf, saetze):
    """Prüft jede Kranentscheidung am Protokoll: ``land_wahl`` (nur Schiff und Lkw) nach Regel Ä, ``bahn_wahl`` nach der Bahnregel des Kopfes; die Schlüssel der Lkw- und Bahnaufträge
    (bereit = Zeit der Platzvergabe); die gewählte Auswahl ist auch der nächste Kranbeginn dieses Blocks. Liefert (Zähler je Lage, Funde)."""
    funde = []
    zaehler = {}

    def fund(text):
        if len(funde) < 5:
            funde.append(text)

    b = kopf.get("bahn")
    regel = b["regel"] if b else None
    zug_von_m, ankunft_zug, platz_l, platz_z = {}, {}, {}, {}
    erwartet = {}                                     # Block → (art, container) des als Nächstes zu beginnenden Auftrags
    for satz in saetze:
        art, t, f = satz[0], satz[1], satz[2:]
        if art == "zug_an":
            ankunft_zug[f[0]] = t
        elif art == "zub_an":
            zug_von_m[f[1]] = f[2]
        elif art == "lkw_platz":
            platz_l[f[1]] = t
        elif art == "zub_platz":
            platz_z[f[1]] = t
        elif art in ("land_wahl", "bahn_wahl"):
            j, wahl, wahlbar = f
            if list(wahlbar) != sorted(wahlbar, key=_schl) or wahl not in wahlbar:
                fund("Wahl nicht unter den (sortierten) Wählbaren, Block %d, t=%d" % (j, t))
                continue
            klassen = "".join(sorted({x[0] for x in wahlbar}))
            zaehler[(art, klassen)] = zaehler.get((art, klassen), 0) + 1
            for x in wahlbar:
                if x[0] == "L" and x[1] != platz_l.get(x[3]):
                    fund("Lkw-Auftrag %d: bereit passt nicht zur Platzvergabe" % x[3])
                if x[0] == "B" and x[1] != platz_z.get(x[3]):
                    fund("Bahnauftrag %d: bereit passt nicht zur Platzvergabe" % x[3])
            if art == "land_wahl":
                if klassen != "LS" or wahl != min(wahlbar, key=_schl):
                    fund("land_wahl nicht nach Regel Ä, Block %d, t=%d" % (j, t))
            else:
                if "B" not in klassen or klassen == "B" or not b:
                    fund("bahn_wahl ohne Bahnauftrag und andere Klasse, Block %d, t=%d" % (j, t))
                    continue
                soll = soll_wahl(regel, wahlbar, t, lambda m: t - ankunft_zug[zug_von_m[m]], b["schwelle_ms"])
                if wahl != soll:
                    fund("Regel %s verletzt, Block %d, t=%d: gewählt %r, verlangt %r" % (regel, j, t, wahl, soll))
            erwartet[j] = (wahl[0], wahl[3], wahl[2])
        elif art in ("kran_a", "land_a", "bahn_a"):
            j = f[0]
            if j in erwartet:
                klasse, container, bruecke = erwartet.pop(j)
                if art == "kran_a":
                    ok = klasse == "S" and f[1:3] == (bruecke, container)
                else:
                    ok = (klasse == "L" and art == "land_a" or klasse == "B" and art == "bahn_a") and f[1] == container
                if not ok:
                    fund("der gewählte Auftrag ist nicht der, der beginnt, Block %d, t=%d" % (j, t))
    return zaehler, funde
