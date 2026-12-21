# SIP HomePBX – Roadmap und Entscheidungen

Stand: 20.12.2026. Alles hier wurde Schritt für Schritt abgestimmt.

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

## Meilensteine

1. **Grundgerüst** (erledigt): Config Flow, Verbindung zur Anlage, Sensor "Verbunden".
2. Asterisk-App (Repo `sip_homepbx_app`): Grundgerüst erledigt (v0.1.0, ARI mit starkem Passwort). Offen: automatische Einrichtung und Erkennung durch die Integration, Test auf echtem HAOS.
3. Nebenstellen pro Person, Status-Entitäten, Anruf-Ereignisse.
4. Anschlüsse: generischer Trunk, Fritz!Box, Anbieter-Vorlagen.
5. Handy-Setup: QR-Code, Companion-Benachrichtigung, Push.
6. Aktionen und Zusatzfunktionen (Anrufbeantworter, Telefonbuch, Türklingel, Sperrliste, Durchsage, Anrufliste, Blueprints).
7. Sicherheit und Fernzugriff (Wahlregeln, Sperre bei Fehlversuchen, TLS/WireGuard-Anleitung).
8. Telefon-Karte fürs Dashboard.

## Offene Punkte

- ~~GitHub-Name eintragen~~ (erledigt: bob15982)
- Lizenz wählen und `LICENSE` anlegen (Marketplace/HACS empfiehlt eine).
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
