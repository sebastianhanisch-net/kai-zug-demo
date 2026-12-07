# Der Zug kommt: Was kostet Vorrang für die Bahn? – Streamlit-Demo

**Stand:** Die Demo ist lokal gebaut; das Repository `github.com/sebastianhanisch-net/kai-zug-demo` ist noch nicht angelegt, und die App ist noch nicht deployt (daher kein Link auf eine Live-Demo).

Siebtes Stück der Reihe zum Containerterminal, nach [Wie viele Fahrzeuge braucht eine Brücke?](https://sebastianhanisch-kai-entkopplung-demo.streamlit.app/),
[Zählen oder rechnen](https://sebastianhanisch-kai-zuteilung-demo.streamlit.app/), [Vorab auslagern](https://sebastianhanisch-kai-vorab-demo.streamlit.app/),
[Freiheit in der Ladefolge](https://sebastianhanisch-kai-ladefolge-demo.streamlit.app/), [Schiff oder Lkw](https://sebastianhanisch-kai-schiff-lkw-demo.streamlit.app/) und
[Das Gedächtnis des Lagers](https://sebastianhanisch-kai-lager-demo.streamlit.app/). Im fünften Stück kamen die **Lkw** an den Stapelkran, an dem auch das Schiff steht. Jetzt kommt ein **Zug**: Er bringt (oder holt) seine
Container nicht einzeln, sondern als **gebündelter Zubringerstrom** (ein Container je Takt des Bahnkrans), und er hat eine **Frist**: Der letzte Container soll nach drei Stunden bedient sein. Am Stapelkran gibt es jetzt drei Klassen
von Aufträgen (Schiff, Lkw, Bahn); wer Vorrang hat, entscheidet eine **Bahnregel**. Die Demo fragt, was es kostet, wenn der Zug seine Frist halten muss: **Hält der Zug seine Frist, wenn er sich hinten anstellt? Was kostet es Schiff und Lkw,
wenn er Vorrang bekommt? Und lohnt sich ein Mittelweg?**

**Alle Anlagen- und Bahnwerte sind angenommen. Das Modell ist nicht validiert; nichts davon ist an einem Terminal gemessen.** Die Zahlen zeigen, wie sich dieses Modell verhält. **Eine der vorab festgelegten Aussagen (F6, „die Aussagen hängen nicht am Takt“, mit der festen Frist von
3 Stunden) ist verfehlt** und steht unten und auf der Seite so, nicht umgedeutet.

## Abgrenzung zu anderen Demos des Portfolios

Der Name „Zug“ steht in mehreren Demos für ganz verschiedene Dinge; hier ist es der **Zug als Quelle von Containeraufträgen am Stapelkran eines Terminals**, im selben ereignisdiskreten Modell wie Schiff und Lkw.

* [`bahnladeplan-demo`](https://sebastianhanisch-bahnladeplan-demo.streamlit.app/) plant die **Beladung** eines Containerzuges (Wagen, Plätze, Gewicht, Zielterminals); der Stapelkran, die Frist und die Konkurrenz mit Schiff und Lkw kommen dort nicht vor, hier ist die Beladung des Zuges kein Thema.
* `gleise-durchgaenge-demo` behandelt Gleise als Warteschlangen am Ablaufberg (wie viele Durchgänge ein Zug zum Sortieren braucht): ein anderes Problem der Zugbildung, ohne Kran und ohne Terminal.
* `zugmenge-demo` und `zugwahl-lernen-demo` meinen mit „Zug“ einen **Suchzug** (zum Beispiel 2-opt) in der lokalen Suche für Rundtouren; mit der Bahn haben sie nichts zu tun.

## Warum dieses Problem

Ein Zug hat eine Frist, und sein letzter Container muss rechtzeitig am Kran gewesen sein. Der Kran arbeitet aber auch für das Schiff und für die Lkw (im Modell gibt es kein Tor und keine Bezahlung, nur diese drei Klassen am selben Kran). Wer dem Zug Vorrang gibt,
kostet das Schiff Umschlag und verlängert die Kranwartezeit der Lkw; die Gesamtzeit der Lkw im Terminal ist unter B2 allerdings kürzer als unter B1 (F4). Wer ihn hinten anstellt, riskiert die Frist. Die Demo macht sichtbar, was beides im Modell kostet, und prüft, ob ein Mittelweg („Vorrang erst, wenn es dringend wird“) etwas spart.

## Befunde und Korrekturen gegenüber der Vormessung

Vor dem Bau lagen eine Vormessung und eine Messung des Taktes mit festgelegten Aussagen und Schwellen (andere Zufalls-Seeds, nicht Teil dieser Demo). Die Demo hat alles mit den Zufalls-Seeds 8000 bis 8049 neu gerechnet; die Zahlen unten sind nur die dieser Rechnung.
**Erfüllt** haben F1 (steht der Zug hinter dem Schiff, B1, hält er die Frist nicht), F2 (mit Vorrang, B2, hält er sie), F3 (der Vorrang kostet das Schiff Umschlag), F4 (er verlängert die Kranwartezeit der Lkw; ihre Gesamtzeit im Terminal sinkt unter B2), F5 (gegenüber B2 gibt es einen billigeren Weg, B3), F6b (F1 bis F3 hängen nicht am Takt, wenn die Frist zum Takt passt; F4 und F5 hängen am Takt) und
F7 (in den 6 900 Läufen kein Stillstand, kein verlorener Zug, mit Auftragsfenster W = 4). **Nicht erfüllt** hat F6: Bei dem Takt von 240 s liegt die Frist von 3 Stunden unter der Untergrenze der Zugdauer; das ist keine Eigenschaft der Regel, sondern der Rechnung, und die Aussage wird nicht umgedeutet. Dazu kommen
Teile von F4 und F5 und zwei Überschläge der Vormessung, die die Messung nicht oder nur zum Teil getragen hat. Das steht auch auf der Seite, damit sie nicht nur die bestandenen Aussagen zeigt.
Aus der Bestätigung (6 900 Läufe auf denselben Zufalls-Seeds) übernimmt die Demo die Entscheidung; bekannt ist eine Abweichung bei einer Zahl: Der Bericht der Bestätigung nennt für F3 „jede Differenz mindestens 30 Standardfehler“, nachgerechnet sind es 29,5; die Seite sagt „mindestens 29“. Eine Untergrenze wird abgerundet, nicht gerundet (bei F4 „mindestens 5,1“, kleinster Wert 5,191).

| Erwartung | Messung | Aussage |
|---|---|---|
| Die Aussagen hängen nicht am Takt: Bei Spiel 60 s und 240 s (Frist fest 3 Stunden) hält B1 unter 50 % und B2 mindestens 90 % der Fristen, im Laden und im Löschen. | **Verfehlt.** Bei 240 s hält B2 0 % (Laden) und 0 % (Löschen), die Zugdauer liegt bei 3,67 h und 3,66 h, die Frist von 3 Stunden unter der Untergrenze von 3,60 h (Fahrt + 53 · Spiel). Bei 60 s gilt die Aussage. | F6 |
| Auch mit mehr Containern je Zug hält B2 die Frist von 3 Stunden. | Bei 90 Containern auf 3 Blöcken (E1) hält B2 sie nicht (0 % und 0 %): Die Untergrenze der Zugdauer liegt bei 3,03 h. | E1 |
| Der Preis am Lkw gilt bei jedem Takt: Die Kranwartezeit der Lkw steigt unter B2 gegen B1 um mindestens 10 %. | Nur für die Takte von 60 und 120 s (Laden +13,2 % und +14,1 %, Löschen +12,5 % und +16,1 %); bei 240 s sind es +2,5 % (Laden) und +6,2 % (Löschen). | F4 |
| B3 hält die Frist in mindestens 90 % der Züge und spart gegen B2 mindestens 1 Pp (in mindestens 4 von 6 Einstellungen, durfte ausbleiben). | Erfüllt, im Löschen aber nur in 4 von 6 Einstellungen: Rahmen mit 6 Fahrzeugen je Brücke und Straddle mit 6 Fahrzeugen je Brücke halten weniger als 90 % der Fristen (88,0 %); gerade eben erreicht die Schwelle Straddle mit 3 Fahrzeugen je Brücke (90,0 %). | F5 |
| Ohne Vorrang braucht der Zug bei freier Kranleistung 8 Stunden (Laden) und 23 Stunden (Löschen). | Gemessen sind 4,2 h (Laden) und 7,4 h (Löschen) im Mittel unter B1; im Mittel der größten Zugdauer je Lauf 4,9 h und 10,2 h (größte beobachtete Zugdauer 7,5 h und 13,9 h): Der Überschlag war zu pessimistisch. | Überschlag Zugdauer |
| Die Kranarbeit eines Zuges liegt bei 82 min je Block. | Gemessen sind 78,4 min (B2, Laden) und 76,5 min (B2, Löschen) je Block, unter B1 81,7 und 77,0 min. | Überschlag Kranarbeit |

## Modell

Die Seeseite ist die der ersten Stücke mit deren Standardwerten: drei Brücken mit je 500 Containern, ein gemeinsamer Pool von Fahrzeugen (drei oder sechs je Brücke), sechs Blöcke mit je einem Stapelkran
und vier **Landplätzen**, die sich die Lkw und der Zug teilen, Laden oder Löschen, drei Bauarten (ATT mit Übergaberahmen, ATT ohne Rahmen, Straddle Carrier). Beim Laden hat eine Brücke höchstens 4 Container voraus
bestellt (Auftragsfenster W = 4, fest; ohne Fenster verklemmte schon der Kern beim Laden, Zählung unter „Ehrliche Grenzen“). Die Lkw kommen bei **Last\*** (Laden 4, Löschen 2 je Stunde und Block) und werden nach der festen Landregel
„älteste zuerst“ bedient; die Landseite ist die des fünften Stücks.

**Der Zug:** Er kommt zu den Stunden 2, 6 und 10 und bringt 54 Container auf zwei benachbarte Blöcke (Zug z: die Blöcke 2z und 2z + 1 modulo 6). Jeder Container ist mit der Wahrscheinlichkeit 0,5 eine Abholung (vom Lager auf den Zug), sonst eine Anlieferung
(vom Zug ins Lager), an einer gleichverteilten Position des Blocks. Der **Zubringer** k (ein Terminal-Chassis) kommt zur Zeit Ankunft + Fahrt + k · **Spiel**, mit der Fahrt von 4 Minuten und dem Spiel von 120 Sekunden; der Bahnkran ist ein
**fester Takt**, kein Server. Der Zubringer stellt sich an den Landplätzen des Blocks an (gemeinsame Schlange mit den Lkw nach Ankunftszeit) und bekommt bei der Platzvergabe einen Kranauftrag der **dritten Klasse**. Die **Zugdauer** reicht von der
Ankunft des Zuges bis zur Abfahrt des letzten Zubringers vom Landplatz (bei Anlieferungen vor dem Einlagern); die **Frist** (Standard 3 Stunden) ist **gehalten**, wenn die Zugdauer sie nicht überschreitet. Die Untergrenze der Zugdauer ist Fahrt + 53 · Spiel (57 / 110 / 216 Minuten bei 60 / 120 / 240 s);
die Frist „passend zum Takt“ ist die Untergrenze plus 70 Minuten (127 / 180 / 286 Minuten).

**Die Bahnregel** ordnet die wählbaren Aufträge am Stapelkran eines Blocks: **B0** nimmt den ältesten Auftrag aller drei Klassen, **B1** („See vor Bahn“) die Bahn nur, wenn kein Schiffsauftrag wählbar ist (dann den älteren von Lkw und Bahn; ist ein Schiffsauftrag wählbar, den ältesten von Schiff und Lkw),
**B2** („Bahn vor allem“) gibt der Bahn absoluten Vorrang, und **B3** verhält sich wie B1, bis ein wählbarer Zubringer zu einem Zug gehört, der älter ist als Frist minus Reserve (90 Minuten); dann wie B2. Unterbrochen wird nie; die Regel sagt nur, welcher Auftrag als Nächster drankommt.
Ohne Zug ist der Lauf bitgleich dem Lauf des Land-Bausteins (Stück 5) und mit Last 0 dem des Kerns; das ist in der Demo geprüft (`tests/test_auswertung.py`).

**Hauptmaß:** Umschlag je Brückenstunde = 500 Container geteilt durch die Stunden, bis die letzte Brücke fertig ist (Maß „ganz“). Der **Verlust** ist der Umschlag gegen den Lauf ohne Zug (mit denselben Lkw) und demselben Zufalls-Seed, in Prozent
des Laufs ohne Zug; Differenzen von Verlusten stehen in Prozentpunkten (Pp) von U₀ (dem Umschlag ohne Zug).

## Methodik

138 Einstellungen (84 des Rasters: Betrieb × Bauart × Fahrzeuge je Brücke × sieben Fälle ohne Zug, B0 bis B3 und die beiden Fälle ohne Lkw; 36 der Empfindlichkeit E1 bis E5; 18 der Taktmessung), je 50 Zufalls-Seeds (8000 bis 8049), zusammen 6 900 Läufe
(138 × 50) in `precomputed.json`. Die Vergleiche sind **gepaart**: Alle Fälle einer Einstellung bekommen dieselben Zufalls-Seeds, also dieselben Dauern der Brücke, dieselben Zufallszahlen der Lkw und dieselben Container des Zuges. „Deutlich“ heißt: mindestens
2 % Unterschied und mindestens 2 Standardfehler; „klein, aber klar“ heißt mindestens 3 Standardfehler. Die Schwellen der Aussagen sind die der Vormessung: F1 unter 50 % gehaltene Fristen ohne Vorrang, F2 mindestens 90 % mit Vorrang, F3 mindestens 2 % und 2 Standardfehler, F4 mindestens 10 % und 2 Standardfehler, F5
mindestens 90 % gehaltene Fristen und 1 Pp Ersparnis (je in mindestens 5 von 6 Einstellungen, bei F5 in mindestens 4 von 6). Jeder der 6 900 Läufe wurde mit Protokoll gerechnet und vom Protokollprüfer mit den Sätzen der Landseite und des Zuges geprüft (0 Funde); ein eigener Zähler prüft die Wahl des Krans bei jeder Entscheidung
gegen die Bahnregel (0 Funde). Die Vorrechnung dauerte beim Bau 274 Sekunden mit 12 Prozessen; ein Einzellauf live rechnet auf diesem Rechner 0,1 bis 0,2 Sekunden (ohne Draufsicht).

## Befunde (gemessen, keine Behauptungen)

Die Zahlen sind Mittel über 50 Zufalls-Seeds im Modell, außer den Zählungen („n von 6 Einstellungen“) und den ausdrücklich genannten Nebenmessungen. Welche Zahl in welchem Test steht, zeigt die Tabelle „Zahl und Test“ im Abschnitt „Tests“; was dort fehlt, ist als „Messung dieser README, nicht im Test“ gekennzeichnet.

| Frage | Befund | Voraussetzung |
|---|---|---|
| Hält der Zug seine Frist? (F1, F2) | Steht der Zug hinter dem Schiff (B1: See vor Bahn), hält er seine Frist von 3 Stunden im Laden in 2,0 bis 8,0 % der Züge, im Löschen in 0,0 bis 4,0 % (in 6 von 6 bzw. 6 von 6 Einstellungen unter 50 %). Mit Vorrang (B2: Bahn vor allem) hält er sie im Laden in 100,0 % und im Löschen in 100,0 % der Züge (in 6 von 6 bzw. 6 von 6 Einstellungen mindestens 90 %); die Zugdauer liegt im Mittel bei 1,98 bis 2,01 h (Laden) bzw. 1,91 h (Löschen). Behandelt der Kran den Zug wie einen Lkw (B0), hält er die Frist im Laden in 73 bis 96 % und im Löschen in 28 bis 93 % der Züge; B3 (Vorrang erst, wenn der Zug dringend wird) hält sie in 97 bis 99 % bzw. 88 bis 100 %. | Frist 3 Stunden, Spiel 120 s, Lkw bei Last\*, W = 4; alle drei Bauarten, 3 und 6 Fahrzeuge je Brücke |
| Was kostet der Vorrang das Schiff? (F3) | Der Vorrang kostet das Schiff: Unter B2 liegt der Umschlag gegen B1 im Laden um 11,6 bis 13,4 % niedriger (6 von 6 Einstellungen deutlich: mindestens 2 % und 2 Standardfehler), im Löschen um 12,7 bis 21,0 % (6 von 6); jede Differenz beträgt mindestens 29 Standardfehler. Gegen den Lauf ohne Zug (derselbe Zufalls-Seed) verliert das Schiff im Mittel der sechs Einstellungen im Laden 12,3 (B0), 3,3 (B1), 15,3 (B2) und 11,5 Pp (B3) von U₀, im Löschen 17,5, 0,0, 18,8 und 15,8 Pp (negativ: mehr Umschlag als ohne Zug). Das Mittel von B1 im Löschen mischt Einstellungen mit Gewinn und mit Verlust (je Einstellung −2,2 bis +3,2 Pp); dort warten die Lkw lange vor dem Landplatz (siehe F4), das Schiff ist also nicht getrennt von den Lkw gemessen. | Wie oben; Verlust gegen den Lauf ohne Zug mit denselben Lkw, gepaart über die Zufalls-Seeds |
| Und den Lkw? (F4) | Der Vorrang verlängert die Kranwartezeit der Lkw: Sie steigt unter B2 gegen B1 im Laden um +13,8 bis +21,1 % (6 von 6 Einstellungen mit mindestens 10 % und 2 Standardfehlern), im Löschen um +10,9 bis +29,1 % (6 von 6); jede Differenz beträgt mindestens 5,1 Standardfehler. Die Schwelle von 10 % liegt in 3 Einstellungen (Laden 0, Löschen 3) innerhalb eines Standardfehlers der Schätzung. Das gilt für den Takt von 120 s (und 60 s: +13,2 % bzw. +12,5 %); bei einem Takt von 240 s steigt sie nur um +2,5 % (Laden) und +6,2 % (Löschen), unter der Schwelle von 10 %. Vor dem Landplatz wartet der Lkw im Löschen im Mittel 0 s (ohne Zug), 3 957 s (B1) und 2 s (B2), im Laden 0, 375 und 12 s: Das ist ein anderer Preis als die Kranwartezeit, und B2 senkt ihn (naheliegende Deutung, nicht isoliert: Die Zubringer belegen den Landplatz kürzer). Die Gesamtzeit der Lkw im Terminal (Ankunft bis Abfahrt) sinkt unter B2 gegen B1: im Laden im Mittel von 760 s auf 437 s, im Löschen von 4 515 s auf 626 s (ohne Zug 336 s und 491 s). Ohne Lkw (Z1, Z2) hält B1 die Frist in 9,1 % (Laden) und 0,3 % (Löschen) der Züge statt 4,0 % und 0,7 %, B2 in 100 % und 100 %: Auch ohne Lkw reicht B1 gegen B2 nicht (ohne Lkw sind nur B1 und B2 gerechnet, B0 und B3 nicht). | Wie oben; Kranwartezeit der Lkw: Mittel gegen Mittel; Z1 und Z2 sind der Zug ohne Lkw |
| Vorrang erst, wenn es dringend wird (F5) | B3 gibt dem Zug erst Vorrang, wenn er älter ist als Frist minus Reserve (90 Minuten). Es hält die Frist im Laden in 96,7 bis 98,7 % der Züge und spart gegen B2 +3,31 bis +4,24 Pp von U₀ (6 von 6 Einstellungen mit mindestens 90 % und 1 Pp), im Löschen in 88,0 bis 100,0 % und +2,50 bis +3,66 Pp (4 von 6 Einstellungen). Unter 90 % bleibt B3 in Löschen, Rahmen mit 6 Fahrzeugen je Brücke (88,0 %); Löschen, Straddle mit 6 Fahrzeugen je Brücke (88,0 %). Gerade eben erreicht B3 die Schwelle in Löschen, Straddle mit 3 Fahrzeugen je Brücke (90,0 %). Billiger ist B3 nur gegen B2: Gegen den Lauf ohne Zug verliert das Schiff unter B3 im Mittel der sechs Einstellungen im Laden 11,5 Pp und im Löschen 15,8 Pp, unter B1 3,3 und 0,0 Pp. | Reserve von 90 Minuten (nicht variiert) |
| Hängt es am Takt? (F6, F6b, F6c) | F6 in der ursprünglichen Fassung ist verfehlt. Mit der festen Frist von 3 Stunden hält B2 bei einem Takt von 240 s im Laden und im Löschen 0,0 % der Züge (bei 60 s: 100 % und 100 %), weil die Frist unter der Untergrenze der Zugdauer liegt (Fahrt 4 min + 53 · 240 s = 3,60 h, der letzte Zubringer kommt erst dann an): Das ist keine Eigenschaft der Regel, sondern der Rechnung. Passt die Frist zum Takt (Untergrenze + 70 min: 127 min bei 60 s, 180 min bei 120 s und 286 min bei 240 s), hält B2 in allen vier Fällen 100 %, B1 höchstens 38,0 % (Laden bei 240 s), und B2 kostet das Schiff gegen B1 bei 60 und 240 s 11,1 bis 20,1 % Umschlag (bei 120 s 13,4 und 20,6 %; F6b erfüllt, es betrifft F1 bis F3, Rahmen, 6 Fahrzeuge je Brücke). Der Preis des Vorrangs (B2 gegen B1) liegt bei 10,9 bis 13,0 Pp von U₀ (Laden) bzw. 20,2 bis 21,0 Pp (Löschen). F4 und F5 hängen am Takt: Die Kranwartezeit der Lkw steigt bei 240 s nur um +2,5 % bzw. +6,2 %, und B3 hält bei passender Frist und 240 s im Löschen nur 85,3 % der Züge. | Rahmen, 6 Fahrzeuge je Brücke; Frist 3 Stunden (verfehlt) und Frist passend zum Takt (erfüllt) |
| Wie sicher sind die Annahmen? (E1 bis E4, Überschlag) | E1 (90 Container auf 3 Blöcken): B2 hält die Frist von 3 Stunden nicht (0 % im Laden, 0 % im Löschen; Zugdauer 3,11 h bzw. 3,10 h), weil schon die Untergrenze der Zugdauer bei 3,03 h liegt. E2 (30 Container): B1 hält sie im Laden in 67 % der Züge, im Löschen in 2 %. E3 (Fahrplan alle 2 Stunden, fünf Züge): B2 hält sie weiter in 100 % und 100 %, der Verlust des Schiffs steigt auf 22,3 bzw. 25,0 Pp. E4 (Frist 2 Stunden): B2 hält sie in 61 % (Laden) und 95 % (Löschen), B3 in 45 % und 75 %. Der Überschlag vor der Messung gegen die Messung: Die Kranarbeit eines Zuges je Block lag bei 82 min, gemessen sind 78,4 min (B2, Laden) und 76,5 min (B2, Löschen); die Zugdauer ohne Vorrang lag bei 8 h (Laden) und 23 h (Löschen), gemessen sind 4,2 h und 7,4 h; die Kranzeit der Bahn im Verhältnis zur Seekranzeit lag bei 13 %, gemessen sind 12 % und 12 %. | Je eine Änderung gegen den Standard, Rahmen, 6 Fahrzeuge je Brücke |
| Kein Stillstand (F7) und was insgesamt erfüllt ist | In den 6 900 vorgerechneten Läufen war keiner verklemmt, keiner mit Fehler, kein Fund des Prüfers, kein Zubringer unbedient; der längste Lauf dauert 29,6 h. Erfüllt (nach den Schwellen der Vormessung): F1 Steht der Zug hinter dem Schiff (B1), hält er die Frist nicht; F2 Mit Vorrang (B2) hält er sie; F3 Der Vorrang kostet das Schiff Umschlag; F4 Der Vorrang verlängert die Kranwartezeit der Lkw (nicht ihre Gesamtzeit im Terminal); F5 Es gibt gegenüber B2 einen billigeren Weg (B3); F6b F1 bis F3 hängen nicht am Takt, wenn die Frist zum Takt passt (F4 und F5 hängen am Takt); F7 In den 6 900 Läufen kein Stillstand, kein verlorener Zug (Fenster W = 4). Nicht erfüllt: F6 Die Aussagen hängen nicht am Takt (Frist fest 3 Stunden). | Mit Auftragsfenster W = 4 |

## Ehrliche Grenzen

| Was das Modell annimmt oder weglässt | Was daraus folgt |
|---|---|
| **Alle Bahnwerte sind Annahmen ohne Beleg:** 54 Container je Zug auf 2 Blöcken, Fahrplan (Stunde 2, 6, 10), Fahrt 4 min, Spiel 120 s, Frist 3 Stunden, Anteil Abholungen 0,5, Position gleichverteilt | Die Zahlen gelten für diese Annahmen, nicht für einen wirklichen Bahnhof. Wie sich ein Zug mit anderen Werten verhält, zeigen nur E1 bis E4 (Experiment 6) und der Takt (Experiment 5). |
| **Der Bahnkran ist ein fester Takt** (ein Container je Spiel), kein Server | Kein Warten des Bahnkrans, keine Gleise, kein Rangieren, keine Verspätungen, nur ein Zug zur Zeit. Ein Bahnkran als Server ist nicht gemessen; F6b zeigt nur, dass F1 bis F3 bei anderem Takt (60 und 240 s, Frist passend zum Takt, Rahmen mit 6 Fahrzeugen je Brücke) bestehen bleiben. Der Takt allein liefert in diesen Messungen keinen Grund, einen Bahnkran als Server zu modellieren. |
| **F6 in der ursprünglichen Fassung ist verfehlt** (Frist fest 3 Stunden) | Bei 240 s liegt die Untergrenze der Zugdauer bei 3,60 h, über der Frist; auch E1 (90 Container auf 3 Blöcken) hält B2 die Frist von 3 Stunden nicht (Untergrenze 3,03 h). Mit der Frist passend zum Takt gilt die Aussage (F6b). |
| **Die Frist gilt für die Abfahrt des letzten Zubringers vom Landplatz.** Die Zubringer warten vor dem Landplatz in derselben Schlange wie die Lkw; ein Warten vor dem Tor ist nicht modelliert | Das ist ein anderer Preis als die Kranwartezeit: Im Löschen wartet der Lkw vor dem Landplatz im Mittel 0 s ohne Zug und 3 957 s unter B1 (unter B2 2 s); im Laden 0, 375 und 12 s. Die Zubringer warten dort unter B1 im Mittel 1 786 s (Laden) und 7 115 s (Löschen), unter B2 103 und 16 s; diese Zeit zählt zur Zugdauer. |
| **Das Auftragsfenster W = 4 ist Voraussetzung** | Ohne Fenster endeten in der Suche vor dem Bau (nicht in precomputed.json und nicht im Test) 6 442 von 20 736 Läufen mit Zug in einer Verklemmung oder einem Fehler, und beim Laden verklemmte schon der Kern: 196 von 648 Läufen ohne Zug; mit Fenster verklemmte keiner der 62 208 Läufe mit Zug. Fenster W > 4 und mehr als 15 Züge je Lauf sind nicht gemessen. |
| **Die Landregel ist fest „älteste zuerst“, ohne Lager mit Gedächtnis, ohne Vorab, ohne Ladefolge** | Ob sie den Preis ändern, ist nicht gemessen. B3 hält im Löschen nur in 4 von 6 Einstellungen mindestens 90 % der Fristen (darunter Rahmen mit 6 Fahrzeugen je Brücke und Straddle mit 6 Fahrzeugen je Brücke: 88,0 %); bei Spiel 120 s sind es (Rahmen, 6 Fahrzeuge je Brücke) 88,0 % und bei 240 s 85,3 %; die Reserve von 90 min wurde nicht variiert. |
| **Keine Verklemmung gefunden, bewiesen ist nichts; nicht validiert** | In den vorgerechneten 6 900 Läufen kam keine vor (längster Lauf 29,6 h); eine gezielte Suche vor dem Bau (62 208 Läufe mit Zug und Fenster, andere Zufalls-Seeds; nicht in precomputed.json und nicht im Test) fand auch keine. Bestätigt ist nur die Reproduzierbarkeit auf anderen Zufalls-Seeds, nicht die Wirklichkeit. |

**Nicht validiert.** Keine Betriebsdaten; die Zahlen zeigen, wie sich dieses Modell verhält, nicht was ein bestimmter Bahnhof oder Terminal leistet.

## Verifikation

* **Ohne Zug gleich dem Land-Baustein und dem Kern:** Mit `zuege = ()` entstehen dieselben Protokollsätze wie im Land-Baustein (mit Lkw) bzw. im Kern (ohne Lkw), in beiden Betrieben (`tests/test_auswertung.py`; Stufe 1 der Prüfleiter).
* **Orakel** (`tests/test_oracle_kai_zug.py`): eigene Formeln für die Ankunft der Zubringer (Ankunft des Zuges + Fahrt + k · Spiel, mit eigener Rundung), den Block jedes Zubringers, die Zugdauer aus den Sätzen (Abfahrt des letzten Zubringers minus Ankunft des Zuges, nie unter der Untergrenze)
  und die Wahl des Krans bei jeder Entscheidung (kleinster Schlüssel je Klasse; Ä zwischen Schiff und Lkw; B0 bis B3, B3 mit eigener Dringlichkeit). Vier Gegenproben verändern den Baustein absichtlich (eine Millisekunde mehr Spiel, B2 handelt wie B0, B3 wird nie dringend, eine falsche Regel gegen das Protokoll)
  und müssen vom Orakel bemerkt werden.
* **Protokollprüfer:** ohne Befund für jede Bauart, jeden Betrieb und jede Bahnregel (`tests/test_draufsicht.py`, verkürzter Lauf mit 250 Containern, 6 Fahrzeugen je Brücke und einem Zufalls-Seed) und in jedem der 6 900 vorgerechneten Läufe (`tests/test_precomputed.py`).
* **Kontrolle gegen die Rohdaten:** Die Bestätigungsmessung vor dem Bau hat dieselben 6 900 Läufe gerechnet (mit den Messbausteinen `vm_bahn` und `vm_bahn_maass`, nicht mit den Dateien dieser Demo). `tests/test_kontrolle_zahlen.py` vergleicht sie Lauf für Lauf mit `precomputed.json`
  (Unterschied höchstens 1e-9) und rechnet F1 bis F7 aus den Rohdaten mit eigenem Code neu; die Rohdaten liegen nicht in diesem Repo, ohne sie wird übersprungen.
* **Draufsicht:** Sie ist die Kern-Vorlage, zur Laufzeit um die Landplätze mit Lkw und Zubringern, ihre Schlange und den gelben Kran bei Zubringern ergänzt (`zug_szene.py`); `tk_szene.py` und `tk_draufsicht.html` bleiben unverändert. Ohne Zug und ohne Lkw ist die Szene die des Kerns.
  Das Zeichenskript wird mit Node abgespielt (ohne Node übersprungen).
* **Zweite Umsetzung und Verklemmungssuche:** Der Baustein des Zuges wurde vor dem Bau von einer zweiten, nur nach der Beschreibung gebauten Umsetzung nachgerechnet (6 012 Läufe, keiner wich ab) und gezielt auf Verklemmungen abgesucht
  (Ergebnisberichte außerhalb dieses Repos; bis auf die Zahl der Suchläufe in den Grenzen steht keine ihrer Zahlen hier, und die Tests wiederholen sie nicht). Beide Umsetzungen sind KI-gestützt
  entstanden, vom selben Modell: unabhängig im Vorgehen, nicht im Urheber.
* **Aussagenprüfung (2026-12-07):** Ein eigener KI-Durchgang ohne Kenntnis früherer Urteile hat die Aussagen von README und Seite gegen Code und `precomputed.json` geprüft; die beanstandeten Sätze sind in dieser Fassung geändert. Das ist keine Prüfung durch einen Menschen.
* **Noch nicht gelaufen:** der Test unter Linux (Docker) und eine Prüfung der Aussagen durch einen Menschen; die Demo ist unter Windows geprüft.
* **Oberfläche:** AppTest (Knöpfe, Auswahlen, Adresszeile, Vergleich, Presets), Layout, Urteils-Texte als reine Funktionen.

## Tests

**326 Tests** (`pytest tests/`): Orakel, Auswertung, vorgerechnete Werte, Urteile, Kontrolle gegen die Rohdaten, Seite (AppTest), Layout, Presets, Fußzeile, Draufsicht, Kernkopie
(Prüfsummen, `tests/kern_pruefsummen.json`) und die Kerntests. Die Läufe der Seite rechnen live. Die Aussagen dieser README und der Seite sind in `tests/test_claims.py` und `tests/test_verdicts.py`
festgehalten, aber nicht jede einzelne Zahl: Die Tabelle nennt, welcher Test welche Zahl oder Aussage prüft, und welche Zahlen nur aus einer Messung stammen, die dieses Repo nicht wiederholt.
„Geprüft“ heißt hier: Die Zahl steht in `precomputed.json` (oder folgt daraus) und der Test rechnet sie mit eigenem Code neu und vergleicht sie mit dem Text; bei den Texten der Seite vergleicht er die Seite im AppTest.

| Zahl oder Aussage | Test |
|---|---|
| Raster: 138 Einstellungen × 50 Zufalls-Seeds = 6 900 Läufe (84 + 36 + 18) | `test_raster` |
| Anlage: 3 Brücken, 6 Blöcke, 500 Container, 4 Landplätze, Auftragsfenster W = 4; Zug: Fahrplan, 54 Container, 2 Blöcke, Fahrt, Spiel, Frist, Reserve; Untergrenzen 57 / 110 / 216 min und Fristen 127 / 180 / 286 min | `test_anlage_und_zug_konstanten` |
| F1, F2: gehaltene Fristen ohne und mit Vorrang, Zugdauer; B0 und B3 | `test_f1_f2_fristen` |
| F3: Umschlag von B2 gegen B1, kleinste Zahl der Standardfehler, Verlust gegen den Lauf ohne Zug je Regel | `test_f3_vorrang_kostet_das_schiff` |
| F4: Kranwartezeit der Lkw, Takte, Wartezeit vor dem Landplatz, Z1 und Z2 | `test_f4_vorrang_kostet_den_lkw`, `test_wartezeit_vor_dem_landplatz_und_zug_ohne_lkw` |
| F5: B3, Einstellungen unter 90 % | `test_f5_dringend` |
| F6, F6b, F6c: Takt, Untergrenze, Frist passend, Preis nach Takt | `test_f6_ist_verfehlt`, `test_f6b_frist_passend_zum_takt` |
| F7: kein Stillstand, längster Lauf | `test_f7_kein_stillstand` |
| E1 bis E5 und der Überschlag gegen die Messung | `test_empfindlichkeit_und_ueberschlag` |
| Die Tabellen „Ehrliche Grenzen“ und „verfehlte Erwartungen“ stehen wortgleich in README und Seite | `test_grenzen_stehen_wort_fuer_wort_auf_seite_und_in_readme`, `test_verfehlte_erwartungen_stehen_auf_seite_und_in_readme` |
| Die Texte der Befunde dieser README sind die der Seite | `test_befunde_der_readme_sind_die_texte_der_seite` |
| F6 steht als verfehlt da und wird nirgends umgedeutet | `test_f6_wird_als_verfehlt_ausgewiesen_und_nicht_umgedeutet` |
| Gepaarte Zufallszahlen, Prüfer, Zweitumsetzung, Kontrolle gegen die Rohdaten | `test_aussagen_ueber_den_zufall_gepaart_und_pruefer` |
| Der Zuschlag von 20 % auf die Fahrzeit der Fahrzeuge im PDF-Hinweis | `test_pdf_hinweis_nennt_den_zuschlag_der_fahrzeuge` |
| Zeiten und Zugdauer von Hand, Wahl des Krans nach den Regeln, Gegenproben | `tests/test_oracle_kai_zug.py` (alle Tests) |
| 62 208 Läufe der Suche nach Verklemmung, 6 442 von 20 736 und 196 von 648 ohne Fenster | `test_suchlaeufe_stehen_in_ergebnis_s2` (nur mit dem Ergebnisbericht neben dem Demo-Ordner, sonst übersprungen) |
| Die README nennt das Repository ohne Link und keine Live-Adresse dieser Demo | `test_readme_nennt_das_repository_ohne_link_und_ohne_live_adresse` |
| Die nach der Aussagenprüfung (2026-12-07) geänderten Sätze (Zugdauer, B1, F4, F6b, Bahnkran, Zubringer vor dem Landplatz, Presets) und ihre Ersatzsätze | `test_nach_der_aussagenpruefung_stehen_die_alten_saetze_nirgends_mehr`, dazu die Tests der Zahlen oben |
| Vorrechnung 274 s mit 12 Prozessen; ein Einzellauf live 0,1 bis 0,2 s; der Überschlag der Vormessung (82 min, 8 und 23 h, 13 %) und die Nebenmessungen (6 442 von 20 736, 196 von 648) | Messung dieser README, nicht im Test (der Überschlag und die Nebenmessungen stehen als Konstanten im Code; `test_empfindlichkeit_und_ueberschlag` prüft, dass Text und Konstante übereinstimmen) |

## Dateistruktur

| Datei | Zweck |
|---|---|
| `app.py` | Streamlit-App |
| `zug_constants.py` | Regler, Raster, Zugwerte, Presets, Farben |
| `zug_evaluation.py` | Einzellauf, Kennzahlen, vorgerechnete Werte, Zahlenformate |
| `zug_urteile.py` | Die Aussagen F1 bis F7, die Urteils-Texte der Seite, die Tabellen der Grenzen und der verfehlten Erwartungen |
| `zug_visualization.py` | Plotly-Abbildungen |
| `zug_presets.py` | Permalink, Schnellstart, Zufalls-Seed |
| `zug_szene.py` | Draufsicht mit Landplätzen, Lkw und Zubringern: Ergänzung der Kern-Vorlage |
| `zug_pdf_export.py`, `zug_layout.py` | PDF-Bericht, fester Kopf |
| `ts_bahn.py`, `ts_bahn_maass.py`, `ts_bahn_pruefer.py` | Der Baustein des Zuges (Unterklasse des Land-Bausteins), seine Kennzahlen und sein Protokollprüfer |
| `ts_land.py`, `ts_land_maass.py`, `ts_land_pruefer.py` | Der Land-Baustein (Lkw, Landplätze, Landregel) |
| `ts_takt.py`, `ts_sim.py` | Ereignisschleife (SimPy) und Abläufe |
| `tk_zufall.py`, `tk_anlage.py`, `tk_regeln.py` | Zufall, Anlage und Containerdaten, Schnittstelle der Regeln |
| `tk_protokoll.py`, `tk_masse.py`, `tk_pruefer.py` | Ablaufprotokoll, Maße, Prüfer |
| `tk_szene.py`, `tk_draufsicht.html` | Draufsicht: Protokoll → Zeitleisten, Zeichnen im Browser |
| `modul_frisch.py` | Neu laden nach einem Update |
| `precomputed.json`, `generate_precomputed.py` | Vorgerechnete Läufe (138 Einstellungen × 50 Zufalls-Seeds) |
| `tools/kern_abgleich.py` | Kopie des Kerns mit der Quelle vergleichen (nur dort, wo die Quelle liegt) |
| `tests/` | siehe Tests |

Die `tk_`- und `ts_`-Dateien und die `test_kern_*`-Tests sind unveränderte Kopien aus der gemeinsamen Quelle der Reihe (`tests/test_kern_kopie.py`).

## Bewusst nicht umgesetzt

Der Bahnkran als eigener Server (Warten des Bahnkrans), Gleise und Rangieren, Verspätungen, mehrere Züge gleichzeitig, mehr als 15 Züge je Lauf, ein Lager mit Gedächtnis zusammen mit dem Zug (nicht kombiniert geprüft), eine andere Landregel als „älteste zuerst“,
Vorab-Auslagern und Freiheit in der Ladefolge zusammen mit dem Zug, ein Auftragsfenster größer als 4, eine andere Reserve von B3 als 90 Minuten, mehrere Annahmen zugleich ändern.

## Lokal ausführen

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

pip install -r requirements.txt
streamlit run app.py
```

Die Werte neu vorrechnen (gemessen beim Bau: 274 s mit 12 Prozessen, hängt vom Rechner ab): `python generate_precomputed.py 12`.

## Tests ausführen

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

Gebaut mit Streamlit, SimPy, NumPy, Plotly und fpdf2.

---

Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). Mehr zu den Demos: [Interaktive Demos](https://sebastianhanisch.net/demos.html).
