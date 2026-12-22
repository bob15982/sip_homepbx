# Handy einrichten (QR-Code)

Mit einem QR-Code richtest du die SIP-App **Linphone** auf dem Handy ein, ohne Zugangsdaten abzutippen.

## So geht es

1. Installiere Linphone auf dem Handy (Android oder iOS) und öffne es.
2. Das Handy muss im Heimnetz (WLAN) sein. Home Assistant muss eine interne Adresse haben (Einstellungen, System, Netzwerk).
3. Im Dashboard "Telefon" im Bereich "Handy einrichten" den Knopf der Nebenstelle drücken. Der QR-Code erscheint für 10 Minuten.
4. In Linphone: Menü, Konto hinzufügen, "Fernkonfiguration abrufen" (englisch "Fetch remote configuration"), den QR-Code scannen, bestätigen.
5. Nach wenigen Sekunden ist die Nebenstelle angemeldet.

## Sicherheit

- Der QR-Code enthält einen Link mit einmaligem Schlüssel. Er gilt 10 Minuten und höchstens dreimal.
- Über den Link werden Nebenstelle und Passwort übertragen. Zeige den QR-Code deshalb nur auf dem Gerät, das du einrichten willst.
- Die Übertragung läuft unverschlüsselt im Heimnetz (HTTP). Mache das nicht in fremden WLANs.

## Hinweise

- Das Konto wird als erstes Konto in Linphone eingetragen und ersetzt dort ein vorhandenes erstes Konto.
- Für den Betrieb unterwegs (Fernzugriff) ist die Einrichtung noch nicht ausgelegt. Das kommt mit dem Fernzugriff.
