# Handy einrichten (QR-Code)

Mit einem QR-Code richtest du die SIP-App **Linphone** auf dem Handy ein, ohne Zugangsdaten abzutippen.

## So geht es

1. Installiere Linphone auf dem Handy (Android oder iOS) und öffne es.
2. Das Handy muss im Heimnetz (WLAN) sein. Home Assistant muss eine interne Adresse haben (Einstellungen, System, Netzwerk).
3. Im Dashboard "Telefon" im Bereich "Handy einrichten" die Kachel "QR-Code erzeugen" antippen, im Fenster die Nebenstelle auswählen und "QR-Code erzeugen" drücken. Der QR-Code erscheint im Dashboard und gilt 10 Minuten. Bei einer neu angelegten Nebenstelle (Wizard) erscheint er sofort.
4. In Linphone: Menü, Konto hinzufügen, "Fernkonfiguration abrufen" (englisch "Fetch remote configuration"), den QR-Code scannen, bestätigen.
5. Nach wenigen Sekunden ist die Nebenstelle angemeldet.

## QR-Code speichern

Im Fenster die Gültigkeit "24 Stunden" wählen. Unter dem QR-Code gibt es dann "QR-Code herunterladen" (PNG-Bild). So lässt er sich zum Beispiel an Diana schicken. Gespeicherte Bilder enthalten den Zugang zur Nebenstelle: nur an dich selbst oder die Person schicken, die das Handy einrichtet, und danach löschen. Mit "QR-Code ausblenden" endet der Link sofort.

## Sicherheit

- Der QR-Code enthält einen Link mit einmaligem Schlüssel. Er gilt 10 Minuten (oder 24 Stunden, wenn du das wählst) und lässt sich nur einmal einlösen: danach verfällt er sofort. Für einen neuen Versuch oder ein weiteres Handy einfach einen neuen QR-Code erzeugen.
- Über den Link werden Nebenstelle und Passwort übertragen. Zeige den QR-Code deshalb nur auf dem Gerät, das du einrichten willst.
- Die Übertragung läuft unverschlüsselt im Heimnetz (HTTP). Mache das nicht in fremden WLANs.

## Hinweise

- Das Konto wird als erstes Konto in Linphone eingetragen und ersetzt dort ein vorhandenes erstes Konto.
- Für den Betrieb unterwegs (Fernzugriff) ist die Einrichtung noch nicht ausgelegt. Das kommt mit dem Fernzugriff.
