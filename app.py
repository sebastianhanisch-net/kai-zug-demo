"""Der Zug kommt: Was kostet Vorrang für die Bahn? - interaktive Konzept-Demo
Sebastian Hanisch - Operations Research und Machine Learning

Ereignisdiskretes Modell der Seeseite eines Containerterminals (Brücken, Fahrzeuge, Stapelkräne) mit einer Landseite, an der Lkw und ein Zug am selben Stapelkran stehen: Der Zug bringt seine Container
als gebündelten Zubringerstrom und hat eine Frist. Die Demo fragt, ob der Zug ohne Vorrang seine Frist hält, was der Vorrang das Schiff und den Lkw kostet und ob ein Mittelweg den Preis senkt.
Alle Werte der Anlage und des Zuges sind Annahmen; das Modell ist nicht validiert. Kern: tk_*.py und ts_*.py (Kopie aus der gemeinsamen Quelle der Reihe), Seite und Auswertung: zug_*.py.

Lauffähig mit: streamlit run app.py
"""
# ruff: noqa: E402  (die Hilfsimporte stehen absichtlich hinter dem ersten Aufruf von modul_frisch)

import streamlit as st

import modul_frisch

modul_frisch.aktualisieren(__file__)      # vor den Hilfsimporten: nach einem Update neu laden

import zug_constants as C
import zug_evaluation as ev
import zug_szene
import zug_urteile as u
import zug_visualization as vis
from zug_layout import dunkles_design, kopf_css
from zug_pdf_export import bericht
from zug_presets import (
    bounds,
    init_session_state_defaults,
    load_permalink_settings,
    randomize_seed,
    sidebar_presets,
    sync_query_params,
)

modul_frisch.aktualisieren(__file__)      # zweiter Aufruf: Stand der eben erst geladenen Hilfsmodule merken

komma = ev.komma
STUECK_1 = "https://sebastianhanisch-kai-entkopplung-demo.streamlit.app"
STUECK_2 = "https://sebastianhanisch-kai-zuteilung-demo.streamlit.app"
STUECK_3 = "https://sebastianhanisch-kai-vorab-demo.streamlit.app"
STUECK_4 = "https://sebastianhanisch-kai-ladefolge-demo.streamlit.app"
STUECK_5 = "https://sebastianhanisch-kai-schiff-lkw-demo.streamlit.app"
STUECK_6 = "https://sebastianhanisch-kai-lager-demo.streamlit.app"

st.set_page_config(page_title="Der Zug kommt – Sebastian Hanisch", layout="wide")


@st.cache_resource(show_spinner=False)
def _vorgerechnet():
    return ev.lade_precomputed()


@st.cache_data(show_spinner=False, max_entries=32)
def _lauf(betrieb, bauart, fahrzeuge, regel, lkw, spiel, frist, seed):
    """Ein Lauf, auf das eingedampft, was die Seite braucht (das Protokoll selbst wäre zu groß für den Zwischenspeicher)."""
    r = ev.lauf(betrieb, bauart, fahrzeuge, regel, lkw, spiel, frist, seed)
    try:
        r.szene = zug_szene.szene(r.kopf, r.saetze, von=int(C.SZENE_AB_H * 3_600_000), dauer_s=C.SZENE_DAUER_S)
    except Exception:                                   # eine Draufsicht ist nur ein Zusatz
        r.szene = None
    r.kopf, r.saetze = None, None
    return r


# Fester Kopf: nur der Titel bleibt beim Scrollen oben (Stylesheet in zug_layout.py).
st.html(kopf_css(dunkles_design()))
with st.container(key="kopf"):
    st.title("🚆 Der Zug kommt: Was kostet Vorrang für die Bahn?")
st.markdown(
    """
In den ersten Stücken geht es um die **Seeseite**; im fünften kamen die **Lkw** dazu, die am selben Stapelkran stehen wie das Schiff. Jetzt kommt ein **Zug**: Er bringt (oder holt) seine Container nicht einzeln, sondern als **gebündelten
Zubringerstrom**, und er hat eine **Frist**: Der letzte Container soll nach drei Stunden bedient sein. Wer am Stapelkran Vorrang hat, entscheidet eine **Bahnregel**. Diese Demo fragt: **Hält der Zug seine Frist, wenn er sich
hinten anstellt? Was kostet es Schiff und Lkw, wenn er Vorrang bekommt? Und lohnt sich ein Mittelweg?** Alle Werte der Anlage und des Zuges sind **angenommen**; das Modell ist **nicht validiert**. Siebtes Stück der Reihe zum
Containerterminal, nach [Wie viele Fahrzeuge braucht eine Brücke?](%s), [Zählen oder rechnen](%s), [Vorab auslagern](%s), [Freiheit in der Ladefolge](%s), [Schiff oder Lkw](%s) und [Das Gedächtnis des Lagers](%s)
""" % (STUECK_1, STUECK_2, STUECK_3, STUECK_4, STUECK_5, STUECK_6)
)

with st.expander("So funktioniert die Anlage", expanded=True):
    st.markdown(
        """
Die Seeseite ist die der ersten Stücke: Drei Brücken **laden** oder **löschen** je 500 Container, ein gemeinsamer Pool von Fahrzeugen fährt zwischen Brücken und den sechs Blöcken des Lagers, jeder Block hat einen
**Stapelkran** und vier **Landplätze**, die die Lkw und der Zug **teilen**. Die Lkw kommen bei **Last\\*** (Laden 4, Löschen 2 je Stunde und Block) und werden nach der festen Landregel „älteste zuerst“ bedient. Das
**Auftragsfenster** (W = 4) ist fest.

**Der Zug** kommt zu den Stunden 2, 6 und 10 und bringt **54 Container auf zwei benachbarten Blöcken**; jeder Container ist mit der Wahrscheinlichkeit 0,5 eine Abholung (vom Lager auf den Zug), sonst eine Anlieferung (vom Zug ins Lager), an einer
zufälligen Position des Blocks. Nach einer Fahrt von 4 Minuten kommt sein **Zubringer** k zur Zeit Ankunft + Fahrt + k · **Spiel**: Der Bahnkran setzt alle 120 Sekunden einen Container ab oder nimmt einen auf, ein **fester Takt**, kein
Server. Jeder Zubringer ist ein Auftrag einer **dritten Klasse** am Stapelkran des Blocks, neben den Aufträgen der Brücken und der Lkw. Die **Zugdauer** reicht von der Ankunft des Zuges bis zur Abfahrt des letzten Zubringers vom Landplatz (bei Anlieferungen vor dem Einlagern); die **Frist**
(Standard 3 Stunden) ist **gehalten**, wenn die Zugdauer sie nicht überschreitet. Die Untergrenze der Zugdauer ist Fahrt + 53 · Spiel (bei 120 s: 1,83 Stunden).

**Die Bahnregel** entscheidet, welcher Auftrag am Kran als Nächster dran ist: **B0** nimmt den ältesten Auftrag aller drei Klassen (bei gleichem Alter Schiff vor Lkw vor Bahn), **B1** („See vor Bahn“) nimmt die Bahn nur, wenn kein
Schiffsauftrag wählbar ist (dann den älteren von Lkw und Bahn; sonst den ältesten von Schiff und Lkw), **B2** („Bahn vor allem“) gibt der Bahn absoluten Vorrang, und **B3** verhält sich wie B1, bis ein Zug älter ist als Frist minus Reserve (90 Minuten), und danach wie B2.

**Gemessen** wird der **Umschlag je Brückenstunde** (Maß „ganz“): 500 Container geteilt durch die Stunden, bis die **letzte** Brücke fertig ist. Der **Verlust** ist der Umschlag gegen den Lauf ohne Zug (mit denselben Lkw) und demselben
Zufalls-Seed, in Prozent (Differenzen von Verlusten in Prozentpunkten, Pp). Der Zufalls-Seed legt die Dauern der Brücke, die Zufallszahlen der Lkw und die Container des Zuges fest und ist für A und B derselbe.
        """
    )

st.caption("🔗 Die Adresszeile oben spiegelt Ihre aktuelle Konfiguration wider – einfach kopieren, um ein Szenario zu teilen.")

load_permalink_settings()
init_session_state_defaults()

with st.sidebar:
    sidebar_presets()  # Schnellstart oben, das aktive Preset ist hervorgehoben
    st.header("⚙️ Anlage")
    betrieb = st.radio("Betrieb", C.BETRIEBE, key="betrieb", format_func=C.BETRIEB_NAME.get, help="Laden oder Löschen: Die Lkw und der Zug laden oder löschen mit dem Schiff in derselben Richtung.")
    bauart = st.radio("Bauart", C.BAUARTEN, key="bauart", format_func=C.BAUART_NAME.get)
    fahrzeuge = st.select_slider("Fahrzeuge je Brücke", C.FLOTTEN, key="fahrzeuge", help="Der Pool aller Fahrzeuge ist dreimal so groß. Nur die gemessenen Werte.")
    st.header("🚆 Zug und Lkw")
    regel = st.radio("Bahnregel (A)", (C.KEIN_ZUG, *C.REGELN), key="regel", format_func=C.REGEL_NAME.get,
                     help="Wer am Stapelkran Vorrang hat. B0: der älteste Auftrag; B1: See vor Bahn; B2: Bahn vor allem; B3: wie B1, bis der Zug dringend wird (älter als Frist minus Reserve). „kein Zug“: der Lauf ohne Zug.")
    lkw = st.radio("Lkw", C.LKW, key="lkw", format_func=C.LKW_NAME.get,
                   help="Lkw bei Last* (Laden 4, Löschen 2 je Stunde und Block) oder keine Lkw. Ohne Lkw sind nur die Regeln B1 und B2 bei Spiel 120 s vorgerechnet.")
    st.header("🔀 Vergleich")
    vergleich = st.radio("B (Vergleich)", C.VERGLEICHE, key="vergleich", format_func=C.VERGLEICH_NAME.get,
                         help="B bekommt denselben Zufalls-Seed, dieselbe Anlage, dieselben Lkw, denselben Takt und dieselbe Frist, nur die Bahnregel ist eine andere. Gleiche Einstellung wie A: nur ein Ergebnis.")
    st.header("⏱️ Takt und Frist")
    ohne_zug = regel == C.KEIN_ZUG and vergleich in (C.KEIN_ZUG, "keiner")
    spiel = st.select_slider("Spiel des Bahnkrans (Sekunden je Container)", C.SPIELE, key="spiel", disabled=ohne_zug,
                             help="Der Takt der Zubringer: Zubringer k kommt Fahrt + k · Spiel nach der Ankunft des Zuges. Ohne Zug ohne Wirkung.")
    frist = st.radio("Frist des Zuges", C.FRISTEN, key="frist", format_func=C.FRIST_NAME.get, disabled=ohne_zug,
                     help="3 Stunden, oder passend zum Takt: rechnerische Untergrenze der Zugdauer plus 70 Minuten (so in der Taktmessung). Ohne Zug ohne Wirkung.")
    frist_min = ev.frist_min(frist, spiel)
    st.caption("Frist: %s Minuten; Untergrenze der Zugdauer: %s Minuten (Fahrt %d min + 53 · Spiel)." % (ev.tausend(frist_min), ev.tausend(C.untergrenze_min(spiel)), C.FAHRT_MIN))
    st.caption("Brücken (3), Blöcke (6), Landplätze (4), Container (500 je Brücke), der Zug (54 Container auf 2 Blöcken, Fahrplan Stunde 2, 6 und 10), die Landregel und das Auftragsfenster (4) sind fest.")
    st.markdown("**Zufalls-Seed dieses Laufs**")
    seed = st.number_input("Zufalls-Seed", *bounds("seed"), key="seed", step=1)
    st.button("🎲 Neue Container und Dauern erzeugen", width="stretch", on_click=randomize_seed)
    st.caption("Ändert nur den einen Lauf (Draufsicht und große Zahlen). Die Mittel und Experimente beruhen auf festen Zufalls-Seeds.")

sync_query_params({"betrieb": betrieb, "bauart": bauart, "fahrzeuge": int(fahrzeuge), "regel": regel, "lkw": lkw, "spiel": int(spiel), "frist": frist, "vergleich": vergleich, "seed": int(seed)})

daten = _vorgerechnet()
e_sel = (bauart, int(fahrzeuge))
regel_a = regel
regel_b = None if vergleich == "keiner" else vergleich
zwei = regel_b is not None and regel_b != regel_a
gezeigt = [regel_a, regel_b] if zwei else [regel_a]
bezug = C.KEIN_ZUG                                  # der Lauf ohne Zug (mit denselben Lkw) ist der Bezug des Verlusts


def text_von(r):
    return C.REGEL_NAME[r] + (", ohne Lkw" if lkw == "keine" else "")


def _argumente(r):
    """Spiel und Frist spielen ohne Zug keine Rolle: für den Zwischenspeicher auf den Standard setzen."""
    if r == C.KEIN_ZUG:
        return (C.SPIEL_STANDARD, "drei")
    return (int(spiel), frist)


with st.spinner("Läufe werden gerechnet …"):
    laeufe = {r: _lauf(betrieb, bauart, int(fahrzeuge), r, lkw, *_argumente(r), int(seed)) for r in dict.fromkeys([*gezeigt, bezug])}


def _name(r) -> str | None:
    return ev.fall(r, lkw, *_argumente(r), bauart, int(fahrzeuge))


def _vorgerechnete_werte(r, feld="ganz"):
    """Werte aller Zufalls-Seeds der aktuellen Einstellung, oder None, wenn sie nicht vorgerechnet ist."""
    n = _name(r)
    z = None if n is None else daten["zellen"].get(ev.schluessel_fall(betrieb, bauart, int(fahrzeuge), n))
    return None if z is None else z[feld]


def _mittel_text(r, feld, einheit="", stellen=1, faktor=1):
    w = _vorgerechnete_werte(r, feld)
    if w is None:
        return "Mittel: nicht vorgerechnet"
    w = [x for x in ev.beendet(w) if x is not None]
    return "Mittel: –" if not w else "Mittel: %s%s" % (ev.tausend(faktor * ev.mittel(w), stellen), einheit)


def _verlust_lauf(r):
    """Verlust des einen Laufs gegen den Lauf ohne Zug mit demselben Zufalls-Seed in Prozent; None beim Bezug selbst oder bei einem verklemmten Lauf."""
    lauf, ref = laeufe[r], laeufe[bezug]
    if r == bezug or lauf.verklemmt or ref.verklemmt:
        return None
    return 100 * (1 - lauf.werte["ganz"] / ref.werte["ganz"])


def _verlust_mittel_text(r):
    if r == bezug:
        return "Lauf ohne Zug: Bezug"
    if lkw != "last" or _name(r) is None:
        return "Mittel: nicht vorgerechnet"
    return "Mittel: %s %%" % ev.tausend(u.verlust(daten, betrieb, e_sel, _name(r)), 1)


# --- Draufsicht ----------------------------------------------------------------------------------------------------------------------------

st.markdown("## 🗺️ Draufsicht")
if zwei:
    if st.session_state.get("draufsicht_lauf") not in gezeigt:      # ein Wert aus einer früheren Einstellung gilt nicht mehr
        st.session_state.pop("draufsicht_lauf", None)
    welche = st.radio("Gezeigt wird", gezeigt, horizontal=True, key="draufsicht_lauf", format_func=text_von)
else:
    welche = regel_a
if laeufe[welche].szene:
    st.caption("%d Minuten, beginnend %s Stunden nach Beginn des Laufs (der erste Zug kommt nach 2 Stunden); %sderselbe Zufalls-Seed. Die Draufsicht rechnet nichts, sie spielt das Protokoll des Laufs ab. Die Zähler darin gelten nur "
               "für diesen Ausschnitt. Ein Container des Zuges am Landplatz hat einen gelben Balken; vor dem Block steht die Schlange der Lkw und die des Zuges getrennt, der Stapelkran ist gelb, wenn er einen Zubringer bedient."
               % (C.SZENE_DAUER_S // 60, komma(C.SZENE_AB_H, 2), "für beide Läufe derselbe Zeitpunkt, " if zwei else ""))
    st.iframe(zug_szene.seite([("%s, %d Fahrzeuge je Brücke, %s" % (text_von(welche), fahrzeuge, C.BETRIEB_NAME[betrieb]), laeufe[welche].szene)], dunkles_design()), height="content")
else:
    st.warning("Keine Draufsicht für diesen Lauf.")

# --- Ergebnis ------------------------------------------------------------------------------------------------------------------------------

st.markdown("## 🎯 Ergebnis")
st.caption("Große Zahl: der eine Lauf mit dem eingestellten Zufalls-Seed. Darunter: Mittel über %d vorgerechnete Läufe mit festen Zufalls-Seeds (nur für die gemessenen Einstellungen)." % len(C.MESS_SEEDS))

a = laeufe[regel_a]
b = laeufe[regel_b] if zwei else None
spalten = st.columns(len(gezeigt))
for spalte, r in zip(spalten, gezeigt):
    lauf = laeufe[r]
    with spalte:
        st.markdown("**%s: %s**" % ("A" if r == regel_a else "B", text_von(r)))
        if lauf.verklemmt:
            st.error("Verklemmt nach %s h." % komma(lauf.stand_ms / 3_600_000))
            continue
        v = lauf.werte
        ref = b if (zwei and r == regel_a and not b.verklemmt) else None
        zug = bool(lauf.zuege)
        m1, m2 = st.columns(2)
        m3, m4 = st.columns(2)
        m5, m6 = st.columns(2)
        m1.metric("Umschlag je Brückenstunde", komma(v["ganz"]),
                  delta=("%s %% gegen B" % ev.vorzeichen(100 * (v["ganz"] / ref.werte["ganz"] - 1)).replace("−", "-")) if ref else None,    # mit ASCII-Minus: nur so färbt Streamlit rot
                  help="500 Container je Brücke geteilt durch die Stunden, bis die letzte Brücke fertig ist. Brückengrenze dieses Laufs: %s." % komma(v["g"]))
        m1.caption(_mittel_text(r, "ganz"))
        verlust = _verlust_lauf(r)
        m2.metric("Verlust gegen den Lauf ohne Zug", "–" if verlust is None else "%s %%" % komma(verlust),
                  help="100 · (1 − Umschlag / Umschlag ohne Zug) mit demselben Zufalls-Seed und denselben Lkw. Negativ: mehr Umschlag als ohne Zug. Beim Lauf ohne Zug selbst gibt es keinen Verlust.")
        m2.caption(_verlust_mittel_text(r))
        m3.metric("Züge, die ihre Frist halten", "–" if not zug else "%d von %d" % (sum(1 for x in lauf.zuege if x[2]), len(lauf.zuege)),
                  help="Ein Zug hält seine Frist, wenn die Zugdauer (Ankunft bis Abfahrt des letzten Zubringers vom Landplatz) die Frist nicht überschreitet. Frist dieses Laufs: %s Minuten." % ev.tausend(frist_min))
        m3.caption(_mittel_text(r, "frist_gehalten", " %", 0, 100) if zug else "kein Zug")
        m4.metric("Zugdauer im Mittel", "–" if not zug else "%s h" % komma(v["zugdauer_mittel_s"] / 3600, 2),
                  help="Von der Ankunft des Zuges bis zur Abfahrt des letzten Zubringers vom Landplatz. Größte Zugdauer dieses Laufs: %s h." % ("–" if not zug else komma(v["zugdauer_max_s"] / 3600, 2)))
        m4.caption(_mittel_text(r, "zugdauer_mittel_s", " h", 2, 1 / 3600) if zug else "kein Zug")
        m5.metric("Kranwartezeit der Lkw", "–" if lkw == "keine" or v["lkw_kran_s"] is None else "%s s" % komma(v["lkw_kran_s"], 0),
                  help="Mittlere Wartezeit eines Lkw vom Landplatz bis zum Beginn der Kranarbeit.")
        m5.caption(_mittel_text(r, "lkw_kran_s", " s", 0) if lkw == "last" else "keine Lkw")
        m6.metric("Zubringer: Wartezeit bis zum Kran", "–" if not zug else "%s s" % komma((v["zub_platz_s"] or 0) + (v["zub_kran_s"] or 0), 0),
                  help="Mittlere Zeit eines Zubringers vor dem Landplatz plus die Zeit vom Landplatz bis zum Kranbeginn.")
        m6.caption("kein Zug" if not zug else "Platz %s s, Kran %s s" % (komma(v["zub_platz_s"] or 0, 0), komma(v["zub_kran_s"] or 0, 0)))
        st.caption("Auslastung des Stapelkrans bis zum Schiffsende: See %s %%, Lkw %s %%, Bahn %s %% (Mittel der Blöcke)." % (komma(100 * v["ausl_see"], 0), komma(100 * v["ausl_land"], 0), komma(100 * v["ausl_bahn"], 0)))
        if zug:
            st.caption("Züge: " + "; ".join("Ankunft %s h, Dauer %s min%s" % (komma(x[0], 1), komma(x[1], 0), "" if x[2] else " (Frist überschritten)") for x in lauf.zuege))

verlust_a = _verlust_lauf(regel_a)
art_einzel, text_einzel = u.verdict_einzel(text_von(regel_a), a, text_von(regel_b) if zwei else None, b, verlust_a)
getattr(st, art_einzel)(text_einzel)
text_paar = None
if zwei:
    ua, ub = _vorgerechnete_werte(regel_a), _vorgerechnete_werte(regel_b)
    if ua is None or ub is None:
        st.caption("Für diesen Vergleich sind keine Mittel vorgerechnet.")
    else:
        art_paar, text_paar = u.verdict_paar(text_von(regel_a), text_von(regel_b), ua, ub)
        getattr(st, art_paar)(text_paar)

kennzahlen = []
for r in gezeigt:
    lauf = laeufe[r]
    kennzahlen.append((text_von(r), "verklemmt nach %s h" % komma(lauf.stand_ms / 3_600_000) if lauf.verklemmt else
                       "%s Container je Brückenstunde%s" % (komma(lauf.werte["ganz"]), "" if not lauf.zuege else
                                                            ", %d von %d Zügen halten ihre Frist" % (sum(1 for x in lauf.zuege if x[2]), len(lauf.zuege)))))
einstellungen = [("Betrieb", C.BETRIEB_NAME[betrieb]), ("Bauart", C.BAUART_NAME[bauart]), ("Fahrzeuge je Brücke", int(fahrzeuge)), ("Bahnregel A", C.REGEL_NAME[regel_a]), ("Lkw", C.LKW_NAME[lkw]),
                 ("Vergleich B", C.VERGLEICH_NAME[vergleich]), ("Spiel des Bahnkrans", "%d s" % spiel), ("Frist", "%s Minuten" % ev.tausend(frist_min)), ("Zufalls-Seed", int(seed))]
st.download_button("📄 Bericht als PDF", data=bericht("Der Zug kommt", einstellungen, kennzahlen, [t for t in (text_einzel, text_paar) if t]),
                   file_name="der_zug_kommt.pdf", mime="application/pdf", on_click="ignore")

st.markdown("---")


def _tabelle(kopf, zeilen):
    return "\n".join(["| %s |" % " | ".join(kopf), "|%s|" % "|".join("---" for _ in kopf)] + ["| %s |" % " | ".join(z) for z in zeilen])


S_ANZ = len(C.MESS_SEEDS)

# --- Experiment 1 --------------------------------------------------------------------------------------------------------------------------

st.subheader("🔬 Hält der Zug seine Frist?")
R1 = u.fristen(daten)
st.caption("Links: Anteil der Züge, die ihre Frist von 3 Stunden halten, je Bahnregel (Mittel der sechs Einstellungen: 3 Bauarten × 3 und 6 Fahrzeuge je Brücke, je %d Zufalls-Seeds, Lkw bei Last*). Rechts: mittlere Zugdauer gegen die Frist." % S_ANZ)
st.plotly_chart(vis.fristen(R1["mittel"], R1["dauer_mittel"]), width="stretch", key="abb_fristen")
art, text = u.verdict_fristen(R1)
getattr(st, art)(text)

st.markdown("---")

# --- Experiment 2 --------------------------------------------------------------------------------------------------------------------------

st.subheader("🔬 Was kostet der Vorrang das Schiff?")
R2 = u.preis(daten)
st.caption("Verlust an Umschlag gegen den Lauf ohne Zug (Prozentpunkte von U₀, Mittel der sechs Einstellungen und %d Zufalls-Seeds). Hinter dem Schiff (B1) kostet der Zug im Mittel wenig, aber er hält seine Frist kaum; "
           "mit Vorrang (B2) kostet er am meisten." % S_ANZ)
st.plotly_chart(vis.preis(R2["verlust"]), width="stretch", key="abb_preis")
art, text = u.verdict_preis(R2)
getattr(st, art)(text)

st.markdown("---")

# --- Experiment 3 --------------------------------------------------------------------------------------------------------------------------

st.subheader("🔬 Und was kostet es den Lkw?")
R3 = u.lkw(daten)
st.caption("Anstieg der Kranwartezeit der Lkw unter B2 gegen B1 in Prozent (Mittel gegen Mittel über %d Zufalls-Seeds); die gestrichelte Linie ist die Schwelle von %d %%. Links für jede Einstellung beim Takt von 120 s, "
           "rechts für die Takte von 60, 120 und 240 s (Frist passend zum Takt; Rahmen, 6 Fahrzeuge je Brücke)." % (S_ANZ, C.DEUTLICH_WARTEN_PROZENT))
st.plotly_chart(vis.lkw(R3["je_einstellung"], R3["je_takt"]), width="stretch", key="abb_lkw")
art, text = u.verdict_lkw(R3)
getattr(st, art)(text)

st.markdown("---")

# --- Experiment 4 --------------------------------------------------------------------------------------------------------------------------

st.subheader("🔬 Vorrang erst, wenn es dringend wird")
R4 = u.dringend(daten)
st.caption("B3 verhält sich wie B1, bis ein Zug älter ist als Frist minus Reserve (%d Minuten), und dann wie B2. Links: Anteil der Züge, die ihre Frist halten; rechts: was B3 gegenüber B2 an Umschlag spart (Prozentpunkte von U₀). "
           "Die gestrichelten Linien sind die Schwellen von 90 %% und 1 Pp (Mittel über %d Zufalls-Seeds)." % (C.RESERVE_MIN, S_ANZ))
st.plotly_chart(vis.dringend(R4["halten"], R4["spar"]), width="stretch", key="abb_dringend")
art, text = u.verdict_dringend(R4)
getattr(st, art)(text)

st.markdown("---")

# --- Experiment 5 --------------------------------------------------------------------------------------------------------------------------

st.subheader("🔬 Hängt es am Takt?")
R5 = u.takt(daten)
st.caption("Anteil der Züge, die ihre Frist halten, bei einem Spiel des Bahnkrans von 60, 120 und 240 Sekunden je Container (Rahmen, 6 Fahrzeuge je Brücke, Lkw bei Last*; Mittel über %d Zufalls-Seeds). "
           "Links die ursprüngliche Fassung mit der festen Frist von 3 Stunden, rechts mit der Frist passend zum Takt (Untergrenze der Zugdauer + 70 Minuten)." % S_ANZ)
st.plotly_chart(vis.takt(R5["drei"], R5["passend"]), width="stretch", key="abb_takt")
art, text = u.verdict_takt(R5)
getattr(st, art)(text)
zeilen = []
for b_ in C.BETRIEBE:
    for s_ in C.SPIELE:
        x, c = R5["f6b"]["je"][(b_, s_)], R5["f6c"][(b_, s_)]
        zeilen.append([C.BETRIEB_NAME[b_], "%d s" % s_, "%s min" % ev.tausend(x["frist_min"]), "%s min" % ev.tausend(C.untergrenze_min(s_)), "%s %%" % komma(100 * x["a1"]), "%s %%" % komma(100 * x["a2"]),
                       "%s Pp" % komma(c["pp"]), "%s %%" % ev.vorzeichen(c["lkw_prozent"]), "%s %%" % komma(100 * c["b3_halt"]), "%s Pp" % ev.vorzeichen(c["b3_spar"], 2)])
st.caption("Preis nach Takt (Frist passend zum Takt; Mittel über %d Zufalls-Seeds): Der Preis des Vorrangs in Prozentpunkten von U₀ und der Anstieg der Lkw-Kranwartezeit unter B2 gegen B1, dazu B3." % S_ANZ)
st.markdown(_tabelle(["Betrieb", "Spiel", "Frist", "Untergrenze der Zugdauer", "B1 hält", "B2 hält", "B2 gegen B1", "Kranwartezeit der Lkw", "B3 hält", "B3 spart gegen B2"], zeilen))

st.markdown("---")

# --- Experiment 6 --------------------------------------------------------------------------------------------------------------------------

st.subheader("🔬 Wie sicher sind die Annahmen?")
st.caption("Je eine Änderung gegen den Standard, für %s, %d Fahrzeuge je Brücke, mit Lkw bei Last* (Mittel über %d Zufalls-Seeds): Anteil der Züge, die ihre Frist halten, unter B1, B2 und B3, und der Verlust von B2 gegen den Lauf ohne Zug."
           % (C.BAUART_NAME[C.EMP_BAUART], C.EMP_FLOTTE, S_ANZ))
EMP = u.emp_alle(daten)
zeilen = []
for name in ("", *C.EMPFINDLICHKEIT):
    zeile_ = [C.EMP_NAME[name]]
    for b_ in C.BETRIEBE:
        zeile_.append(" / ".join(komma(100 * EMP[(b_, name)][r]["anteil"], 0) for r in C.EMP_REGELN) + " %")
    zeile_.extend("%s Pp" % komma(EMP[(b_, name)]["B2"]["verlust"]) for b_ in C.BETRIEBE)
    zeilen.append(zeile_)
st.markdown(_tabelle(["Annahme", "Laden: Frist gehalten B1 / B2 / B3", "Löschen: Frist gehalten B1 / B2 / B3", "Verlust B2, Laden", "Verlust B2, Löschen"], zeilen))
UE = u.ueberschlag(daten)
st.caption("Überschlag gegen Messung (Mittel der sechs Einstellungen): Was vor der Messung angenommen war, und was die Läufe ergeben.")
st.markdown(_tabelle(["Größe", "Überschlag", "Laden gemessen", "Löschen gemessen"], [
    ["Kranarbeit eines Zuges je Block (B2)", "%d min" % C.UEBERSCHLAG_KRANARBEIT_MIN, "%s min" % komma(UE[C.LADEN]["kran_b2"]), "%s min" % komma(UE[C.LOESCHEN]["kran_b2"])],
    ["Zugdauer ohne Vorrang (B1), im Mittel", "%d h (Laden), %d h (Löschen)" % (C.UEBERSCHLAG_FREI[C.LADEN], C.UEBERSCHLAG_FREI[C.LOESCHEN]), "%s h" % komma(UE[C.LADEN]["dauer_b1"]), "%s h" % komma(UE[C.LOESCHEN]["dauer_b1"])],
    ["Kranzeit der Bahn im Verhältnis zur Seekranzeit (B2)", "%d %%" % C.UEBERSCHLAG_BAHN_ZU_SEE, "%s %%" % komma(100 * UE[C.LADEN]["verhaeltnis"], 0), "%s %%" % komma(100 * UE[C.LOESCHEN]["verhaeltnis"], 0)],
]))
art, text = u.verdict_annahmen(EMP, UE)
getattr(st, art)(text)

st.markdown("---")

# --- Experiment 7 --------------------------------------------------------------------------------------------------------------------------

st.subheader("🔬 Alle Einstellungen")
st.caption("Mittel über %d Zufalls-Seeds, Lkw bei Last*. Verlust gegen den Lauf ohne Zug in Prozentpunkten von U₀ und Anteil der Züge, die ihre Frist halten, für B0 bis B3 und beide Betriebe; fett: B2 hält die Frist, B1 nicht." % S_ANZ)
zeilen = []
for x in u.tabelle_alle(daten):
    fett = x["halten"]["B2"] >= C.SCHWELLE_F2 and x["halten"]["B1"] < C.SCHWELLE_F1
    zeile_ = [C.BETRIEB_NAME[x["betrieb"]], u.e_text(x["e"]), komma(x["u0"])]
    zeile_.extend("%s Pp, %s %%" % (komma(x["verlust"][r]), komma(100 * x["halten"][r], 0)) for r in C.REGELN)
    zeilen.append([("**%s**" % z) if fett and i < 2 else z for i, z in enumerate(zeile_)])
st.markdown(_tabelle(["Betrieb", "Einstellung", "Umschlag ohne Zug"] + ["%s: Verlust, Frist gehalten" % r for r in C.REGELN], zeilen))
with st.expander("Alle %d Zellen (Betrieb × Bauart × Fahrzeuge × Fall)" % len(daten["zellen"])):
    st.dataframe([{"Betrieb": C.BETRIEB_NAME[k.split("|")[0]], "Bauart": C.BAUART_KURZ[k.split("|")[1]], "Fahrzeuge je Brücke": int(k.split("|")[2]), "Fall": k.split("|")[3],
                   "Umschlag (Mittel)": round(ev.mittel(ev.beendet(z["ganz"])), 2), "Standardfehler": round(ev.standardfehler(ev.beendet(z["ganz"])), 3)}
                  for k, z in daten["zellen"].items()], hide_index=True)
art, text = u.verdict_alle(u.erfuellt(daten))
getattr(st, art)(text)

st.markdown("---")

# --- Grenzen -------------------------------------------------------------------------------------------------------------------------------

st.subheader("🚧 Wo die Annahmen enden")
st.markdown(_tabelle(["Was das Modell annimmt oder weglässt", "Was daraus folgt"], [list(z) for z in u.grenzen(daten)]))

st.markdown("**Was vor der Messung erwartet war und nicht oder nur zum Teil bestätigt wurde**")
st.caption("Diese Erwartungen hat die Messung auf den Zufalls-Seeds der Demo nicht bestanden (F6 steht als verfehlt da und wird nicht umgedeutet), nur zum Teil bestanden (sie durften teils ausbleiben) oder sie standen als Überschlag vor der Messung. "
           "Ihre Zahlen stehen hier, damit die Seite nicht nur die bestandenen Aussagen zeigt.")
st.markdown(_tabelle(["Erwartung", "Messung", "Aussage"], [[erw, bef, k] for k, erw, bef in u.verfehlt(daten)]))

st.markdown("---")

with st.expander("📐 Modellbeschreibung (Skizze)"):
    st.markdown(
        r"""
Dies ist eine Skizze; sie nennt die wesentlichen Werte, nicht jede Ablaufregel. Zeit läuft ereignisgesteuert in ganzen Millisekunden. Die Seeseite (Anlage, Fahrzeiten, Brücke, Block und Stapelkran) ist die des ersten
Stücks mit dessen Standardwerten, die Landseite mit den Lkw die des fünften Stücks mit der festen Landregel „älteste zuerst“, das Maß das des vierten Stücks.

**Maß:** Mit $T_b$ als Zeitpunkt, zu dem Brücke $b$ ihren 500. Container fertig hat, ist der Umschlag je Brückenstunde

$$U = \frac{500}{\max_b T_b / 3600\,\text{s}}$$

und der Verlust gegen den Lauf ohne Zug mit demselben Zufalls-Seed $V = 100\,(1 - U / U_0)$ in Prozent (Differenzen in Prozentpunkten).

**Der Zug:** Zug $z$ kommt zur Zeit $T_z \in \{2, 6, 10\}$ Stunden und bringt $n = 54$ Container auf zwei benachbarte Blöcke (jeder mit Wahrscheinlichkeit 0,5 eine Abholung). Sein Zubringer $k = 0, \dots, n - 1$ kommt zur Zeit

$$t_k = T_z + F + k \cdot s$$

mit der Fahrt $F = 4$ Minuten und dem Spiel $s$ des Bahnkrans (Standard 120 Sekunden). Er stellt sich mit dem Auftrag der dritten Klasse an einem Landplatz des Blocks an (die Plätze teilt er mit den Lkw) und wartet auf den Stapelkran.
Die Zugdauer ist $D_z = e_z - T_z$, mit $e_z$ als Abfahrt des letzten Zubringers vom Landplatz; die Frist $\Phi$ ist gehalten, wenn $D_z \le \Phi$. Eine Untergrenze der Zugdauer ist

$$D_{\min} = F + (n - 1) \cdot s \quad (\text{bei } 120\ \text{s: } 4 + 53 \cdot 2 = 110 \text{ min}),$$

denn der letzte Zubringer kommt erst dann an, und sein Auftrag dauert noch. Die Frist „passend zum Takt“ ist $D_{\min} + 70$ Minuten.

**Die Bahnregel** ordnet die wählbaren Aufträge am Stapelkran eines Blocks nach ihrem Alter. B0: der älteste aller drei Klassen; B1: gibt es einen wählbaren Schiffsauftrag, der ältere von Schiff und Lkw, sonst der ältere von Lkw
und Bahn; B2: die Bahn vor allem; B3: wie B2, wenn ein wählbarer Zubringer zu einem Zug gehört, der älter ist als $\Phi - 90$ Minuten, sonst wie B1. Das Auftragsfenster $W = 4$ ist fest.

Ohne Zug ist der Lauf bitgleich dem des Land-Bausteins (Stück 5) und mit Last 0 dem Kern (in der Demo geprüft).
        """
    )

st.markdown("---")
st.caption(
    "Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – "
    "Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). "
    "Mehr zu den Demos: [Interaktive Demos](https://sebastianhanisch.net/demos.html)."
)
