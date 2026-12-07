"""Messgrößen eines Laufs mit Landseite (LAND.md), aus den Aufzeichnungen des Terminals (``kranlog``, ``lkw``).

Zeiten in Sekunden, wenn nicht anders gesagt. Ein Lauf ist ein dict (JSON-fähig).
"""

import math
from bisect import bisect_right

import ts_sim  # noqa: F401  (zuerst: setzt den Suchpfad der tk_-Module)

import tk_anlage as an
import tk_masse as tm

ZONE = (0, 0)


def _p95(werte):
    if not werte:
        return None
    s = sorted(werte)
    return s[math.ceil(0.95 * len(s)) - 1]


def segmente(t, j):
    """Der Kran von Block j als Liste (Beginn, Ende, Zustand) mit Zustand S (Schiffsauftrag, Arbeit), H (hält mit Container, Schiffsauftrag), L (Landauftrag)."""
    a, l = t.a, t.land
    erg = []
    for beginn, ende, art, bereit, b, k, stand in t.kranlog[j]:
        if art == "L":
            erg.append((beginn, ende, "L"))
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
    """Sekunden der Zeit [von, bis) je Zustand des Krans: S, H, L, frei."""
    summen = {"S": 0, "H": 0, "L": 0}
    i = max(0, bisect_right(starts, von) - 1)
    while i < len(seg) and seg[i][0] < bis:
        b, e, z = seg[i]
        summen[z] += max(0, min(e, bis) - max(b, von))
        i += 1
    summen["frei"] = (bis - von) - sum(summen.values())
    return summen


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

    segs = [segmente(t, j) for j in range(a.n_bloecke)]
    starts = [[s[0] for s in sg] for sg in segs]
    ausl = {"S": [], "L": []}
    for sg in segs:
        for art in ("S", "L"):
            ausl[art].append(sum(max(0, min(e, schluss) - b) for b, e, zu in sg if zu in (("S", "H") if art == "S" else ("L",)) and b < schluss) / schluss)
    z["ausl_see"] = sum(ausl["S"]) / a.n_bloecke
    z["ausl_land"] = sum(ausl["L"]) / a.n_bloecke
    z["ausl_max"] = max(s + l for s, l in zip(ausl["S"], ausl["L"]))

    # Aufträge: Wartezeit = Beginn − bereit, zerlegt nach dem Zustand des Krans
    wartezeit = {"S": [], "L": []}
    zerleg = {"S": {"S": 0, "H": 0, "L": 0, "frei": 0}, "L": {"S": 0, "H": 0, "L": 0, "frei": 0}}
    gewicht_summe = gewicht_wait = 0.0
    for j in range(a.n_bloecke):
        for beginn, ende_j, art, bereit, b, k, stand in t.kranlog[j]:
            w = beginn - bereit
            wartezeit[art].append(w)
            for zu, s in _zerlege(segs[j], starts[j], bereit, beginn).items():
                zerleg[art][zu] += s
            gewicht_summe += ende_j - beginn
            gewicht_wait += (ende_j - beginn) * w
    ns, nl = len(wartezeit["S"]), len(wartezeit["L"])
    z["n_see"], z["n_lkw"] = ns, nl
    z["see_warten_s"] = sum(wartezeit["S"]) / ns / 1000.0
    z["C_s"] = gewicht_wait / gewicht_summe / 1000.0
    z["matrix_see"] = {k: v / ns / 1000.0 for k, v in zerleg["S"].items()}
    if nl:
        platz = [(v[6] - v[5]) / 1000.0 for v in t.lkw.values()]
        kran = [w / 1000.0 for w in wartezeit["L"]]
        kranzeit = [(e - b) / 1000.0 for j in range(a.n_bloecke) for b, e, art, *_ in t.kranlog[j] if art == "L"]
        verweil = [(v[7] - v[5]) / 1000.0 for v in t.lkw.values()]
        z.update({"lkw_platz_s": sum(platz) / nl, "lkw_kran_s": sum(kran) / nl, "lkw_kran_p95_s": _p95(kran), "lkw_kranzeit_s": sum(kranzeit) / nl,
                  "lkw_verweil_s": sum(verweil) / nl, "lkw_verweil_p95_s": _p95(verweil), "lkw_verweil_max_s": max(verweil),
                  "matrix_lkw": {k: v / nl / 1000.0 for k, v in zerleg["L"].items()}})
        z["schlange_max"] = max(_schlange_max([(v[5], v[6]) for v in t.lkw.values() if v[0] == j]) for j in range(a.n_bloecke))
    return z


def _schlange_max(intervalle):
    ereignisse = sorted([(x, 1) for x, _ in intervalle] + [(y, -1) for _, y in intervalle], key=lambda e: (e[0], e[1]))
    n = hoechst = 0
    for _, d in ereignisse:
        n += d
        hoechst = max(hoechst, n)
    return hoechst
