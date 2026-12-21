"""Anmeldestatus der Anschlüsse in Klartext erklären."""

from __future__ import annotations

REGISTERED = "Registered"

# Anbieter-spezifische Zusatzhinweise bei abgelehnter Anmeldung
_PROVIDER_REJECTED_DE = {
    "telekom": (
        "Bei der Telekom ist die Rufnummer im Format +49… einzutragen; "
        "der Benutzername ist anonymous@t-online.de oder die Telekom-E-Mail-Adresse."
    ),
    "1und1": "Bei 1&1 lautet Rufnummer und Benutzername 49<Vorwahl ohne 0><Nummer>.",
    "o2": "Bei o2 lautet der Benutzername 49<Vorwahl ohne 0><Nummer>.",
    "sipgate": "Bei sipgate ist der Benutzername die SIP-ID, nicht die Rufnummer.",
    "deutsche_glasfaser": (
        "Bei der Deutschen Glasfaser gilt: SIP-Benutzername und SIP-Passwort "
        "aus dem Kundenportal, nicht das Passwort des Kundenkontos."
    ),
    "vodafone": (
        "Vodafone gibt SIP-Daten nur bei eigenem Router heraus; "
        "den Server genau wie in den Zugangsdaten eintragen."
    ),
    "fritzbox": (
        "In der FRITZ!Box muss unter Telefoniegeräte ein IP-Telefon "
        "mit diesem Benutzernamen und Passwort angelegt sein."
    ),
}

_PROVIDER_REJECTED_EN = {
    "telekom": "For Telekom use the number as +49… and the user name anonymous@t-online.de or your Telekom e-mail.",
    "1und1": "For 1&1 use 49<area code without 0><number> as number and user name.",
    "o2": "For o2 use 49<area code without 0><number> as user name.",
    "sipgate": "For sipgate the user name is the SIP ID, not the phone number.",
    "deutsche_glasfaser": "For Deutsche Glasfaser use the SIP user name and SIP password from the customer portal, not your account password.",
    "vodafone": "Vodafone only issues SIP data for your own router; enter the server exactly as in your credentials.",
    "fritzbox": "The FRITZ!Box needs an IP phone with this user name and password under telephony devices.",
}


def hint(status: str | None, provider: str | None, language: str = "de") -> str | None:
    """Gib einen verständlichen Hinweis zum Anmeldestatus zurück."""
    german = not language.startswith("en")
    extra_map = _PROVIDER_REJECTED_DE if german else _PROVIDER_REJECTED_EN
    extra = extra_map.get(provider or "")
    if status is None:
        return None
    if status == REGISTERED:
        return "Angemeldet beim Anbieter." if german else "Registered with the provider."
    if status == "Rejected":
        base = (
            "Der Anbieter lehnt die Anmeldung ab. Meist stimmen Benutzername oder "
            "Passwort nicht. Bei vielen Anbietern ist der Anmeldename nicht die "
            "Rufnummer. Tippe das Passwort neu ein (ohne Leerzeichen)."
            if german
            else "The provider rejects the registration. Usually the user name or "
            "password is wrong. Check whether the login name differs from the phone "
            "number, and retype the password (no spaces)."
        )
        return f"{base} {extra}" if extra else base
    if status == "Unregistered":
        return (
            "Noch nicht angemeldet. Der Anbieter antwortet nicht oder der Server ist "
            "falsch geschrieben. Prüfe Server und Internetverbindung."
            if german
            else "Not registered yet. The provider does not answer or the server is "
            "misspelled. Check server and internet connection."
        )
    if status == "Stopped":
        return (
            "Die Anmeldung ist angehalten."
            if german
            else "The registration is stopped."
        )
    return None
