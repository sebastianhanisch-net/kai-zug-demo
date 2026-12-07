"""Ereignisablauf des Terminalmodells (KERN.md, Abschnitte 4 bis 9): die Geräte und ihre Entscheidungen.

* ``ts_takt.py`` – Uhr, Reihenfolge innerhalb eines Zeitpunkts, Plätze und Warteschlangen. Nur dort wird SimPy benutzt.
* hier           – Brücke, Fahrzeug und Stapelkran als Abläufe je Betriebsart (Abschnitt 5), danach die sofortigen
                   Übergänge in Stufen (Abschnitt 9) und die Entscheidungen (Abschnitte 7 und 8).

Erweitern:

* Neuer Gerätetyp: eine Klasse hinten in ``ts_takt``, sein Ablauf (Dauern nur über ``takt.nach``) und, wenn er auf eine
  Bedingung wartet, eine Stufe in ``Terminal.stufen``.
* Neue Aufgabe für den Stapelkran: ein ``Kranauftrag`` mit eigenem ``ablauf`` und eigener Bedingung ``darf_beginnen``.
  Der Stapelkran selbst bleibt unverändert.
* Noch nicht vorbereitet: Löschen und Laden im selben Lauf (``self.laden`` gilt für den ganzen Lauf).
"""

import heapq
import pathlib
import sys
from dataclasses import dataclass

KERN_ORDNER = pathlib.Path(__file__).resolve().parent.parent / "kern"
if KERN_ORDNER.is_dir():                               # in der Quelle liegen die tk_-Module dort, in einer Demo daneben
    sys.path.insert(0, str(KERN_ORDNER))

import tk_anlage as an  # noqa: E402
import tk_protokoll as tp  # noqa: E402
import tk_regeln as rg  # noqa: E402
from ts_takt import BRUECKE, FAHRZEUG, STAPELKRAN, Ablauffehler, Plaetze, Schlange, Takt  # noqa: E402

ZONE = (0, 0)                                    # Übergabezone in Blockkoordinaten (bay, reihe)


class UnzulaessigeEntscheidung(ValueError):
    pass


@dataclass
class Ergebnis:
    anlage: object
    seed: int
    fertig: list
    zuteilungen: list
    kranstarts: list
    eingelagert: list
    ende: int
    verklemmt: bool
    grund: str | None
    kopf: dict | None
    saetze: list | None


class Halt:
    """Ein Fahrzeug in einer Spur: sein Container (beim Löschen erst bei der Übergabe) und das Ende der Übergabe."""

    def __init__(self, takt, v, k=None):
        self.v = v
        self.k = k
        self.uebergeben = takt.ereignis()


class Kranauftrag:
    """Ein Auftrag samt dem, was Fahrzeug und Stapelkran miteinander verabreden.

    ``ablauf(j, auftrag, stand)`` ist, was der Stapelkran dafür tut (liefert seinen neuen Standort);
    ``darf_beginnen(j, auftrag)`` sagt, ob er jetzt damit anfangen kann.
    """

    def __init__(self, takt, block, bruecke, container, ablauf, darf_beginnen, fahrzeug=None):
        self.schluessel = rg.Auftrag(takt.jetzt, bruecke, container)
        self.block, self.b, self.k = block, bruecke, container
        self.ablauf, self.darf_beginnen = ablauf, darf_beginnen
        self.fahrzeug = fahrzeug
        self.vorgemerkt = False                  # Laden, ATT: ein Übergabeplatz ist für das Fahrzeug reserviert
        self.auf_platz = takt.ereignis()         # ATT: das Fahrzeug steht auf einem Übergabeplatz (Laden)
        self.umgesetzt = takt.ereignis()         # ATT: aufgenommen (Löschen) bzw. abgesetzt (Laden)
        self.aufnahme = None                     # Laden, Rahmen/Boden: hierauf wartet das Fahrzeug am Block


# =================================================================== Terminal

class Terminal:
    def __init__(self, anlage, daten, verfahren, protokoll):
        a = self.a = anlage
        self.d = daten
        self.verfahren = verfahren
        takt = self.takt = Takt()
        nb, ny = a.n_bruecken, a.n_bloecke
        self.nb, self.nc = nb, a.n_container
        self.laden = a.laden
        self.spurbetrieb = a.bruecke_wie_att     # ATT und Rahmen: Spuren; Straddle: Bodenplätze
        self.att_block = a.block_wie_att         # nur ATT; Rahmen und Straddle legen am Block ab
        self.fahrzeiten = an.fahrzeiten(nb, ny, a.behinderung, a.fahrt_null)

        # Ausgaben
        self.fertig, self.zuteilungen, self.kranstarts, self.eingelagert = [], [], [], []
        self.saetze = [] if protokoll else None

        # Brücken
        self.brueckenplaetze = [Plaetze(takt, a.plaetze_bruecke) for _ in range(nb)]
        self.in_spur = [{} if self.laden else [] for _ in range(nb)]   # Laden: Container → Halt; Löschen: Heap
        self.am_boden = [set() for _ in range(nb)]               # Straddle: Container auf einem Bodenplatz
        self.unter_bruecke = [Schlange(takt) for _ in range(nb)]  # Straddle löschen: warten ohne Platz
        self.aufnahmen = [0] * nb                                # begonnene Aufnahmen (Straddle löschen)
        self.wartet = [None] * nb                                # (Ereignis, Container, Bedingung)
        self.warten_notiert = [False] * nb
        self.zugeteilt = [0] * nb
        self.uebernommen = [0] * nb
        self.erledigt = [0] * nb

        # Blöcke
        self.uebergabeplaetze = [Plaetze(takt, a.plaetze_block) for _ in range(ny)]
        self.liegt_am_block = [{} for _ in range(ny)]            # Laden, Rahmen/Boden: (b, k) → Auftrag
        self.auftraege = [{} for _ in range(ny)]                 # offene Aufträge: rg.Auftrag → Kranauftrag
        self.kran_frei = [None] * ny

        # Fahrzeuge
        self.ort = [nb + v % ny for v in range(a.n_fahrzeuge)]
        self.freie = {}                                          # v → (frei seit, Ereignis der Zuteilung)

        bruecke, fahrzeug = ((self.bruecke_laden, self.fahrzeug_laden) if self.laden
                             else (self.bruecke_loeschen, self.fahrzeug_loeschen))
        for b in range(nb):
            takt.starte(bruecke(b))
        for v in range(a.n_fahrzeuge):
            takt.starte(fahrzeug(v))
        for j in range(ny):
            takt.starte(self.stapelkran(j))
        # Reihenfolge innerhalb eines Durchgangs der sofortigen Übergänge (Abschnitt 9)
        self.stufen = (self.stufe_bloecke, self.stufe_vor_bruecken, self.stufe_wartende_bruecken, self.stufe_unter_bruecken)

    def satz(self, art, *felder):
        if self.saetze is not None:
            self.saetze.append((art, self.takt.jetzt) + felder)

    # ------------------------------------------------------------ Löschen (Abschnitt 5.1)

    def bruecke_loeschen(self, b):
        a, takt, d = self.a, self.takt, self.d
        for k in range(self.nc):
            # 1. Schiffsseite
            self.satz("schiff_a", b, k)
            yield takt.nach(d.schiff_ms[b][k], BRUECKE, b)
            self.satz("schiff_e", b, k, d.stillstand_ms[b][k])

            # 2. Übergabe
            if self.spurbetrieb:             # braucht ein wartendes Fahrzeug in einer Spur
                yield self.warte_auf_uebergabe(b, k, lambda: self.in_spur[b])
                halt = heapq.heappop(self.in_spur[b])[2]
                halt.k, v = k, halt.v
            else:                            # braucht einen freien Bodenplatz, belegt ab Beginn
                yield self.warte_auf_uebergabe(b, k, lambda: self.brueckenplaetze[b].frei > 0)
                self.brueckenplaetze[b].belegen()
                v = None
                self.satz("boden_ein", b, k)
            self.satz("ueb_a", b, k, v)
            yield takt.nach(a.uebergabe_ms, BRUECKE, b)
            self.satz("ueb_e", b, k, v)
            self.container_fertig(b, k)
            if self.spurbetrieb:
                self.erledigt[b] += 1
                halt.uebergeben.succeed()
            else:
                self.am_boden[b].add(k)

    def fahrzeug_loeschen(self, v):
        a, d = self.a, self.d
        while True:
            b = yield self.warte_auf_zuteilung(v)
            yield from self.fahren(v, b, beladen=False)

            # 2./3. an der Brücke
            if self.spurbetrieb:
                ankunft = self.takt.jetzt
                yield self.brueckenplaetze[b].anstellen(v)
                self.satz("spur_ein", b, v)
                halt = Halt(self.takt, v)
                heapq.heappush(self.in_spur[b], (ankunft, v, halt))
                yield halt.uebergeben
                k = halt.k
                self.brueckenplaetze[b].raeumen()
                self.satz("spur_aus", b, v)
            else:
                k = yield self.unter_bruecke[b].anstellen(v)
                yield from self.heben(v, b, k, "aufnehmen", a.fz_aufnehmen_ms)
                self.brueckenplaetze[b].raeumen()
                self.satz("boden_aus", b, k)
                self.erledigt[b] += 1
            j = d.block[b][k]
            yield from self.fahren(v, self.nb + j, beladen=True)

            # 4. am Block
            yield self.uebergabeplaetze[j].anstellen(v)
            if self.att_block:               # bleibt stehen, bis der Stapelkran aufgenommen hat
                self.satz("block_an", j, v)
                auftrag = self.neuer_auftrag(Kranauftrag(self.takt, j, b, k, self.kran_einlagern, self.darf_immer, fahrzeug=v))
                yield auftrag.umgesetzt
                self.uebergabeplaetze[j].raeumen()
                self.satz("block_ab", j, v)
            else:                            # setzt selbst ab, dann erst entsteht der Auftrag
                self.satz("platz_ein", j, b, k)
                yield from self.heben(v, b, k, "absetzen", a.fz_absetzen_ms)
                self.neuer_auftrag(Kranauftrag(self.takt, j, b, k, self.kran_einlagern, self.darf_immer))
            self.satz("frei", v)

    def kran_einlagern(self, j, auftrag, stand):
        """Stapelkran beim Löschen: von der Übergabezone in den Stapel. Liefert den neuen Standort."""
        a, takt, d = self.a, self.takt, self.d
        b, k = auftrag.b, auftrag.k
        ziel = (d.bay[b][k], d.reihe[b][k])
        self.satz("kran_a", j, b, k, *stand)

        # 5. Teil 1: zur Übergabezone, (positionieren,) greifen
        teil1 = an.kran_fahrt(stand, ZONE) + (a.positionieren_ms if self.att_block else 0) \
            + an.greifzeit(an.HOEHE_ATT if self.att_block else an.HOEHE_BODEN)
        yield takt.nach(self.kranzeit(teil1), STAPELKRAN, j)
        self.satz("kran_auf", j, b, k)
        if self.att_block:
            auftrag.umgesetzt.succeed()              # Platz und ATT werden frei
        else:
            self.uebergabeplaetze[j].raeumen()
            self.satz("platz_aus", j, b, k)

        # 5. Teil 2: zum Stapelplatz, greifen
        teil2 = an.kran_fahrt(ZONE, ziel) + an.greifzeit(an.stapelhoehe(d.lage[b][k]))
        yield takt.nach(self.kranzeit(teil2), STAPELKRAN, j)
        self.satz("kran_e", j, b, k)
        self.eingelagert.append((self.takt.jetzt, j, b, k))
        return ziel

    # ------------------------------------------------------------ Laden (Abschnitt 5.2)

    def bruecke_laden(self, b):
        a, takt, d = self.a, self.takt, self.d
        for k in range(self.nc):
            # 5./6. Übergabe des nächsten Containers
            if self.spurbetrieb:             # in einer Spur steht das Fahrzeug mit Container k
                yield self.warte_auf_uebergabe(b, k, lambda: k in self.in_spur[b])
                halt = self.in_spur[b].pop(k)
                v = halt.v
            else:                            # Container k liegt unter der Brücke
                yield self.warte_auf_uebergabe(b, k, lambda: k in self.am_boden[b])
                self.am_boden[b].remove(k)
                v = None
            self.satz("ueb_a", b, k, v)
            yield takt.nach(a.uebergabe_ms, BRUECKE, b)
            self.satz("ueb_e", b, k, v)

            # 7. übernommen, dann Schiffsseite
            self.uebernommen[b] += 1
            self.erledigt[b] += 1
            if self.spurbetrieb:
                halt.uebergeben.succeed()
            else:                            # der Bodenplatz bleibt bis zum Ende der Übergabe belegt
                self.brueckenplaetze[b].raeumen()
                self.satz("boden_aus", b, k)
            self.satz("schiff_a", b, k)
            yield takt.nach(d.schiff_ms[b][k], BRUECKE, b)
            self.satz("schiff_e", b, k, d.stillstand_ms[b][k])
            self.container_fertig(b, k)

    def fahrzeug_laden(self, v):
        a = self.a
        while True:
            # 1. Zuteilung (der Kranauftrag ist dabei schon entstanden), leer zum Block
            auftrag = yield self.warte_auf_zuteilung(v)
            j, b, k = auftrag.block, auftrag.b, auftrag.k
            yield from self.fahren(v, self.nb + j, beladen=False)

            # 3./4. am Block
            if self.att_block:               # auf den vorgemerkten Platz, sonst anstellen
                if not auftrag.vorgemerkt:
                    yield self.uebergabeplaetze[j].anstellen(v)
                self.satz("block_an", j, v)
                auftrag.auf_platz.succeed()
                yield auftrag.umgesetzt                  # der Stapelkran hat abgesetzt
                self.uebergabeplaetze[j].raeumen()
                self.satz("block_ab", j, v)
            else:                            # warten, ohne Platz, bis der eigene Container liegt
                auftrag.aufnahme = self.takt.ereignis()
                yield auftrag.aufnahme
                yield from self.heben(v, b, k, "aufnehmen", a.fz_aufnehmen_ms)
                self.uebergabeplaetze[j].raeumen()
                self.satz("platz_aus", j, b, k)
            yield from self.fahren(v, b, beladen=True)

            # 5./6. an der Brücke
            yield self.brueckenplaetze[b].anstellen(v)
            if self.spurbetrieb:             # in der Spur bis zum Ende der Übergabe
                self.satz("spur_ein", b, v)
                halt = Halt(self.takt, v, k)
                self.in_spur[b][k] = halt
                yield halt.uebergeben
                self.brueckenplaetze[b].raeumen()
                self.satz("spur_aus", b, v)
            else:                            # selbst absetzen; den Platz räumt die Brücke
                self.satz("boden_ein", b, k)
                yield from self.heben(v, b, k, "absetzen", a.fz_absetzen_ms)
                self.am_boden[b].add(k)
            self.satz("frei", v)

    def kran_auslagern(self, j, auftrag, stand):
        """Stapelkran beim Laden: aus dem Stapel zur Übergabezone. Liefert den neuen Standort."""
        a, takt, d = self.a, self.takt, self.d
        b, k = auftrag.b, auftrag.k
        quelle = (d.bay[b][k], d.reihe[b][k])
        self.satz("kran_a", j, b, k, *stand)
        if self.att_block and a.reservierung and not auftrag.auf_platz.triggered:     # Abschnitt 8
            self.uebergabeplaetze[j].belegen()
            auftrag.vorgemerkt = True
            self.satz("vormerk", j, auftrag.fahrzeug)

        # 2. Teil 1: zum Stapelplatz, greifen, zur Übergabezone
        teil1 = an.kran_fahrt(stand, quelle) + an.greifzeit(an.stapelhoehe(d.lage[b][k])) + an.kran_fahrt(quelle, ZONE)
        yield takt.nach(self.kranzeit(teil1), STAPELKRAN, j)
        self.satz("kran_zone", j, b, k)

        # 3./4. absetzen
        if self.att_block:               # erst wenn das ATT auf einem Platz steht
            yield auftrag.auf_platz
            absetzen = a.positionieren_ms + an.greifzeit(an.HOEHE_ATT)
        else:                            # Übergabeplatz ab jetzt belegt
            self.uebergabeplaetze[j].belegen()
            self.satz("platz_ein", j, b, k)
            absetzen = an.greifzeit(an.HOEHE_BODEN)
        self.satz("kran_setz", j, b, k)
        yield takt.nach(self.kranzeit(absetzen), STAPELKRAN, j)
        self.satz("kran_e", j, b, k)
        if self.att_block:
            auftrag.umgesetzt.succeed()
        else:
            self.liegt_am_block[j][(b, k)] = auftrag
        return ZONE

    # ------------------------------------------------------------ Stapelkran, für beide Betriebsarten

    def stapelkran(self, j):
        """Auf einen Auftrag warten, ihn ausführen, von vorn. Was dabei geschieht, bringt der Auftrag mit."""
        stand = ZONE
        while True:
            auftrag = yield self.warte_auf_auftrag(j)
            stand = yield from auftrag.ablauf(j, auftrag, stand)

    def darf_immer(self, j, auftrag):
        return True

    def darf_auslagern(self, j, auftrag):
        """Abschnitt 8: Ist ein Übergabeplatz frei, oder braucht der Auftrag keinen neuen (sein ATT steht schon dort)?"""
        braucht_platz = not self.att_block or self.a.reservierung
        return not braucht_platz or self.uebergabeplaetze[j].frei > 0 or auftrag.auf_platz.triggered

    # ------------------------------------------------------------ Bausteine der Prozesse

    def fahren(self, v, ziel, beladen):
        self.satz("fahrt", v, self.ort[v], ziel, beladen)
        yield self.takt.nach(self.fahrzeiten[self.ort[v]][ziel], FAHRZEUG, v)
        self.ort[v] = ziel
        self.satz("ankunft", v, ziel)

    def heben(self, v, b, k, was, ticks):
        """Das Fahrzeug nimmt selbst auf oder setzt selbst ab (Rahmen, Straddle)."""
        ort = self.ort[v]
        self.satz("fz_a", v, ort, b, k, was)
        yield self.takt.nach(ticks, FAHRZEUG, v)
        self.satz("fz_e", v, ort, b, k, was)

    def kranzeit(self, ticks):
        return 0 if self.a.kranzeit_null else ticks

    def container_fertig(self, b, k):
        self.fertig.append((self.takt.jetzt, b, k))
        self.satz("fertig", b, k)

    def neuer_auftrag(self, auftrag):
        self.auftraege[auftrag.block][auftrag.schluessel] = auftrag
        return auftrag

    def warte_auf_uebergabe(self, b, k, moeglich):
        """Die Brücke wartet; geweckt wird sie in den sofortigen Übergängen, sobald ``moeglich()`` gilt."""
        ereignis = self.takt.ereignis()
        self.wartet[b] = (ereignis, k, moeglich)
        self.warten_notiert[b] = False
        return ereignis

    def warte_auf_zuteilung(self, v):
        ereignis = self.takt.ereignis()
        self.freie[v] = (self.takt.jetzt, ereignis)
        return ereignis

    def warte_auf_auftrag(self, j):
        self.kran_frei[j] = self.takt.ereignis()
        return self.kran_frei[j]

    # ------------------------------------------------------------ sofortige Übergänge (Abschnitt 9, ein Durchgang)

    def sofortige_uebergaenge(self):
        """Ein Durchgang durch alle Stufen in fester Folge. True, wenn dabei etwas ausgelöst wurde."""
        geaendert = False
        for stufe in self.stufen:
            if stufe():
                geaendert = True
        return geaendert

    def stufe_bloecke(self):
        """Je Block: Angestellte bekommen freie Übergabeplätze; wartende Fahrzeuge nehmen ihren Container auf."""
        geaendert = False
        for plaetze, liegende in zip(self.uebergabeplaetze, self.liegt_am_block):
            if plaetze.schlange.wartende and plaetze.vergeben():
                geaendert = True
            if liegende:                                        # Rahmen/Boden beim Laden
                for schluessel in sorted(liegende):
                    auftrag = liegende[schluessel]
                    if auftrag.aufnahme is not None:            # sein Fahrzeug wartet dort
                        del liegende[schluessel]
                        auftrag.aufnahme.succeed()
                        geaendert = True
        return geaendert

    def stufe_vor_bruecken(self):
        """Angestellte vor den Brücken bekommen eine Spur bzw. einen Bodenplatz zum Absetzen."""
        geaendert = False
        for plaetze in self.brueckenplaetze:
            if plaetze.schlange.wartende and plaetze.vergeben():
                geaendert = True
        return geaendert

    def stufe_wartende_bruecken(self):
        """Wartende Brücken beginnen, sobald ihre Bedingung gilt."""
        geaendert = False
        for b, wartend in enumerate(self.wartet):
            if wartend is not None and wartend[2]():
                self.wartet[b] = None
                wartend[0].succeed()
                geaendert = True
        return geaendert

    def stufe_unter_bruecken(self):
        """Straddle beim Löschen: Aufnahme in der Folge der Containernummern."""
        geaendert = False
        for b, schlange in enumerate(self.unter_bruecke):
            while schlange.wartende and self.aufnahmen[b] in self.am_boden[b]:
                k = self.aufnahmen[b]
                self.aufnahmen[b] += 1
                self.am_boden[b].remove(k)
                schlange.naechster().succeed(k)
                geaendert = True
        return geaendert

    def zeitpunkt_erledigt(self):
        """Nur Protokoll: wer jetzt noch auf die Übergabe wartet, wartet wirklich."""
        if self.saetze is None:
            return
        grund = "container" if self.laden else "fahrzeug" if self.spurbetrieb else "platz"
        for b, wartend in enumerate(self.wartet):
            if wartend is not None and not self.warten_notiert[b]:
                self.warten_notiert[b] = True
                self.satz("warten_a", b, wartend[1], grund)

    # ------------------------------------------------------------ Entscheidungen (Abschnitte 7 und 8)

    def naechster_block(self, b):
        return self.d.block[b][self.zugeteilt[b]]

    def zulaessig(self, b):
        n = self.zugeteilt[b]
        if n >= self.nc:
            return False
        return not self.laden or self.a.fenster is None or n < self.uebernommen[b] + self.a.fenster

    def lage(self):
        freie = tuple(rg.FreiesFahrzeug(v, self.freie[v][0], self.ort[v]) for v in sorted(self.freie))
        bruecken = []
        for b in range(self.nb):
            offen = self.zulaessig(b)
            ziel = None
            if offen:
                ziel = self.nb + self.naechster_block(b) if self.laden else b
            bruecken.append(rg.BrueckenLage(b, self.zugeteilt[b] - self.erledigt[b], offen, ziel))
        return rg.Lage(self.takt.jetzt, freie, tuple(bruecken), self.fahrzeiten)

    def waehlbar(self, j):
        return tuple(sorted(s for s, auftrag in self.auftraege[j].items() if auftrag.darf_beginnen(j, auftrag)))

    def kranbeginn(self):
        """Genau ein Stapelkran beginnt (kleinste Blocknummer). False, wenn keiner."""
        for j, ereignis in enumerate(self.kran_frei):
            if ereignis is None or not self.auftraege[j]:
                continue
            waehlbar = self.waehlbar(j)
            if not waehlbar:
                continue
            if len(waehlbar) == 1:
                wahl = waehlbar[0]
            else:
                wahl = self.verfahren.kran(self.lage(), j, waehlbar)
                if wahl is None:
                    continue
                if wahl not in waehlbar:
                    raise UnzulaessigeEntscheidung("Kran %d: Auftrag %r nicht wählbar" % (j, wahl))
            auftrag = self.auftraege[j].pop(wahl)
            self.kran_frei[j] = None
            self.kranstarts.append((self.takt.jetzt, j, auftrag.b, auftrag.k))
            ereignis.succeed(auftrag)
            return True
        return False

    def beginne(self):
        """Schritt c, sonst d: genau ein Kranbeginn oder genau eine Zuteilung."""
        return self.kranbeginn() or self.zuteilung()

    def entscheidung_moeglich(self):
        return bool(self.freie) and any(self.zulaessig(b) for b in range(self.nb))

    def zuteilung(self):
        """Genau eine Zuteilung eines freien Fahrzeugs zu einer Brücke. False, wenn keine."""
        if not self.entscheidung_moeglich():
            return False
        wahl = self.verfahren.fahrzeug(self.lage())
        if wahl is None:
            return False
        v, b = wahl
        if v not in self.freie or not 0 <= b < self.nb or not self.zulaessig(b):
            raise UnzulaessigeEntscheidung("Zuteilung Fahrzeug %r an Brücke %r bei t=%d" % (v, b, self.takt.jetzt))
        ereignis = self.freie.pop(v)[1]
        self.zuteilungen.append((self.takt.jetzt, v, b))
        if self.laden:                       # Container steht fest, der Kranauftrag entsteht gleichzeitig
            k, j = self.zugeteilt[b], self.naechster_block(b)
            self.satz("zuteilung", v, b, k)
            ereignis.succeed(self.neuer_auftrag(
                Kranauftrag(self.takt, j, b, k, self.kran_auslagern, self.darf_auslagern, fahrzeug=v)))
        else:
            self.satz("zuteilung", v, b, None)
            ereignis.succeed(b)
        self.zugeteilt[b] += 1
        return True

    # ------------------------------------------------------------ Lauf (Abschnitt 10)

    def laufe(self):
        self.takt.laufe(self)
        soll = self.nb * self.nc
        verklemmt = len(self.fertig) < soll or (not self.laden and len(self.eingelagert) < soll)
        grund = None
        if verklemmt:                        # hätte noch etwas beginnen können, lag es am Verfahren
            offen = self.entscheidung_moeglich() or any(
                e is not None and self.waehlbar(j) for j, e in enumerate(self.kran_frei))
            grund = "verfahren" if offen else "physisch"
        else:
            self.pruefe_endzustand()
        return verklemmt, grund

    def pruefe_endzustand(self):
        """Nach einem vollständigen Lauf darf nirgends etwas liegen, stehen oder warten."""
        plaetze = self.brueckenplaetze + self.uebergabeplaetze
        reste = {
            "belegte Plätze": any(p.frei != p.anzahl for p in plaetze),
            "angestellte Fahrzeuge": any(p.schlange.wartende for p in plaetze) or any(s.wartende for s in self.unter_bruecke),
            "Fahrzeuge in Spuren": any(self.in_spur),
            "Container unter Brücken": any(self.am_boden),
            "Container am Block": any(self.liegt_am_block),
            "offene Kranaufträge": any(self.auftraege),
            "laufende Dauern": bool(self.takt.termine),
            "doppelt fertige Container": len(self.fertig) != len(set((b, k) for _, b, k in self.fertig)),
        }
        schlecht = [name for name, rest in reste.items() if rest]
        if schlecht:
            raise Ablauffehler("Lauf fertig, aber übrig: " + ", ".join(schlecht))


def laufe(anlage, seed, verfahren=None, protokoll=False, daten=None):
    """Ein Lauf; Schnittstelle und Ergebnisfelder wie beim bisherigen Kern."""
    if daten is None:
        daten = an.zieh_daten(anlage, seed)
    if verfahren is None:
        verfahren = rg.Einfach()
    verfahren.start(anlage)
    t = Terminal(anlage, daten, verfahren, protokoll)
    verklemmt, grund = t.laufe()
    return Ergebnis(anlage, seed, t.fertig, t.zuteilungen, t.kranstarts, t.eingelagert, t.takt.jetzt, verklemmt, grund,
                    tp.kopf(anlage, daten) if protokoll else None, t.saetze)
