"""Der Zug am Stapelkran (BAHN.md): der Zug als Auftragsquelle als Unterklasse des Land-Bausteins ``ts_land.LandTerminal`` (der Kern und ``ts_land`` bleiben unverändert).

Ein Zug kommt zu einem festen Zeitpunkt (Eingabe ``zuege``, Stunden ab Laufbeginn) und schickt ``container`` Zubringer (Terminal-Chassis) an ``bloecke_je_zug`` benachbarte Blöcke;
Zubringer k des Zuges z kommt am Block ``(z · bloecke_je_zug + k mod bloecke_je_zug) mod n_bloecke`` zur Zeit ``T_Zug + Fahrt + k · Spiel``. Er stellt sich an den Landplätzen des Blocks an
(geteilt mit den Lkw, gemeinsame Schlange nach (Ankunftszeit, Nummer)), bekommt bei Platzvergabe einen Kranauftrag (Abholung: Auslagern zum Zubringer; Anlieferung: Einlagern vom Zubringer;
Dauerformeln wie die Landaufträge, LAND.md Abschnitt 4) und fährt ab wie ein Lkw. Der Zug ist **fertig**, wenn sein letzter Zubringer abgefahren ist; Zugdauer = diese Abfahrt minus Ankunft des Zuges.

Drei Klassen am Stapelkran: Schiff (Brücke < n_bruecken), Lkw (Pseudo-Brücke n_bruecken, Stück 5) und Bahn (Pseudo-Brücke n_bruecken + 1). Innerhalb einer Klasse gilt K1 (kleinster
Schlüssel (bereit, Brücke, Container)); zwischen Schiff und Lkw gilt die Regel Ä (LAND.md, ``A``); zwischen der Bahn und den anderen die Bahnregel:
``B0`` Ä über alle drei Klassen; ``B1`` See vor Bahn (Bahn nur, wenn kein Schiffsauftrag wählbar ist; Lkw gegen Bahn nach Ä); ``B2`` Bahn vor allem (absolut, nicht unterbrechend);
``B3`` wie B1, bis ein wählbarer Bahnauftrag zu einem Zug gehört, der älter ist als ``Frist − Reserve``; dann wie B2.
Ohne Zug (``zuege`` leer) ist der Lauf bitgleich dem Lauf von ``ts_land.laufe`` (Last > 0) bzw. ``ts_sim.laufe`` (Last 0), alle Ausgaben und alle Protokollsätze.

Neue Zufallszwecke 17 (Art), 18 (bay), 19 (reihe), 20 (lage); Nummer = Zugnummer 0 bis 14 (mehr als 15 Züge je Lauf lehnt ``Bahn`` ab).

Neue Protokollsätze (nur mit Zug): zug_an(zug, n_zubringer), zub_an(block, m, zug, k, art, bay, reihe, lage), zub_platz(block, m), bahn_a(block, m, bay, reihe: Kranstand),
bahn_t1(block, m), bahn_e(block, m), bahn_weg(block, m) und bahn_wahl(block, gewählt, wählbare) mit Auftragsschlüsseln (art "S"/"L"/"B", bereit, brücke, container); bahn_wahl entsteht nur, wenn
unter den Wählbaren ein Bahnauftrag und mindestens ein Schiffs- oder Lkw-Auftrag ist (sonst ``land_wahl`` wie in ts_land bzw. keine Wahlmeldung).
"""

import math
from dataclasses import dataclass
from functools import lru_cache

import ts_sim  # noqa: E402  (zuerst: Suchpfad der tk_-Module)
import ts_land as tl  # noqa: E402
from ts_takt import Ablauffehler, Plaetze, STAPELKRAN  # noqa: E402

import tk_anlage as an  # noqa: E402
import tk_zufall as zf  # noqa: E402

Land = tl.Land
ZUG = 4                                             # neue Geräteklasse hinter Brücke, Fahrzeug, Stapelkran, Lkw (Gerätenummer = Zugnummer)
ZWECK_ART, ZWECK_BAY, ZWECK_REIHE, ZWECK_LAGE = 17, 18, 19, 20
MAX_ZUEGE = 15                                      # Zugnummern 0 bis 14
REGELN = ("B0", "B1", "B2", "B3")
ZUB_OFFSET = 1_000_000                              # Schlangenschlüssel der Zubringer (Lkw-Nummern bleiben darunter)
STANDARD_ZUEGE = (2.0, 6.0, 10.0)


@dataclass(frozen=True)
class Bahn:
    """Die Eingaben des Zuges. ``zuege`` leer = Baustein aus."""

    zuege: tuple = ()                  # Ankunftszeiten der Züge in Stunden ab Laufbeginn, streng aufsteigend
    container: int = 54                # Zubringer (Container) je Zug
    bloecke_je_zug: int = 2            # benachbarte Blöcke je Zug
    abholung: float = 0.5              # Anteil Abholungen (Container vom Lager auf den Zug)
    fahrt_min: float = 4               # Fahrt Bahnhof–Block in Minuten
    spiel_s: float = 120               # Spiel des Bahnkrans je Container in Sekunden (Takt der Zubringer)
    frist_h: float = 3                 # Frist des Zuges in Stunden
    reserve_min: float = 90            # B3: dringend, wenn Zugalter > Frist − Reserve
    regel: str = "B0"                  # B0 | B1 | B2 | B3

    def __post_init__(self):
        if len(self.zuege) > MAX_ZUEGE:
            raise ValueError("höchstens %d Züge je Lauf (Zugnummer höchstens %d)" % (MAX_ZUEGE, MAX_ZUEGE - 1))
        if any(z < 0 for z in self.zuege) or any(y <= x for x, y in zip(self.zuege, self.zuege[1:])):
            raise ValueError("Züge: Ankunftszeiten ab 0, streng aufsteigend")
        if self.container < 1 or self.bloecke_je_zug < 1 or not 0.0 <= self.abholung <= 1.0:
            raise ValueError("ungültiger Zug")
        if self.fahrt_min < 0 or self.spiel_s < 0 or self.frist_h <= 0 or self.reserve_min < 0:
            raise ValueError("ungültiger Zug")
        if self.regel not in REGELN:
            raise ValueError("Bahnregel B0, B1, B2 oder B3")

    # alles in Ticks (ganze Millisekunden), wie der Kern
    def ankunft_ms(self, z):
        return an.runde(self.zuege[z] * 3600.0)

    @property
    def fahrt_ms(self):
        return an.runde(self.fahrt_min * 60.0)

    @property
    def spiel_ms(self):
        return an.runde(self.spiel_s)

    @property
    def frist_ms(self):
        return an.runde(self.frist_h * 3600.0)

    @property
    def schwelle_ms(self):
        """B3: dringend, wenn das Zugalter größer ist als Frist − Reserve."""
        return an.runde(self.frist_h * 3600.0) - an.runde(self.reserve_min * 60.0)

    def zubringer_ms(self, z, k):
        return self.ankunft_ms(z) + self.fahrt_ms + k * self.spiel_ms

    def bloecke(self, z, n_bloecke):
        return tuple((z * self.bloecke_je_zug + i) % n_bloecke for i in range(self.bloecke_je_zug))

    def block(self, z, k, n_bloecke):
        return (z * self.bloecke_je_zug + k % self.bloecke_je_zug) % n_bloecke


# ------------------------------------------------------------------ Zufall: die Container eines Zuges

@lru_cache(maxsize=4096)
def _strom(seed, zug, zweck, n):
    return zf.gleichverteilt(zf.strom_zustand(seed, zweck, zug), n).tolist()


@lru_cache(maxsize=4096)
def zug_strom(seed, zug, n, abholung):
    """Die Container eines Zuges: je Container (abholung, bay, reihe, lage). Hängt nur von (Seed, Zugnummer, n, abholung) ab."""
    art, bay, reihe, lage = (_strom(seed, zug, z, n) for z in (ZWECK_ART, ZWECK_BAY, ZWECK_REIHE, ZWECK_LAGE))
    return tuple((art[i] < abholung, int(math.floor(bay[i] * an.N_BAY)) + 1, int(math.floor(reihe[i] * an.N_REIHE)),
                  int(math.floor(lage[i] * an.N_LAGE)) + 1) for i in range(n))


# ------------------------------------------------------------------ Vorrangregel

class BahnVerfahren(tl.LandVerfahren):
    """F1 und K1 des Kerns; zwischen Schiff und Lkw die Regel Ä (``A``), mit Bahnaufträgen die Bahnregel B0 bis B3. Ohne Bahnauftrag ist es genau ``LandVerfahren("A")``."""

    def __init__(self, bahn=Bahn()):
        super().__init__("A")
        self.bahn = bahn
        self.name = "F1 + Vorrang Ä + Bahn " + bahn.regel
        self.melde_bahn = None                 # (block, gewählt, wählbare) an das Protokoll
        self.zugankunft = None                 # Zubringernummer → Ankunft seines Zuges in Ticks (B3)

    def kran(self, lage, block, waehlbar):
        bahn = [a for a in waehlbar if a.bruecke > self.nb]
        if not bahn:
            return super().kran(lage, block, waehlbar)
        schiff = [a for a in waehlbar if a.bruecke < self.nb]
        lkw = [a for a in waehlbar if a.bruecke == self.nb]
        if not schiff and not lkw:
            return min(waehlbar)                                  # nur eine Klasse: K1
        regel = self.bahn.regel
        if regel == "B3":
            dringend = any(lage.zeit - self.zugankunft(a.container) > self.bahn.schwelle_ms for a in bahn)
            regel = "B2" if dringend else "B1"
        if regel == "B0":
            wahl = min(waehlbar)
        elif regel == "B2":
            wahl = min(bahn)
        else:                                                     # B1
            wahl = min(schiff + lkw) if schiff else min(lkw + bahn)
        if self.melde_bahn is not None:
            def schluessel(a):
                return ("S" if a.bruecke < self.nb else "L" if a.bruecke == self.nb else "B", a.bereit, a.bruecke, a.container)
            self.melde_bahn(block, schluessel(wahl), tuple(schluessel(a) for a in sorted(waehlbar)))
        return wahl


# ------------------------------------------------------------------ Terminal

class BahnTerminal(tl.LandTerminal):
    def __init__(self, anlage, daten, verfahren, protokoll, land=Land(), bahn=Bahn(), seed=0, log=True):
        self.bahn = bahn
        self.zub = {}                       # Zubringernummer → [block, abholung, bay, reihe, lage, a, p, w, zug, k]  (w = Abfahrt)
        self.zug = {}                       # Zugnummer → [Ankunft in Ticks, [Zubringernummern]] (nur angekommene Züge)
        self.zug_entfallen = []             # Zugnummern, die nach dem Schiffsende kämen
        self.n_zub = 0
        if bahn.zuege and bahn.bloecke_je_zug > anlage.n_bloecke:
            raise ValueError("mehr Blöcke je Zug als Blöcke")
        super().__init__(anlage, daten, verfahren, protokoll, land, seed, log)
        if isinstance(verfahren, BahnVerfahren):
            verfahren.melde_bahn = lambda j, wahl, wahlbar: self.satz("bahn_wahl", j, wahl, wahlbar)
            verfahren.zugankunft = lambda m: self.zug[self.zub[m][8]][0]
        if bahn.zuege:
            if not self.landplaetze:                                   # die Zubringer brauchen die Landplätze auch ohne Lkw
                self.landplaetze = [Plaetze(self.takt, land.plaetze) for _ in range(anlage.n_bloecke)]
                self.stufen = self.stufen + (self.stufe_land,)
            for z in range(len(bahn.zuege)):
                self.takt.starte(self.zug_ablauf(z))

    # ------------------------------------------------------------ Züge und Zubringer

    def zug_ablauf(self, z):
        takt, b = self.takt, self.bahn
        t_zug = b.ankunft_ms(z)
        yield takt.nach(t_zug - takt.jetzt, ZUG, z)
        if self.alle_fertig():                                         # nach dem Schiffsende kommt kein Zug mehr
            self.zug_entfallen.append(z)
            return
        self.zug[z] = [takt.jetzt, []]
        self.satz("zug_an", z, b.container)
        strom = zug_strom(self.seed, z, b.container, b.abholung)
        for k in range(b.container):
            yield takt.nach(b.zubringer_ms(z, k) - takt.jetzt, ZUG, z)
            j = b.block(z, k, self.a.n_bloecke)
            abholung, bay, reihe, lage = strom[k]
            m = self.n_zub
            self.n_zub += 1
            self.zub[m] = [j, abholung, bay, reihe, lage, takt.jetzt, None, None, z, k]
            self.zug[z][1].append(m)
            takt.starte(self.zub_ablauf(j, m))

    def zub_ablauf(self, j, m):
        takt = self.takt
        eintrag = self.zub[m]
        abholung, bay, reihe, lage, z, k = eintrag[1:5] + eintrag[8:10]
        self.satz("zub_an", j, m, z, k, "abholung" if abholung else "anlieferung", bay, reihe, lage)
        yield self.landplaetze[j].anstellen(ZUB_OFFSET + m)
        eintrag[6] = takt.jetzt
        self.satz("zub_platz", j, m)
        ablauf = self.kran_bahn_abholung if abholung else self.kran_bahn_anlieferung
        auftrag = self.neuer_auftrag(ts_sim.Kranauftrag(takt, j, self.nb + 1, m, ablauf, self.darf_immer))
        yield auftrag.umgesetzt
        eintrag[7] = takt.jetzt
        self.landplaetze[j].raeumen()
        self.satz("bahn_weg", j, m)

    # ------------------------------------------------------------ Kranaufträge der Zubringer (Formeln wie die Landaufträge)

    def kran_bahn_abholung(self, j, auftrag, stand):
        takt, l = self.takt, self.land
        m = auftrag.k
        _, _, bay, reihe, lage = self.zub[m][:5]
        quelle = (bay, reihe)
        self.satz("bahn_a", j, m, *stand)
        teil1 = an.kran_fahrt(stand, quelle) + an.greifzeit(an.stapelhoehe(lage)) + an.kran_fahrt(quelle, l.zone)
        yield takt.nach(self.kranzeit(teil1), STAPELKRAN, j)
        self.satz("bahn_t1", j, m)
        teil2 = l.positionieren_ms + an.greifzeit(an.HOEHE_ATT)
        yield takt.nach(self.kranzeit(teil2), STAPELKRAN, j)
        self.satz("bahn_e", j, m)
        auftrag.umgesetzt.succeed()
        return l.zone

    def kran_bahn_anlieferung(self, j, auftrag, stand):
        takt, l = self.takt, self.land
        m = auftrag.k
        _, _, bay, reihe, lage = self.zub[m][:5]
        ziel = (bay, reihe)
        self.satz("bahn_a", j, m, *stand)
        teil1 = an.kran_fahrt(stand, l.zone) + l.positionieren_ms + an.greifzeit(an.HOEHE_ATT)
        yield takt.nach(self.kranzeit(teil1), STAPELKRAN, j)
        self.satz("bahn_t1", j, m)
        auftrag.umgesetzt.succeed()
        teil2 = an.kran_fahrt(l.zone, ziel) + an.greifzeit(an.stapelhoehe(lage))
        yield takt.nach(self.kranzeit(teil2), STAPELKRAN, j)
        self.satz("bahn_e", j, m)
        return ziel

    # ------------------------------------------------------------ Aufzeichnung der Kranaufträge (nur lesend; Art S, L oder B)

    def neuer_auftrag(self, auftrag):
        if self.log:
            innen = auftrag.ablauf
            art = "S" if auftrag.b < self.nb else "L" if auftrag.b == self.nb else "B"
            takt = self.takt

            def ablauf(j, a, stand, innen=innen, art=art):
                t0 = takt.jetzt
                neu = yield from innen(j, a, stand)
                self.kranlog[j].append((t0, takt.jetzt, art, a.schluessel.bereit, a.b, a.k, stand))
                return neu
            auftrag.ablauf = ablauf
        return ts_sim.Terminal.neuer_auftrag(self, auftrag)          # bewusst an der Landklasse vorbei (sie kennt nur zwei Klassen)

    def pruefe_endzustand(self):
        super().pruefe_endzustand()
        reste = {
            "Zubringer ohne Ende": any(e[7] is None for e in self.zub.values()),
            "Zug mit fehlenden Zubringern": any(len(zs) != self.bahn.container for _, zs in self.zug.values()),
        }
        schlecht = [name for name, rest in reste.items() if rest]
        if schlecht:
            raise Ablauffehler("Lauf fertig, aber übrig: " + ", ".join(schlecht))


def kopf_bahn(anlage, daten, land, bahn):
    k = tl.kopf_land(anlage, daten, land)
    if bahn.zuege:
        k["bahn"] = {"zuege_ms": [bahn.ankunft_ms(z) for z in range(len(bahn.zuege))], "container": bahn.container, "bloecke_je_zug": bahn.bloecke_je_zug,
                     "fahrt_ms": bahn.fahrt_ms, "spiel_ms": bahn.spiel_ms, "frist_ms": bahn.frist_ms, "schwelle_ms": bahn.schwelle_ms,
                     "regel": bahn.regel, "zub_offset": ZUB_OFFSET}
    return k


def laufe(anlage, seed, land=Land(), bahn=Bahn(), protokoll=False, daten=None, log=True):
    """Ein Lauf mit F1, der Regel Ä zwischen Schiff und Lkw und der Bahnregel ``bahn.regel``; Ergebnis wie ``ts_sim.laufe``, dazu das Terminal."""
    if daten is None:
        daten = an.zieh_daten(anlage, seed)
    verfahren = BahnVerfahren(bahn)
    verfahren.start(anlage)
    t = BahnTerminal(anlage, daten, verfahren, protokoll, land, bahn, seed, log)
    verklemmt, grund = t.laufe()
    erg = ts_sim.Ergebnis(anlage, seed, t.fertig, t.zuteilungen, t.kranstarts, t.eingelagert, t.takt.jetzt, verklemmt, grund,
                          kopf_bahn(anlage, daten, land, bahn) if protokoll else None, t.saetze)
    return erg, t
