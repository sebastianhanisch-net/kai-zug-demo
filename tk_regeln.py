"""Planungsverfahren: Schnittstelle (vorläufig) und die Regeln F1 und K1 (KERN.md, Abschnitt 7).

Ein Verfahren bekommt nur die sichtbare Lage. Die Lage enthält keinen Verweis auf die vorab gezogenen Dauern.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class FreiesFahrzeug:
    nr: int
    frei_seit: int
    ort: int


@dataclass(frozen=True)
class BrueckenLage:
    nr: int
    unterwegs: int
    zulaessig: bool
    ziel_ort: int | None      # wohin die nächste Zuteilung zuerst fährt; None, wenn nichts zulässig ist


@dataclass(frozen=True)
class Lage:
    zeit: int
    freie: tuple
    bruecken: tuple
    fahrzeiten: tuple         # Matrix Ort × Ort in Ticks

    def leerfahrt(self, fahrzeug: FreiesFahrzeug, bruecke: BrueckenLage) -> int:
        return self.fahrzeiten[fahrzeug.ort][bruecke.ziel_ort]


@dataclass(frozen=True, order=True)
class Auftrag:
    """Offener Auftrag eines Stapelkrans. Beim Löschen steht der Container fest, sobald der Auftrag entsteht."""

    bereit: int
    bruecke: int
    container: int


class Planungsverfahren:
    """Vorläufige Schnittstelle. `fahrzeug` gibt (Fahrzeugnummer, Brückennummer) oder None zurück, `kran` einen Auftrag oder None."""

    name = "eigenes Verfahren"

    def start(self, anlage):
        """Einmal vor dem Lauf."""

    def fahrzeug(self, lage: Lage):
        return None

    def kran(self, lage: Lage, block: int, waehlbar: tuple):
        return None


def f1(lage: Lage):
    """Längst freies Fahrzeug; Brücke mit den wenigsten Containern unterwegs, dann kürzere Leerfahrt, dann kleinere Nummer."""
    offen = [b for b in lage.bruecken if b.zulaessig]
    if not lage.freie or not offen:
        return None
    fz = min(lage.freie, key=lambda f: (f.frei_seit, f.nr))
    ziel = min(offen, key=lambda b: (b.unterwegs, lage.leerfahrt(fz, b), b.nr))
    return fz.nr, ziel.nr


def k1(waehlbar: tuple) -> Auftrag:
    """Wer am längsten wartet."""
    return min(waehlbar)


class Einfach(Planungsverfahren):
    name = "F1 + K1"

    def fahrzeug(self, lage):
        return f1(lage)

    def kran(self, lage, block, waehlbar):
        return k1(waehlbar)
