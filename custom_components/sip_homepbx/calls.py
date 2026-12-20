"""Anruf-Ereignisse: erkennt eingehende Anrufe aus den Ereignissen der Anlage."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .const import TRUNK_CONTEXT_PREFIX, TRUNK_PREFIX

UNKNOWN_NUMBER = "Unbekannt"

# Art des Ereignisses: incoming (klingelt), answered (angenommen),
# ended (nach Gespräch aufgelegt), missed (verpasst)
CallCallback = Callable[[str, dict[str, Any]], None]


class CallTracker:
    """Verfolgt eingehende Anrufe über ihre Kanäle."""

    def __init__(self, callback: CallCallback) -> None:
        self._callback = callback
        self._calls: dict[str, dict[str, Any]] = {}

    def handle(self, event: dict[str, Any]) -> None:
        """Verarbeite ein Ereignis der Anlage."""
        kind = event.get("type")
        channel = event.get("channel") or {}
        channel_id = channel.get("id")
        if not channel_id:
            return
        if kind == "ChannelCreated":
            self._created(channel_id, channel)
        elif kind == "ChannelStateChange":
            call = self._calls.get(channel_id)
            if call and channel.get("state") == "Up" and not call["answered"]:
                call["answered"] = True
                self._callback("answered", dict(call))
        elif kind == "ChannelDestroyed":
            call = self._calls.pop(channel_id, None)
            if call:
                self._callback("ended" if call["answered"] else "missed", dict(call))

    def _created(self, channel_id: str, channel: dict[str, Any]) -> None:
        dialplan = channel.get("dialplan") or {}
        context = dialplan.get("context") or ""
        name = channel.get("name") or ""
        if not (
            name.startswith(f"PJSIP/{TRUNK_PREFIX}")
            and context.startswith(TRUNK_CONTEXT_PREFIX)
        ):
            return
        caller = channel.get("caller") or {}
        number = (caller.get("number") or "").strip()
        if number.lower() in ("", "anonymous", "unknown"):
            number = UNKNOWN_NUMBER
        caller_name = (caller.get("name") or "").strip()
        if caller_name == number or caller_name.lower() in ("anonymous", "unknown"):
            caller_name = ""
        call = {
            "number": number,
            "name": caller_name,
            "trunk": context.removeprefix(TRUNK_CONTEXT_PREFIX),
            "called": dialplan.get("exten") or "",
            "answered": False,
        }
        self._calls[channel_id] = call
        self._callback("incoming", dict(call))
