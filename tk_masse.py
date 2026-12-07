"""Maße (KERN.md, Abschnitt 10) und die Zerlegung der Durchlaufzeit aus dem Protokoll.

Gemessen werden je Brücke die Container vorlauf … n_container−nachlauf−1 (eingeschwungener Betrieb). Das Fenster einer Brücke reicht
von der Fertigzeit des Containers davor (bei vorlauf = 0 ab 0) bis zur Fertigzeit des letzten gemessenen.

Zerlegt wird beim Laden der Weg eines Containers (Zuteilung bis Ende der Übergabe an der Brücke, das ist die Größe im Auftragsfenster),
beim Löschen das Spiel eines Fahrzeugs (Zuteilung bis wieder frei).
"""

STUNDE_MS = 3_600_000
VORLAUF = 100
NACHLAUF = 100
TEILE_LADEN = ("anfahrt", "warten_kran", "block", "rueckfahrt", "bruecke")
TEILE_LOESCHEN = ("anfahrt", "bruecke", "fahrt_block", "am_block")


def zeiten_je_bruecke(fertig, n_bruecken: int):
    """Aus (Zeit, Brücke, Container) je Brücke eine Liste der Fertigzeiten, Stelle = Containernummer."""
    je = [dict() for _ in range(n_bruecken)]
    for t, b, k in fertig:
        je[b][k] = t
    return [[z[k] for k in range(len(z))] for z in je]


def fenster(zeiten, von: int, bis: int):
    """(Beginn, Ende) für die Container von … bis−1 einer Brücke; None, wenn keiner oder keine Dauer."""
    if bis - von < 1:
        return None
    a = zeiten[von - 1] if von else 0
    e = zeiten[bis - 1]
    return (a, e) if e > a else None


def umschlag_abschnitt(je_bruecke, von: int, bis: int):
    """Container je Brückenstunde für die Containernummern von … bis−1, Mittel über die Brücken."""
    summe = 0.0
    for zeiten in je_bruecke:
        f = fenster(zeiten, von, bis)
        if f is None:
            return None
        summe += (bis - von) / ((f[1] - f[0]) / STUNDE_MS)
    return summe / len(je_bruecke)


def umschlag(ergebnis, vorlauf: int = VORLAUF, nachlauf: int = NACHLAUF):
    if ergebnis.verklemmt:
        return None
    a = ergebnis.anlage
    return umschlag_abschnitt(zeiten_je_bruecke(ergebnis.fertig, a.n_bruecken), vorlauf, a.n_container - nachlauf)


def ideale_zeiten(anlage, daten):
    """Fertigzeiten, wenn keine Brücke je wartet; folgen allein aus den gezogenen Dauern."""
    je = []
    for b in range(anlage.n_bruecken):
        t, zeiten = 0, []
        for dauer in daten.schiff_ms[b]:
            t += dauer + anlage.uebergabe_ms
            zeiten.append(t)
        je.append(zeiten)
    return je


def brueckengrenze(anlage, daten, vorlauf: int = VORLAUF, nachlauf: int = NACHLAUF):
    return umschlag_abschnitt(ideale_zeiten(anlage, daten), vorlauf, anlage.n_container - nachlauf)


def transporte(kopf, saetze):
    """Je Transport ein dict mit Brücke, Beginn, Ende und den Teilzeiten in Ticks."""
    laden = kopf["betrieb"] == "laden"
    att_block = kopf["variante"] == "ATT"
    nb = kopf["n_bruecken"]
    offen = {}            # Fahrzeug → laufender Transport
    je_cont = {}          # (b, k) → Transport (Laden)
    liegt_seit = {}       # (b, k) → Ende des Kranauftrags (Laden)
    fertig = []
    for satz in saetze:
        art, t, f = satz[0], satz[1], satz[2:]
        if art == "zuteilung":
            v, b, k = f
            offen[v] = {"v": v, "b": b, "k": k, "beginn": t}
            if laden:
                je_cont[(b, k)] = offen[v]
        elif art == "ankunft":
            v, ort = f
            tr = offen.get(v)
            if tr is None:
                continue
            if laden:
                tr["ank_block" if ort >= nb else "ank_bruecke"] = t
            else:
                tr["ank_bruecke" if ort < nb else "ank_block"] = t
        elif art == "fahrt" and f[3] and f[0] in offen:
            offen[f[0]]["abfahrt"] = t
        elif art == "kran_setz" and laden and att_block:
            je_cont[(f[1], f[2])]["bereit"] = t
        elif art == "kran_e" and laden:
            liegt_seit[(f[1], f[2])] = t
        elif art == "ueb_a" and laden:
            je_cont[(f[0], f[1])]["ueb_a"] = t
        elif art == "ueb_e" and laden:
            tr = je_cont.pop((f[0], f[1]))
            tr["ende"] = t
            fertig.append(tr)
        elif art == "frei" and not laden:
            tr = offen.pop(f[0])
            tr["ende"] = t
            fertig.append(tr)
    for tr in fertig:
        if laden:
            if not att_block:
                tr["bereit"] = max(tr["ank_block"], liegt_seit[(tr["b"], tr["k"])])
            tr["teile"] = {"anfahrt": tr["ank_block"] - tr["beginn"], "warten_kran": tr["bereit"] - tr["ank_block"],
                           "block": tr["abfahrt"] - tr["bereit"], "rueckfahrt": tr["ank_bruecke"] - tr["abfahrt"],
                           "bruecke": tr["ende"] - tr["ank_bruecke"]}
            tr["warten_bruecke"] = tr["ueb_a"] - tr["ank_bruecke"]
        else:
            tr["teile"] = {"anfahrt": tr["ank_bruecke"] - tr["beginn"], "bruecke": tr["abfahrt"] - tr["ank_bruecke"],
                           "fahrt_block": tr["ank_block"] - tr["abfahrt"], "am_block": tr["ende"] - tr["ank_block"]}
    return fertig


def _messfenster(kopf, saetze, vorlauf: int, nachlauf: int):
    """Je Brücke (Beginn, Ende) aus den Protokollsätzen „fertig“ (Zeit, Brücke, Container)."""
    nb = kopf["n_bruecken"]
    je = zeiten_je_bruecke([(s[1], s[2], s[3]) for s in saetze if s[0] == "fertig"], nb)
    return [fenster(z, vorlauf, kopf["n_container"] - nachlauf) for z in je]


def zerlegung(kopf, saetze, vorlauf: int = VORLAUF, nachlauf: int = NACHLAUF):
    """Mittlere Teilzeiten (Sekunden) und Little: je Brücke n̄ und T̄ in ihrem Messfenster, daraus ein Umschlag je Brückenstunde."""
    alle = transporte(kopf, saetze)
    nb = kopf["n_bruecken"]
    namen = TEILE_LADEN if kopf["betrieb"] == "laden" else TEILE_LOESCHEN
    im_fenster, n_quer, little = [], [], []
    for b, (von, bis) in enumerate(_messfenster(kopf, saetze, vorlauf, nachlauf)):
        eigene = [tr for tr in alle if tr["b"] == b]
        drin = [tr for tr in eigene if von < tr["ende"] <= bis]
        ueberlappung = sum(max(0, min(tr["ende"], bis) - max(tr["beginn"], von)) for tr in eigene)
        mittel_n = ueberlappung / (bis - von)
        mittel_t = sum(tr["ende"] - tr["beginn"] for tr in drin) / len(drin) / 1000.0
        n_quer.append(mittel_n)
        little.append(3600.0 * mittel_n / mittel_t)
        im_fenster += drin
    n = len(im_fenster)
    ergebnis = {"teile": {name: sum(tr["teile"][name] for tr in im_fenster) / n / 1000.0 for name in namen},
                "durchlauf": sum(tr["ende"] - tr["beginn"] for tr in im_fenster) / n / 1000.0,
                "n_quer": sum(n_quer) / nb, "little": sum(little) / nb, "anzahl": n}
    if kopf["betrieb"] == "laden":
        ergebnis["warten_bruecke"] = sum(tr["warten_bruecke"] for tr in im_fenster) / n / 1000.0
    return ergebnis


def brueckenwartezeit(kopf, saetze, vorlauf: int = VORLAUF, nachlauf: int = NACHLAUF):
    """Anteil des Messfensters, in dem die Brücke auf die Übergabe wartet (Mittel über die Brücken)."""
    grenzen = _messfenster(kopf, saetze, vorlauf, nachlauf)
    seit, summe = {}, [0] * kopf["n_bruecken"]
    for satz in saetze:
        art, t, f = satz[0], satz[1], satz[2:]
        if art == "warten_a":
            seit[f[0]] = t
        elif art == "ueb_a" and f[0] in seit:
            von, bis = grenzen[f[0]]
            summe[f[0]] += max(0, min(t, bis) - max(seit.pop(f[0]), von))
    return sum(s / (bis - von) for s, (von, bis) in zip(summe, grenzen)) / len(grenzen)
