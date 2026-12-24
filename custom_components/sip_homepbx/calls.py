"""Anruf-Ereignisse: erkennt eingehende Anrufe aus den Wahl-Ereignissen der Anlage."""

from __future__ import annotations

from collections.abc import Callable
import re
from typing import Any

from .const import LATE_CHANNEL_PREFIX, TRUNK_CONTEXT_PREFIX, TRUNK_PREFIX

UNKNOWN_NUMBER = "Unbekannt"

# Art des Ereignisses: incoming (klingelt), answered (angenommen),
# ended (nach Gespräch aufgelegt), missed (verpasst)
# Nur intern: silent (klingelt nirgends mehr), ringing (klingelt wieder)
CallCallback = Callable[[str, dict[str, Any]], None]

# Mit diesen Meldungen endet das Klingeln an einem Telefon
_LEG_ENDED = {"NOANSWER", "CANCEL", "BUSY", "CONGESTION", "CHANUNAVAIL"}


def _public(call: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in call.items() if not k.startswith("_")}


def _endpoint_kind(channel: dict[str, Any] | None) -> tuple[str, str] | None:
    """("trunk", Name) für einen Anschluss, ("ext", Nummer) für eine Nebenstelle."""
    if str((channel or {}).get("name") or "").startswith(LATE_CHANNEL_PREFIX):
        return ("ext", "")  # Platzhalter für den Hörer im Browser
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
                self._callback("ended" if call["answered"] else "missed", _public(call))

    def _dial(self, event: dict[str, Any]) -> None:
        caller = event.get("caller") or {}
        channel_id = caller.get("id")
        c_kind = _endpoint_kind(caller)
        p_kind = _endpoint_kind(event.get("peer"))
        if not channel_id or not c_kind or not p_kind:
            return
        if c_kind[0] != "trunk":
            return
        call = self._calls.get(channel_id)
        if p_kind[0] != "ext":
            if call and event.get("dialstatus") == "ANSWER" and not call["answered"]:
                # Über die Rufumleitung angenommen: kein verpasster Anruf
                call["answered"] = True
                self._callback("answered", _public(call))
            return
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
                "id": channel_id,
                "_legs": set(),
                "_silent": False,
            }
            self._calls[channel_id] = call
            self._callback("incoming", _public(call))
        if event.get("dialstatus") == "ANSWER" and not call["answered"]:
            call["answered"] = True
            self._callback("answered", _public(call))
        if not call["answered"]:
            self._legs(call, (event.get("peer") or {}).get("id"), event.get("dialstatus") or "")

    def _legs(self, call: dict[str, Any], leg: str | None, status: str) -> None:
        """Klingelt es noch irgendwo? Am Anrufbeantworter zum Beispiel nicht mehr."""
        if not status and leg:
            call["_legs"].add(leg)
            if call["_silent"]:
                call["_silent"] = False
                self._callback("ringing", _public(call))
        elif status in _LEG_ENDED:
            call["_legs"].discard(leg)
            if not call["_legs"] and not call["_silent"]:
                call["_silent"] = True
                self._callback("silent", _public(call))

    @property
    def channels(self) -> set[str]:
        return set(self._calls)


class UnrungCalls:
    """Erkennt eingehende Anrufe, bei denen gar kein Telefon klingeln konnte.

    Dann gibt es kein Wahl-Ereignis. Ein eingehender Kanal läuft im Wählplan des
    Anschlusses und endet dort in der Endung "h". Kanäle, die die Anlage selbst zum
    Anschluss aufbaut, durchlaufen keinen Wählplan.
    """

    def __init__(self, callback: Callable[[dict[str, Any]], None]) -> None:
        self._callback = callback
        self._dialed: set[str] = set()

    @property
    def channels(self) -> set[str]:
        return set(self._dialed)

    def handle(self, event: dict[str, Any]) -> None:
        """Verarbeite ein Ereignis der Anlage."""
        kind = event.get("type")
        if kind == "Dial":
            for side in ("caller", "peer"):
                channel_id = (event.get(side) or {}).get("id")
                if channel_id:
                    self._dialed.add(channel_id)
            return
        if kind != "ChannelDestroyed":
            return
        channel = event.get("channel") or {}
        channel_id = channel.get("id")
        if channel_id in self._dialed:
            self._dialed.discard(channel_id)
            return
        endpoint = _endpoint_kind(channel)
        dialplan = channel.get("dialplan") or {}
        if (
            not endpoint
            or endpoint[0] != "trunk"
            or not str(dialplan.get("context", "")).startswith(TRUNK_CONTEXT_PREFIX)
            or dialplan.get("exten") != "h"
        ):
            return
        info = channel.get("caller") or {}
        number = (info.get("number") or "").strip()
        if number.lower() in ("", "anonymous", "unknown"):
            number = UNKNOWN_NUMBER
        name = (info.get("name") or "").strip()
        if name == number or name.lower() in ("anonymous", "unknown"):
            name = ""
        self._callback(
            {
                "number": number,
                "name": name,
                "trunk": endpoint[1],
                "called": "",
                "answered": False,
            }
        )
