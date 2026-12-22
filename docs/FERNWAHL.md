# Fernwahl: Anleitung

Mit der Fernwahl telefonierst du von unterwegs über deine Festnetznummer. Du rufst dein Festnetz an, gibst eine PIN ein und wählst dann die Zielnummer.

## Einrichten (einmal)

Im Dashboard "Telefon" (oder unter Einstellungen → Geräte & Dienste → SIP HomePBX):

1. **Erlaubte Handynummern** eintragen. Mehrere Nummern trennst du mit Komma. `+49…` und `0049…` werden automatisch zu `0…`.
2. **PIN** festlegen (4 bis 12 Ziffern, besser 6 oder mehr).
3. **Fernwahl** einschalten.

Nur Anrufe von den erlaubten Nummern bekommen die PIN-Abfrage. Alle anderen klingeln ganz normal im Haus.

## Benutzen

1. Festnetznummer anrufen. Die Anlage nimmt nach etwa einer Sekunde ab und spielt einen kurzen Ton.
2. PIN über die Wähltasten eingeben und mit `#` abschließen.
3. Ein zweiter Ton folgt. Zielnummer eingeben und mit `#` abschließen.
   - `0`: das ganze Haus klingelt
   - Nebenstelle, zum Beispiel `20`
   - externe Nummer mit Vorwahl, zum Beispiel `0151…`; Ausland beginnt mit `00`

Das `#` beschleunigt die Eingabe. Ohne `#` übernimmt die Anlage die Eingabe nach bis zu 12 Sekunden.

Es gelten dieselben Sperren wie im Haus (Ausland, teure Nummern, Notruf). Ein Gespräch über die Fernwahl endet nach spätestens einer Stunde.

## Sicherheit

- Nach 6 falschen PINs sperrt sich die Fernwahl, bis eine PIN richtig eingegeben wird oder die Anlage neu startet.
- Die PIN wird nie angezeigt.

## Handy mit unterdrückter Rufnummer

Wenn dein Handy die Rufnummer immer unterdrückt, erkennt die Anlage dich nicht. Setze vor die Festnetznummer `*31#`, zum Beispiel `*31#0…`. Das hebt die Unterdrückung nur für diesen Anruf auf. Als Kontakt gespeichert musst du es nicht jedes Mal tippen. Ob der Code funktioniert, hängt vom Mobilfunkanbieter ab (getestet mit einem deutschen Anbieter).
