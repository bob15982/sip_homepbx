# Anleitung

## 1. Installieren

1. **App:** Einstellungen, Apps, App-Store, Menü (drei Punkte), Repositories: `https://github.com/bob15982/sip_homepbx_app` hinzufügen. Dann "SIP HomePBX (Asterisk)" installieren und starten. Das geht nur mit Home Assistant OS oder Supervised.
2. **Integration:** Im Marketplace (HACS) `https://github.com/bob15982/sip_homepbx` als eigenes Repository, Kategorie *Integration*, hinzufügen, herunterladen und Home Assistant neu starten.
3. Home Assistant findet die App von selbst und bietet die Einrichtung an.

Alle Einstellungen liegen danach in der Integration und in der Telefon-Karte. In der App musst du nichts eintragen.

## 2. Anschluss einrichten

Einstellungen, Geräte & Dienste, SIP HomePBX, Konfigurieren, *Anschluss einrichten oder ändern*. Anbieter wählen und die SIP-Zugangsdaten eintragen. Die Entität "Verbunden" am Anschluss zeigt, ob die Anmeldung klappt, und nennt bei Problemen den Grund.

Die Rufnummer darf nicht gleichzeitig in einem anderen Gerät (zum Beispiel der FRITZ!Box) angemeldet sein.

## 3. Telefon-Karte ins Dashboard

Karte hinzufügen, *Manuell*:

```yaml
type: custom:sip-homepbx-card
```

Mehr ist nicht nötig, die Karte findet alles selbst.

## 4. Nebenstellen

- **Einzeln:** in der Karte im Menü mit den drei Punkten unter Einstellungen, *Nebenstelle anlegen*.
- **Für die Familie:** Konfigurieren, *Nebenstellen für Personen anlegen*. Zur Wahl stehen die Personen aus Home Assistant (Einstellungen, Personen), die noch keine Nebenstelle haben. Jede gewählte bekommt die nächste freie Nummer (10, 20, 30 und so weiter) und ein eigenes Passwort. Danach das Handy per QR-Code einrichten. Von selbst wird nichts angelegt.
- **Handy einrichten:** in der Karte im Menü mit den drei Punkten unter Einstellungen den *QR-Code* der Nebenstelle öffnen und mit Linphone scannen, siehe [Handy einrichten](HANDY_EINRICHTUNG.md).
- **DECT über die FRITZ!Box:** In der FRITZ!Box eine Rufnummer bei "Anderer Anbieter" anlegen. Registrar ist die Adresse von Home Assistant, Benutzername die Nummer der Nebenstelle, dazu ihr Passwort.

An einer Nebenstelle dürfen bis zu fünf Geräte angemeldet sein. Bei einem Anruf klingeln alle.

## 5. Telefonieren

| Wählen | Wirkung |
|---|---|
| Nummer einer Nebenstelle | interner Anruf |
| `0...`, `+49...` | Anruf nach außen |
| 4 oder mehr Ziffern ohne 0 | Ortsnummer (wenn der Anbieter das erlaubt) |
| 115, 116117 | Behördennummer, ärztlicher Bereitschaftsdienst |
| `*80` | Durchsage an alle anderen Nebenstellen |
| `*99` | eigene Ansage für den Anrufbeantworter aufnehmen |
| `*98` | Ansage anhören |

**Notruf:** 110 und 112 gehen nur, wenn "Notruf 110/112 erlauben" eingeschaltet ist. Bei Strom- oder Internetausfall funktioniert die Anlage nicht. Halte für Notfälle immer ein Mobiltelefon bereit.

**Sperren:** Ausland und teure Nummern (0900, 0137, 0190, 118...) sind gesperrt, bis du sie freigibst.

### Im Browser telefonieren (ohne SIP-App)

In der Telefon-Karte unter *Wähltasten* bei *Anrufen über* "Dieses Gerät" wählen, dann die Nummer eintippen oder überall auf den grünen Hörer tippen.

- Der Browser gibt das Mikrofon nur über eine sichere Adresse (https) frei. Ist die Karte über http geöffnet, öffnet *Anrufen* die externe https-Adresse aus den Netzwerk-Einstellungen von Home Assistant im Browser. Beim ersten Mal musst du dich dort anmelden und das Mikrofon erlauben.
- Der Ton geht direkt zwischen Browser und Anlage. Unterwegs braucht das Gerät deshalb ein VPN ins Heimnetz (zum Beispiel WireGuard oder Tailscale). Nur die https-Adresse freizugeben reicht nicht.
- Eingehende Anrufe klingeln im Browser, solange die Seite mit der Karte offen ist. Ein- und ausschalten je Gerät: Einstellungen, *Auf diesem Gerät klingeln*.
- **Bei geschlossener Seite:** Unter Konfigurieren, *Meldungen bei Anrufen*, die Handys wählen (`mobile_app_...`) und in der Karte im Menü mit den drei Punkten unter Einstellungen *Anrufe per Benachrichtigung* einschalten. Bei einem Anruf die Meldung antippen, dann öffnet sich die Seite zum Annehmen. Tippen mehrere Personen darauf, klingelt es bei allen, bis zu vier Handys gleichzeitig. Den Klingelton stellst du am Handy ein: Benachrichtigungen der Home-Assistant-App, Kanal "Telefon klingelt".
- **Seite beim Antippen:** Unter Konfigurieren, *Meldungen bei Anrufen*, eine Dashboard-Seite eintragen, zum Beispiel `/mein-dashboard/telefon`. Sie öffnet sich beim Antippen der übrigen Meldungen (verpasster Anruf, neue Nachricht, Telefon nicht erreichbar).
- Alle Browser teilen sich eine eingebaute Nebenstelle (70, oder die nächste freie Nummer). Sie ist über diese Nummer auch intern erreichbar.

## 6. Funktionen

- **Anrufbeantworter:** in der Karte unter *Anrufbeantworter*, die Ansage unter Einstellungen. Für die gesprochene Standardansage unter Konfigurieren, *Meldungen bei Anrufen*, eine Sprachausgabe wählen. Ohne sie hört der Anrufer nur den Ton. Unter *Nachrichten löschen nach* räumt er alte Nachrichten nach einigen Tagen selbst weg (0 = nie).
- **Nicht stören:** je Nebenstelle. Gilt für Anrufe von außen, Durchsage und Türklingel. Interne Anrufe und Ansagen aus Home Assistant klingeln trotzdem.
- **Telefonbuch:** in der Karte unter *Kontakte*. **Sperrliste:** Menü mit den drei Punkten.
- **Anrufliste löschen:** in der Karte im Menü mit den drei Punkten, *Anrufliste löschen*, oder einen einzelnen Anruf antippen. Dort steht auch, warum ein Anruf nicht zustande kam.
- **Rufumleitung:** braucht zwei Leitungen beim Anbieter, siehe [Rufumleitung](RUFUMLEITUNG.md). Ist sie eingeschaltet, hat sie Vorrang vor dem Anrufbeantworter.
- **Fernwahl per PIN:** siehe [Fernwahl](FERNWAHL.md).

## 7. Automationen

### Fertige Vorlagen (Blueprints)

Einstellungen, Automationen & Szenen, Blueprints, *Blueprint importieren* und eine dieser Adressen einfügen:

- Türklingel auf dem Telefon, mit Tür öffnen per Ziffer:
  `https://github.com/bob15982/sip_homepbx/blob/main/blueprints/automation/sip_homepbx/tuerklingel.yaml`
- Musik und Fernseher beim Telefonieren pausieren:
  `https://github.com/bob15982/sip_homepbx/blob/main/blueprints/automation/sip_homepbx/medien_pausieren.yaml`
- Lichtsignal bei Anruf:
  `https://github.com/bob15982/sip_homepbx/blob/main/blueprints/automation/sip_homepbx/lichtsignal.yaml`

Tür öffnen: Jeder, der an einer klingelnden Nebenstelle abnimmt, kann die Ziffer drücken. Wähle die Nebenstellen entsprechend.

### Aktionen

`sip_homepbx.call`, `hangup`, `announce`, `doorbell`, `add_extension`, `remove_extension`, `create_qr`, `phonebook_set`, `phonebook_remove`, `block_add`, `block_remove`, `call_log_delete`, `voicemail_play`, `voicemail_delete`

### Ereignisse

| Ereignis | Inhalt |
|---|---|
| `sip_homepbx_call` | `type` (incoming, answered, ended, missed), `number`, `name`, `trunk` |
| `sip_homepbx_voicemail` | neue Nachricht: `id`, `nummer`, `name`, `sekunden`, `zeit` |
| `sip_homepbx_extension` | `type` (offline, online), `extension` |
| `sip_homepbx_doorbell` | `door_id`, `key` (gedrückte Ziffer) |

## 8. Sicherheit

- Port 8088 und 5060 nie im Router ins Internet freigeben.
- Von unterwegs nur über VPN anmelden (zum Beispiel WireGuard der FRITZ!Box).
- Das SIP-Protokoll nur zur Fehlersuche einschalten.

## 9. Wenn etwas nicht geht

- **"Anlage nicht erreichbar":** Läuft die App? Nach einem Neustart dauert es etwa eine halbe Minute.
- **Telefone sind nach einem Neustart der App offline:** Sie melden sich innerhalb von 5 Minuten von selbst wieder an.
- **Besetztzeichen beim Wählen:** Ziel gesperrt (siehe Sperren) oder Nebenstelle nicht angemeldet.
- **Im Browser kein Ton:** Unterwegs VPN einschalten. Unter Einstellungen in der Karte das *Mikrofon testen*.
- **Ansage kommt nicht:** Sprachausgabe unter Konfigurieren, *Meldungen bei Anrufen*, wählen.
- **Karte sieht alt aus:** Seite neu laden, in der App unter Einstellungen, Companion App, den Frontend-Cache leeren.
