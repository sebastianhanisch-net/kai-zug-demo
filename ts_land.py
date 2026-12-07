"""Landseite am Stapelkran (LAND.md): Lkw kommen an die Landseite der Blöcke und teilen sich den Stapelkran mit dem Schiff (Unterklasse des SimPy-Terminals, der Kern bleibt unverändert).

Lkw kommen an die Landseite der Blöcke (Poisson-Strom je Block), belegen einen Landplatz und bekommen einen Kranauftrag (Abholung: Auslagern zum Lkw;
Anlieferung: Einlagern vom Lkw). Land und See teilen nur den Stapelkran. Die Regel entscheidet, welcher Auftrag als Nächster dran ist (nicht unterbrechend):
"S" Schiff vor Land, "L" Land vor Schiff, "A" älteste zuerst (= K1 des Kerns), "G½" und "G2" gemischt nach Wartezeit (Gewichte Schiff : Land = 2 : 1 bzw. 1 : 2).
Mit ``Land.last`` = 0 ist der Lauf bitgleich dem Lauf von ``ts_sim.laufe``.

Protokollsätze nur bei Lkw: lkw_an(block, lkw, art, bay, reihe, lage), lkw_platz(block, lkw), land_a(block, lkw, bay, reihe: Kranstand), land_t1(block, lkw),
land_e(block, lkw), land_weg(block, lkw), land_wahl(block, gewählt, wählbare) mit Auftragsschlüsseln (art "S"/"L", bereit, brücke, container).
"""

import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np  # noqa: E402
import ts_sim  # noqa: E402  (zuerst: Suchpfad der tk_-Module)
from ts_takt import Ablauffehler, Plaetze, STAPELKRAN  # noqa: E402

import tk_anlage as an  # noqa: E402
import tk_protokoll as tp  # noqa: E402
import tk_regeln as rg  # noqa: E402
import tk_zufall as zf  # noqa: E402

LKW = 3                                            # neue Geräteklasse hinter Brücke, Fahrzeug, Stapelkran
ZWECK_ANKUNFT, ZWECK_ART, ZWECK_BAY, ZWECK_REIHE, ZWECK_LAGE = 9, 10, 11, 12, 13
N_ANKUENFTE = 800                                  # je Block vorab gezogen (technische Größe)
REGELN = ("S", "G½", "A", "G2", "L")
GEWICHTE = {"G½": (2, 1), "A": (1, 1), "G2": (1, 2)}   # (Schiff, Land)

@dataclass(frozen=True)
class Land:
    """Die Eingaben der Landseite. ``last`` = Lkw je Stunde und Block (0 = aus)."""

    last: float = 0.0
    profil: tuple = ((0.0, 1.0),)      # Stufen (Beginn in Stunden, Faktor auf last)
    abholung: float = 0.5              # Anteil Abholungen
    plaetze: int = 4                   # Landplätze je Block
    positionieren_ms: int = 30_000     # Kran am Lkw
    bay: int = 41                      # Landzone (bay, reihe 0)
    ende: int | None = None            # None: Ankünfte bis zum Schiffsende; sonst letzte Ankunftszeit in Ticks (nur Prüfungen)
    n_ankuenfte: int = N_ANKUENFTE
    fest: tuple | None = None          # nur Prüfungen: je Block eine Liste von (Zeit ms, abholung, bay, reihe, lage)

    def __post_init__(self):
        if self.last < 0 or self.plaetze < 1 or not 0.0 <= self.abholung <= 1.0:
            raise ValueError("ungültige Landseite")
        if any(f <= 0 for _, f in self.profil) or self.profil[0][0] != 0.0 or any(y[0] <= x[0] for x, y in zip(self.profil, self.profil[1:])):
            raise ValueError("Profil: Stufen ab 0 aufsteigend, Faktoren > 0")

    @property
    def zone(self):
        return (self.bay, 0)

# ------------------------------------------------------------------ Ankünfte (plattformfester Zufall)

def umkehrung(e, last, profil):
    """Zeitpunkt in Stunden, zu dem im Profil (Rate last · Faktor) im Mittel e Ankünfte erwartet sind."""
    kum = 0.0
    for i, (beginn, faktor) in enumerate(profil):
        rate = last * faktor
        if i + 1 < len(profil):
            laenge = profil[i + 1][0] - beginn
            if e < kum + rate * laenge:
                return beginn + (e - kum) / rate
            kum += rate * laenge
        else:
            return beginn + (e - kum) / rate

@lru_cache(maxsize=4096)
def _strom(seed, block, zweck, n):
    return zf.gleichverteilt(zf.strom_zustand(seed, zweck, block), n).tolist()

@lru_cache(maxsize=4096)
def lkw_strom(seed, block, last, profil, abholung, n):
    """Die vorab gezogenen Ankünfte eines Blocks: Liste (Zeit in Ticks, abholung, bay, reihe, lage). Hängt nur von diesen Größen ab."""
    u = _strom(seed, block, ZWECK_ANKUNFT, n)
    art, bay, reihe, lage = (_strom(seed, block, z, n) for z in (ZWECK_ART, ZWECK_BAY, ZWECK_REIHE, ZWECK_LAGE))
    x = zf.ln(1.0 - np.asarray(u)).tolist()
    ergebnis, summe = [], 0.0
    for i in range(n):
        summe += -x[i]
        t_h = umkehrung(summe, last, profil)
        ergebnis.append((an.runde(t_h * 3600.0), art[i] < abholung, int(math.floor(bay[i] * an.N_BAY)) + 1,
                         int(math.floor(reihe[i] * an.N_REIHE)), int(math.floor(lage[i] * an.N_LAGE)) + 1))
    return tuple(ergebnis)

# ------------------------------------------------------------------ Vorrangregel

class LandVerfahren(rg.Einfach):
    """F1 und K1 des Kerns; zwischen Schiffs- und Landaufträgen entscheidet die Regel. Ohne Landauftrag ist es genau K1."""

    def __init__(self, regel="A"):
        if regel not in REGELN:
            raise ValueError("Regel S, G½, A, G2 oder L")
        self.regel = regel
        self.name = "F1 + Vorrang " + regel
        self.nb = None
        self.melde = None                   # (art, bereit, bruecke, container)-Sätze an das Protokoll

    def start(self, anlage):
        self.nb = anlage.n_bruecken

    def kran(self, lage, block, waehlbar):
        schiff = [a for a in waehlbar if a.bruecke < self.nb]
        land = [a for a in waehlbar if a.bruecke >= self.nb]
        if not schiff or not land:
            return min(waehlbar)
        s, l = min(schiff), min(land)
        if self.regel == "S":
            wahl = s
        elif self.regel == "L":
            wahl = l
        elif self.regel == "A":
            wahl = min(waehlbar)
        else:
            p, q = GEWICHTE[self.regel]
            wahl = l if q * (lage.zeit - l.bereit) > p * (lage.zeit - s.bereit) else s
        if self.melde is not None:
            def schluessel(a):
                return ("L" if a.bruecke >= self.nb else "S", a.bereit, a.bruecke, a.container)
            self.melde(block, schluessel(wahl), tuple(schluessel(a) for a in sorted(waehlbar)))
        return wahl

# ------------------------------------------------------------------ Terminal

class LandTerminal(ts_sim.Terminal):
    def __init__(self, anlage, daten, verfahren, protokoll, land=Land(), seed=0, log=True):
        self.land, self.seed, self.log = land, seed, log
        self.kranlog = [[] for _ in range(anlage.n_bloecke)]   # je Block: (Beginn, Ende, art, bereit, brücke, container, Kranstand)
        self.lkw = {}                                          # Lkw-Nummer → [block, art, bay, reihe, lage, a, p, e]
        self.n_lkw = 0
        self.landplaetze = []
        super().__init__(anlage, daten, verfahren, protokoll)
        if isinstance(verfahren, LandVerfahren):
            verfahren.melde = lambda j, wahl, wahlbar: self.satz("land_wahl", j, wahl, wahlbar)
        if land.last > 0 or land.fest is not None:
            self.landplaetze = [Plaetze(self.takt, land.plaetze) for _ in range(anlage.n_bloecke)]
            self.stufen = self.stufen + (self.stufe_land,)
            for j in range(anlage.n_bloecke):
                self.takt.starte(self.ankuenfte(j))

    # ------------------------------------------------------------ Ankünfte und Lkw

    def alle_fertig(self):
        return len(self.fertig) == self.nb * self.nc

    def strom(self, j):
        if self.land.fest is not None:
            return self.land.fest[j] if j < len(self.land.fest) else ()
        return lkw_strom(self.seed, j, self.land.last, self.land.profil, self.land.abholung, self.land.n_ankuenfte)

    def ankuenfte(self, j):
        takt = self.takt
        vorher = 0
        strom = self.strom(j)
        for zeit, abholung, bay, reihe, lage in strom:
            if self.land.ende is not None and zeit > self.land.ende:
                return
            yield takt.nach(zeit - vorher, LKW, j)
            vorher = zeit
            if self.land.ende is None and self.alle_fertig():
                return
            n = self.n_lkw
            self.n_lkw += 1
            self.lkw[n] = [j, abholung, bay, reihe, lage, takt.jetzt, None, None]
            takt.starte(self.lkw_ablauf(j, n))
        if self.land.ende is None and self.land.fest is None and not self.alle_fertig():
            raise Ablauffehler("die vorab gezogenen Ankünfte reichen nicht (Block %d)" % j)

    def lkw_ablauf(self, j, n):
        takt = self.takt
        eintrag = self.lkw[n]
        abholung, bay, reihe, lage = eintrag[1:5]
        self.satz("lkw_an", j, n, "abholung" if abholung else "anlieferung", bay, reihe, lage)
        yield self.landplaetze[j].anstellen(n)
        eintrag[6] = takt.jetzt
        self.satz("lkw_platz", j, n)
        ablauf = self.kran_abholung if abholung else self.kran_anlieferung
        auftrag = self.neuer_auftrag(ts_sim.Kranauftrag(takt, j, self.nb, n, ablauf, self.darf_immer))
        yield auftrag.umgesetzt
        eintrag[7] = takt.jetzt
        self.landplaetze[j].raeumen()
        self.satz("land_weg", j, n)

    def stufe_land(self):
        geaendert = False
        for plaetze in self.landplaetze:
            if plaetze.schlange.wartende and plaetze.vergeben():
                geaendert = True
        return geaendert

    # ------------------------------------------------------------ Kranaufträge der Landseite

    def kran_abholung(self, j, auftrag, stand):
        """Auslagern zum Lkw: Position, greifen, zur Landzone; positionieren, absetzen auf Höhe 1,5. Der Lkw fährt am Ende ab."""
        takt, l = self.takt, self.land
        n = auftrag.k
        _, _, bay, reihe, lage = self.lkw[n][:5]
        quelle = (bay, reihe)
        self.satz("land_a", j, n, *stand)
        teil1 = an.kran_fahrt(stand, quelle) + an.greifzeit(an.stapelhoehe(lage)) + an.kran_fahrt(quelle, l.zone)
        yield takt.nach(self.kranzeit(teil1), STAPELKRAN, j)
        self.satz("land_t1", j, n)
        teil2 = l.positionieren_ms + an.greifzeit(an.HOEHE_ATT)
        yield takt.nach(self.kranzeit(teil2), STAPELKRAN, j)
        self.satz("land_e", j, n)
        auftrag.umgesetzt.succeed()
        return l.zone

    def kran_anlieferung(self, j, auftrag, stand):
        """Einlagern vom Lkw: zur Landzone, positionieren, greifen auf Höhe 1,5 (der Lkw fährt ab); zur Position, absetzen im Stapel."""
        takt, l = self.takt, self.land
        n = auftrag.k
        _, _, bay, reihe, lage = self.lkw[n][:5]
        ziel = (bay, reihe)
        self.satz("land_a", j, n, *stand)
        teil1 = an.kran_fahrt(stand, l.zone) + l.positionieren_ms + an.greifzeit(an.HOEHE_ATT)
        yield takt.nach(self.kranzeit(teil1), STAPELKRAN, j)
        self.satz("land_t1", j, n)
        auftrag.umgesetzt.succeed()
        teil2 = an.kran_fahrt(l.zone, ziel) + an.greifzeit(an.stapelhoehe(lage))
        yield takt.nach(self.kranzeit(teil2), STAPELKRAN, j)
        self.satz("land_e", j, n)
        return ziel

    # ------------------------------------------------------------ Aufzeichnung der Kranaufträge (nur lesend)

    def neuer_auftrag(self, auftrag):
        if self.log:
            innen = auftrag.ablauf
            art = "L" if auftrag.b >= self.nb else "S"
            takt = self.takt

            def ablauf(j, a, stand, innen=innen, art=art):
                t0 = takt.jetzt
                neu = yield from innen(j, a, stand)
                self.kranlog[j].append((t0, takt.jetzt, art, a.schluessel.bereit, a.b, a.k, stand))
                return neu
            auftrag.ablauf = ablauf
        return super().neuer_auftrag(auftrag)

    def pruefe_endzustand(self):
        super().pruefe_endzustand()
        reste = {
            "belegte Landplätze": any(p.frei != p.anzahl for p in self.landplaetze),
            "wartende Lkw": any(p.schlange.wartende for p in self.landplaetze),
            "Lkw ohne Ende": any(e[7] is None for e in self.lkw.values()),
        }
        schlecht = [name for name, rest in reste.items() if rest]
        if schlecht:
            raise Ablauffehler("Lauf fertig, aber übrig: " + ", ".join(schlecht))

def kopf_land(anlage, daten, land):
    k = tp.kopf(anlage, daten)
    k["land"] = {"plaetze": land.plaetze, "positionieren_ms": land.positionieren_ms, "bay": land.bay}
    return k

def laufe(anlage, seed, land=Land(), regel="A", protokoll=False, daten=None, log=True):
    """Ein Lauf mit F1 und der Vorrangregel ``regel``; Ergebnis wie ``ts_sim.laufe``, dazu das Terminal."""
    if daten is None:
        daten = an.zieh_daten(anlage, seed)
    verfahren = LandVerfahren(regel)
    verfahren.start(anlage)
    t = LandTerminal(anlage, daten, verfahren, protokoll, land, seed, log)
    verklemmt, grund = t.laufe()
    erg = ts_sim.Ergebnis(anlage, seed, t.fertig, t.zuteilungen, t.kranstarts, t.eingelagert, t.takt.jetzt, verklemmt, grund,
                          kopf_land(anlage, daten, land) if protokoll else None, t.saetze)
    return erg, t
