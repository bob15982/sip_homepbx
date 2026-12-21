"""Anbieter-Vorlagen für Anschlüsse (spiegeln die Vorlagen der App)."""

from __future__ import annotations

# Der Server steckt in der App. Hier stehen nur Hinweise für den Einrichtungsdialog.
NEEDS_HOST = {"generic", "vodafone"}

PROVIDERS = ("deutsche_glasfaser", "telekom", "1und1", "o2", "sipgate", "vodafone", "fritzbox", "generic")

HINTS_DE = {
    "deutsche_glasfaser": "SIP-Benutzername und SIP-Passwort stehen im Kundenportal oder in der DG-App. Die Rufnummer ist die Festnetznummer mit Vorwahl.",
    "telekom": "Rufnummer im Format +49…; Benutzername anonymous@t-online.de oder die Telekom-E-Mail-Adresse.",
    "1und1": "Rufnummer und Benutzername im Format 49<Vorwahl ohne 0><Nummer>; das Passwort ist das Telefonie-Passwort.",
    "o2": "Benutzername im Format 49<Vorwahl ohne 0><Nummer>; das Passwort steht in den o2-Zugangsdaten.",
    "sipgate": "Benutzername ist die SIP-ID, Passwort das SIP-Passwort (beides im sipgate-Konto).",
    "vodafone": "Server genau wie in den Vodafone-Zugangsdaten eintragen (Kabel zum Beispiel sip.kabelfon.vodafone.de). Vodafone gibt SIP-Daten nur bei eigenem Router heraus.",
    "fritzbox": "In der FRITZ!Box unter Telefonie → Telefoniegeräte ein IP-Telefon anlegen und dessen Benutzername und Passwort hier eintragen.",
    "generic": "Server, Benutzername und Passwort so eintragen, wie dein Anbieter sie nennt.",
}
HINTS_EN = {
    "deutsche_glasfaser": "SIP user name and password are in the customer portal or the DG app. The number is your landline number with area code.",
    "telekom": "Number as +49…; user name anonymous@t-online.de or the Telekom e-mail address.",
    "1und1": "Number and user name as 49<area code without 0><number>; the password is the telephony password.",
    "o2": "User name as 49<area code without 0><number>; the password is in the o2 credentials.",
    "sipgate": "User name is the SIP ID, password the SIP password (both in the sipgate account).",
    "vodafone": "Enter the server exactly as in your Vodafone credentials. Vodafone only issues SIP data for your own router.",
    "fritzbox": "In the FRITZ!Box create an IP phone under Telephony → Telephony devices and enter its user name and password here.",
    "generic": "Enter server, user name and password as your provider states them.",
}


def provider_hint(provider: str, language: str) -> str:
    """Hinweis zum gewählten Anbieter."""
    table = HINTS_EN if language.startswith("en") else HINTS_DE
    return table.get(provider, "")
