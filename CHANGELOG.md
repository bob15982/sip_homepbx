# Änderungen

## 0.33.0
- Neu: Unter Konfigurieren, *Meldungen bei Anrufen*, lässt sich eine Dashboard-Seite eintragen (zum Beispiel `/mein-dashboard/telefon`). Sie öffnet sich, wenn du am Handy auf eine Meldung tippst: verpasster Anruf, neue Nachricht, Telefon nicht erreichbar. Eingehende Anrufe nimmst du weiter per Antippen an, wenn das Annehmen am Handy eingerichtet ist. Bleibt das Feld leer, ändert sich nichts.

## 0.32.1

- Behoben: *Internes Passwort erneuern* erkannte die eigene App nicht, wenn sie sich selbst bei Home Assistant gemeldet hatte.

## 0.32.0
- Neu: Die Anrufliste zeigt, warum ein Anruf nicht zustande kam: besetzt, keine Antwort, abgelehnt, nicht erreichbar, Nummer nicht vergeben oder selbst aufgelegt. Mit der App ab 0.17.0 stehen dort auch gesperrte Ziele.
- Neu: Tippen mehrere Personen auf die Meldung, klingelt es bei allen, bis zu vier Handys gleichzeitig (App ab 0.17.0). Wer zuerst annimmt, bekommt den Anruf.
- Neu: Die Telefon-Karte und die Seite zum Annehmen gibt es auch auf Englisch. Die Sprache kommt aus Home Assistant.
- Neu: Nachrichten auf dem Anrufbeantworter können nach einer Zahl von Tagen von selbst gelöscht werden. Ab Werk ist das aus.
- Neu: Unter Konfigurieren lässt sich das interne Passwort zwischen Integration und App erneuern.
- Sicherheit: Nebenstellen anlegen, löschen und QR-Codes erzeugen können nur noch Administratoren.
- Behoben: "Aktive Gespräche" zählt interne Platzhalter der Anlage nicht mehr mit.
- Intern: Automatische Tests bei jeder Änderung.

## 0.31.0
- Neu: Die Telefon-Karte lässt sich jetzt bedienen wie die Telefon-App auf dem Handy, mit Start, Wähltasten, Kontakten und Anrufbeantworter. Farben und Flächen kommen weiter vom Dashboard.
- Neu: Suche über Kontakte und Anrufe, Menü mit drei Punkten für Einstellungen, Nebenstellen, Sperrliste, Ansage und das Löschen der Anrufliste.
- Neu: Anrufliste mit Filtern, nach Heute, Gestern und Älter gegliedert. Mehrere Anrufe derselben Nummer stehen in einer Zeile. Antippen zeigt Dauer und Aktionen.
- Neu: Wähltasten mit Kontaktvorschlag (auch über die Buchstaben), langes Drücken auf 0 gibt ein +, langes Drücken auf Löschen leert die Nummer.
- Neu: Auswahl "Anrufen über" (dieses Gerät oder eine Nebenstelle). Die letzte Wahl merkt sich das Gerät.
- Neu: Kontakte lassen sich bearbeiten.
- Neu: Nachrichten mit eigenem Spieler zum Spulen. Die Wiedergabe läuft weiter, auch wenn sich in Home Assistant etwas ändert.
- Neu: Ansicht über den ganzen Bildschirm für laufende Gespräche. Der Status einer Nebenstelle meldet dafür im Attribut "gespraech", ob es klingelt, gewählt wird oder verbunden ist, und seit wann.
- Geändert: Tippen auf den Hörer ruft sofort über das gewählte Telefon an, ohne weitere Rückfrage.

## 0.30.2
- Behoben: Wurde die Integration neu geladen, während es klingelte, blieb sie bis zum nächsten Neustart von Home Assistant tot.
- Behoben: Die Meldung "Eingehender Anruf" klingelte weiter, obwohl der Anrufbeantworter schon dran war. Riss die Verbindung zur Anlage beim Klingeln ab, hörte sie gar nicht mehr auf.
- Behoben: "Anrufen" direkt nach dem Öffnen der Seite endete mit "Die Anlage ist gerade nicht erreichbar".
- Behoben: Ein über die Rufumleitung angenommener Anruf wurde als verpasst gemeldet.
- Behoben: Nach einem Neustart der App wurde nicht mehr gemeldet, wenn ein Telefon abgemeldet blieb.
- Behoben: Zwei Änderungen an Nebenstellen oder Anschlüssen kurz hintereinander konnten sich überschreiben.
- Behoben: Eine fehlgeschlagene Neuanmeldung im Browser konnte ein laufendes Gespräch beenden.
- Verbessert: Der Hörer meldet sich sofort wieder an, wenn das Handy aus dem Hintergrund kommt oder das Netz wechselt.
- Verbessert: Nach einem Abriss verbindet sich die Integration schon nach 1 Sekunde neu (bisher 10) und gleicht laufende Anrufe ab.
- Verbessert: Deutlich weniger Abfragen an die Anlage. Die Integration lädt nicht mehr bei jedem Start der App neu.
- Verbessert: Hängt die Umwandlung einer Ansage, bricht sie nach 30 Sekunden ab.

## 0.30.1
- Behoben: Die Seite zum Annehmen konnte bei "Verbinde …" hängen bleiben. War noch ein altes Dashboard im Browser offen, bekam dieses den Anruf statt der Seite. Außerdem wird der Zugang jetzt bei jedem Öffnen frisch von der Anlage gelesen.
- Neu: Hat jemand die Seite zum Annehmen geöffnet, wartet der Anrufbeantworter (und die Rufumleitung) bis zu 25 Sekunden länger.
- Verbessert: Die Seite lädt im Mobilfunk schneller und zeigt genauer, was gerade passiert.
- Neu: Findet der Ton unterwegs keinen Weg, sagt der Hörer das und legt auf.
- Klappt das Annehmen nicht, steht der Ablauf mit Zeiten im Protokoll von Home Assistant (ohne Rufnummern).
- Braucht die Asterisk-App ab Version 0.16.1.

## 0.30.0
- Neu: Anrufe per Benachrichtigung annehmen, auch wenn keine Seite offen ist. Bei einem Anruf meldet sich die Home-Assistant-App auf den gewählten Handys. Antippen öffnet eine schlanke Seite im Browser zum Annehmen oder Ablehnen, der Knopf "Annehmen" in der Meldung nimmt direkt an. Einschalten in der Telefon-Karte unter Einstellungen, "Anrufe per Benachrichtigung".
- Die Meldung wiederholt sich alle 8 Sekunden, solange es klingelt, und verschwindet, wenn jemand abnimmt.
- Ist kein Telefon erreichbar, klingelt es beim Anrufer trotzdem weiter, damit Zeit zum Annehmen bleibt. Stehen alle Nebenstellen auf "Nicht stören", bleibt es still.
- Der Link in der Meldung gilt nur für diesen einen Anruf.
- Braucht die Asterisk-App ab Version 0.16.0 und eine externe https-Adresse.

## 0.29.2
- Behoben: Nach einem Update konnte der Browser weiter die alte Telefon-Karte benutzen. Die Dateien werden jetzt bei jedem Laden geprüft. Ist eine Seite noch von vor dem Update offen, steht im Hörer ein Hinweis zum Neuladen.

## 0.29.1
- Behoben: "Anrufen" im Browser blieb auf Handys mit mehreren Netzwerken (WLAN, Mobilfunk, VPN) bei "Wird gewählt" hängen. Die Anfrage war für die Anlage zu groß und wird jetzt gekürzt. Gilt auch für das Annehmen von Anrufen.

## 0.29.0
- Neu: Telefonieren direkt im Browser, ohne SIP-App. "Anrufen" in der Telefon-Karte öffnet einen Hörer mit Wählfeld und Telefonbuch. Während des Gesprächs: Auflegen, Stummschalten, Zifferntasten.
- Neu: Ist die Adresse nicht sicher (zum Beispiel http in der Home-Assistant-App), öffnet "Anrufen" zuerst die sichere Adresse im Browser und dort gleich das Wählfeld. Dafür muss unter Einstellungen, System, Netzwerk eine externe https-Adresse eingetragen sein. Sonst wird wie bisher über eine Nebenstelle gewählt.
- Neu: Anrufe im Browser annehmen, solange die Seite mit der Karte offen ist. Je Gerät abschaltbar unter Einstellungen, "Anrufe hier annehmen".
- Geändert: "Zurückrufen" in der Anrufliste nutzt ebenfalls den Hörer. Über ein anderes Telefon wählen geht weiter mit "Von hier wählen" oder im Hörer unten.
- Braucht die Asterisk-App ab Version 0.15.0. Alles andere läuft auch mit 0.14.0 weiter.
- Enthält JsSIP 3.15.1 (MIT-Lizenz).

## 0.28.1
- Behoben: Fenster der Telefon-Karte öffnen sich immer am unteren Bildschirmrand, nicht mehr am Ende der Karte. Fehlermeldungen erscheinen auch im offenen Fenster.
- Verbessert: Der Mikrofon-Test zeigt die Ergebnisse als Liste statt als Kästen, die wie Knöpfe aussehen. Ist die Adresse nicht sicher, öffnet ein Knopf die sichere Adresse im Browser.

## 0.28.0
- Neu: "Mikrofon testen" in der Telefon-Karte unter Einstellungen. Zeigt, ob das Gerät im Dashboard telefonieren könnte (Vorbereitung für das Telefonieren ohne SIP-App). Der Ton bleibt auf dem Gerät.

## 0.27.0
- Neu: Anrufe löschen. In der Telefon-Karte unter Anrufe gibt es "Anrufe löschen" für verpasste, angenommene, ausgehende, interne oder alle Anrufe, jeweils mit Rückfrage. Einzelne Einträge löschst du durch Antippen, auch bei "Unbekannt".
- Neu: Aktion `sip_homepbx.call_log_delete` für Automationen.
- Behoben: Sprachausgaben, die Deutsch als "de_DE" oder "de-DE" führen (zum Beispiel Piper oder Home Assistant Link), funktionieren jetzt für Ansagen und Meldungen.

## 0.26.0
- Neu: Türklingel. Die Aktion `sip_homepbx.doorbell` lässt Telefone klingeln, spricht einen Text und meldet die gedrückte Ziffer als Ereignis `sip_homepbx_doorbell`, zum Beispiel zum Öffnen der Tür.
- Neu: Drei Blueprints: Türklingel auf dem Telefon, Medien beim Telefonieren pausieren, Lichtsignal bei Anruf.
- Neu: "Nebenstellen für Personen anlegen" unter Konfigurieren.
- Neu: [Anleitung](docs/ANLEITUNG.md) für alles von der Installation bis zur Fehlersuche.
- Neu: Ist die Asterisk-App zu alt, erscheint ein Hinweis unter Reparaturen.
- Verbessert: Ansagen klingeln auf allen Geräten einer Nebenstelle. Gleiche Texte werden wiederverwendet, zwei Ansagen überschreiben sich nicht mehr.
- Behoben: Nach einem Neustart der App kommt keine Meldung "Telefon nicht erreichbar" mehr, solange sich die Telefone noch neu anmelden (bis zu 6 Minuten).
- Behoben: Eine ohne Passwort angelegte Nebenstelle bekommt jetzt sofort eines, damit der QR-Code funktioniert.
- Braucht die Asterisk-App ab Version 0.14.0.

## 0.25.0
- Behoben: Anrufe, bei denen kein Telefon klingeln konnte (alle Nebenstellen offline oder auf "Nicht stören"), stehen jetzt als verpasst in der Anrufliste und werden gemeldet. Gesperrte Anrufer zählen nicht dazu.
- Behoben: Schlägt das Umschalten in der Telefon-Karte fehl, zeigt der Schalter wieder den wirklichen Stand.
- Behoben: Neue Nachrichten auf dem Anrufbeantworter werden erst gemeldet, wenn die Aufnahme fertig ist.
- Behoben: Eine gelöschte und mit gleicher Nummer neu angelegte Nebenstelle bekommt ihre Entitäten sofort wieder. "Nicht stören" wird beim Löschen mit entfernt.
- Behoben: "Nebenstelle anlegen" überschreibt keine vorhandene Nebenstelle mehr. 110, 112 und 115 sind als Nebenstelle nicht erlaubt.
- Behoben: Beim Neuladen der Integration gehen gerade erst gespeicherte Anrufe, Kontakte und Regeln nicht mehr verloren.
- Behoben: Umgeleitete Anrufe stehen auch dann richtig in der Anrufliste, wenn vorher kein Telefon klingeln konnte.
- Schneller: Gespräche und An- oder Abmeldungen erscheinen nach etwa einer Sekunde statt nach bis zu 30 Sekunden.
- Geändert: "Nebenstelle abgemeldet" wird nur noch gemeldet, wenn die Nebenstelle seit dem Start schon einmal angemeldet war.
- Geändert: Der Ansagetext ist auf 255 Zeichen begrenzt (mehr lässt Home Assistant nicht zu).
- Klarere Meldung beim Anrufen von einer abgemeldeten Nebenstelle.
- Für alle klingelnden Geräte, 115, 116117 und Ortsnummern wird die Asterisk-App ab Version 0.13.0 gebraucht.

## 0.24.0
- Telefon-Karte überarbeitet.
- Fehler behoben: Schalter blockieren das Neuzeichnen nicht mehr, die Wiedergabe von Nachrichten läuft bei Zustandsänderungen weiter, Doppeltipp löst Dialoge nur einmal aus, "Unbekannt" wird nicht als Rückruf angeboten, bei nicht erreichbarer Anlage wird das klar angezeigt und Bedienfelder sind gesperrt, Kartenversion und Integrationsversion stimmen überein.
- Bedienung: "Von hier wählen" je Nebenstelle, Kontakte im Wähl-Dialog, vier Reiter in einer Zeile, Nebenstelle anlegen, löschen und QR-Code in den Einstellungen, Tippflächen mindestens 44 px, Ansagetext und erlaubte Nummern in voller Breite, Bestätigungen als Bottom-Sheet.
- Optik: Statuskarte, Kacheln für verpasste Anrufe und Nachrichten, Anrufliste nach Tagen mit Filter "Verpasst", gleiche Anrufe zusammengefasst, "Mehr anzeigen", Telefonbuch und Sperrliste einklappbar.
- Neu: deutlicher Warnhinweis, solange "Notruf 110/112 erlauben" aus ist (dann bekommen 110 und 112 aus den Nebenstellen ein Besetztzeichen).

## 0.23.2
- Telefon-Karte im Stil des Dashboards "Schloß Bunzelstein": Glas-Optik, runde Zeilen und Reiter, Inter-Schrift, Bedienfelder als Bottom-Sheet. Passt sich Hell/Dunkel und Tageszeit an, eigener Rahmen und Titel entfallen. Anrufliste mit Symbolen statt Emojis.

## 0.23.1
- Telefon-Karte: Schalter beschriftet ("Nicht stören"), Knöpfe stehen in einer eigenen Zeile und werden auf schmalen Handys nicht mehr abgeschnitten, Löschen-Knopf lesbar.

## 0.23.0
- Neu: Telefon-Karte für das Dashboard (`type: custom:sip-homepbx-card`). Ersetzt die vielen Kacheln und Pop-ups durch eine Karte mit vier Reitern: Übersicht (Nebenstellen mit Status, Nicht stören, Anrufen, Auflegen, QR-Code, Nebenstelle anlegen und löschen, Ansage sprechen), Anrufe (letzte Anrufe mit Zurückrufen, Kontakt speichern und Sperren, Telefonbuch, Sperrliste), Nachrichten (Anrufbeantworter, Abspielen im Browser, Löschen, Ansage) und Einstellungen (Rufumleitung, Fernwahl, Sperren, Absender).
- Die Karte findet die Entitäten selbst, es ist keine Einrichtung und kein Browser Mod nötig. Sie wird von der Integration mitgeliefert und beim Start geladen.

## 0.22.0
- Neu: Anrufen und Auflegen. Dienst `sip_homepbx.call` lässt eine Nebenstelle klingeln und wählt nach dem Abnehmen die Nummer, `sip_homepbx.hangup` beendet die Gespräche einer Nebenstelle.
- Neu: Ansage. Dienst `sip_homepbx.announce` spricht einen Text auf einer, mehreren oder allen erreichbaren Nebenstellen (Nebenstelle klingelt, nach dem Abnehmen kommt die Ansage). Braucht eine Sprachausgabe unter Einrichten und `ffmpeg`.
- Neu: Nicht stören je Nebenstelle. Schalter „Nicht stören“ an jedem Nebenstellen-Gerät: Die Nebenstelle klingelt bei Anrufen von außen nicht. Interne Anrufe gehen weiter.
- Neu: Sperrliste. Dienste `sip_homepbx.block_add` und `block_remove`, Sensor „Sperrliste“ (Anzahl, Liste im Attribut `nummern`). Gesperrte Anrufer werden abgewiesen. Höchstens 100 Nummern.
- Telefon-Dashboard: neue Abschnitte „Anrufen und Ansagen“, „Nicht stören“ und „Sperrliste“.
- Braucht die Asterisk-App ab Version 0.12.0.

## 0.21.0
- Neu: Anrufbeantworter. Nimmt niemand ab, spielt die Anlage nach einer einstellbaren Wartezeit (Standard 30 Sekunden) eine Ansage ab und nimmt eine Nachricht auf (bis zu 2 Minuten). Schalter, Wartezeit, Ansage und Ansagetext stehen als Entitäten und im Telefon-Dashboard bereit. Braucht die Asterisk-App ab Version 0.11.0.
- Ansage: entweder Standardansage (Text frei änderbar, gesprochen mit der gewählten Sprachausgabe; braucht `ffmpeg`) oder eigene Aufnahme (am Telefon `*99` wählen, mit `*98` anhören).
- Nachrichten: neuer Sensor „Anrufbeantworter Nachrichten“ (Anzahl, Liste im Attribut `nachrichten`), Meldung bei neuer Nachricht an Handy und Alexa, Ereignis `sip_homepbx_voicemail`. Dienste `voicemail_play` (auf Lautsprecher abspielen) und `voicemail_delete` (eine oder alle löschen).
- Die Aufnahmen liegen in `/share/sip_homepbx/messages`.
- Enthält 0.20.1 (`via_device_id`).

## 0.20.1
- Technisch: Die Anlage wird beim Start als Gerät angelegt und die Nebenstellen und Anschlüsse hängen mit `via_device_id` daran. Das ersetzt `via_device`, das Home Assistant ab 2027.8 nicht mehr annimmt (die Warnung im Log verschwindet). Keine Änderung der Funktion.
- Voraussetzung: Home Assistant 2026.8 oder neuer (`hacs.json`).

## 0.20.0
- Neu: Telefonbuch. Zu einer Rufnummer lässt sich ein Name speichern (Dienste `sip_homepbx.phonebook_set` und `phonebook_remove`, im Dashboard als Kacheln). Die Schreibweise der Nummer ist egal: `0175 123`, `+49 175 123` und `0049175123` sind dieselbe Nummer.
- Der Name erscheint bei eingehenden Anrufen (Meldung am Handy, Alexa, Lautsprecher-Ansage), in der Anrufliste und im Sensor Anrufliste (neues Feld `name`). Alexa und Lautsprecher sagen nur den Namen, nicht die Nummer. Ein Name im Telefonbuch geht dem vom Anbieter gelieferten Namen vor.
- Neuer Sensor Telefonbuch (Anzahl der Kontakte, die Liste steht im Attribut `eintraege`). Höchstens 500 Kontakte.

## 0.19.1
- Behoben: "Nebenstelle löschen" im Dashboard entfernt jetzt auch das Gerät und alle Entitäten der Nebenstelle in Home Assistant. Vorher blieben sie als "nicht verfügbar" stehen.

## 0.19.0
- Neu: Nebenstelle löschen direkt im Telefon-Dashboard (Kachel "Nebenstelle löschen", mit Bestätigung). Sie wird aus der App entfernt, die App startet neu.
- Geändert: "Gerät entfernen" bei einer Nebenstelle in der Integration löscht sie jetzt auch aus der App. Vorher wurde das abgelehnt ("rejected by integration"), solange die Nebenstelle in der App stand. Der Anschluss und die Anlage selbst lassen sich weiter nicht so entfernen.
- Neuer Dienst `sip_homepbx.remove_extension` (Nebenstelle und `confirm: true`).

## 0.18.1
- Geändert: Ein QR-Code ist nur noch einmal nutzbar. Sobald Linphone die Einrichtung abgerufen hat, verfällt er sofort und verschwindet aus dem Dashboard. Für weitere Handys oder einen neuen Versuch einfach einen neuen QR-Code erzeugen.

## 0.18.0
- Neu: QR-Code zum Handy-Einrichten direkt im Dashboard. Statt über die Integration: Kachel antippen, im Fenster die Nebenstelle auswählen, der QR-Code erscheint im Dashboard.
- Neu: Nach dem Anlegen einer Nebenstelle über den Wizard wird der QR-Code gleich angezeigt.
- Neu: QR-Code als Bild (PNG) herunterladbar. Zum Speichern und späteren Nutzen gibt es die Gültigkeit "24 Stunden" (sonst 10 Minuten). Der Link ist weiter nur im Heimnetz erreichbar (ab 0.18.1 nur einmal nutzbar).
- Neue Dienste: `sip_homepbx.create_qr` (Nebenstelle und Gültigkeit) und `sip_homepbx.clear_qr` (QR-Code sofort ausblenden). Der Dienst `add_extension` hat die Option `show_qr`.

## 0.17.1
- Technisch: Prüfung der Integration (hassfest) wieder grün: Manifest sortiert, Konfigurationsschema ergänzt. Keine Änderung der Funktion.

## 0.17.0
- Neu: Handy einrichten per QR-Code. Zu jeder Nebenstelle gibt es einen Knopf "Handy einrichten (QR)" und ein Bild "Handy-Einrichtung (QR-Code)". Beim Drücken erscheint für 10 Minuten ein QR-Code, den Linphone über "Fernkonfiguration abrufen" einliest (Nebenstelle und Passwort werden übernommen). Der Link ist nur im Heimnetz erreichbar und höchstens dreimal nutzbar. Anleitung: docs/HANDY_EINRICHTUNG.md.
- Enthält auch die Namensänderung aus 0.16.3 (Fernwahl erlaubte Nummern: mehrere mit Komma trennen).
- Nach dem Update lädt Home Assistant das Paket "segno" für die QR-Codes nach, dafür braucht der Neustart etwas länger.

## Dokumentation
- Neu: Anleitung zur Fernwahl (docs/FERNWAHL.md), README ergänzt.
- Neu: Hinweis zur Rufumleitung (docs/RUFUMLEITUNG.md): Sie braucht beim Anbieter zwei Leitungen, sonst meldet er "Besetzt".

## 0.16.3
- Der Name des Felds für die erlaubten Fernwahl-Nummern sagt jetzt, dass mehrere Nummern mit Komma getrennt eingetragen werden können.

## 0.16.2
- Behoben: Alexa sagte bei einem Anruf nur "Unbekannt" oder den Namen. Geräte mit Meldungs-Entität bekommen jetzt einen ganzen Satz, zum Beispiel "Eingehender Anruf von Max" oder "Eingehender Anruf von einer unbekannten Nummer".

## 0.16.1
- Behoben: Bei einem ausgehenden Anruf meldete die Integration fälschlich einen eingehenden Anruf (Alexa sagte die gewählte Nummer an, Handys bekamen eine Meldung). Eingehende Anrufe werden jetzt daran erkannt, dass ein Anruf vom Anschluss bei einer Nebenstelle klingelt.
- Bei Fernwahl kommt die Meldung erst, wenn nach der PIN die Telefone im Haus klingeln.

## 0.16.0
- Neu: Anrufliste. Die Integration merkt sich die letzten 50 Anrufe (eingehend, ausgehend, intern, verpasst) mit Uhrzeit, Nummer, Nebenstelle und Dauer, auch nach einem Neustart. Sie steht im Sensor „Anrufliste" (Attribut `anrufe`) und lässt sich im Dashboard anzeigen.
- Unterdrückte Nummern erscheinen als „Unbekannt". Anrufe über Fernwahl und Rufumleitung stehen als ausgehend mit Nebenstelle „Fernwahl" beziehungsweise „→ Zielnummer".
- Der Status-Sensor einer Nebenstelle heißt jetzt „Nebenstelle 20" statt „Nebenstelle 20 Status" (0.15.1).

## 0.15.1
- Der Status-Sensor einer Nebenstelle heißt jetzt nur noch „Nebenstelle 20" (vorher „Nebenstelle 20 Status"). Das sieht in Kacheln im Dashboard besser aus. Die Entitäts-IDs bleiben gleich.

## 0.15.0
- Neu: Sensor „Nebenstellen offline" (Anzahl der nicht angemeldeten Nebenstellen, die Nummern stehen im Attribut). Damit lässt sich im Dashboard ein Hinweis zeigen, wenn eine Nebenstelle fehlt.
- Neu: Der Status-Sensor jeder Nebenstelle trägt jetzt Nummer und Bezeichnung als Attribute (Bezeichnung aus der App, nur mit Home Assistant OS oder Supervised). Damit kann das Dashboard alle Nebenstellen von selbst auflisten.

## 0.14.0
- Neu: Schalter „Rufnummer unterdrücken". Ist er an, gehen alle ausgehenden Anrufe ohne Absendernummer raus, von allen Nebenstellen und auch vom DECT-Telefon an der FRITZ!Box. Der Schalter merkt sich seinen Stand und ist standardmäßig aus.
- Braucht die App SIP HomePBX ab Version 0.10.0.

## 0.13.0
- Neu: Dienst „SIP HomePBX: Nebenstelle anlegen" (sip_homepbx.add_extension) mit Nummer, Bezeichnung und Passwort. Er legt die Nebenstelle in der App an und startet sie neu. Er wird vom Pop-up-Wizard im Telefon-Dashboard benutzt.

## 0.12.0
- Neu: Das SIP-Protokoll (Fehlersuche) lässt sich im Menü unter Konfigurieren ein- und ausschalten. Die App startet danach kurz neu. Damit ist die ganze Einrichtung in der Integration möglich; die App muss nur noch für das Protokoll-Lesen geöffnet werden.

## 0.11.0
- Neu: Nebenstellen lassen sich jetzt ebenfalls in der Integration einrichten. Im Menü unter Konfigurieren gibt es „Nebenstelle einrichten oder ändern" und „Nebenstelle entfernen". Nummer, Bezeichnung und Passwort werden in der App gespeichert, die App startet danach kurz neu.
- Lässt du das Passwort leer, bleibt das bisherige erhalten; gibt es keines, erzeugt die App eines.

## 0.10.1
- Behoben: Die Integration ließ sich nicht entladen. Dadurch scheiterte das automatische Neuladen nach dem Speichern von Einstellungen (Meldung „cannot be unloaded"), und der Optionen-Dialog ließ sich nicht öffnen. Jetzt wird die Integration sauber entladen und neu geladen.

## 0.10.0
- Neu: Anschlüsse lassen sich jetzt in Home Assistant einrichten, ohne in die App zu wechseln. Unter Einstellungen → Geräte & Dienste → SIP HomePBX → Konfigurieren gibt es jetzt ein Menü: Meldungen bei Anrufen, Anschluss einrichten oder ändern, Anschluss entfernen.
- Beim Einrichten wählst du den Anbieter (Deutsche Glasfaser, Telekom, 1&1, o2, sipgate, Vodafone, FRITZ!Box oder anderer). Der Dialog zeigt je Anbieter, welche Zugangsdaten gebraucht werden, und fragt nur Benutzername, Passwort und bei Bedarf Rufnummer und Server.
- Die Einstellungen werden in der App gespeichert und die App startet kurz neu (laufende Gespräche brechen ab). Lässt du beim Ändern das Passwort leer, bleibt das bisherige erhalten. Das Passwort wird nirgends angezeigt.
- Das geht nur mit Home Assistant OS oder Supervised und braucht die App SIP HomePBX ab Version 0.9.0. Sonst zeigt der Dialog einen Hinweis und man trägt den Anschluss wie bisher in der App ein.
- Die bisherigen Meldungs-Einstellungen sind unverändert, nur ein Menüpunkt weiter.

## 0.9.0
- Neu: Der Anschluss zeigt jetzt die echte Anmeldung beim Anbieter (angemeldet, abgelehnt, nicht angemeldet) statt nur, ob der Server antwortet. Braucht die App SIP HomePBX ab Version 0.9.0, mit älterer App bleibt es bei der bisherigen Anzeige.
- Neu: Zum Anschluss gehört jetzt ein Hinweis in Klartext (Attribut "hint"), zum Beispiel was bei abgelehnter Anmeldung zu prüfen ist, mit Besonderheiten je Anbieter.
- Neu: Wird die Anmeldung abgelehnt, zeigt Home Assistant einmal eine Meldung. Sie verschwindet, sobald der Anschluss angemeldet ist.
- Behoben (Aufräumen): Zwischendateien (__pycache__) liegen nicht mehr im Repository.

## 0.8.0
- Neu: Die Sperren sind jetzt Schalter in Home Assistant: Ausland erlauben, Teure Nummern erlauben, Notruf 110/112 erlauben. Aus heißt gesperrt (Standard).
- Dafür entfallen die drei Optionen in der App. Braucht die App SIP HomePBX ab Version 0.8.0.
- Wichtig: Nach dem Update sind Ausland, teure Nummern und Notruf zunächst gesperrt. Schalte sie bei Bedarf ein.

## 0.7.0
- Neu: Fernwahl. Mit einer freigegebenen Handynummer die Festnetznummer anrufen, die PIN eingeben und dann beliebige Nummern wählen. Als Absender erscheint die Festnetznummer.
- Dazu gibt es einen Schalter, ein Feld für die PIN und ein Feld für die erlaubten Handynummern (mehrere mit Komma trennen, jede Schreibweise ist erlaubt).
- Die PIN wird nie angezeigt. Das Feld zeigt nur Sternchen, wenn eine PIN gesetzt ist. Sie braucht mindestens 4 Ziffern.
- Nach 6 falschen PINs schaltet sich die Fernwahl aus und Home Assistant zeigt eine Meldung.
- Braucht die App SIP HomePBX ab Version 0.7.0.

## 0.6.1
- Behoben: Die Zielnummer der Rufumleitung wurde nach dem Eintippen nicht angezeigt und der Schalter blieb gesperrt.
- Das Textfeld nimmt jetzt jede Schreibweise an (Leerzeichen, Bindestriche). Die Anlage räumt die Nummer selbst auf.

## 0.6.0
- Neu: Rufumleitung per Schalter. Dazu gibt es einen Schalter, ein Feld für die Zielnummer und ein Feld für die Wartezeit in Sekunden (1 bis 300).
- Nummer und Wartezeit bleiben erhalten, auch wenn der Schalter ausgeschaltet wird.
- Braucht die App SIP HomePBX ab Version 0.6.0.

## 0.5.4
- Hilfetexte in den Optionen (Deutsch und Englisch).

## 0.5.3
- Alte, leere Geräte lassen sich in der Oberfläche löschen.

## 0.5.2
- Meldung, wenn eine Nebenstelle länger als 2 Minuten abgemeldet ist.

## 0.5.1
- Mehrere Ziele für Anrufmeldungen: Handys, Alexa-Geräte, Lautsprecher mit Ansage.

## 0.5.0
- Meldung bei eingehenden, angenommenen und verpassten Anrufen, plus Ereignis `sip_homepbx_call`.
