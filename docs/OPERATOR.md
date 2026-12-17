# Bedienung am Wettkampftag

## Zugang und Sprache

Die Bedienung liegt unter `/`, die Veranstaltungsverwaltung unter `/events`,
die Einrichtung der aktiven Veranstaltung unter `/config`.
Mit **EN / DE / CS** im Header lässt sich die Sprache wechseln; Englisch ist
die Voreinstellung. Der Wechsel lädt die Seite neu, deshalb Formulare vorher
speichern. Teilnehmernamen bleiben unverändert; Profiltexte werden in der gewählten Sprache angezeigt.

Das Kopfband ist auf allen Seiten gleich aufgebaut und gleich groß, damit beim Seitenwechsel nichts springt: „LiveScore“ mit Version
(Commit und Branch im Tooltip), die aktive Veranstaltung, die Verbindung mit der
Uhrzeit der letzten Daten, etwa „● Verbunden · 19:42:10“, und die Seiten
**Bedienung · Kommentatoren · Veranstaltungen · Einrichtung**; die geöffnete Seite
ist unterstrichen. Rechts stehen Sprache, **Hell**/**Dunkel**, das Konto und
**Abmelden**; auf schmalen Geräten zeigt der Tooltip von **Abmelden** das Konto.
Admins erreichen die Benutzerverwaltung über **Benutzer** neben dem Konto; auf
dieser Seite ist der Eintrag unterstrichen (#85). Muss das Admin-Passwort erst
geändert werden, zeigt die Benutzerseite keine Veranstaltung und keine Verbindung,
weil die Sitzung bis dahin keine Live-Daten erhält.
Getrennt erscheint rot umrandet „Offline · Bedienung gesperrt · seit 19:42:10“.

Die Bedienung ist dunkel, Einrichtung, Kommentatorenansicht und Anmeldung sind
hell. **Hell** bzw. **Dunkel** im Kopfband schaltet sofort um; der Browser merkt
sich die Wahl für alle Seiten, etwa für die Halle bei Tageslicht oder den
abgedunkelten Regieraum. Andere Geräte und die Grafik bleiben unberührt.

Der Bediener (`operator`) bereitet eine Veranstaltung selbst vor und führt sie durch:
Veranstaltung anlegen oder als neue aus JSON importieren, ein Sportprofil aus der
Bibliothek wählen und übernehmen, Veranstaltungsdaten, Teilnehmer und Spielplan als
Excel-Arbeitsmappe oder CSV-Liste importieren und korrigieren, Spiele bedienen,
Ergebnisse erfassen und die Veranstaltung exportieren. **Einrichtung** im Kopfband führt
von jeder Seite zur Einrichtung, auch während eines Spiels. Der `admin` darf dasselbe und
zusätzlich: die Profilbibliothek pflegen (Profile anlegen, ändern, löschen; Texte,
Felder und Zähler im Detail bearbeiten), eine bestehende Veranstaltung durch eine
Importdatei ersetzen oder zurücksetzen und Passwörter verwalten. Ein Bediener sieht diese
Bedienelemente gesperrt mit dem Hinweis **nur Admin**; der Server lehnt sie ebenfalls ab.
Ein Bediener übernimmt Profile nur unverändert aus der Bibliothek.
[Zugang einrichten und Passwörter zurücksetzen](INSTALLATION.md#benutzer-und-passwörter).

## Veranstaltung vorbereiten

Der Ablauf ist linear: **Veranstaltungen → Neue Veranstaltung** anlegen,
**Auswählen**, **Einrichten**, dort die Schritte 1 bis 8 abarbeiten.

Die Einrichtung unter `/config` zeigt die Schritte als nummerierte Kacheln in
dieser Reihenfolge; die Leiste darüber springt zum jeweiligen Schritt:

| Schritt | Inhalt |
|---|---|
| 1 Sportprofil | aktuelles Profil der Veranstaltung; **Profil aus der Bibliothek** wählen und **Übernehmen**; **Profil im Detail bearbeiten** zugeklappt |
| 2 Arbeitsmappe | Excel-Arbeitsmappe einlesen oder herunterladen; **Einzelne CSV-Listen** zugeklappt |
| 3 Veranstaltung | Name, Datum, Ort, Logos, Freigabe des Spielplans; **Angaben bearbeiten** zugeklappt |
| 4 Play Areas | Liste, **Neuer Eintrag** |
| 5 Referees | Liste, **Neuer Eintrag** (optional) |
| 6 Teilnehmer | Liste, **Neuer Eintrag** |
| 7 Spielplan | Liste, **Neuer Eintrag** |
| 8 Bereit | was der Bedienung noch fehlt, je mit dem Schritt, der es behebt; **Spielplan öffentlich freigeben** mit einem Klick; **Zur Bedienung** |

Jede Kachel nennt ihren Zweck und den Stand mit Zahl, etwa „● 4 Teilnehmer“.
Was die Arbeitsmappe schon gefüllt hat, erscheint damit als erledigt. Fehlt
etwas, nennt eine gelbe Zeile die Handlung, etwa „Noch keine Teilnehmer:
Arbeitsmappe einlesen (Schritt 2) oder Neuer Eintrag“. Rot erscheinen nur Fehler.
Listen zeigen zuerst die Einträge; das Formular erscheint erst mit einem Klick auf
einen Eintrag oder **Neuer Eintrag** und schließt mit **Schließen**. Im Spielplan
steht am Eintrag nur ein Zustand, der vom geplanten abweicht: **BEREIT**, **LÄUFT**
oder **BEENDET**. Über jedem
Speichern-Knopf steht, was das Speichern bewirkt; danach zeigt die Kachel
„Gespeichert“ mit Uhrzeit. Ist keine Veranstaltung ausgewählt, erscheint statt der
Schritte ein Hinweis mit **Zu den Veranstaltungen**; die Profilbibliothek bleibt
für den Admin zugeklappt erreichbar. Direkt erreichbar sind die Schritte auch über
die Adresse, etwa `/config#section-event` oder `/config#step-profile`.

Schritt 8 schließt die Einrichtung ab. Er warnt, solange Teilnehmer, Spielplan oder
Play Area fehlen, die Kampfstatistik zu prüfen ist oder der Spielplan noch nicht
öffentlich ist; ohne Freigabe zeigen Kommentatorenansicht und Grafik ihn nicht. Ist
alles da, steht dort „● Bereit“ mit Zahl der Spiele und Teilnehmer, und **Zur
Bedienung** ist die Haupthandlung.

1. Unter **Veranstaltungen → Neue Veranstaltung** zuerst das **Sportprofil**
   wählen, dann Name und Zeitraum eintragen. Alles Weitere steht zugeklappt unter
   **Weitere Angaben (optional)**; die Arbeitsmappe bringt diese Angaben mit.
   Alternativ eine native LiveScore-JSON-Datei importieren. Danach **Auswählen**
   und **Einrichten** klicken; Anlegen und Importieren aktivieren die
   Veranstaltung nicht automatisch.
2. Unter **Einrichtung** die Arbeitsmappe einlesen (Schritt 2) oder Ort,
   Score-Bezeichnung und Play Areas von Hand festlegen.
   Eine Play Area kann etwa „Field 1“, „Table 1“ oder „Ring A“ heißen.
3. Teilnehmer mit Namen, optional Kurznamen, Ländercodes und Verein erfassen.
   Ländercodes sind zweistellig, etwa `CZ` oder `DE`. Legt das Sportprofil Felder
   fest, etwa Größe oder Auslage beim Boxen, erscheinen sie im selben Formular;
   als „nicht öffentlich“ markierte Werte wie das Geburtsdatum erscheinen nie in der
   Live-API oder im öffentlichen Spielplan. Leere Felder bleiben leer.
4. Referees erfassen und den Spielen als Officials zuweisen. Der Spiel-Editor
   bietet drei optionale Plätze; bei importierten Spielen mit mehr Officials
   bleiben alle Zuweisungen bearbeitbar.
5. Spiele mit Datum, Uhrzeit, Play Area, optional Kampf- bzw. Spielnummer,
   Turnierphase und Runde anlegen. Spiele müssen im Veranstaltungszeitraum liegen.
   Offene Paarungen dürfen Platzhalter tragen; sie werden vor Spielbeginn manuell
   festgelegt. Profilfelder des Spiels (etwa Gewichtsklasse) und kampfbezogene Werte
   je Teilnehmer (etwa das Wiegegewicht) stehen im selben Formular; Teilnehmer 1 und 2
   meinen die Paarung, nicht die Bildschirmseite. Legt das Profil Funktionen fest,
   etwa Ringrichter und Punktrichter, wird sie je Official gewählt.
6. Den öffentlichen Spielplan in Schritt 8 oder unter **3 Veranstaltung → Angaben bearbeiten** mit **Spielplan öffentlich
   freigeben** freischalten, sobald er gezeigt werden darf; optional die Zeitzone
   angeben, etwa `Europe/Berlin`. Abgesagte Spiele aus dem Plan entfernen; die
   Nummern der übrigen bleiben.

Vorhandene Einträge zum Bearbeiten auswählen. IDs bleiben dabei erhalten.
Nach einer Korrektur bleibt das Spiel im Formular ausgewählt. **Neuer Eintrag**
öffnet ein leeres Formular. Nach dem Anlegen eines neuen Eintrags ist das Formular
automatisch für den nächsten frei.
Logo-Pfade sind Metadaten; ein Bild-Upload ist nicht enthalten.
Das Sportprofil wird beim Anlegen gewählt und lässt sich unter **Einrichtung → 1 Sportprofil** wechseln.
Das Dateiformat steht im [Datenmodell](DATA_MODEL.md#sportprofil).

Es gibt eine aktive Veranstaltung und ein gemeinsam ausgewähltes Spiel,
auch bei mehreren Play Areas. Ein vorbereitetes oder laufendes Spiel sperrt den
Veranstaltungswechsel, Veranstaltungsdaten, Play Areas sowie die Teilnehmer und
Officials dieses Spiels. Andere Teilnehmer, Referees und geplante Spiele lassen sich
währenddessen vorbereiten und korrigieren, auch per CSV-Liste. Profiltexte und
Anzeigegrenzen bleiben auch während einer Abschnittspause bearbeitbar.
Vor dem Start kann die Vorbereitung
zurückgenommen werden; nach dem Start muss das Ergebnis bestätigt werden.

## Veranstaltungsangaben übernehmen und korrigieren

Unter **Veranstaltungen → Neue Veranstaltung** zuerst das **Sportprofil**
wählen. Es bestimmt Abschnitte, Zähler und Profilfelder und damit auch die Spalten
der Arbeitsmappe; die Veranstaltung erhält eine Kopie aus der Bibliothek. Dann Name
und Datum eingeben. Das genügt, wenn danach eine Arbeitsmappe die übrigen Angaben
bringt. Ort, Beginn, Zeitzone, Veranstalter, Logos und Score-Bezeichnung stehen
unter **Weitere Angaben (optional)**; dort lässt sich mit **Aus CSV-Datei
übernehmen** auch eine [CSV mit einer Datenzeile](../examples/csv/veranstaltung.csv)
laden. Die Vorschau steht direkt im Formular. Prüfen und **Veranstaltung anlegen**;
die Meldung nennt den nächsten Schritt: **Auswählen**, danach **Einrichten**. Die
aktive Veranstaltung ändert sich erst mit **Auswählen**. Eine native JSON-Datei mit
Teilnehmern, Spielplan und Sportprofil lässt sich wie bisher über **JSON
importieren** übernehmen.

Nach jedem Import zeigt **Einrichtung → 3 Veranstaltung** die Angaben.
Korrekturen dort unter **Angaben bearbeiten** speichern oder unter **2 Arbeitsmappe** die Arbeitsmappe bzw.
die CSV-Vorlage herunterladen, ändern und nach der Vorschau übernehmen. Das geht
auch als Operator. Der Beginn bezeichnet die Ortszeit am ersten Tag.
Bei leerer Sportart gilt die Sportart des Profils, sofern vorhanden.
Logo-Verweise sollen von der Grafik erreichbar sein. Alle Veranstaltungsangaben
sind öffentlich, sobald die Veranstaltung ausgewählt ist. Titel, Ort und Datum
lassen sich in der Grafik je Feld überschreiben und durch Leeren wieder übernehmen.

## Listen importieren und exportieren (Excel, CSV)

Veranstaltungsangaben, Teilnehmer und Spielplan lassen sich als Excel-Arbeitsmappe
oder als einzelne CSV-Listen bearbeiten, etwa aus einer Meldeliste oder einem
Kampfplan. Beides geht für jede Sportart, für Personen wie für Mannschaften, und
beide Wege prüfen und speichern gleich. Die vollständige Veranstaltung mit Sportprofil,
Scores und Protokoll ist die JSON-Datei unter **Veranstaltungen**.

**Mit der Excel-Arbeitsmappe** (empfohlen):

1. Veranstaltung auswählen. Sie braucht nur ihr Sportprofil: Veranstaltungsangaben,
   Teilnehmer und Spielplan kommen aus der Mappe, ebenso Play Areas und Officials,
   die der Spielplan beim Namen nennt.
2. Unter **Einrichtung → 2 Arbeitsmappe** die **Arbeitsmappe mit aktuellem
   Stand** herunterladen, für eine neue Veranstaltung die **Leere Arbeitsmappe**.
   Sie erscheint in der gewählten Sprache und hat je ein Blatt für Veranstaltung,
   Teilnehmer und Spielplan, mit allen Spalten dieser Veranstaltung einschließlich
   der Profilfelder.
3. In Excel oder LibreOffice bearbeiten und als `.xlsx` speichern. Im Spielplan
   bieten die Spalten für die Teilnehmer, die Play Area und die Officials
   Auswahllisten. Neue Teilnehmer erscheinen dort, sobald sie im Blatt Teilnehmer
   stehen. Das Blatt **Druckansicht** zeigt den Spielplan mit Namen und Vereinen
   druckfertig im Querformat und rechnet bei jeder Änderung neu.
4. Unter **Arbeitsmappe auswählen** die Datei wählen. Die Vorschau zeigt je Blatt
   neue, geänderte und unveränderte Einträge. Play Areas und Officials, die der
   Import neu anlegen würde, stehen gesondert und hervorgehoben darüber; ein
   Tippfehler wie „Rng 1“ fällt so vor dem Speichern auf. Bei Fehlern nennt sie Blatt
   und Zelle wie in Excel und übernimmt nichts. Blätter, die der Import nicht liest, etwa ein
   umbenanntes Datenblatt oder eigene Notizen, nennt sie gesondert. Neue Einträge
   stehen nur als Zahl da, ihre Namen zugeklappt unter **… neue Einträge anzeigen**;
   Änderungen stehen offen mit altem und neuem Wert, ab mehr als zehn ebenfalls
   zugeklappt.
5. **Import übernehmen** speichert alle Blätter auf einmal oder nichts;
   **Verwerfen** speichert nichts. Beide Knöpfe bleiben beim Scrollen durch die
   Vorschau am unteren Rand sichtbar.

Spaltentitel und Blattnamen nicht umbenennen und keine Formeln in die Datenblätter
schreiben. Die Druckansicht und das versteckte Blatt `LiveScore` liest der Import
nicht. Wird im Blatt Teilnehmer ein Name berichtigt, bleibt der Spielplan gültig,
auch wenn er noch den alten Namen nennt. Den Veranstaltungszeitraum kann eine Mappe
erweitern, aber nicht so verschieben, dass vorhandene Spiele herausfallen; dafür
zuerst den Zeitraum erweitern und die Spiele verlegen, dann den Zeitraum kürzen.

**Mit CSV-Listen:**

1. Unter **2 Arbeitsmappe → Einzelne CSV-Listen** die **Vorlage mit aktuellem Stand** für
   Veranstaltung, Teilnehmer bzw. Spielplan herunterladen.
2. Die Liste ausfüllen und als **CSV UTF-8** speichern. Zuerst die Teilnehmer
   importieren, dann den Spielplan.
3. Die Datei auswählen. Die Vorschau zeigt neue, geänderte und unveränderte Einträge,
   bei geänderten den alten und den neuen Wert. Bei Fehlern nennt sie Zeile und Spalte
   und übernimmt nichts; dann die Datei korrigieren und erneut auswählen.

Was für beide gilt:

- Die ID verbindet eine Zeile dauerhaft mit ihrem Eintrag. Dieselbe Datei erneut
  importiert ändert nichts und legt keine Duplikate an. Ein Import löscht nichts;
  nicht eingesetzte Teilnehmer bleiben erhalten.
- Fehlt eine Spalte, bleibt der gespeicherte Wert. Eine leere Zelle leert den Wert.
  So lässt sich etwa eine Liste nur mit `id`, `weigh_in_1` und `weigh_in_2`
  nachträglich einlesen.
- Ein erneuter Import überschreibt geänderte Werte, auch Korrekturen im Browser. Die
  Vorschau listet sie vorher auf. Am sichersten ist es, vor dem Bearbeiten die aktuelle
  Vorlage herunterzuladen.
- Im Spielplan trifft ein Name eine vorhandene Play Area bzw. einen vorhandenen
  Referee, unabhängig von Groß- und Kleinschreibung; ein neuer Name legt den Eintrag
  an. Umbenennen geht danach im Browser.
- Meldet die Vorschau Spalten als unbekannt oder nicht zum Sportprofil gehörig (je Blatt
  eine Zeile mit den Spaltennamen, darunter die Abhilfe mit Link **Zu Schritt 1**),
  hat die Veranstaltung ein anderes oder älteres Profil als die Mappe. Dann unter
  **Einrichtung → 1 Sportprofil** das passende Profil aus der Bibliothek wählen und
  **Übernehmen**; Felder lassen sich auch nach gespielten Kämpfen
  ergänzen. Ein Upgrade ergänzt neue Standardfelder, Ergebnisarten und Funktionen in
  der Bibliothek, nicht in bestehenden Veranstaltungen.
- Begonnene und beendete Spiele, Scores und Ergebnisse ändert ein Import nicht.
  Während ein Spiel läuft, bleiben seine Teilnehmer und Officials gesperrt.
- Alle importierten Werte lassen sich danach im Browser korrigieren; Paarungen lassen
  sich weiterhin im Spiel-Editor ergänzen und ändern.
- Vorlagen können nicht öffentliche Werte wie Geburtsdaten enthalten. Die Dateien
  entsprechend sorgfältig behandeln.
- Eine unverändert wieder eingelesene Datei ist auch während eines Spiels zulässig.
- **Zurücksetzen** einer Veranstaltung lädt ihre gespeicherte JSON-Importdatei; per
  Arbeitsmappe oder CSV übernommene Änderungen gehen dabei verloren.

Spalten, Formate und Regeln im Einzelnen stehen in der API-Beschreibung zu den
[CSV-Listen](API.md#csv-listen-für-teilnehmer-und-spielplan) und zur
[XLSX-Arbeitsmappe](API.md#xlsx-arbeitsmappe). Beispiele liegen unter `examples/csv/`
und `examples/xlsx/`: Boxen, Blindenfußball und Showdown.

### Kampfplan am Wiegetag

Name, Ort, Datum und der hinterlegte Logo-Verweis sind öffentlich. Als Logo
eine für die Grafik erreichbare Adresse oder einen relativen Pfad eintragen.

1. Die native LiveScore-JSON-Datei unter **Veranstaltungen → JSON
   importieren** prüfen, übernehmen und auswählen. Der Import legt immer eine
   neue Veranstaltung an und überschreibt keine; das in der Datei enthaltene
   Sportprofil mit seinen Feldern kommt mit. Den vorläufigen
   Spielplan bis zum offiziellen Abgleich ohne öffentliche Freigabe führen.
2. Unter **Einrichtung → 7 Spielplan** den Kampf wählen und die Paarung und Kampfnummer
   korrigieren. Die Liste zeigt beide Namen. Profilrollen wie rote und blaue
   Ecke beschriften die Auswahlfelder. Beim Wechsel der Person bleiben die
   Gewichte an der bisherigen Teilnehmer-ID. Den Nachrücker bei Bedarf zuerst
   unter **Teilnehmer** anlegen.
3. Das **gemeldete Gewicht** bei Bedarf korrigieren. Das **Wiegegewicht** nach
   dem Wiegen separat pro Person im Kampf eintragen. Platzhalterzeiten
   erscheinen in den Listen ohne Uhrzeit. Gibt es eine konkrete Zeit für einen
   Kampf, diese eintragen und das interne Feld **Zeitstatus** leeren.
   Viele Wiegegewichte auf einmal lassen sich auch in der Arbeitsmappe mit
   aktuellem Stand im Blatt Spielplan eintragen und wieder einlesen.
4. Unter **Teilnehmer** die bisherige Kampfanzahl sowie Siege, Niederlagen und
   Unentschieden pflegen. Bei fehlender Information das Feld leer lassen.
   Eine bestätigte Null als `0` eintragen. JSON- und CSV-Vorschau sowie die
   Teilnehmerliste melden eine vollständige Bilanz mit abweichender Summe.
   Für strukturierte Angaben wird der Bilanztext automatisch für die API
   gebildet. Bei älteren Datensätzen bleibt das Textfeld **Bilanz** verwendbar.
5. Nach dem offiziellen Abgleich in **8 Bereit für den Einsatz** auf **Kampfplan öffentlich
   freigeben** drücken; die Freigabe unter **3 Veranstaltung → Angaben bearbeiten** wirkt gleich.
   In der Grafikprobenausgabe Kampfnummern, Ecken und
   die Anzeige von Bilanz und Wiegegewicht kontrollieren.

## Sportprofile wählen und verwalten

Bediener und Admin wählen unter **Einrichtung → 1 Sportprofil** ein Profil aus der
Bibliothek und **Übernehmen** es. Solange Spiele vorbereitet oder gespielt sind, geht
das nur, wenn Abschnitte und Zähler gleich bleiben; passt ein vorhandener Wert nicht
zum neuen Profil, wird nichts geändert. Während ein Kampf vorbereitet ist oder läuft,
kann ein Bediener das Profil nicht wechseln. Felder, die in der Veranstaltung privat
sind, bleiben bei der Übernahme durch einen Bediener privat. Hat die Veranstaltung eine ältere Fassung desselben Profils mit weniger
Zusatzfeldern, Siegarten oder Funktionen, nennt ein Hinweis darüber den Unterschied.
Texte in DE/EN/CS, Felder und Zähler stehen zugeklappt unter **Profil im Detail
bearbeiten**; zum Einrichten einer Veranstaltung sind sie nicht nötig. Diese Pflege
der Profile ist dem Admin vorbehalten. Die
Veranstaltung speichert eine Kopie; Änderungen an
Bibliotheksprofilen verändern sie nicht. Profile können unabhängig von Veranstaltungen
angelegt und gepflegt werden, alle Sprachtexte gemeinsam für DE/EN/CS.

Erfassungsmodi, Standardprofile, Rollen und Änderungsregeln stehen in der
[Profilanleitung](SPORT_PROFILES.md). Nach einem Speicherkonflikt **Gespeicherten Stand
laden**, prüfen und erneut bearbeiten.

## Spiel bedienen

### Kurzeinweisung für den Kampfabend

Mit dem Boxprofil sagen Bedienung, Einrichtung und Kommentatorenansicht „Kampf“ statt
„Spiel“, „Ring“ statt „Play Area“ und „Kampfrichter“ statt „Referees“ (Profilangabe
`match_term`). Die Knöpfe heißen dann etwa **Kampf starten** und **Kampf Ende**.

1. Unter **Als Nächstes** Nummer, Ecken und Namen prüfen und **Kampf starten**
   drücken. LiveScore übernimmt die bereits erfasste Paarung. Oben im Kampf
   steht jetzt **● LÄUFT**.
2. Zwischen Runden **Rundenpause** drücken; oben steht blau **● RUNDENPAUSE**.
   Zum nächsten Gong die nächste Runde starten und bestätigen.
3. **Kampf Ende** drücken, Sieger und Siegart auswählen und das Ergebnis
   bestätigen. Steht die Entscheidung noch aus, beides leer lassen: Oben steht
   dann gelb **● BEENDET · Entscheidung fehlt**, bis sie mit **Ergebnis erfassen**
   nachgetragen ist (auf dem Smartphone im Hochformat nur **BEENDET** in Gelb).
4. Unter **Als Nächstes** den folgenden Kampf starten, sobald das Ergebnis im
   Bild war oder die Regie das Zeichen gibt. Die Regie kann das Einzelergebnis
   nur einblenden, solange der beendete Kampf noch gewählt ist. Fehlt noch ein Ergebnis,
   heißt der Knopf **Ohne Ergebnis starten**: Das Ergebnis lässt sich dann erst
   nach dem neuen Kampf über **Beendete Kämpfe anzeigen** nachtragen.

Zustände stehen als Wort mit Punkt: **LÄUFT** (grüner Punkt), Abschnittspause
(blau, wartet auf den nächsten Abschnitt), **BEREIT**, **NÄCHSTER KAMPF** und
**BEENDET** (grauer Punkt), fehlende Entscheidung gelb. „LÄUFT“ heißt: Der
Wettkampf wird erfasst. Ob eine Grafik oder Übertragung läuft, zeigt LiveScore nicht.
Rot umrandet sind nur **Kampf Ende**, Zurücksetzen und eine getrennte Verbindung.

Die Bedienknöpfe stehen neben dem Kampf, auf dem Smartphone im Hochformat
darunter. Alle Knöpfe für den laufenden Kampf sind ohne Scrollen erreichbar.
Das gilt vom Smartphone, auch quer, bis zum 4K-Bildschirm. Rote und blaue Ecke
sind farbig markiert. Meldungen erscheinen in einem Feld fester Höhe über dem Kampf
und verschieben keine Knöpfe. **Kampf zurücksetzen / Paarung korrigieren** steht
abgesetzt unten im Kampf.

Bestätigungen erscheinen als zweiter Schritt in der Spielkachel, nicht als Fenster
über der Seite: Spielende und Ergebnis, nächster Abschnitt, Wiederöffnen und
Zurücksetzen. Die Fläche deckt genau die Kachel ab; Kopfband, Meldungsfeld und die
Spielliste bleiben sichtbar und unverändert. **Zurück** (oder Escape) steht unten
links, die Bestätigung unten rechts; beide sind ohne Scrollen erreichbar. Was
beendet oder löscht, ist rot umrandet. Ändert ein anderer Bediener inzwischen das
Spiel, schließt sich die Bestätigung mit einer Meldung.

Für Änderungen führt der Link unter der Paarung direkt zum jeweiligen Eintrag
im Spielplan. Das Speichern dort gelingt auch, wenn währenddessen ein anderer
Bediener die Runde wechselt. Nur wenn sich derselbe Eintrag inzwischen geändert
hat, muss er neu geladen werden. Fällt ein geplanter Kampf aus, **Spiel entfernen** wählen und die
angezeigte Paarung bestätigen. Andere Kampfnummern bleiben erhalten. Die
Kommentatoren öffnen **Kommentatoren** im Kopfband oder direkt `/briefing`.
Diese Ansicht wird automatisch aktualisiert; das Kopfband zeigt „Verbunden“ mit der Uhrzeit der letzten Daten. Bei einer Unterbrechung bleibt der letzte Stand stehen, rot umrandet mit „Verbindung unterbrochen · letzter Stand“ und dieser Uhrzeit. Aktueller Kampf und bestätigte
Ergebnisse stammen aus LiveScore. Der nächste Kampf und der vollständige Plan
werden nach deren öffentlicher Freigabe angezeigt. Ab Tablet-Breite stehen
aktueller und nächster Kampf nebeneinander, darunter der Plan mit Vereinen und
Ergebnissen. Auf breiten Bildschirmen ist der Plan aufgeklappt und zweispaltig.
Sportart und Datum erscheinen in der gewählten Sprache.

### Ansicht je Gerät

Die Bilder zeigen synthetische Testdaten. Sie entstehen mit
`tests/browser_layout_smoke.py --screenshots VERZEICHNIS`, siehe
[Entwicklung](DEVELOPMENT.md).

| Gerät | Ansicht |
|---|---|
| Smartphone hoch, 390 × 844 | ![Bedienung auf dem Smartphone im Hochformat](bilder/bedienung-smartphone.png) |
| Smartphone quer, 844 × 390 | ![Bedienung auf dem Smartphone im Querformat](bilder/bedienung-smartphone-quer.png) |
| Tablet hoch, 768 × 1024 | ![Bedienung auf dem Tablet im Hochformat](bilder/bedienung-tablet.png) |
| Tablet quer, 1024 × 768 | ![Bedienung auf dem Tablet im Querformat](bilder/bedienung-tablet-quer.png) |
| Notebook, 1366 × 768, Showdown mit Sätzen | ![Showdown-Bedienung auf dem Notebook](bilder/bedienung-notebook-showdown.png) |
| Full HD, 1920 × 1080, Kampf beendet, Entscheidung fehlt | ![Bedienung in Full HD nach Kampfende ohne Entscheidung](bilder/bedienung-full-hd.png) |
| 4K, 3840 × 2160 | ![Bedienung auf einem 4K-Bildschirm](bilder/bedienung-4k.png) |
| Kommentatoren, Tablet | ![Kommentatorenansicht auf dem Tablet](bilder/kommentatoren-tablet.png) |
| Einrichtung, Smartphone | ![Einrichtung auf dem Smartphone](bilder/konfiguration-smartphone.png) |
| Einrichtung, Notebook, 1366 × 768 | ![Einrichtung auf dem Notebook mit Schrittkacheln](bilder/einrichtung-notebook.png) |

### Ablauf mit manueller Paarungs- und Seitenprüfung

1. In der **Bedienung** ein Spiel auswählen. Die Liste folgt zuerst der Kampf- bzw.
   Spielnummer. Spiele ohne Nummer folgen anschließend nach Datum und Uhrzeit.
2. **Paarung bestätigen** oder **Paarung ändern**. Zwei verschiedene bekannte
   Teilnehmer sind erforderlich. L/R prüfen und bei Bedarf **Seiten tauschen**.
3. Den Wettkampf starten: je nach Profil etwa **1. Halbzeit starten**, **1. Runde starten**
   oder **1. Satz starten**, ohne Profil **Spiel starten**. Die vom Profil vorgesehenen Punkte und Satzgewinne manuell erfassen.
   Negative Scores sind nicht möglich.
4. **UNDO** nimmt die letzte noch nicht zurückgenommene Punkte- oder Satzaktion dieses Spiels
   zurück, auch die eines anderen Bedieners. Das funktioniert nach Seitenwechsel,
   Reload und Serverneustart. Zähleränderungen werden nicht mit Undo zurückgenommen.
5. Bei Bedarf eine **Abschnittspause** setzen oder **Seitenwechsel** nutzen.
   Beide wirken für alle Browser. Score-Korrekturen und Undo bleiben in der Pause möglich.
6. **Spiel Ende** öffnet die Endstandprüfung. Erst **Ergebnis bestätigen** beendet
   das Spiel. Legt das Profil Siegarten fest, etwa beim Boxen, werden dort Sieger,
   Siegart, Abschnitt des Kampfendes und optional die Zeit im Abschnitt sowie die
   Stimmen der Punktrichter erfasst. Steht die Entscheidung noch nicht fest, beide
   leer lassen: Das Spiel endet ohne Ergebnis, das danach mit **Ergebnis erfassen**
   eingetragen wird. LiveScore ermittelt keinen Sieger. Bei zwischenzeitlichen Änderungen durch einen
   anderen Bediener muss der neue Stand erneut geprüft werden.
7. Nächstes Spiel auswählen. Ergebnisse bleiben im Spielplan erhalten.

**L/R bezeichnet links/rechts im Programmbild oder Overlay.** Ein Seitenwechsel
vertauscht die Darstellung; Namen, Scores, Satzgewinne, Länder, Rollen und Zähler bleiben beim Teilnehmer.

Ein bestätigtes Ergebnis lässt sich mit **Ergebnis bearbeiten** korrigieren, ohne
das Spiel wieder zu öffnen; für ein früheres Spiel zuerst **Beendete Spiele anzeigen**
und das Spiel auswählen.

Wurde ein Spiel versehentlich beendet, lässt es sich mit **Spiel wieder öffnen**
nach Bestätigung fortsetzen. Frühere Spiele sind über **Beendete Spiele anzeigen**
erneut auswählbar, sofern kein anderes Spiel vorbereitet oder aktiv ist.
Punkte einschließlich Abschnittshistorie, Satzstand, Seiten, Abschnitt und Zähler bleiben erhalten; der Wettkampf ist sofort
wieder **LÄUFT** und bedienbar. Eine zuvor gesetzte Abschnittspause wurde durch das
Spielende beendet und muss gegebenenfalls erneut gesetzt werden. Das bestätigte
Ergebnis entfällt beim Wiederöffnen und wird beim erneuten Beenden wieder erfasst.

## Einzelnes Spiel korrigieren

Bei falscher Paarung oder einem versehentlichen Start **Spiel zurücksetzen / Paarung
korrigieren** wählen. Dieselbe Aktion steht bei vorbereiteten, laufenden und beendeten
Spielen bereit und ist auch für Operatoren verfügbar. Für ein früheres Ergebnis zuerst
**Beendete Spiele anzeigen** und das betreffende Spiel auswählen. Dafür darf kein
anderes Spiel vorbereitet oder laufend sein.

Die Bestätigung nennt Spiel, Termin, Play Area, Paarung und aktuellen Score. **Spiel
zurücksetzen** wird bei laufenden und beendeten Spielen erst nach Eingabe von **RESET** wählbar; bei einem
vorbereiteten Spiel ist nichts erfasst, dort genügt die Bestätigung. Es leert ausschließlich dessen Scores, Abschnittspunkte, Satzstand, Seiten und sämtliche Zählerwerte;
der Abschnitt beginnt wieder bei 1, ohne Abschnittspause. Dieser Schritt ist nicht
mit Undo rückgängig zu machen. Bei einer zwischenzeitlichen Änderung durch einen
anderen Bediener schließt sich die Bestätigung; den aktuellen Stand erneut prüfen.

Danach erscheint die normale Paarungsauswahl: zwei Teilnehmer prüfen oder korrigieren,
**Paarung bestätigen**, L/R festlegen und erneut starten. Zeit, Play Area, Platzhalter,
Turnierphase und Officials bleiben erhalten. Alle anderen Spiele, Ergebnisse und
Veranstaltungsdaten bleiben unverändert.

Frühere Bedienereignisse bleiben im Export nachvollziehbar. Undo berücksichtigt
nur Punkte- und Satzaktionen seit dem letzten Zurücksetzen dieses Spiels. Soll lediglich ein
versehentlich bestätigtes Ergebnis weiterbearbeitet werden, **Spiel wieder öffnen**
nutzen: dabei bleiben die Wettkampfdaten erhalten.

## Wettkampfabschnitte, Pausen und Zähler

Bei konfiguriertem Sportprofil erscheinen Abschnittssteuerung und zusätzliche
Zähler, etwa Teamfouls. Zähler werden mit **+1 / −1** korrigiert und können nicht
negativ werden. Warnschwellen verändern nur die Anzeige und lösen keine Sportregel
oder Strafaktion aus.

Es gibt eine Art von Pause: **zwischen zwei Wettkampfabschnitten**. Anzahl und
Bezeichnung kommen aus dem Sportprofil; der Ablauf ist für jede Anzahl gleich:

```text
Abschnitt n → Abschnittspause → Abschnitt n+1
```

Der Pausenbutton steht neben **Seitenwechsel**, vor **Spiel Ende** und verwendet
die Pausenbezeichnung aus dem Profil. Das Statusschild zeigt denselben Text.
Bei älteren Profilen ohne Übersetzungen werden bekannte Abschnittsbegriffe ergänzt;
eigene Begriffe bleiben erhalten und erhalten eine neutrale Pausenbezeichnung.

Erst während dieser Pause erscheint beispielsweise **2. Runde starten**.
Eine Bestätigung in der Spielkachel schützt den Abschnittswechsel. Eine versehentlich
gesetzte Pause lässt sich mit **Zurück zu 1. Runde** aufheben; das ändert keinen
Abschnitt. Beim letzten Abschnitt und ohne weitere konfigurierte Abschnitte gibt es
keine Pausensteuerung. Abschnitte können weder übersprungen noch zurückgeschaltet werden.

Beim Abschnittswechsel bleiben Score, Seiten und Officials erhalten. Zähler beginnen
je nach Profil bei null oder übernehmen den bisherigen Wert; frühere Abschnittswerte
bleiben gespeichert. Auch während einer Abschnittspause sind Score, Zähler, Undo
und Seitenwechsel bedienbar. Es gibt keine allgemeine Pause-/Fortsetzen-Schaltfläche.
Unterbrechungen innerhalb eines Abschnitts, etwa Verletzungen oder Time-outs, werden
nicht erfasst. Keine Spieluhr, automatische Pausendauer oder automatischer Wechsel;
der Bediener entscheidet über Abschnittswechsel und Wettkampfende.

## Import, Export und Zurücksetzen

Unter **Veranstaltungen → JSON importieren** eine native LiveScore-Datei auswählen
(maximal 10 MiB). Die Vorschau prüft die Datei und zeigt deren Inhalt an;
erst **Importieren** speichert sie. Ein importierter Live- oder Pausenstand bleibt
erhalten. Ältere gespeicherte `paused`-Stände sind sofort bedienbar und werden als
laufend angezeigt; nur `intermission` kennzeichnet eine Abschnittspause.
Bei gleicher Veranstaltungs-ID kann der Import abgebrochen oder als
neue Veranstaltung gespeichert werden. Ein normaler Import überschreibt nichts.

**JSON exportieren** lädt den vollständigen Stand einer Veranstaltung mit Scores,
Zählerhistorie und Ereignisprotokoll herunter. Auch inaktive Veranstaltungen sind
exportierbar. Einzelne Listen lassen sich als Excel-Arbeitsmappe oder CSV
bearbeiten, siehe [Listen importieren und exportieren](#listen-importieren-und-exportieren-excel-csv).
Fremdformate wie eigene Tabellen eines Veranstalters und eine automatische
Tournify-Anbindung sind nicht implementiert.

Für den Admin stehen zwei weitere Aktionen zur Verfügung:

- **Zurücksetzen** lädt eine Veranstaltung aus ihrer gespeicherten Importdatei neu.
  Verfügbar ist dies nach einem JSON-Import und für die vom Installer angelegte Prag-Veranstaltung.
- **Bestehende Veranstaltung ersetzen** übernimmt bei einer ID-Kollision eine
  andere Importdatei und macht sie zur neuen Grundlage für das Zurücksetzen.

Beide Aktionen verlangen eine Bestätigung. Sie ersetzen **alle Spiele, Ergebnisse,
Paarungen, Konfiguration und das Ereignisprotokoll** der betroffenen Veranstaltung.
Bei Bedarf vorher exportieren. Für die aktive Veranstaltung sind sie gesperrt,
solange ein Spiel vorbereitet oder laufend ist. Manuell angelegte oder ältere
importierte Veranstaltungen ohne gespeicherte Importdatei können erst nach einem
ausdrücklichen Ersetzen zurückgesetzt werden.

## Mehrere Bediener und Verbindungsverlust

Alle Browser bedienen dasselbe ausgewählte Spiel. Zwei getrennte Score-Klicks
verschiedener Bediener zählen als zwei Aktionen; doppelte Erfassung mit Undo korrigieren.

Bei Verbindungsverlust zeigt das Kopfband rot umrandet **Offline · Bedienung gesperrt**
mit der Uhrzeit der letzten Daten.
Aktionen werden offline nicht gesammelt. Nach Wiederverbindung wird der aktuelle
Serverstand geladen. Bei unklarer HTTP-Antwort zuerst die Anzeige prüfen, bevor
erneut gebucht wird. Ein Reload löst keine Aktion erneut aus.
Nach einem Neustart des Servers bei aktivierter Anmeldung erneut anmelden.
Dann Kampfnummer, Runde und gegebenenfalls Rundenpause prüfen. Gespeicherte
Ergebnisse und der aktuelle Stand bleiben erhalten.
