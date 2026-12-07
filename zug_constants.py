"""Konstanten: Reglerwerte, feste Anlage, Raster der vorgerechneten Werte, Messung und Presets."""

import tk_anlage as an

# Feste Anlage (nur für sie gilt die Messung)
N_BRUECKEN, N_BLOECKE, N_CONTAINER = 3, 6, 500
PLAETZE, FENSTER = 4, 4                                # Landplätze je Block (geteilt mit den Lkw), Auftragsfenster (fest)

LADEN, LOESCHEN = an.LADEN, an.LOESCHEN
BETRIEBE = (LADEN, LOESCHEN)
BETRIEB_NAME = {LADEN: "Laden", LOESCHEN: "Löschen"}
LASTSTERN = {LADEN: 4.0, LOESCHEN: 2.0}                # Lkw je Stunde und Block bei „Last*“ (wie in Stück 5)

BAUARTEN = (an.RAHMEN, an.ATT, an.STRADDLE)
BAUART_NAME = {an.RAHMEN: "ATT mit Übergaberahmen", an.ATT: "ATT ohne Rahmen", an.STRADDLE: "Straddle Carrier"}
BAUART_KURZ = {an.RAHMEN: "Rahmen", an.ATT: "ATT", an.STRADDLE: "Straddle"}
BAUART_FARBE = {an.RAHMEN: "#1f6feb", an.ATT: "#c4652f", an.STRADDLE: "#2da44e"}
FLOTTEN = (3, 6)                                       # Fahrzeuge je Brücke (nur die gemessenen)
EINST = [(bt, fz) for bt in BAUARTEN for fz in FLOTTEN]    # die sechs Einstellungen der Anlage

# Der Zug (alles Annahmen ohne Beleg, siehe README)
ZUEGE = (2.0, 6.0, 10.0)                               # Ankunft der Züge in Stunden ab Laufbeginn
ZUG_CONTAINER, ZUG_BLOECKE = 54, 2                     # Container und benachbarte Blöcke je Zug
ZUG_ABHOLUNG = 0.5                                     # Anteil Abholungen
FAHRT_MIN = 4                                          # Fahrt Bahnhof–Block in Minuten
SPIELE = (60, 120, 240)                                # Spiel des Bahnkrans je Container in Sekunden (der Takt der Zubringer)
SPIEL_STANDARD = 120
FRIST_STANDARD_H = 3                                   # Frist des Zuges in Stunden
RESERVE_MIN = 90                                       # Reserve von B3 in Minuten
UEBERSCHLAG_KRANARBEIT_MIN = 82                        # Überschlag vor der Messung: Kranarbeit eines Zuges (54 Container auf 2 Blöcken) je Block in Minuten
UEBERSCHLAG_FREI = {LADEN: 8, LOESCHEN: 23}            # Überschlag vor der Messung: Zugdauer in Stunden, wenn der Zug nur die freie Kranleistung bekommt (B1)


def untergrenze_min(spiel_s: float) -> float:
    """Kleinste Zugdauer in Minuten: Der letzte der 54 Zubringer kommt erst nach Fahrt + 53 · Spiel an (sein Auftrag dauert dann noch)."""
    return FAHRT_MIN + (ZUG_CONTAINER - 1) * spiel_s / 60.0


def frist_passend_min(spiel_s: float) -> float:
    """Frist, die zum Takt passt: Untergrenze plus 70 Minuten (so in der Taktmessung)."""
    return untergrenze_min(spiel_s) + 70


# Bahnregel
KEIN_ZUG = "kein"
REGELN = ("B0", "B1", "B2", "B3")
REGEL_NAME = {KEIN_ZUG: "kein Zug", "B0": "B0: Bahn wie Lkw", "B1": "B1: See vor Bahn", "B2": "B2: Bahn vor allem", "B3": "B3: Bahn vor, wenn dringend"}
REGEL_KURZ = {KEIN_ZUG: "kein Zug", "B0": "B0", "B1": "B1", "B2": "B2", "B3": "B3"}
REGEL_STANDARD = "B2"
LKW = ("last", "keine")                                # Lkw bei Last* oder keine Lkw
LKW_NAME = {"last": "Lkw bei Last*", "keine": "keine Lkw"}
FRISTEN = ("drei", "passend")                          # Frist 3 h oder „zum Takt passend“ (Untergrenze + 70 min)
FRIST_NAME = {"drei": "3 Stunden", "passend": "zum Takt passend (Untergrenze + 70 min)"}
VERGLEICHE = (KEIN_ZUG, "B0", "B1", "B2", "B3", "keiner")   # B: kein Zug, eine Bahnregel oder kein Vergleich
VERGLEICH_NAME = {**REGEL_NAME, "keiner": "kein Vergleich"}
FARBE_REGEL = {KEIN_ZUG: "#7f7f7f", "B0": "#8c6bb1", "B1": "#c4652f", "B2": "#1f6feb", "B3": "#2da44e"}

# Messung
MESS_SEEDS = tuple(range(8000, 8050))
SEED_MAX, DEFAULT_SEED = 999999, 201
LAUFLAENGE_H = 100                                     # Schranke der Lauflänge (F7)
SOLL_LAEUFE = 6900                                     # 4 200 Raster, 1 800 Empfindlichkeit, 900 Taktmessung
SZENE_AB_H = 2.25                                      # die Draufsicht beginnt zu diesem Zeitpunkt (der erste Zug kommt nach 2 Stunden)
SZENE_DAUER_S = 600                                    # und zeigt diese Zeitspanne

# Schwellen der Vormessung (F1 bis F7), unverändert in der Bestätigung
SCHWELLE_F1 = 0.5                                      # B1 hält die Frist in weniger als 50 % der Züge
SCHWELLE_F2 = 0.9                                      # B2 in mindestens 90 %
DEUTLICH_PROZENT, DEUTLICH_SE = 2.0, 2.0               # „deutlich“ beim Umschlag (F3, F6b)
DEUTLICH_WARTEN_PROZENT = 10.0                         # „deutlich“ bei Wartezeiten (F4)
F5_HALTEN, F5_PP = 0.9, 1.0                            # F5: B3 hält mindestens 90 % und spart mindestens 1 Pp gegen B2
MEHRHEIT = 5                                           # „in mindestens 5 von 6 Einstellungen“ je Betrieb (F1 bis F4)
MEHRHEIT_F5 = 4                                        # „in mindestens 4 von 6“ (F5)

# Empfindlichkeit: je eine Änderung gegen den Standard, nur Rahmen, 6 Fahrzeuge, Regeln B1, B2, B3
EMP_BAUART, EMP_FLOTTE = an.RAHMEN, 6
EMP_NAME = {"": "Standard (54 Container auf 2 Blöcken, Fahrplan 2 / 6 / 10 h, Frist 3 h, Spiel 120 s)",
            "E1": "E1: 90 Container auf 3 Blöcken", "E2": "E2: 30 Container auf 2 Blöcken", "E3": "E3: Fahrplan alle 2 Stunden (Stunde 2, 4, 6, 8, 10)",
            "E4": "E4: Frist 2 Stunden", "E5_60": "E5: Spiel 60 s (Frist 3 Stunden)", "E5_240": "E5: Spiel 240 s (Frist 3 Stunden)"}
EMPFINDLICHKEIT = ("E1", "E2", "E3", "E4", "E5_60", "E5_240")
EMP_REGELN = ("B1", "B2", "B3")

# Presets: Werte wie die Regler; fehlende Regler bedeuten Standard (die Hilfetexte nennen keine Zahlen)
PRESETS = {
    "Ohne Zug gegen mit Zug": {"regel": "B2", "vergleich": KEIN_ZUG},
    "Ohne Vorrang gegen Vorrang": {"regel": "B2", "vergleich": "B1"},
    "Vorrang, wenn dringend": {"regel": "B3", "vergleich": "B2"},
    "Langsamer Takt, falsche Frist": {"regel": "B2", "vergleich": "B1", "spiel": 240, "frist": "drei"},
}
PRESET_HELP = {
    "Ohne Zug gegen mit Zug": "Laden mit ATT und Übergaberahmen, 6 Fahrzeuge je Brücke, Lkw bei Last*: A hat den Zug mit Vorrang (B2), B hat keinen Zug. Derselbe Zufalls-Seed, der Zug kostet das Schiff Umschlag.",
    "Ohne Vorrang gegen Vorrang": "Dieselbe Anlage: A gibt dem Zug absoluten Vorrang am Stapelkran (B2), B lässt das Schiff vor (B1). Hinter dem Schiff (B1) hält der Zug seine Frist kaum; mit Vorrang (B2) hält er sie in diesen Messungen, und das Schiff zahlt dafür.",
    "Vorrang, wenn dringend": "A gibt dem Zug erst Vorrang, wenn er älter ist als Frist minus Reserve (B3), B immer (B2): Wie viel des Preises spart das Warten?",
    "Langsamer Takt, falsche Frist": "Der Bahnkran braucht 240 Sekunden je Container, die Frist bleibt bei 3 Stunden: Sie liegt unter der rechnerischen Untergrenze der Zugdauer, auch mit Vorrang hält kein Zug sie.",
}

# Überschlag vor der Messung (Vormessung, Abschnitt 1.4): Kranzeit des Zuges im Verhältnis zur Seekranzeit der Blöcke (Auslastung Bahn zu Auslastung See)
UEBERSCHLAG_BAHN_ZU_SEE = 13

# Nebenmessungen vor dem Bau (stueck7/ERGEBNIS-S2.md, Auftragsfenster W = 4; nicht in precomputed.json und nicht im Test)
NEBEN_KENNZ = "nicht in precomputed.json und nicht im Test"
NEBEN_FENSTER_LAEUFE = 62_208                          # Läufe mit Zug und Fenster 1, 2 und 4 (Fenster 4: 2 592 je Zugart und Spiel), keiner verklemmt
NEBEN_OHNE_FENSTER = {"mit_zug": (6_442, 20_736), "ohne_zug": (196, 648)}   # ohne Fenster: Läufe mit Verklemmung oder Fehler von allen (beim Laden verklemmt schon der Kern)
