"""Ereignisse der Anlage zum Nachspielen. Alle Nummern sind erfunden."""

from __future__ import annotations

from typing import Any

NUMBER = "03023125014"


def channel(name: str, number: str = "", exten: str = "", context: str = "") -> dict[str, Any]:
    return {
        "id": name,
        "name": f"PJSIP/{name}-0000000a",
        "caller": {"number": number, "name": ""},
        "dialplan": {"exten": exten, "context": context},
    }


def dial(caller: dict[str, Any] | None, peer: dict[str, Any], status: str = "", to: str = "") -> dict[str, Any]:
    event = {"type": "Dial", "peer": peer, "dialstatus": status, "dialstring": to}
    return {**event, "caller": caller} if caller else event


def gone(chan: dict[str, Any], cause: int = 16) -> dict[str, Any]:
    return {"type": "ChannelDestroyed", "channel": chan, "cause": cause}


TRUNK = channel("trunk-test", NUMBER, "s", "from-trunk-test")
