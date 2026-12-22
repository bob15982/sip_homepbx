"""Anruf-Ereignisse: erkennt eingehende Anrufe aus den Wahl-Ereignissen der Anlage."""

from __future__ import annotations

from collections.abc import Callable
import re
from typing import Any

from .const import TRUNK_PREFIX

UNKNOWN_NUMBER = "Unbekannt"

# Art des Ereignisses: incoming (klingelt), answered (angenommen),
# ended (nach Gespräch aufgelegt), missed (verpasst)
CallCallback = Callable[[str, dict[str, Any]], None]


def _endpoint_kind(channel: dict[str, Any] | None) -> tuple[str, str] | None:
    """("trunk", Name) für einen Anschluss, ("ext", Nummer) für eine Nebenstelle."""
    match = re.match(r"^PJSIP/(.+)-[0-9a-fA-F]{8}$", (channel or {}).get("name") or "")
    if not match:
        return None
    endpoint = match.group(1)
    if endpoint.startswith(TRUNK_PREFIX):
        return ("trunk", endpoint.removeprefix(TRUNK_PREFIX))
    return ("ext", endpoint)


class CallTracker:
    """Verfolgt eingehende Anrufe: ein Anruf vom Anschluss, der bei einer Nebenstelle klingelt.

    Die Wahl-Ereignisse (Dial) zeigen, wer wen anruft. Der Kanal, den die Anlage
    selbst für einen ausgehenden Anruf zum Anschluss aufbaut, gilt dadurch nicht
    als eingehender Anruf.
    """

    def __init__(self, callback: CallCallback) -> None:
        self._callback = callback
        self._calls: dict[str, dict[str, Any]] = {}

    def handle(self, event: dict[str, Any]) -> None:
        """Verarbeite ein Ereignis der Anlage."""
        kind = event.get("type")
        if kind == "Dial":
            self._dial(event)
        elif kind == "ChannelDestroyed":
            channel_id = (event.get("channel") or {}).get("id")
            call = self._calls.pop(channel_id, None) if channel_id else None
            if call:
                self._callback("ended" if call["answered"] else "missed", dict(call))

    def _dial(self, event: dict[str, Any]) -> None:
        caller = event.get("caller") or {}
        channel_id = caller.get("id")
        c_kind = _endpoint_kind(caller)
        p_kind = _endpoint_kind(event.get("peer"))
        if not channel_id or not c_kind or not p_kind:
            return
        if c_kind[0] != "trunk" or p_kind[0] != "ext":
            return
        call = self._calls.get(channel_id)
        if call is None:
            if event.get("dialstatus"):
                return
            info = caller.get("caller") or {}
            number = (info.get("number") or "").strip()
            if number.lower() in ("", "anonymous", "unknown"):
                number = UNKNOWN_NUMBER
            caller_name = (info.get("name") or "").strip()
            if caller_name == number or caller_name.lower() in ("anonymous", "unknown"):
                caller_name = ""
            call = {
                "number": number,
                "name": caller_name,
                "trunk": c_kind[1],
                "called": (caller.get("dialplan") or {}).get("exten") or "",
                "answered": False,
            }
            self._calls[channel_id] = call
            self._callback("incoming", dict(call))
        if event.get("dialstatus") == "ANSWER" and not call["answered"]:
            call["answered"] = True
            self._callback("answered", dict(call))
