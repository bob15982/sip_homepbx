# SIP HomePBX

**DE:** Haus-Telefonanlage für Home Assistant. Handys werden zu Nebenstellen deiner Festnetznummer, auch von unterwegs. Status: frühes Grundgerüst (v0.1.0), noch keine Telefonfunktionen.

**EN:** Home phone system for Home Assistant. Turn your mobile phones into extensions of your landline, also when away from home. Status: early skeleton (v0.1.0), no telephony features yet.

## Was schon geht / What works today

- Einrichtung über die Oberfläche (Config Flow), Deutsch und Englisch
- Verbindung zu einer Asterisk-Anlage über ARI
- Sensor "Verbunden" zeigt, ob die Anlage erreichbar ist
- Nebenstellen, Rufumleitung, Sperren, Rufnummer unterdrücken, Anrufliste, Meldungen bei Anrufen
- Fernwahl per PIN: [Anleitung](docs/FERNWAHL.md)
- Handy einrichten per QR-Code: [Anleitung](docs/HANDY_EINRICHTUNG.md)
- Rufumleitung: [Hinweise (braucht zwei Leitungen)](docs/RUFUMLEITUNG.md)

## Installation

Über den Marketplace in Home Assistant (ab 2026.11) oder HACS: Eigenes Repository hinzufügen, Kategorie *Integration*.

## Geplant

Siehe [docs/ROADMAP.md](docs/ROADMAP.md).
