"""Zeit und Gleichzeitigkeit (KERN.md, Abschnitt 9). **Das einzige Modul, das SimPy anfasst.**

Die Geräteabläufe in ``ts_sim.py`` bekommen von hier alles, was sie brauchen: ``jetzt``, ``ereignis()``, ``starte()``,
``nach()``, ``Plaetze`` und ``Schlange``. Die SimPy-Umgebung selbst benutzen sie nicht. Das ist Absicht: SimPys eigene
Dauern (``timeout``) und Warteschlangen (``Resource``, ``Store``) ordnen Gleichzeitiges anders, als Abschnitt 9 verlangt,
und der Fehler fiele kaum auf. ``tests/test_ts_takt.py`` hält diese Grenze fest.

Von SimPy werden nur Prozesse, Ereignisse und die Uhr verwendet.
"""

import heapq

import simpy

BRUECKE, FAHRZEUG, STAPELKRAN = 0, 1, 2          # Geräteklassen in der Reihenfolge von Abschnitt 9; neue hinten anfügen


class Ablauffehler(RuntimeError):
    """Ein Fehler im Modellcode (nicht im Planungsverfahren und nicht in den Eingaben)."""


class Takt:
    """Die Uhr und die Reihenfolge: Was innerhalb eines Zeitpunkts in welcher Folge geschieht, steht nur hier.

    Ablauf je Zeitpunkt: zuerst alle fälligen Dauern nach (Geräteklasse, Gerätenummer); dann a sofortige Übergänge,
    b neu fällig gewordene Dauern, c/d eine Entscheidung; von vorn, bis sich nichts mehr tut (e).
    """

    def __init__(self):
        self.umgebung = simpy.Environment()
        self.termine = []                        # Heap (Zeit, Geräteklasse, Gerätenummer, Ereignis)
        self.beschaeftigt = set()                # (Geräteklasse, Gerätenummer) mit laufender Dauer

    @property
    def jetzt(self):
        return self.umgebung.now

    def ereignis(self):
        return self.umgebung.event()

    def starte(self, ablauf):
        self.umgebung.process(ablauf)

    def nach(self, ticks, klasse, nr):
        """Ereignis, das nach ``ticks`` Millisekunden für dieses Gerät fällig wird. Ein Gerät tut nur eines zugleich."""
        if ticks.__class__ is not int or ticks < 0:
            raise Ablauffehler("Dauer muss eine ganze Zahl ab 0 sein, nicht %r" % (ticks,))
        geraet = (klasse, nr)
        if geraet in self.beschaeftigt:
            raise Ablauffehler("Gerät %r hat schon eine laufende Dauer" % (geraet,))
        self.beschaeftigt.add(geraet)
        ereignis = self.umgebung.event()
        heapq.heappush(self.termine, (self.umgebung.now + ticks, klasse, nr, ereignis))
        return ereignis

    def faellig(self):
        return bool(self.termine) and self.termine[0][0] == self.umgebung.now

    def ruhe(self):
        """Alle ausgelösten Ereignisse abarbeiten, bis jeder Prozess wieder wartet."""
        umgebung = self.umgebung
        while umgebung.peek() == umgebung.now:
            umgebung.step()

    def abarbeiten(self):
        """Alle fälligen Dauern, immer die kleinste zuerst; neu entstehende (Dauer 0) gehören dazu."""
        self.ruhe()
        while self.faellig():
            _, klasse, nr, ereignis = heapq.heappop(self.termine)
            self.beschaeftigt.discard((klasse, nr))
            ereignis.succeed()
            self.ruhe()

    def laufe(self, modell):
        """``modell`` liefert ``sofortige_uebergaenge()``, ``beginne()`` und ``zeitpunkt_erledigt()``."""
        umgebung = self.umgebung
        while True:
            self.abarbeiten()
            while True:
                if modell.sofortige_uebergaenge():                    # a
                    self.ruhe()
                elif self.faellig():                                  # b
                    self.abarbeiten()
                elif modell.beginne():                                # c, sonst d
                    self.ruhe()
                else:                                                 # e
                    break
            modell.zeitpunkt_erledigt()
            if not self.termine:
                return
            umgebung.timeout(self.termine[0][0] - umgebung.now)       # Uhr auf den nächsten Zeitpunkt stellen
            umgebung.step()


class Schlange:
    """Angestellte Fahrzeuge in der Folge (Ankunftszeit, Fahrzeugnummer). Bedient wird nur in den sofortigen Übergängen."""

    def __init__(self, takt):
        self.takt = takt
        self.wartende = []

    def anstellen(self, v):
        ereignis = self.takt.ereignis()
        heapq.heappush(self.wartende, (self.takt.jetzt, v, ereignis))
        return ereignis

    def naechster(self):
        return heapq.heappop(self.wartende)[2]


class Plaetze:
    """Spuren, Bodenplätze oder Übergabeplätze: wie viele frei sind und wer auf einen wartet."""

    def __init__(self, takt, anzahl):
        self.anzahl = anzahl
        self.frei = anzahl
        self.schlange = Schlange(takt)

    def anstellen(self, v):
        return self.schlange.anstellen(v)

    def belegen(self):
        """Sofort belegen; der Aufrufer weiß, dass ein Platz frei ist."""
        if self.frei <= 0:
            raise Ablauffehler("belegt, obwohl kein Platz frei ist")
        self.frei -= 1

    def raeumen(self):
        if self.frei >= self.anzahl:
            raise Ablauffehler("geräumt, obwohl kein Platz belegt ist")
        self.frei += 1

    def vergeben(self):
        geaendert = False
        while self.schlange.wartende and self.frei > 0:
            self.belegen()
            self.schlange.naechster().succeed()
            geaendert = True
        return geaendert
