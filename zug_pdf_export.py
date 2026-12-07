"""Kurzer PDF-Bericht zur gewählten Einstellung (fpdf2, Kernschrift Helvetica: Umlaute gehen, Gedankenstrich und Pfeile nicht)."""

from fpdf import FPDF

ERSATZ = {"–": "-", "—": "-", "−": "-", "„": '"', "“": '"', "→": "->", "≥": ">=", "≤": "<=", "≈": "ca.", " ": " ", "…": "...", "·": "*", "φ": "phi", "₀": "0", "±": "+-"}
HINWEIS = ("Alle Werte der Anlage und des Zuges (54 Container, Fahrplan, Fahrt, Spiel des Bahnkrans, Frist) sind Annahmen, an keinem Terminal gemessen; das Modell ist nicht validiert. Der Bahnkran ist ein fester Takt, "
           "kein Server; es gibt keine Gleise und keine Verspätungen. Die Landregel ist fest (älteste zuerst), das Auftragsfenster ist 4. Fahrzeuge behindern sich nur über einen festen Zuschlag von 20 % auf die Fahrzeit (keine Staus), "
           "und der Pool der Fahrzeuge ist begrenzt. Die Zahlen gelten nur für dieses Modell.")


def pdf_text(text: str) -> str:
    """Auf den Zeichenvorrat der Kernschrift bringen und Markdown-Sterne entfernen."""
    for alt, neu in ERSATZ.items():
        text = text.replace(alt, neu)
    return text.replace("**", "").encode("latin-1", "replace").decode("latin-1")


def bericht(titel, einstellungen, kennzahlen, absaetze) -> bytes:
    """`einstellungen`, `kennzahlen`: Listen von (Name, Wert); `absaetze`: Texte."""
    pdf = FPDF()
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()

    def zeile(text, groesse=10, fett=False, hoehe=5.5):
        pdf.set_font("Helvetica", "B" if fett else "", groesse)
        pdf.multi_cell(0, hoehe, pdf_text(text), new_x="LMARGIN", new_y="NEXT")

    zeile(titel, 15, True, 8)
    for kopf, paare in (("Einstellungen", einstellungen), ("Ergebnis dieses einen Laufs", kennzahlen)):
        pdf.ln(2)
        zeile(kopf, 12, True, 7)
        for name, wert in paare:
            zeile(f"{name}: {wert}")
    pdf.ln(2)
    for text in absaetze:
        zeile(text)
        pdf.ln(1)
    pdf.ln(3)
    zeile(HINWEIS, 9)
    return bytes(pdf.output())
