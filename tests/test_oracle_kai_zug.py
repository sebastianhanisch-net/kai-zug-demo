"""Orakel: Zubringerzeiten, Zugdauer und die Reihenfolge der Klassen am Stapelkran auf einem zweiten Rechenweg.

Alles hier ist aus BAHN.md neu hingeschrieben und liest aus der Demo nur, was geprüft werden soll: die Eingaben (Zugzeiten, Fahrt, Spiel, Frist, Reserve) stehen hier als eigene Zahlen, die Zeiten werden
mit eigener Rundung gerechnet, die Zugdauer kommt aus den Sätzen des Ablaufprotokolls (Ankunft des Zuges, Abfahrt des letzten Zubringers), und die Wahl des Krans bei jeder Entscheidung
(Sätze `land_wahl` und `bahn_wahl`) wird mit einer eigenen Fassung der Regeln B0 bis B3 nachgerechnet (kleinster Schlüssel (bereit, Brücke, Container) je Klasse, Ä zwischen Schiff und Lkw).
Dazu Gegenproben: Wird der Baustein absichtlich falsch gemacht (eine Millisekunde zu viel Spiel, B2 handelt wie B0, B3 ohne Dringlichkeit), muss dieser Orakeltest anschlagen.
"""

import dataclasses
import math

import pytest

import tk_anlage as an
import ts_bahn as vb
import zug_constants as C
import zug_evaluation as ev

# ------------------------------------------------------------------ eigene Eingaben und Formeln (BAHN.md)

ZUEGE_H = (2.0, 6.0, 10.0)
FAHRT_MIN, FRIST_H, RESERVE_MIN = 4.0, 3.0, 90.0
CONTAINER, BLOECKE_JE_ZUG, N_BLOECKE = 54, 2, 6


def ms(sekunden):
    """Ganze Millisekunden, kaufmännisch gerundet."""
    return int(math.floor(sekunden * 1000.0 + 0.5))


def ankunft(z):
    return ms(ZUEGE_H[z] * 3600.0)


def zubringer_an(z, k, spiel_s=120.0):
    """Zubringer k des Zuges z kommt Fahrt + k · Spiel nach dem Zug."""
    return ankunft(z) + ms(FAHRT_MIN * 60.0) + k * ms(spiel_s)


def block(z, k):
    return (z * BLOECKE_JE_ZUG + k % BLOECKE_JE_ZUG) % N_BLOECKE


def untergrenze_ms(spiel_s=120.0):
    """Der letzte Zubringer kommt Fahrt + (n − 1) · Spiel nach dem Zug; früher kann der Zug nicht fertig sein."""
    return ms(FAHRT_MIN * 60.0) + (CONTAINER - 1) * ms(spiel_s)


def schluessel(x):
    """Auftragsschlüssel (art, bereit, brücke, container) → Reihenfolge innerhalb einer Klasse und über Klassen."""
    return (x[1], x[2], x[3])


def test_zeiten_von_hand():
    assert ankunft(0) == 7_200_000 and zubringer_an(0, 0) == 7_440_000 and zubringer_an(0, 53) == 7_440_000 + 53 * 120_000 == 13_800_000
    assert zubringer_an(2, 1, 240.0) == 36_000_000 + 240_000 + 240_000
    assert [untergrenze_ms(s) // 60_000 for s in (60.0, 120.0, 240.0)] == [57, 110, 216]               # Minuten
    assert [block(0, k) for k in range(4)] == [0, 1, 0, 1] and [block(1, k) for k in range(4)] == [2, 3, 2, 3] and [block(2, k) for k in range(2)] == [4, 5]
    assert block(3, 0) == 0                                                                           # (3 · 2) mod 6: ein vierter Zug fiele wieder auf die Blöcke 0 und 1


def test_konstanten_der_demo_gleich_den_eigenen_eingaben():
    assert (C.ZUEGE, C.FAHRT_MIN, C.FRIST_STANDARD_H, C.RESERVE_MIN, C.ZUG_CONTAINER, C.ZUG_BLOECKE, C.N_BLOECKE) == (ZUEGE_H, FAHRT_MIN, FRIST_H, RESERVE_MIN, CONTAINER, BLOECKE_JE_ZUG, N_BLOECKE)


# ------------------------------------------------------------------ der zweite Rechenweg am Protokoll

def befunde(saetze, regel, spiel_s=120.0, frist_h=FRIST_H):
    """Geht das Protokoll Satz für Satz durch und meldet jede Abweichung von BAHN.md. Liefert (Funde, Zähler, Zugdauern in ms); leere Funde: alles stimmt."""
    funde = []
    schwelle = ms(frist_h * 3600.0) - ms(RESERVE_MIN * 60.0)
    zug_zeit, zug_von, ende_zubringer, zub_zahl = {}, {}, {}, {}
    platz_l, platz_z = {}, {}
    erwartet = {}
    gezaehlt = {"bahn_wahl": 0, "land_wahl": 0, "bahn_gewaehlt": 0, "schiff_gewaehlt_trotz_bahn": 0, "dringend": 0}

    def fund(*x):
        funde.append(x)

    for s in saetze:
        art, t, f = s[0], s[1], s[2:]
        if art == "zug_an":
            z, n = f
            zug_zeit[z] = t
            if t != ankunft(z) or n != CONTAINER:
                fund("Ankunft oder Größe des Zuges", t, s)
        elif art == "zub_an":
            j, m, z, k, _, bay, reihe, lage = f
            zug_von[m], zub_zahl[z] = z, zub_zahl.get(z, 0) + 1
            if t != zubringer_an(z, k, spiel_s):
                fund("Ankunft des Zubringers", t, s, zubringer_an(z, k, spiel_s))
            if j != block(z, k):
                fund("Block des Zubringers", t, s, block(z, k))
            if not (1 <= bay <= an.N_BAY and 0 <= reihe < an.N_REIHE and 1 <= lage <= an.N_LAGE):
                fund("Ort des Containers außerhalb des Blocks", t, s)
        elif art == "bahn_weg":
            _, m = f
            ende_zubringer[zug_von[m]] = max(ende_zubringer.get(zug_von[m], 0), t)
        elif art == "lkw_platz":
            platz_l[f[1]] = t
        elif art == "zub_platz":
            platz_z[f[1]] = t
        elif art in ("land_wahl", "bahn_wahl"):
            j, wahl, wahlbar = f
            gezaehlt[art] += 1
            if list(wahlbar) != sorted(wahlbar, key=schluessel) or wahl not in wahlbar:
                fund("Wählbare nicht sortiert oder Wahl nicht darunter", t, s)
                continue
            s_, l_, b_ = ([x for x in wahlbar if x[0] == c] for c in "SLB")
            if art == "land_wahl":                                                                 # Ä: zwischen Schiff und Lkw der kleinste Schlüssel
                if b_ or not s_ or not l_ or wahl != min(wahlbar, key=schluessel):
                    fund("land_wahl nicht nach Regel Ä", t, s)
            else:
                if not b_ or not (s_ or l_):
                    fund("bahn_wahl ohne Bahnauftrag oder ohne anderen Auftrag", t, s)
                    continue
                r = regel
                if r == "B3":
                    dringend = any(t - zug_zeit[zug_von[x[3]]] > schwelle for x in b_)
                    gezaehlt["dringend"] += dringend
                    r = "B2" if dringend else "B1"
                soll = min(wahlbar, key=schluessel) if r == "B0" else min(b_, key=schluessel) if r == "B2" else min(s_ + l_, key=schluessel) if s_ else min(l_ + b_, key=schluessel)
                if wahl != soll:
                    fund("Regel %s verletzt" % regel, t, s, soll)
                gezaehlt["bahn_gewaehlt"] += wahl[0] == "B"
                gezaehlt["schiff_gewaehlt_trotz_bahn"] += wahl[0] == "S"
            for x in wahlbar:
                if x[0] == "L" and x[1] != platz_l.get(x[3]):
                    fund("Lkw: bereit ist nicht die Zeit der Platzvergabe", t, s)
                if x[0] == "B" and x[1] != platz_z.get(x[3]):
                    fund("Zubringer: bereit ist nicht die Zeit der Platzvergabe", t, s)
            erwartet[j] = wahl
        elif art in ("kran_a", "land_a", "bahn_a"):
            j = f[0]
            if j in erwartet:                                                                      # die Wahl ist der nächste Kranbeginn dieses Blocks
                w = erwartet.pop(j)
                gleich = (art == "kran_a" and w[0] == "S" and f[1:3] == (w[2], w[3])) or (art == "land_a" and w[0] == "L" and f[1] == w[3]) or (art == "bahn_a" and w[0] == "B" and f[1] == w[3])
                if not gleich:
                    fund("gewählter Auftrag ist nicht der, der beginnt", t, s)
    for z, t_ende in ende_zubringer.items():
        if zub_zahl[z] != CONTAINER:
            fund("Zahl der Zubringer", z, zub_zahl[z])
        if t_ende - zug_zeit[z] < untergrenze_ms(spiel_s):
            fund("Zugdauer unter der Untergrenze", z, t_ende - zug_zeit[z])
    return funde, gezaehlt, {z: ende_zubringer[z] - zug_zeit[z] for z in ende_zubringer}


def _lauf(regel, betrieb="laden", bauart=an.RAHMEN, fz=6, seed=8000, spiel_s=120.0, frist_min=180.0, lkw=True):
    return ev.einzellauf(ev.anlage(bauart, fz, betrieb), ev.land(betrieb, lkw), ev.bahn(regel, spiel_s, frist_min), seed)


@pytest.mark.parametrize("regel", C.REGELN)
@pytest.mark.parametrize("bauart", C.BAUARTEN)
@pytest.mark.parametrize("betrieb", C.BETRIEBE)
def test_zeiten_regeln_und_zugdauer_am_protokoll(betrieb, bauart, regel):
    lauf = _lauf(regel, betrieb, bauart)
    funde, zaehler, dauern = befunde(lauf.saetze, regel)
    assert funde == [] and len(dauern) == 3
    assert sorted(d / 60_000 for d in dauern.values()) == pytest.approx(sorted(x[1] for x in lauf.zuege))        # die Zugdauern der Demo sind die der Sätze
    assert zaehler["bahn_wahl"] > 0                                                                  # die Probe ist nicht leer: es gibt Entscheidungen zwischen Bahn und anderen Aufträgen


@pytest.mark.parametrize("spiel_s", [60.0, 240.0])
def test_andere_takte(spiel_s):
    frist = C.frist_passend_min(int(spiel_s))
    lauf = _lauf("B2", spiel_s=spiel_s, frist_min=frist)
    funde, _, dauern = befunde(lauf.saetze, "B2", spiel_s, frist / 60.0)
    assert funde == [] and min(dauern.values()) >= untergrenze_ms(spiel_s)


def test_regeln_wirken_so_wie_sie_heissen():
    """B2 nimmt bei jeder Wahl mit Bahnauftrag die Bahn; B1 nimmt auch Schiffsaufträge vor der Bahn; B3 wird erst ab dem Alter Frist − Reserve zu B2."""
    funde, zaehler, _ = befunde(_lauf("B2").saetze, "B2")
    assert funde == [] and zaehler["schiff_gewaehlt_trotz_bahn"] == 0 and zaehler["bahn_gewaehlt"] == zaehler["bahn_wahl"] > 0
    funde, zaehler, _ = befunde(_lauf("B1").saetze, "B1")
    assert funde == [] and zaehler["schiff_gewaehlt_trotz_bahn"] > 0
    funde, zaehler, _ = befunde(_lauf("B3").saetze, "B3")
    assert funde == [] and zaehler["dringend"] > 0 and zaehler["schiff_gewaehlt_trotz_bahn"] > 0               # beide Zweige kommen vor


def test_ohne_zug_gibt_es_keine_bahnsaetze():
    lauf = _lauf(C.KEIN_ZUG)
    assert not any(s[0] in ("zug_an", "zub_an", "zub_platz", "bahn_a", "bahn_t1", "bahn_e", "bahn_weg", "bahn_wahl") for s in lauf.saetze)
    assert any(s[0] == "lkw_an" for s in lauf.saetze)


# ------------------------------------------------------------------ Gegenproben: ein absichtlich falscher Baustein muss auffallen

def test_gegenprobe_kein_fund_beim_unveraenderten_baustein():
    for regel in C.REGELN:
        assert befunde(_lauf(regel, "loeschen", seed=8001).saetze, regel)[0] == []


def test_gegenprobe_falsche_regel_im_protokoll_faellt_auf():
    """Das Protokoll von B2, gegen B1 gehalten (und umgekehrt), muss Verstöße zeigen: Die Probe unterscheidet die Regeln."""
    assert any(f[0].startswith("Regel B1") for f in befunde(_lauf("B2").saetze, "B1")[0])
    assert any(f[0].startswith("Regel B2") for f in befunde(_lauf("B1").saetze, "B2")[0])
    b3 = _lauf("B3").saetze
    assert befunde(b3, "B1")[0] and befunde(b3, "B2")[0]                                            # B3 ist weder reines B1 noch reines B2


def test_gegenprobe_eine_millisekunde_zu_viel_spiel(monkeypatch):
    """Das Spiel ist im Baustein um 1 ms zu lang: Die Ankunft der Zubringer stimmt nicht mehr mit der eigenen Formel."""
    monkeypatch.setattr(vb.Bahn, "spiel_ms", property(lambda self: an.runde(self.spiel_s) + 1))
    assert any(f[0] == "Ankunft des Zubringers" for f in befunde(_lauf("B2").saetze, "B2")[0])


def _mit_regel(monkeypatch, regel):
    """Der Baustein wählt, als hätte der Zug die Regel `regel`, während das Protokoll weiter die eingestellte nennt."""
    echt = vb.BahnVerfahren.kran

    def falsch(self, lage, blk, waehlbar):
        eigene = self.bahn
        self.bahn = dataclasses.replace(eigene, regel=regel)
        try:
            return echt(self, lage, blk, waehlbar)
        finally:
            self.bahn = eigene

    monkeypatch.setattr(vb.BahnVerfahren, "kran", falsch)


def test_gegenprobe_b2_handelt_wie_b0(monkeypatch):
    """Ein Baustein, dessen B2 die Klassen gleich behandelt (wie B0), fällt bei der Regelprüfung auf."""
    _mit_regel(monkeypatch, "B0")
    assert any(f[0].startswith("Regel B2") for f in befunde(_lauf("B2").saetze, "B2")[0])


def test_gegenprobe_b3_ohne_dringlichkeit(monkeypatch):
    """B3, das nie dringend wird (immer wie B1), fällt auf: Mit der Frist 3 Stunden gibt es dringende Wahlen."""
    _mit_regel(monkeypatch, "B1")
    assert any(f[0].startswith("Regel B3") for f in befunde(_lauf("B3").saetze, "B3")[0])
