"""Plotly-Abbildungen. Alle Achsen sind gesperrt, damit Touch-Scrollen nicht am Diagramm hängen bleibt."""

import plotly.graph_objects as go
from plotly.subplots import make_subplots

import zug_constants as C

FARBE_GRENZE = "#8b0000"
FARBE_BETRIEB = {C.LADEN: "#1f6feb", C.LOESCHEN: "#c4652f"}


def _fest(fig, hoehe):
    fig.update_xaxes(fixedrange=True)
    fig.update_yaxes(fixedrange=True)
    fig.update_layout(height=hoehe, margin=dict(l=10, r=10, t=90, b=10), legend=dict(orientation="h", yanchor="bottom", y=1.14, x=0), separators=", ")
    return fig


def _balken(fig, serien: dict, farben: dict, row: int, col: int, einheit: str, nachkomma: int = 1, legende: bool = True):
    """`serien`: Name → {x-Beschriftung: Wert}; je Serie ein Balken je x."""
    for name, werte in serien.items():
        fig.add_trace(go.Bar(x=list(werte), y=list(werte.values()), name=name, marker=dict(color=farben[name]), showlegend=legende,
                             hovertemplate="%{x}: %{y:." + str(nachkomma) + "f} " + einheit + "<extra>" + name + "</extra>"), row=row, col=col)


def fristen(anteile: dict, dauern: dict, frist_h: float = C.FRIST_STANDARD_H):
    """Links: Anteil der Züge, die ihre Frist gehalten haben (Prozent), je Bahnregel und Betrieb (Mittel der sechs Einstellungen); rechts: mittlere Zugdauer in Stunden gegen die Frist.
    `anteile`, `dauern`: Betrieb → Regel → Wert."""
    fig = make_subplots(rows=1, cols=2, subplot_titles=["Anteil der Züge, die ihre Frist halten (%)", "Mittlere Zugdauer (Stunden)"])
    farben = {C.BETRIEB_NAME[b]: FARBE_BETRIEB[b] for b in C.BETRIEBE}
    _balken(fig, {C.BETRIEB_NAME[b]: {C.REGEL_KURZ[r]: 100 * v for r, v in anteile[b].items()} for b in anteile}, farben, 1, 1, "%", 0)
    _balken(fig, {C.BETRIEB_NAME[b]: {C.REGEL_KURZ[r]: v for r, v in dauern[b].items()} for b in dauern}, farben, 1, 2, "h", 2, legende=False)
    for y in (100 * C.SCHWELLE_F1, 100 * C.SCHWELLE_F2):
        fig.add_hline(y=y, line=dict(color=FARBE_GRENZE, width=1, dash="dash"), row=1, col=1)
    fig.add_hline(y=frist_h, line=dict(color=FARBE_GRENZE, width=1, dash="dash"), row=1, col=2, annotation_text="Frist", annotation_position="top left")
    fig.update_yaxes(range=[0, 105], row=1, col=1)
    fig.update_layout(barmode="group")
    return _fest(fig, 380)


def preis(verluste: dict):
    """Verlust an Umschlag gegen den Lauf ohne Zug (Pp), je Bahnregel und Betrieb (Mittel der sechs Einstellungen). `verluste`: Betrieb → Regel → Pp."""
    fig = go.Figure()
    for b, je in verluste.items():
        fig.add_trace(go.Bar(x=[C.REGEL_KURZ[r] for r in je], y=list(je.values()), name=C.BETRIEB_NAME[b], marker=dict(color=FARBE_BETRIEB[b]),
                             hovertemplate="%{x}: %{y:.1f} Pp<extra>" + C.BETRIEB_NAME[b] + "</extra>"))
    fig.add_hline(y=0, line=dict(color=C.FARBE_REGEL[C.KEIN_ZUG], width=1))
    fig.update_layout(barmode="group")
    fig.update_yaxes(title="Verlust gegen den Lauf ohne Zug (Pp von U₀)", zeroline=True)
    return _fest(fig, 380)


def lkw(je_einstellung: dict, je_takt: dict):
    """Links: Anstieg der Kranwartezeit der Lkw unter B2 gegen B1 je Einstellung (Prozent); rechts: derselbe Anstieg bei den Takten 60 / 120 / 240 s (Frist passend zum Takt).
    `je_einstellung`: Betrieb → Text der Einstellung → Prozent; `je_takt`: Betrieb → Spiel → Prozent."""
    fig = make_subplots(rows=1, cols=2, subplot_titles=["Je Einstellung (Spiel 120 s)", "Je Takt (Rahmen, 6 Fahrzeuge)"])
    farben = {C.BETRIEB_NAME[b]: FARBE_BETRIEB[b] for b in C.BETRIEBE}
    _balken(fig, {C.BETRIEB_NAME[b]: v for b, v in je_einstellung.items()}, farben, 1, 1, "%", 1)
    _balken(fig, {C.BETRIEB_NAME[b]: {"%d s" % s: x for s, x in v.items()} for b, v in je_takt.items()}, farben, 1, 2, "%", 1, legende=False)
    for col in (1, 2):
        fig.add_hline(y=C.DEUTLICH_WARTEN_PROZENT, line=dict(color=FARBE_GRENZE, width=1, dash="dash"), row=1, col=col)
    fig.update_layout(barmode="group")
    fig.update_yaxes(title="Kranwartezeit der Lkw (%)", row=1, col=1)
    fig.update_xaxes(tickangle=-35, row=1, col=1)
    return _fest(fig, 420)


def dringend(halten: dict, spar: dict):
    """Links: Anteil der Züge, die unter B3 ihre Frist halten (Prozent), rechts: Umschlag, den B3 gegen B2 spart (Pp), je Einstellung. Betrieb → Text der Einstellung → Wert."""
    fig = make_subplots(rows=1, cols=2, subplot_titles=["B3 hält die Frist (%)", "B3 spart gegen B2 (Pp von U₀)"])
    farben = {C.BETRIEB_NAME[b]: FARBE_BETRIEB[b] for b in C.BETRIEBE}
    _balken(fig, {C.BETRIEB_NAME[b]: v for b, v in halten.items()}, farben, 1, 1, "%", 1)
    _balken(fig, {C.BETRIEB_NAME[b]: v for b, v in spar.items()}, farben, 1, 2, "Pp", 2, legende=False)
    fig.add_hline(y=100 * C.F5_HALTEN, line=dict(color=FARBE_GRENZE, width=1, dash="dash"), row=1, col=1)
    fig.add_hline(y=C.F5_PP, line=dict(color=FARBE_GRENZE, width=1, dash="dash"), row=1, col=2)
    fig.update_yaxes(range=[0, 105], row=1, col=1)
    fig.update_layout(barmode="group")
    fig.update_xaxes(tickangle=-35)
    return _fest(fig, 420)


def takt(frist_drei: dict, frist_passend: dict):
    """Anteil der Züge, die ihre Frist halten (Prozent), bei Spiel 60 / 120 / 240 s: links mit Frist 3 Stunden (die verfehlte Fassung von F6), rechts mit der Frist passend zum Takt (F6b).
    Beide: Regel → x-Beschriftung (Betrieb, Spiel) → Prozent."""
    fig = make_subplots(rows=1, cols=2, subplot_titles=["Frist 3 Stunden (F6 verfehlt)", "Frist passend zum Takt (F6b erfüllt)"], shared_yaxes=True)
    _balken(fig, frist_drei, C.FARBE_REGEL, 1, 1, "%", 0)
    _balken(fig, frist_passend, C.FARBE_REGEL, 1, 2, "%", 0, legende=False)
    for col in (1, 2):
        for y in (100 * C.SCHWELLE_F1, 100 * C.SCHWELLE_F2):
            fig.add_hline(y=y, line=dict(color=FARBE_GRENZE, width=1, dash="dash"), row=1, col=col)
    fig.update_yaxes(range=[0, 105], title="Züge, die ihre Frist halten (%)", row=1, col=1)
    fig.update_layout(barmode="group")
    fig.update_xaxes(tickangle=-35)
    return _fest(fig, 420)
