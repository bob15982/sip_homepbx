# SIP HomePBX

**DE:** Haus-Telefonanlage für Home Assistant. Handys, DECT und Tablets werden zu Nebenstellen deiner Festnetznummer.

**EN:** Home phone system for Home Assistant. Turn mobile phones, DECT phones and tablets into extensions of your landline.

## Funktionen / Features

- Anschluss an deinen Anbieter (Vorlagen für Deutsche Glasfaser, Telekom, 1&1, o2, sipgate, Vodafone, FRITZ!Box) oder jeden SIP-Anschluss
- Telefon-Karte fürs Dashboard, bedienbar wie eine Handy-Telefon-App: Anrufliste, Wähltasten, Kontakte, Anrufbeantworter, Einstellungen
- Telefonieren direkt im Browser, ohne SIP-App
- Nebenstellen anlegen, auch für Personen aus Home Assistant, Handy einrichten per QR-Code (Linphone)
- Anrufliste, Telefonbuch, Sperrliste, Nicht stören, Rufnummer unterdrücken
- Anrufbeantworter mit Meldung und Abspielen im Browser
- Anrufen, Auflegen, Ansage und Türklingel als Aktionen, Durchsage mit *80
- Meldungen auf Handys, Alexa und Lautsprechern
- [Fernwahl per PIN](docs/FERNWAHL.md), [Rufumleitung](docs/RUFUMLEITUNG.md) (braucht zwei Leitungen)
- Sperren für Ausland, teure Nummern und Notruf
- Blueprints für Türklingel, Medien pausieren und Lichtsignal

## Installation

Siehe **[Anleitung](docs/ANLEITUNG.md)**. Kurz: App aus [sip_homepbx_app](https://github.com/bob15982/sip_homepbx_app) installieren (Home Assistant OS oder Supervised), dann diese Integration über den Marketplace (HACS) hinzufügen.

**Notruf:** Verlass dich im Notfall nicht auf diese Anlage. 110 und 112 sind gesperrt, bis du sie freigibst, und ohne Strom oder Internet geht kein Anruf.

## Roadmap

Siehe [docs/ROADMAP.md](docs/ROADMAP.md). Änderungen: [CHANGELOG.md](CHANGELOG.md).

Lizenz: Apache 2.0. Enthält [JsSIP](https://jssip.net) (MIT).
