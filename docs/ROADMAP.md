# SIP HomePBX – Roadmap und Entscheidungen

Stand: 21.12.2026 (Integration 0.16.0, App 0.10.1). Alles hier wurde Schritt für Schritt abgestimmt.

## Grundentscheidungen

- **Architektur:** Alles in einem, Zielgruppe Einsteiger. Drei Teile:
  1. HA-Integration (dieses Repo, `custom_components/sip_homepbx`)
  2. Asterisk-App für HAOS/Supervised (eigenes Repo, wird von der Integration eingerichtet)
  3. Telefon-Karte fürs Dashboard (eigenes Frontend-Repo)
- **Einschränkung:** Auf Container/Core kann die Integration die Asterisk-App nicht selbst einrichten. Dort bringt der Nutzer eine eigene Anlage mit.
- **Anschlussarten:** generischer SIP-Trunk, Fritz!Box als Trunk, Anbieter-Vorlagen, rein interne Telefonie.
- **Fernzugriff:** WireGuard/VPN, SIP über TLS oder nur Heimnetz (Nutzer wählt).
- **Klingeln am Handy:** Companion-Benachrichtigung plus Push-Dienst der SIP-App.
- **Handy-Setup:** QR-Code pro Person und Zugangsdaten zum Abtippen.
- **Nebenstellen:** automatisch pro HA-Person und frei anlegbar.
- **Entitäten:** Status je Nebenstelle, Anschluss verbunden, aktueller Anruf, Anruf-Ereignisse.
- **Aktionen:** Anrufen/Auflegen, Ansage abspielen (TTS), Nicht stören je Person, Rufumleitung.
- **Zusatzfunktionen:** Anrufbeantworter, Telefonbuch/Anrufername, Türklingel-Anruf (mit Tür öffnen per Ziffer), Sperrliste, Durchsage, fertige Blueprints, Anrufliste.
- **Später/vorerst nicht:** Assist am Telefon.
- **Sicherheit:** Teure Ziele (Ausland, Mehrwert) standardmäßig gesperrt, automatisch erzeugte starke Passwörter. Notrufnummern stellt der Nutzer in den Wahlregeln selbst ein. Wird SIP über TLS aus dem Internet freigeschaltet, ist die automatische Sperre bei Fehlversuchen zwingend aktiv (Vorschlag, noch zu bestätigen).
- **Sprachen:** Deutsch und Englisch.
- **Dashboard:** eigene Telefon-Karte (aufwendigster Teil, deshalb zuletzt).
- **Name:** SIP HomePBX, interner Name `sip_homepbx`.

## Meilensteine (Stand 23.12.2026)

1. **Grundgerüst**: erledigt (Config Flow, Verbindung zur Anlage, Sensor "Verbunden").
2. **Asterisk-App** (Repo `sip_homepbx_app`): erledigt und auf echtem HAOS im Betrieb (App 0.10.1). Die Integration richtet sie über den Supervisor ein.
3. **Nebenstellen, Status, Ereignisse**: erledigt. Nebenstellen frei anlegbar (Dialog und Wizard im Dashboard), Status und "angemeldet" je Nebenstelle, aktive Gespräche, Nebenstellen offline, Anruf-Ereignisse. Offen: Anrufen/Auflegen als Aktion, Nebenstellen automatisch pro HA-Person.
4. **Anschlüsse**: erledigt. Generischer Trunk, FRITZ!Box, Anbieter-Vorlagen (Deutsche Glasfaser, Telekom, 1&1, o2, sipgate, Vodafone), Einrichtung in der Integration, Status mit Klartext-Hinweisen. Offen: TLS.
5. **Handy-Setup**: teilweise. Erledigt: Meldungen bei Anrufen (Handy, Alexa, Lautsprecher), QR-Code für Linphone (0.17/0.18, Nebenstelle 99 per QR eingerichtet). Offen: Push-Dienst für das Klingeln im Hintergrund (siehe „Als Nächstes“ Punkt 3).
6. **Aktionen und Zusatzfunktionen**: teilweise. Erledigt: Rufumleitung, Fernwahl per PIN, Rufnummer unterdrücken, Anrufliste (letzte 50). Erledigt außerdem: Telefonbuch/Anrufername (0.20.0), Anrufbeantworter (0.21.0, App 0.11.0), Anrufen/Auflegen, Ansage (TTS), Nicht stören je Nebenstelle und Sperrliste (0.22.0, App 0.12.0). Offen: Türklingel-Anruf, Durchsage an mehrere Telefone gleichzeitig (Ansage ist ein Anfang), Blueprints, Nebenstellen automatisch pro HA-Person.
7. **Sicherheit und Fernzugriff**: teilweise. Erledigt: Sperren (Ausland, teure Nummern, Notruf), Sperre der Fernwahl nach 6 falschen PINs, starke Passwörter. Offen: Fernzugriff (VPN oder SIP über TLS), Sperre bei Fehlversuchen an der Anmeldung, Anleitung.
8. **Telefon im Dashboard**: vorläufig mit Kacheln gelöst (Dashboard "Telefon" mit Status, Nebenstellen von selbst, Rufumleitung, Fernwahl, Sperren, Absendernummer, Einstellungen, letzte Anrufe; Hinweise auf der Startseite). Offen: eigene Telefon-Karte.

## Als Nächstes (Vorschlag)

1. Live-Tests mit echten Anrufen: erledigt für ausgehend vom DECT-Telefon, Fernwahl, Anrufliste. Rufumleitung siehe Punkt 6.
2. Kürzere Anmeldezeit (Expiry): erledigt (App 0.10.4, 5 Minuten).
3. Fernzugriff mit Push für das Klingeln im Hintergrund (Hauptziel: Handys als Festnetz auch unterwegs). Recherche 23.12.2026: Die normale Linphone-App bekommt Push nur mit Konten bei sip.linphone.org, Asterisk kann selbst keinen Push senden. Gewählter Weg (Entscheidung Maurice): eigene Linphone-App (Fork, eigener Paketname und Name, eigene Firebase-Datei `google-services.json`) plus Flexisip als Push-Vermittler vor Asterisk (als HA-App) plus Firebase-Projekt (FCM). Nötig: Portfreigabe (TLS) in der FRITZ!Box, MyFritz-Name, Zertifikat. Nur Android (iPhone bräuchte Apple-Entwicklerkonto). Quellcode ist baubar (gitlab.linphone.org/BC/public/linphone-android, Version 6.2.13 geprüft). Zurückgestellt, Arbeit folgt später. Alternativen: (a) Linphone-Konto als Brücke, Asterisk ruft zusätzlich sip.linphone.org an, (b) Linphone ohne Push mit VPN und Dienst im Vordergrund, (c) Fremd-App mit eigenem Push-Server (Groundwire, Zoiper).
4. QR-Code für das Handy-Setup (Diana): gebaut in 0.17.0, Auswahl per Pop-up im Dashboard, QR nach Neuanlage und Download in 0.18.0 (Linphone-Fernkonfiguration, nur Heimnetz), Test steht aus.
5. Telefonbuch und Anrufername: erledigt in 0.20.0 (Dashboard-Kacheln, Namen in Anrufliste und Meldungen). Anrufbeantworter: gebaut in 0.21.0 (Wartezeit einstellbar, Standardansage per Sprachausgabe oder eigene Aufnahme mit *99, Meldung, Abspielen und Löschen). Live-Test mit echtem Anruf steht aus.
8. Weitere Dienste (0.22.0): Anrufen/Auflegen, Ansage per Sprachausgabe, Nicht stören je Nebenstelle, Sperrliste. Tests mit echten Anrufen stehen aus. Offen aus der Liste: Türklingel-Anruf, Blueprints, TLS, Sperre bei Fehlversuchen an der Anmeldung, eigene Telefon-Karte, Anleitung.
9. Tests: Audio zwischen Nebenstelle 10 und 99, Dashboard-Pop-ups antippen (Telefonbuch, Nebenstelle löschen, Anrufbeantworter, Sperrliste, Ansage). Dianas Nebenstelle 30 erst, wenn alle Funktionen gebaut und getestet sind.
6. Rufumleitung: klappt technisch nur mit zwei Leitungen beim Anbieter (Test 22.12.2026, Deutsche Glasfaser mit einer Leitung: "Besetzt"). Siehe docs/RUFUMLEITUNG.md. Mit zwei Leitungen erneut testen.
7. Idee (22.12.2026): Telefonieren per WebRTC direkt im HA-Dashboard (SIP-Karte, z. B. SIP Core, im Browser oder in der Companion-App), ohne extra SIP-App. Nötig: HA per gültigem HTTPS von außen erreichbar, WSS-Zugang in Asterisk (Zertifikat, Port im Internet), Absicherung. Grenze: Klingeln nur bei offener Seite (kein Push im Hintergrund), deshalb nur Ergänzung für gelegentliche Anrufe unterwegs, kein Ersatz für Linphone mit Push (Punkt 3).

## Technische Schulden

- ~~Veraltetes `via_device`~~ (erledigt in 0.20.1/0.21.0, `via_device_id`, Home Assistant ab 2026.8).
- Passwort der internen Schnittstelle (ARI) erneuern (Entscheidung: nur diese, Nebenstellen bleiben). App-Option `ari_password` und Eintrag in der Integration müssen gleich bleiben.
- GitHub verlangt bis 06.02.2027 Zwei-Faktor-Anmeldung (Maurice richtet sie selbst ein).
- Browser Mod und auto-entities sind für die Dashboard-Kacheln nötig (Wizard-Pop-up und dynamische Nebenstellen). Ohne sie bleiben diese Kacheln leer.

## Offene Punkte

- ~~GitHub-Name eintragen~~ (erledigt: bob15982)
- ~~Lizenz~~ (erledigt: Apache 2.0)
- Marketplace: Hängt am Release eine ZIP, muss `hacs.json` oben in der ZIP liegen. Sonst einfach keine ZIP anhängen.
- Es gibt ähnliche Projekte (z. B. SIP-HASS von TECH7Fox, ha-sip). Unsere Abgrenzung: Alles-in-einem, Fritz!Box und Anbieter-Vorlagen, QR-Setup, sichere Voreinstellungen.
- Aussagen zu Linphone-Provisionierung und Push-Diensten vor dem Bau von Meilenstein 5 prüfen.

- Meilenstein 3 (Stand 0.2.0): Nebenstellen per App-Option, Status-Entitäten je Nebenstelle (angemeldet, Status), aktive Gespräche. Offen: Anruf-Ereignisse, Aktionen (Anrufen/Auflegen), automatische Anlage der Nebenstellen durch die Integration.

- Meilenstein 4 (Stand 0.4.0): Anschlüsse zum Amt (Fritz!Box und generisch), Wählregeln, Entität "Anschluss verbunden". Erledigt in 0.9.0: Anbieter-Vorlagen (in der App), Anschluss-Status per Registrierung mit Klartext-Hinweisen. Offen: TLS.

## Stand 0.5.0 – Anruf-Meldungen
- Die Integration hört per ARI-Websocket auf die Ereignisse der Anlage und erkennt eingehende Anrufe (Kanal `PJSIP/trunk-*` im Kontext `from-trunk-*`).
- Ereignis `sip_homepbx_call` mit `type` = incoming, answered, ended oder missed sowie `number`, `name`, `trunk`, `called`.
- Einstellung "Meldung bei Anrufen": ein Benachrichtigungsdienst (zum Beispiel `mobile_app_…`) bekommt "Eingehender Anruf", beim Annehmen wird die Meldung entfernt, sonst folgt "Verpasster Anruf".
- Noch nicht gegen eine echte Anlage getestet (die Auswertung der Ereignisse ist mit Beispieldaten geprüft).

## Stand 0.5.1 – Mehrere Ziele für Anruf-Meldungen
- Einstellungen: mehrere Benachrichtigungsdienste (Handys, `alexa_media_…`, andere), Geräte mit `notify`-Entität (zum Beispiel Alexa), und Lautsprecher mit Sprachausgabe (`tts.speak`) für eine Ansage bei eingehenden Anrufen.
- Die frühere Einzelwahl (0.5.0) wird weiter gelesen und beim Speichern in die Liste übernommen.

## Stand 0.5.2 – Meldung bei abgemeldeter Nebenstelle
- Ist eine Nebenstelle länger als 2 Minuten offline, gibt es einmal die Meldung "Telefon nicht erreichbar" an die gewählten Ziele (ohne Lautsprecher). Kommt sie zurück, wird die Meldung auf Handys entfernt.
- Ereignis `sip_homepbx_extension` (`type` = offline oder online, `extension`). Abschaltbar in den Einstellungen.

## 0.5.3
- Alte, leere Geräte lassen sich in der Oberfläche löschen (z. B. früherer "Nebenstelle trunk-dg").
- Rufumleitung mit frei wählbarer Wartezeit liegt in der App (0.5.0): `forward_number`, `forward_after`.

## Grundsatz: alle Einstellungen an einem Platz (Entscheidung 2026-12-20)
- Einstellungen gehören in die Integration, nicht in die App. Kein Hin und Her.
- Schon in der Integration: Rufumleitung (Schalter, Zielnummer, Wartezeit), Fernwahl (Schalter, PIN, erlaubte Nummern), Sperren (Ausland, teure Nummern, Notruf), Meldungen.
- Als Nächstes aus der App in die Integration verlegen: Nebenstellen, Anschlüsse, SIP-Protokoll.
- Weg dahin: Die Integration legt die Einstellungen in der Anlage ab, die App liest sie und lädt die Konfiguration neu.
- Die App behält nur, was sie zum Starten braucht (ARI-Zugang, Ports).
- Anschlüsse einrichten, ändern und entfernen über das Konfigurieren-Menü der Integration (0.10.0, schreibt die App-Optionen über den Supervisor). Nebenstellen ebenfalls (0.11.0). SIP-Protokoll ebenfalls (0.12.0).

## Stand 0.10.0 bis 0.16.0 (20./21.12.2026)
- 0.10.0 bis 0.12.0: Anschluss, Nebenstellen und SIP-Protokoll in der Integration einrichten. 0.10.1: Integration lässt sich sauber entladen und neu laden.
- 0.13.0: Dienst `sip_homepbx.add_extension` und Wizard-Pop-up im Dashboard (Browser Mod). DECT-Telefone laufen über die FRITZ!Box als Nebenstelle (FRITZ!Box meldet sich wie ein Telefon an der Anlage an, ohne eigene Telefonie).
- 0.14.0 (App 0.10.0): Schalter "Rufnummer unterdrücken" für alle ausgehenden Anrufe. Funktioniert (am Handy erscheint "Unbekannt").
- App 0.10.1: Freizeichen bei ausgehenden Anrufen.
- 0.15.0/0.15.1: Sensor "Nebenstellen offline", Nummer und Bezeichnung als Attribute, kürzere Namen.
- 0.16.0: Anrufliste (eingehend, ausgehend, intern, verpasst, mit Dauer), im Sensor "Anrufliste".
