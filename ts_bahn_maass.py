"""Messgrößen eines Laufs mit Zug (BAHN.md, Abschnitt 8), aus den Aufzeichnungen des Terminals (``kranlog``, ``lkw``, ``zub``, ``zug``).

Erweitert ``ts_land_maass`` um die dritte Klasse am Kran (Art ``B``): Umschlag „ganz“ und Kranauslastung (See, Lkw, Bahn), Wartezeiten der Lkw und der Zubringer, Zugdauer und Frist gehalten,
und „wer wartet auf wen“ (die Wartezeit jedes Auftrags, zerlegt nach dem, was der Kran in dieser Zeit tut). Zeiten in Sekunden, wenn nicht anders gesagt. Ein Lauf ist ein dict (JSON-fähig).
Ohne Zug und ohne Lkw entsprechen ``ganz``, ``ausl_see`` und ``see_warten_s`` denen von ``ts_land_maass``.
"""

import math
from bisect import bisect_right

import ts_sim  # noqa: E402,F401  (zuerst: Suchpfad der tk_-Module)

import tk_anlage as an  # noqa: E402
import tk_masse as tm  # noqa: E402

ZONE = (0, 0)
ZUSTAENDE = ("S", "H", "L", "B")


def _p95(werte):
    if not werte:
        return None
    s = sorted(werte)
    return s[math.ceil(0.95 * len(s)) - 1]


def _mittel(werte):
    return sum(werte) / len(werte) if werte else None


def segmente(t, j):
    """Der Kran von Block j als Liste (Beginn, Ende, Zustand): S Schiffsauftrag (Arbeit), H hält mit Container (Schiffsauftrag), L Lkw-Auftrag, B Bahnauftrag."""
    a = t.a
    erg = []
    for beginn, ende, art, bereit, b, k, stand in t.kranlog[j]:
        if art in ("L", "B"):
            erg.append((beginn, ende, art))
            continue
        halt = 0
        if a.laden and a.block_wie_att and a.reservierung and not a.kranzeit_null:      # nur hier wartet der Kran mit dem Container
            quelle = (t.d.bay[b][k], t.d.reihe[b][k])
            teil1 = an.kran_fahrt(stand, quelle) + an.greifzeit(an.stapelhoehe(t.d.lage[b][k])) + an.kran_fahrt(quelle, ZONE)
            arbeit = teil1 + a.positionieren_ms + an.greifzeit(an.HOEHE_ATT)
            halt = ende - beginn - arbeit
            if halt < 0:
                raise AssertionError("Auftrag kürzer als seine Arbeit")
            if halt:
                erg.append((beginn, beginn + teil1, "S"))
                erg.append((beginn + teil1, beginn + teil1 + halt, "H"))
                erg.append((beginn + teil1 + halt, ende, "S"))
                continue
        erg.append((beginn, ende, "S"))
    return erg


def _zerlege(seg, starts, von, bis):
    """Sekunden der Zeit [von, bis) je Zustand des Krans: S, H, L, B, frei."""
    summen = {"S": 0, "H": 0, "L": 0, "B": 0}
    i = max(0, bisect_right(starts, von) - 1)
    while i < len(seg) and seg[i][0] < bis:
        b, e, z = seg[i]
        summen[z] += max(0, min(e, bis) - max(b, von))
        i += 1
    summen["frei"] = (bis - von) - sum(summen.values())
    return summen


def _schlange_max(intervalle):
    ereignisse = sorted([(x, 1) for x, _ in intervalle] + [(y, -1) for _, y in intervalle], key=lambda e: (e[0], e[1]))
    n = hoechst = 0
    for _, d in ereignisse:
        n += d
        hoechst = max(hoechst, n)
    return hoechst


def kennzahlen(t, erg):
    a = t.a
    if erg.verklemmt:
        return {"verklemmt": True, "grund": erg.grund, "fertig": len(erg.fertig)}
    je = tm.zeiten_je_bruecke(erg.fertig, a.n_bruecken)
    ende = [z[-1] for z in je]
    schluss = max(ende)
    ideal = tm.ideale_zeiten(a, t.d)
    z = {"verklemmt": False, "ganz": a.n_container / (schluss / tm.STUNDE_MS),
         "g_ganz": a.n_container / (max(x[-1] for x in ideal) / tm.STUNDE_MS), "schluss_s": schluss / 1000.0, "ende_s": erg.ende / 1000.0}

    # Kranauslastung je Klasse bis zum Schiffsende (Mittel über die Blöcke)
    segs = [segmente(t, j) for j in range(a.n_bloecke)]
    starts = [[s[0] for s in sg] for sg in segs]
    ausl = {"S": [], "L": [], "B": []}
    for sg in segs:
        for art, zus in (("S", ("S", "H")), ("L", ("L",)), ("B", ("B",))):
            ausl[art].append(sum(max(0, min(e, schluss) - b) for b, e, zu in sg if zu in zus and b < schluss) / schluss)
    z["ausl_see"] = sum(ausl["S"]) / a.n_bloecke
    z["ausl_land"] = sum(ausl["L"]) / a.n_bloecke
    z["ausl_bahn"] = sum(ausl["B"]) / a.n_bloecke
    z["ausl_max"] = max(s + l + b for s, l, b in zip(ausl["S"], ausl["L"], ausl["B"]))

    # Aufträge: Wartezeit = Beginn − bereit, zerlegt nach dem Zustand des Krans
    wartezeit = {"S": [], "L": [], "B": []}
    zerleg = {art: {"S": 0, "H": 0, "L": 0, "B": 0, "frei": 0} for art in wartezeit}
    kranzeiten = {"S": [], "L": [], "B": []}
    bahn_je_zug_block = {}
    for j in range(a.n_bloecke):
        for beginn, ende_j, art, bereit, b, k, stand in t.kranlog[j]:
            w = beginn - bereit
            wartezeit[art].append(w)
            kranzeiten[art].append(ende_j - beginn)
            for zu, s in _zerlege(segs[j], starts[j], bereit, beginn).items():
                zerleg[art][zu] += s
            if art == "B":
                key = (t.zub[k][8], j)
                bahn_je_zug_block[key] = bahn_je_zug_block.get(key, 0) + (ende_j - beginn)
    ns, nl, nb_ = len(wartezeit["S"]), len(wartezeit["L"]), len(wartezeit["B"])
    z["n_see"], z["n_lkw"], z["n_zub"] = ns, nl, nb_
    z["see_warten_s"] = sum(wartezeit["S"]) / ns / 1000.0
    z["kranzeit_see_s"] = sum(kranzeiten["S"]) / ns / 1000.0
    z["matrix_see"] = {k: v / ns / 1000.0 for k, v in zerleg["S"].items()}
    if nl:
        platz = [(v[6] - v[5]) / 1000.0 for v in t.lkw.values()]
        kran = [w / 1000.0 for w in wartezeit["L"]]
        verweil = [(v[7] - v[5]) / 1000.0 for v in t.lkw.values()]
        z.update({"lkw_platz_s": sum(platz) / nl, "lkw_kran_s": sum(kran) / nl, "lkw_kran_p95_s": _p95(kran), "lkw_kranzeit_s": sum(kranzeiten["L"]) / nl / 1000.0,
                  "lkw_verweil_s": sum(verweil) / nl, "lkw_verweil_p95_s": _p95(verweil), "lkw_verweil_max_s": max(verweil),
                  "matrix_lkw": {k: v / nl / 1000.0 for k, v in zerleg["L"].items()}})
    if nb_:
        platz = [(v[6] - v[5]) / 1000.0 for v in t.zub.values()]
        kran = [w / 1000.0 for w in wartezeit["B"]]
        verweil = [(v[7] - v[5]) / 1000.0 for v in t.zub.values()]
        z.update({"zub_platz_s": sum(platz) / nb_, "zub_platz_p95_s": _p95(platz), "zub_kran_s": sum(kran) / nb_, "zub_kran_p95_s": _p95(kran),
                  "zub_kranzeit_s": sum(kranzeiten["B"]) / nb_ / 1000.0, "zub_verweil_s": sum(verweil) / nb_, "zub_verweil_p95_s": _p95(verweil),
                  "zub_verweil_max_s": max(verweil), "matrix_zub": {k: v / nb_ / 1000.0 for k, v in zerleg["B"].items()}})
        z["schlange_zub_max"] = max(_schlange_max([(v[5], v[6]) for v in t.zub.values() if v[0] == j]) for j in range(a.n_bloecke))
        # Kranarbeit eines Zuges je beteiligtem Block (Minuten), Mittel über (Zug, Block)
        z["zug_kranarbeit_min"] = sum(bahn_je_zug_block.values()) / len(bahn_je_zug_block) / 60000.0

    # Züge: Dauer = Abfahrt des letzten Zubringers − Ankunft des Zuges; Frist gehalten, wenn Dauer ≤ Frist
    b = t.bahn
    dauern, gehalten, fehlend = [], [], 0
    for zn in sorted(t.zug):
        ank, ms = t.zug[zn]
        fehlend += b.container - len(ms)
        letzte = [t.zub[m][7] for m in ms]
        if any(x is None for x in letzte):
            fehlend += sum(1 for x in letzte if x is None)
            continue
        d = max(letzte) - ank
        dauern.append(d / 1000.0)
        gehalten.append(d <= b.frist_ms)
    z["n_zuege"] = len(t.zug)
    z["n_zuege_entfallen"] = len(t.zug_entfallen)
    z["zub_fehlend"] = fehlend
    if dauern:
        z["zugdauer_s"] = dauern
        z["zugdauer_mittel_s"] = sum(dauern) / len(dauern)
        z["zugdauer_max_s"] = max(dauern)
        z["frist_gehalten"] = sum(gehalten) / len(gehalten)
        z["frist_gehalten_n"] = sum(gehalten)
    return z
