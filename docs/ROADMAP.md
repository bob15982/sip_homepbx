# SIP HomePBX – Roadmap und Entscheidungen

Stand: 24.12.2026. Alles hier wurde Schritt für Schritt abgestimmt.

## Grundentscheidungen

- **Architektur:** Alles in einem, Zielgruppe Einsteiger. Drei Teile:
  1. HA-Integration (dieses Repo, `custom_components/sip_homepbx`)
  2. Asterisk-App für HAOS/Supervised (eigenes Repo, wird von der Integration eingerichtet)
  3. Telefon-Karte fürs Dashboard (in der Integration enthalten)
- **Einschränkung:** Auf Container/Core kann die Integration die Asterisk-App nicht selbst einrichten. Dort bringt der Nutzer eine eigene Anlage mit.
- **Anschlussarten:** generischer SIP-Trunk, Fritz!Box als Trunk, Anbieter-Vorlagen, rein interne Telefonie.
- **Fernzugriff:** WireGuard/VPN, SIP über TLS oder nur Heimnetz (Nutzer wählt).
- **Klingeln am Handy:** Benachrichtigung der Home-Assistant-App, Antippen öffnet den Hörer im Browser. Eine eigene SIP-App mit Push nur, falls das nicht reicht.
- **Handy-Setup:** QR-Code pro Person und Zugangsdaten zum Abtippen.
- **Nebenstellen:** automatisch pro HA-Person und frei anlegbar.
- **Entitäten:** Status je Nebenstelle, Anschluss verbunden, aktueller Anruf, Anruf-Ereignisse.
- **Aktionen:** Anrufen/Auflegen, Ansage abspielen (TTS), Nicht stören je Person, Rufumleitung.
- **Zusatzfunktionen:** Anrufbeantworter, Telefonbuch/Anrufername, Türklingel-Anruf (mit Tür öffnen per Ziffer), Sperrliste, Durchsage, fertige Blueprints, Anrufliste.
- **Später/vorerst nicht:** Assist am Telefon.
- **Sicherheit:** Teure Ziele (Ausland, Mehrwert) standardmäßig gesperrt, automatisch erzeugte starke Passwörter. Notrufnummern stellt der Nutzer in den Wahlregeln selbst ein. Wird SIP über TLS aus dem Internet freigeschaltet, ist die automatische Sperre bei Fehlversuchen zwingend aktiv (Vorschlag, noch zu bestätigen).
- **Sprachen:** Deutsch und Englisch.
- **Dashboard:** eigene Telefon-Karte mit Hörer.
- **Name:** SIP HomePBX, interner Name `sip_homepbx`.

## Stand 25.12.2026 (Integration 0.32.1, App 0.17.0)

Fertig: Grundgerüst, Asterisk-App, Nebenstellen (auch für Personen), Anschlüsse mit Anbieter-Vorlagen, Handy-Setup per QR-Code, Meldungen, Anrufliste, Telefonbuch, Anrufbeantworter, Sperrliste, Nicht stören, Rufumleitung, Fernwahl, Sperren, Rufnummer unterdrücken, Anrufen/Auflegen, Ansage, Türklingel-Anruf mit Ziffer, Durchsage (*80), Telefon-Karte, Blueprints, Anleitung, Anrufliste löschen, Telefonieren im Browser (WebRTC), Annehmen per Benachrichtigung, neue Telefon-Karte mit Bedienung wie auf dem Handy, genauer Gesprächsstand je Nebenstelle, Grund bei gescheiterten Anrufen, mehrere Handys gleichzeitig, Karte auf Englisch, Aufbewahrung der Nachrichten, Verwaltung nur für Administratoren, internes Passwort erneuern, automatische Tests.

## Bestätigt mit echten Anrufen

- Aus dem Browser nach draußen anrufen, mit Ton in beide Richtungen (24.12.2026)
- Meldung der Home-Assistant-App bei eingehenden Anrufen
- Ansage auf einer Nebenstelle

## Offen, braucht echte Anrufe

- Mehrere Handys gleichzeitig über die Meldung (an der Testanlage geprüft)
- Anruf aus der neuen Karte über eine Nebenstelle (klingelt, wählt, verbunden mit Dauer)
- Anruf über die Meldung annehmen (erster Versuch gescheitert, in 0.30.1/0.16.1 überarbeitet)
- Browser-Telefonie im Mobilfunk: mit VPN und ohne VPN über IPv6
- Anrufbeantworter, Nicht stören, Sperrliste, Anrufen/Auflegen, Türklingel und Durchsage am echten Telefon
- 116117 und Ortsnummern ohne Vorwahl beim eigenen Anbieter
- Ob die verwendeten Telefone bei der Durchsage von selbst abnehmen
- Rufumleitung mit zwei Leitungen (mit einer Leitung kommt "Besetzt", siehe [Rufumleitung](RUFUMLEITUNG.md))

## Danach

- Weitere Personen anlegen, sobald alles getestet ist
- Meldungen und Entitäten außerhalb der Karte ganz auf Englisch (bisher teils nur Deutsch)

## Offen, braucht eine Entscheidung

1. **Eigene SIP-App mit Push** (Linphone-Ableger, Flexisip, Firebase). Nur nötig, wenn das Annehmen per Benachrichtigung nicht reicht. Zurückgestellt.
2. **SIP über TLS** mit **automatischer Sperre bei Fehlversuchen**. Gehört zu Punkt 1. Offen: wie lange gesperrt wird und welche Netze ausgenommen sind.
3. **Assist am Telefon.** Später.

## Technische Schulden

- ~~Veraltetes `via_device`~~ (erledigt in 0.20.1/0.21.0, `via_device_id`, Home Assistant ab 2026.8).
- ~~Passwort der internen Schnittstelle (ARI) erneuern~~ (seit 0.32.0 unter Konfigurieren, *Internes Passwort erneuern*).
- GitHub verlangt bis 06.02.2027 Zwei-Faktor-Anmeldung (richtet der Betreiber selbst ein).

## Offene Punkte

- ~~GitHub-Name eintragen~~ (erledigt: bob15982)
- ~~Lizenz~~ (erledigt: Apache 2.0)
- Marketplace: Hängt am Release eine ZIP, muss `hacs.json` oben in der ZIP liegen. Sonst einfach keine ZIP anhängen.
- Es gibt ähnliche Projekte (z. B. SIP-HASS von TECH7Fox, ha-sip). Unsere Abgrenzung: Alles-in-einem, Fritz!Box und Anbieter-Vorlagen, QR-Setup, sichere Voreinstellungen.

## Grundsatz: alle Einstellungen an einem Platz (Entscheidung 2026-12-20)
- Einstellungen gehören in die Integration, nicht in die App. Kein Hin und Her.
- Schon in der Integration: Rufumleitung (Schalter, Zielnummer, Wartezeit), Fernwahl (Schalter, PIN, erlaubte Nummern), Sperren (Ausland, teure Nummern, Notruf), Meldungen.
- Weg dahin: Die Integration legt die Einstellungen in der Anlage ab, die App liest sie und lädt die Konfiguration neu.
- Die App behält nur, was sie zum Starten braucht (ARI-Zugang, Ports).
- Anschlüsse einrichten, ändern und entfernen über das Konfigurieren-Menü der Integration (0.10.0, schreibt die App-Optionen über den Supervisor). Nebenstellen ebenfalls (0.11.0). SIP-Protokoll ebenfalls (0.12.0).
