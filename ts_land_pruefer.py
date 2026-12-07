"""Protokollprüfer des Kerns, um die Landsätze erweitert (LAND.md, Stufe 4). Rechnet die Dauern der Landaufträge mit eigenen Formeln aus tk_pruefer nach.

Die Seeseite prüft unverändert der Prüfer des Kerns (Kran-Standort, Dauern, Kapazitäten); der Kran bearbeitet nie zwei Aufträge zugleich,
weil ``kran[j]`` auch für Landaufträge belegt ist.
"""
import ts_sim  # noqa: E402  (zuerst: setzt den Suchpfad der tk_-Module)

import tk_pruefer as tpr  # noqa: E402


class _LandPruefung(tpr._Pruefung):
    def __init__(self, kopf, fordere):
        super().__init__(kopf, fordere)
        self.land = kopf["land"]
        self.zone = (self.land["bay"], 0)
        self.lkw = {}                         # n → dict
        self.platz = [set() for _ in range(kopf["n_bloecke"])]

    # ---- Soll-Dauern aus eigenen Formeln
    def _soll(self, teil, j, n):
        if self.k["kranzeit_null"]:
            return 0
        d = self.lkw[n]
        pos, quelle = self.kran_pos[j], (d["bay"], d["reihe"])
        stapel = tpr.greifen((d["lage"] - 1) * 2.6)
        if d["abholung"]:
            return (tpr.kranfahrt(pos, quelle) + stapel + tpr.kranfahrt(quelle, self.zone)) if teil == 1 \
                else self.land["positionieren_ms"] + tpr.greifen(1.5)
        return (tpr.kranfahrt(pos, self.zone) + self.land["positionieren_ms"] + tpr.greifen(1.5)) if teil == 1 \
            else tpr.kranfahrt(self.zone, quelle) + stapel

    # ---- Lkw
    def _lkw_an(self, j, n, art, bay, reihe, lage):
        self.f(n not in self.lkw, "Lkw %d kommt zweimal" % n)
        self.f(art in ("abholung", "anlieferung") and 1 <= bay <= 40 and 0 <= reihe <= 9 and 1 <= lage <= 4, "Lkw %d: ungültige Daten" % n)
        self.lkw[n] = {"j": j, "abholung": art == "abholung", "bay": bay, "reihe": reihe, "lage": lage, "a": self.t,
                       "platz": None, "t1": None, "e": None, "weg": None, "beginn": None}

    def _lkw_platz(self, j, n):
        d = self.lkw.get(n)
        self.f(d is not None and d["platz"] is None and d["j"] == j, "Lkw %d bekommt einen Platz ohne Ankunft" % n)
        wartende = [(x["a"], m) for m, x in self.lkw.items() if x["j"] == j and x["platz"] is None]
        self.f(min(wartende) == (d["a"], n), "Lkw %d überholt in der Schlange vor den Landplätzen" % n)
        d["platz"] = self.t
        self.platz[j].add(n)
        self.f(len(self.platz[j]) <= self.land["plaetze"], "zu viele Lkw auf den Landplätzen, Block %d" % j)

    def _land_a(self, j, n, bay, reihe):
        d = self.lkw.get(n)
        self.f(d is not None and d["platz"] is not None and d["beginn"] is None, "Landauftrag %d ohne Platz oder doppelt" % n)
        self.f(self.kran[j] is None, "Kran %d hat schon einen Auftrag (Land %d)" % (j, n))
        self.f((bay, reihe) == self.kran_pos[j], "Kran %d beginnt Land %d an falscher Position" % (j, n))
        d["beginn"] = self.t
        self.kran[j] = {"land": n, "beginn": self.t, "teil2": None}

    def _land_t1(self, j, n):
        auf = self.kran[j]
        self.f(auf is not None and auf.get("land") == n, "Kran %d: anderer Auftrag bei Teil 1 von Land %d" % (j, n))
        self.f(self.t - auf["beginn"] == self._soll(1, j, n), "Land %d: Dauer von Teil 1 falsch" % n)
        auf["teil2"] = self.t
        self.lkw[n]["t1"] = self.t

    def _land_e(self, j, n):
        auf = self.kran[j]
        self.f(auf is not None and auf.get("land") == n and auf["teil2"] is not None, "Kran %d: Ende von Land %d ohne Auftrag" % (j, n))
        self.f(self.t - auf["teil2"] == self._soll(2, j, n), "Land %d: Dauer von Teil 2 falsch" % n)
        d = self.lkw[n]
        d["e"] = self.t
        self.kran_pos[j] = self.zone if d["abholung"] else (d["bay"], d["reihe"])
        self.kran[j] = None

    def _land_weg(self, j, n):
        d = self.lkw.get(n)
        self.f(d is not None and n in self.platz[j] and d["weg"] is None, "Lkw %d fährt ab, ohne auf einem Platz zu sein" % n)
        soll = d["e"] if d["abholung"] else d["t1"]                 # Abholung: Ende des Auftrags; Anlieferung: Ende von Teil 1
        self.f(soll is not None and soll == self.t, "Lkw %d fährt zur falschen Zeit ab" % n)
        d["weg"] = self.t
        self.platz[j].discard(n)

    def _land_wahl(self, j, wahl, wahlbar):
        self.f(wahl in wahlbar, "Wahl nicht unter den Wählbaren")

    def _ende(self):
        super()._ende()
        self.f(all(d["weg"] is not None and d["e"] is not None for d in self.lkw.values()), "nicht alle Lkw bedient")
        self.f(not any(self.platz), "Landplätze noch belegt")


def pruefe(kopf, saetze, vollstaendig=True, hoechstens=5):
    """Liste der Verletzungen (leer = in Ordnung)."""
    funde = []

    def fordere(bedingung, text):
        if not bedingung:
            funde.append(text)
            if len(funde) >= hoechstens:
                raise tpr._Abbruch()

    try:
        _LandPruefung(kopf, fordere).laufe(saetze, vollstaendig)
    except tpr._Abbruch:
        pass
    except Exception as e:
        funde.append("Prüfer abgebrochen: %r" % (e,))
    return funde
