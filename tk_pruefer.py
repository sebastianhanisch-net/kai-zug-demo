"""Protokollprüfer: liest nur Kopf und Sätze eines Ablaufprotokolls und rechnet Zeiten und Belegungen selbst nach.

Importiert bewusst nichts aus den anderen Kernmodulen; Geometrie und Gerätewerte stehen hier noch einmal.
Er prüft Kapazitäten, Folgen, Dauern und Verbleib, nicht die Auswahlregeln F1 und K1.
"""

from math import floor, sqrt


def _ms(sekunden):
    return int(floor(sekunden * 1000.0 + 0.5))


def _strecke(d, v, a):
    if d <= 0:
        return 0.0
    return d / v + v / a if d >= v * v / a else 2.0 * sqrt(d / a)


def _xy(ort, nb):
    return ((40, 120, 200)[ort], 0) if ort < nb else (20 + 40 * (ort - nb), 60)


def fahrzeit(kopf, von, nach):
    if kopf["fahrt_null"]:
        return 0
    (x1, y1), (x2, y2) = _xy(von, kopf["n_bruecken"]), _xy(nach, kopf["n_bruecken"])
    return _ms(_strecke(abs(x1 - x2) + abs(y1 - y2), 4.0, 0.5) * kopf["behinderung"])


def kranfahrt(p, q):
    return _ms(max(_strecke(6.5 * abs(p[0] - q[0]), 4.0, 0.4), _strecke(2.8 * abs(p[1] - q[1]), 1.0, 0.3)))


def greifen(hoehe):
    d = 13.0 - hoehe
    return _ms(_strecke(d, 1.2, 0.5) + 2.0 + _strecke(d, 0.6, 0.35))


class _Abbruch(Exception):
    pass


def pruefe(kopf, saetze, vollstaendig=True, hoechstens=5):
    """Liste der Verletzungen (leer = in Ordnung). `vollstaendig`: am Ende muss alles fertig sein."""
    funde = []

    def fordere(bedingung, text):
        if not bedingung:
            funde.append(text)
            if len(funde) >= hoechstens:
                raise _Abbruch()

    try:
        _Pruefung(kopf, fordere).laufe(saetze, vollstaendig)
    except _Abbruch:
        pass
    except Exception as e:                      # ein kaputtes Protokoll ist auch ein Fund
        funde.append("Prüfer abgebrochen: %r" % (e,))
    return funde


class _Pruefung:
    def __init__(self, kopf, fordere):
        self.k = kopf
        self.f = fordere
        nb, ny, nf, nc = kopf["n_bruecken"], kopf["n_bloecke"], kopf["n_fahrzeuge"], kopf["n_container"]
        self.nb, self.nc = nb, nc
        self.laden = kopf["betrieb"] == "laden"
        self.att_bruecke = kopf["variante"] != "STRADDLE"
        self.att_block = kopf["variante"] == "ATT"
        self.t = 0
        # Fahrzeuge
        self.ort = [nb + v % ny for v in range(nf)]
        self.fahrt = [None] * nf        # (Ankunftszeit, Ziel)
        self.frei = [True] * nf
        self.op = [None] * nf           # (Ende, ort, b, k, was)
        self.hat = [None] * nf          # (b, k) laut Zuteilung bzw. Übergabe
        # Brücken
        self.schiff = [None] * nb       # (Beginn, k)
        self.ueb = [None] * nb          # (Beginn, k, fz)
        self.naechstes_schiff = [0] * nb
        self.naechste_ueb = [0] * nb
        self.spuren = [set() for _ in range(nb)]
        self.boden = [set() for _ in range(nb)]
        self.zugeteilt = [0] * nb
        self.uebernommen = [0] * nb
        self.fertig = set()
        # Blöcke
        self.att_platz = [set() for _ in range(ny)]
        self.cont_platz = [set() for _ in range(ny)]
        self.vorgemerkt = [set() for _ in range(ny)]
        self.kran = [None] * ny         # dict des laufenden Auftrags
        self.kran_pos = [(0, 0)] * ny
        self.kran_erledigt = set()

    def laufe(self, saetze, vollstaendig):
        for satz in saetze:
            art, t, felder = satz[0], satz[1], satz[2:]
            self.f(t >= self.t, "Zeit läuft zurück bei %r" % (satz,))
            self.t = t
            getattr(self, "_" + art)(*felder)
        if vollstaendig:
            self._ende()

    def _ende(self):
        soll = self.nb * self.nc
        self.f(len(self.fertig) == soll, "nicht alle Container fertig: %d von %d" % (len(self.fertig), soll))
        if not self.laden:
            self.f(len(self.kran_erledigt) == soll, "nicht alle eingelagert")
        self.f(all(self.frei), "nicht alle Fahrzeuge frei")
        self.f(not any(self.spuren) and not any(self.boden), "unter den Brücken liegt noch etwas")
        self.f(not any(self.att_platz) and not any(self.cont_platz) and not any(self.vorgemerkt), "Übergabeplätze noch belegt")

    # ---- Fahrzeuge
    def _steht_in_spur_oder_auf_platz(self, v):
        return any(v in x for x in self.spuren) or any(v in x for x in self.att_platz)

    def _zuteilung(self, v, b, k):
        self.f(self.frei[v], "Zuteilung an belegtes Fahrzeug %d" % v)
        self.frei[v] = False
        self.f(self.zugeteilt[b] < self.nc, "zu viele Zuteilungen an Brücke %d" % b)
        if self.laden:
            self.f(k == self.zugeteilt[b], "Zuteilung nicht in der Ladefolge: Brücke %d, %r" % (b, k))
            w = self.k["fenster"]
            self.f(w is None or k < self.uebernommen[b] + w, "Auftragsfenster verletzt: Brücke %d, Container %r" % (b, k))
            self.hat[v] = (b, k)
        else:
            self.f(k is None, "beim Löschen steht der Container erst bei der Übergabe fest")
            self.hat[v] = (b, None)
        self.zugeteilt[b] += 1

    def _fahrt(self, v, von, nach, beladen):
        self.f(self.fahrt[v] is None and self.op[v] is None, "Fahrzeug %d ist beschäftigt" % v)
        self.f(von == self.ort[v], "Fahrzeug %d fährt von %d, steht aber bei %d" % (v, von, self.ort[v]))
        self.f(not self._steht_in_spur_oder_auf_platz(v), "Fahrzeug %d fährt los, steht aber noch in Spur oder Platz" % v)
        self.fahrt[v] = (self.t + fahrzeit(self.k, von, nach), nach)

    def _ankunft(self, v, ort):
        self.f(self.fahrt[v] == (self.t, ort), "Ankunft von Fahrzeug %d passt nicht zur Fahrt" % v)
        self.fahrt[v] = None
        self.ort[v] = ort

    def _frei(self, v):
        self.f(not self.frei[v] and self.fahrt[v] is None and self.op[v] is None, "Fahrzeug %d wird zu Unrecht frei" % v)
        self.f(not self._steht_in_spur_oder_auf_platz(v), "Fahrzeug %d wird frei, steht aber noch in Spur oder Platz" % v)
        self.frei[v] = True
        self.hat[v] = None

    def _fz_a(self, v, ort, b, k, was):
        self.f(self.fahrt[v] is None and self.op[v] is None and ort == self.ort[v], "Vorgang von Fahrzeug %d unmöglich" % v)
        self.f(self.k["variante"] != "ATT", "ein ATT hebt nicht selbst")
        dauer = self.k["fz_absetzen_ms"] if was == "absetzen" else self.k["fz_aufnehmen_ms"]
        self.op[v] = (self.t + dauer, ort, b, k, was)
        if not self.laden and was == "aufnehmen":
            self.f((b, k) in {(b, x) for x in self.boden[b]}, "Aufnahme eines Containers, der nicht unter der Brücke liegt")
            self.hat[v] = (b, k)
        else:
            self.f(self.hat[v] == (b, k), "Fahrzeug %d bewegt einen fremden Container" % v)

    def _fz_e(self, v, ort, b, k, was):
        self.f(self.op[v] == (self.t, ort, b, k, was), "Ende eines Vorgangs passt nicht, Fahrzeug %d" % v)
        self.op[v] = None

    # ---- Brücke
    def _schiff_a(self, b, k):
        self.f(self.schiff[b] is None and self.ueb[b] is None, "Brücke %d tut zwei Dinge zugleich" % b)
        self.f(k == self.naechstes_schiff[b], "Schiffsseite außer der Folge, Brücke %d" % b)
        if self.laden:
            self.f(self.naechste_ueb[b] == k + 1, "Schiffsseite vor der Übergabe, Brücke %d" % b)
        self.schiff[b] = (self.t, k)

    def _schiff_e(self, b, k, still):
        self.f(self.schiff[b] is not None and self.schiff[b][1] == k, "Ende ohne Beginn, Brücke %d" % b)
        self.f(self.t - self.schiff[b][0] == self.k["schiff_ms"][b][k], "Dauer der Schiffsseite falsch, Brücke %d" % b)
        self.f(still == self.k["stillstand_ms"][b][k], "Stillstandsanteil falsch, Brücke %d" % b)
        self.schiff[b] = None
        self.naechstes_schiff[b] = k + 1

    def _warten_a(self, b, k, grund):
        self.f(self.schiff[b] is None and self.ueb[b] is None and k == self.naechste_ueb[b], "Warten unpassend, Brücke %d" % b)

    def _ueb_a(self, b, k, v):
        self.f(self.schiff[b] is None and self.ueb[b] is None, "Brücke %d tut zwei Dinge zugleich" % b)
        self.f(k == self.naechste_ueb[b], "Übergabe außer der Folge, Brücke %d" % b)
        if not self.laden:
            self.f(self.naechstes_schiff[b] == k + 1, "Übergabe vor der Schiffsseite, Brücke %d" % b)
        if self.att_bruecke:
            self.f(v in self.spuren[b] and self.fahrt[v] is None, "Übergabe ohne Fahrzeug in der Spur, Brücke %d" % b)
            if self.laden:
                self.f(self.hat[v] == (b, k), "Fahrzeug bringt den falschen Container zu Brücke %d" % b)
            else:
                self.f(self.hat[v] == (b, None), "Fahrzeug gehört nicht zu Brücke %d" % b)
                self.hat[v] = (b, k)
        else:
            self.f(v is None, "Straddle: Brücke arbeitet ohne Fahrzeug")
            if self.laden:
                self.f(k in self.boden[b], "Brücke %d holt einen Container, der nicht liegt" % b)
        self.ueb[b] = (self.t, k, v)

    def _ueb_e(self, b, k, v):
        self.f(self.ueb[b] is not None and self.ueb[b][1:] == (k, v), "Ende ohne Beginn der Übergabe, Brücke %d" % b)
        self.f(self.t - self.ueb[b][0] == self.k["uebergabe_ms"], "Dauer der Übergabe falsch, Brücke %d" % b)
        self.ueb[b] = None
        self.naechste_ueb[b] = k + 1
        if self.laden:
            self.uebernommen[b] += 1

    def _fertig(self, b, k):
        self.f((b, k) not in self.fertig, "Container zweimal fertig: %d/%d" % (b, k))
        self.f(k == sum(1 for x in self.fertig if x[0] == b), "Fertig außer der Folge, Brücke %d" % b)
        self.fertig.add((b, k))

    def _spur_ein(self, b, v):
        self.f(self.ort[v] == b and self.fahrt[v] is None, "Fahrzeug %d fährt in eine Spur, ohne da zu sein" % v)
        self.f(not self._steht_in_spur_oder_auf_platz(v), "Fahrzeug %d fährt zweimal ein" % v)
        self.spuren[b].add(v)
        self.f(len(self.spuren[b]) <= self.k["plaetze_bruecke"], "zu viele Fahrzeuge in den Spuren, Brücke %d" % b)

    def _spur_aus(self, b, v):
        self.f(v in self.spuren[b], "Fahrzeug %d verlässt eine Spur, in der es nicht ist" % v)
        self.spuren[b].discard(v)

    def _boden_ein(self, b, k):
        self.f(k not in self.boden[b], "Bodenplatz doppelt, Brücke %d" % b)
        self.boden[b].add(k)
        self.f(len(self.boden[b]) <= self.k["plaetze_bruecke"], "zu viele Container am Boden, Brücke %d" % b)

    def _boden_aus(self, b, k):
        self.f(k in self.boden[b], "Container %d liegt nicht unter Brücke %d" % (k, b))
        self.boden[b].discard(k)

    # ---- Übergabeplätze
    def _belegt(self, j):
        return len(self.att_platz[j]) + len(self.cont_platz[j]) + len(self.vorgemerkt[j])

    def _pruefe_plaetze(self, j):
        self.f(self._belegt(j) <= self.k["plaetze_block"], "zu viele Übergabeplätze belegt, Block %d" % j)

    def _block_an(self, j, v):
        self.f(self.ort[v] == self.nb + j and self.fahrt[v] is None, "Fahrzeug %d ist nicht an Block %d" % (v, j))
        self.vorgemerkt[j].discard(v)
        self.att_platz[j].add(v)
        self._pruefe_plaetze(j)

    def _block_ab(self, j, v):
        self.f(v in self.att_platz[j], "Fahrzeug %d steht nicht auf einem Platz von Block %d" % (v, j))
        self.att_platz[j].discard(v)

    def _vormerk(self, j, v):
        self.f(v not in self.att_platz[j], "Vormerkung für ein Fahrzeug auf dem Platz")
        self.vorgemerkt[j].add(v)
        self._pruefe_plaetze(j)

    def _platz_ein(self, j, b, k):
        self.f((b, k) not in self.cont_platz[j], "Container zweimal auf den Plätzen von Block %d" % j)
        self.cont_platz[j].add((b, k))
        self._pruefe_plaetze(j)

    def _platz_aus(self, j, b, k):
        self.f((b, k) in self.cont_platz[j], "Container liegt nicht an Block %d" % j)
        self.cont_platz[j].discard((b, k))

    # ---- Stapelkran
    def _stapel(self, b, k):
        return self.k["bay"][b][k], self.k["reihe"][b][k]

    def _soll_teil1(self, j, b, k):
        if self.k["kranzeit_null"]:
            return 0
        if self.laden:
            return kranfahrt(self.kran_pos[j], self._stapel(b, k)) + greifen((self.k["lage"][b][k] - 1) * 2.6) \
                + kranfahrt(self._stapel(b, k), (0, 0))
        extra = self.k["positionieren_ms"] if self.att_block else 0
        return kranfahrt(self.kran_pos[j], (0, 0)) + extra + greifen(1.5 if self.att_block else 0.0)

    def _soll_teil2(self, b, k):
        if self.k["kranzeit_null"]:
            return 0
        if self.laden:
            return (self.k["positionieren_ms"] if self.att_block else 0) + greifen(1.5 if self.att_block else 0.0)
        return kranfahrt((0, 0), self._stapel(b, k)) + greifen((self.k["lage"][b][k] - 1) * 2.6)

    def _kran_a(self, j, b, k, bay, reihe):
        self.f(self.kran[j] is None, "Kran %d hat schon einen Auftrag" % j)
        self.f(self.k["block"][b][k] == j, "Container %d/%d gehört nicht zu Block %d" % (b, k, j))
        self.f((bay, reihe) == self.kran_pos[j], "Kran %d beginnt an falscher Position" % j)
        self.kran[j] = {"b": b, "k": k, "beginn": self.t, "teil2": None}

    def _teil1_zu_ende(self, j, b, k):
        auf = self.kran[j]
        self.f(auf is not None and (auf["b"], auf["k"]) == (b, k), "Kran %d: anderer Auftrag" % j)
        self.f(self.t - auf["beginn"] == self._soll_teil1(j, b, k), "Kran %d: Dauer von Teil 1 falsch" % j)

    def _kran_auf(self, j, b, k):
        self.f(not self.laden, "Aufnehmen an der Zone nur beim Löschen")
        self._teil1_zu_ende(j, b, k)
        self.kran[j]["teil2"] = self.t

    def _kran_zone(self, j, b, k):
        self.f(self.laden, "an der Zone absetzen nur beim Laden")
        self._teil1_zu_ende(j, b, k)

    def _kran_setz(self, j, b, k):
        auf = self.kran[j]
        self.f(auf is not None and auf["teil2"] is None, "Kran %d setzt ohne Auftrag ab" % j)
        if self.att_block:
            self.f(any(self.hat[v] == (b, k) for v in self.att_platz[j]), "Kran %d setzt ohne ATT ab" % j)
        auf["teil2"] = self.t

    def _kran_e(self, j, b, k):
        auf = self.kran[j]
        self.f(auf is not None and (auf["b"], auf["k"]) == (b, k) and auf["teil2"] is not None, "Kran %d: Ende ohne Auftrag" % j)
        self.f(self.t - auf["teil2"] == self._soll_teil2(b, k), "Kran %d: Dauer von Teil 2 falsch" % j)
        self.f((b, k) not in self.kran_erledigt, "Container zweimal vom Kran bearbeitet")
        self.kran_erledigt.add((b, k))
        self.kran[j] = None
        self.kran_pos[j] = (0, 0) if self.laden else self._stapel(b, k)
