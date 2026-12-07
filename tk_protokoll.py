"""Ablaufprotokoll, Fassung 1: ein Kopf (alles, was ein Prüfer braucht) und Sätze (Art, Zeit, …) in der Reihenfolge des Geschehens."""

VERSION = 1

# Art → Felder hinter der Zeit
SAETZE = {
    "zuteilung": ("fahrzeug", "bruecke", "container"),      # Löschen: container None
    "fahrt": ("fahrzeug", "von", "nach", "beladen"),
    "ankunft": ("fahrzeug", "ort"),
    "frei": ("fahrzeug",),
    "schiff_a": ("bruecke", "container"),
    "schiff_e": ("bruecke", "container", "stillstand_ms"),
    "warten_a": ("bruecke", "container", "grund"),          # grund: fahrzeug | platz | container; endet mit ueb_a
    "ueb_a": ("bruecke", "container", "fahrzeug"),
    "ueb_e": ("bruecke", "container", "fahrzeug"),
    "fertig": ("bruecke", "container"),
    "spur_ein": ("bruecke", "fahrzeug"),
    "spur_aus": ("bruecke", "fahrzeug"),
    "boden_ein": ("bruecke", "container"),
    "boden_aus": ("bruecke", "container"),
    "block_an": ("block", "fahrzeug"),                      # ATT fährt auf einen Übergabeplatz
    "block_ab": ("block", "fahrzeug"),
    "platz_ein": ("block", "bruecke", "container"),         # Container belegt einen Übergabeplatz (Rahmen, Boden)
    "platz_aus": ("block", "bruecke", "container"),
    "vormerk": ("block", "fahrzeug"),
    "fz_a": ("fahrzeug", "ort", "bruecke", "container", "was"),   # was: aufnehmen | absetzen
    "fz_e": ("fahrzeug", "ort", "bruecke", "container", "was"),
    "kran_a": ("block", "bruecke", "container", "bay", "reihe"),  # bay, reihe: Position des Krans beim Beginn
    "kran_auf": ("block", "bruecke", "container"),          # Löschen: an der Übergabezone aufgenommen
    "kran_zone": ("block", "bruecke", "container"),         # Laden: mit Container an der Übergabezone
    "kran_setz": ("block", "bruecke", "container"),         # Laden: Absetzen beginnt
    "kran_e": ("block", "bruecke", "container"),
}


def kopf(anlage, daten):
    k = {"version": VERSION}
    k.update(anlage.als_dict())
    for name in ("block", "bay", "reihe", "lage", "schiff_ms", "stillstand_ms"):
        k[name] = [list(x) for x in getattr(daten, name)]
    return k
