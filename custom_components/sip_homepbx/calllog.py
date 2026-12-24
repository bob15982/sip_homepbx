"""Anrufliste: merkt sich eingehende, ausgehende, interne und verpasste Anrufe."""

from __future__ import annotations

from collections.abc import Callable
import re
import time
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN, LATE_CHANNEL_PREFIX, TRUNK_PREFIX

STORAGE_VERSION = 1
MAX_ENTRIES = 50
SAVE_DELAY_SECONDS = 10

INCOMING = "eingehend"
OUTGOING = "ausgehend"
INTERNAL = "intern"
MISSED = "verpasst"
# Auswahl der Aktion "Anrufliste löschen"
KINDS = {
    "missed": MISSED,
    "incoming": INCOMING,
    "outgoing": OUTGOING,
    "internal": INTERNAL,
}

_ENDPOINT = re.compile(r"^PJSIP/(.+)-[0-9a-fA-F]{8}$")


def _kind(channel: dict[str, Any] | None) -> tuple[str, str] | None:
    """("trunk", Name) für einen Anschluss, ("ext", Nummer) für eine Nebenstelle."""
    if str((channel or {}).get("name") or "").startswith(LATE_CHANNEL_PREFIX):
        return ("ext", "Browser")  # Platzhalter für den Hörer im Browser
    match = _ENDPOINT.match((channel or {}).get("name") or "")
    if not match:
        return None
    endpoint = match.group(1)
    if endpoint.startswith(TRUNK_PREFIX):
        return ("trunk", endpoint.removeprefix(TRUNK_PREFIX))
    return ("ext", endpoint)


def _dialed(event: dict[str, Any]) -> str:
    """Die gewählte Nummer aus dem Wählstring ("0123@trunk-dg") oder der Wahl des Anrufers."""
    raw = (event.get("dialstring") or "").split("/")[-1].split("@")[0].strip()
    if raw:
        return raw
    return ((event.get("caller") or {}).get("dialplan") or {}).get("exten") or ""


class CallLog:
    """Verfolgt Gespräche über die Wahl-Ereignisse der Anlage und speichert die letzten."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        on_change: Callable[[], None],
        is_forward: Callable[[str], bool],
    ) -> None:
        self._store: Store[dict] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.calllog_{entry_id}")
        self._on_change = on_change
        self._is_forward = is_forward
        self.entries: list[dict[str, Any]] = []
        self._active: dict[str, dict[str, Any]] = {}

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.entries = list(data.get("entries") or [])[:MAX_ENTRIES]

    @property
    def channels(self) -> set[str]:
        """Kanäle der laufenden Anrufe."""
        return set(self._active)

    def handle(self, event: dict[str, Any]) -> None:
        kind = event.get("type")
        if kind == "Dial":
            self._dial(event)
        elif kind == "ChannelDestroyed":
            self._destroyed(event)

    def _dial(self, event: dict[str, Any]) -> None:
        caller = event.get("caller") or {}
        if str(caller.get("name") or "").startswith(LATE_CHANNEL_PREFIX):
            return  # gehört zum eingehenden Anruf
        cid = caller.get("id")
        c_kind = _kind(caller)
        p_kind = _kind(event.get("peer"))
        if not cid or not c_kind or not p_kind:
            return
        status = event.get("dialstatus") or ""
        call = self._active.get(cid)
        if call is None:
            if c_kind[0] == "ext" and p_kind[0] == "trunk":
                direction, number, ext = OUTGOING, _dialed(event), c_kind[1]
            elif c_kind[0] == "ext":
                direction, number, ext = INTERNAL, p_kind[1], c_kind[1]
            elif p_kind[0] == "ext" or self._is_forward(_dialed(event)):
                number = ((caller.get("caller") or {}).get("number") or "").strip()
                if number.lower() in ("", "anonymous", "unknown"):
                    number = "Unbekannt"
                direction, ext = INCOMING, ""
            else:  # Fernwahl: Anrufer von außen wählt nach außen
                direction, number, ext = OUTGOING, _dialed(event), "Fernwahl"
            call = {
                "zeit": dt_util.now().isoformat(timespec="seconds"),
                "richtung": direction,
                "nummer": number,
                "nebenstelle": ext,
                "_answered_at": None,
            }
            self._active[cid] = call
        if call["richtung"] == INCOMING and p_kind[0] == "trunk":
            # Rufumleitung nach außen (die Nummer steht nur im ersten Ereignis)
            call.setdefault("_forward", _dialed(event))
        if status == "ANSWER" and call["_answered_at"] is None:
            call["_answered_at"] = time.monotonic()
            if call["richtung"] == INCOMING:
                call["nebenstelle"] = (
                    f"→ {call['_forward']}" if p_kind[0] == "trunk" and call.get("_forward") else p_kind[1]
                )

    def _destroyed(self, event: dict[str, Any]) -> None:
        cid = (event.get("channel") or {}).get("id")
        call = self._active.pop(cid, None) if cid else None
        if call is None:
            return
        answered_at = call.pop("_answered_at")
        call.pop("_forward", None)
        call["dauer"] = round(time.monotonic() - answered_at) if answered_at else 0
        if answered_at is None and call["richtung"] == INCOMING:
            call["richtung"] = MISSED
        self._add(call)

    def add_missed(self, number: str) -> None:
        """Trage einen Anruf nach, bei dem kein Telefon klingeln konnte."""
        self._add(
            {
                "zeit": dt_util.now().isoformat(timespec="seconds"),
                "richtung": MISSED,
                "nummer": number,
                "nebenstelle": "",
                "dauer": 0,
            }
        )

    def delete(self, kind: str | None, times: set[str]) -> int:
        """Lösche alle Anrufe einer Art ("all" für alle) oder die mit diesen Zeitpunkten."""
        keep = [
            e
            for e in self.entries
            if not (
                e.get("zeit") in times
                or (kind is not None and (kind == "all" or e.get("richtung") == KINDS[kind]))
            )
        ]
        removed = len(self.entries) - len(keep)
        if removed:
            self.entries[:] = keep
            self._store.async_delay_save(lambda: {"entries": self.entries}, 1)
            self._on_change()
        return removed

    async def async_flush(self) -> None:
        """Sofort speichern (vor dem Neuladen)."""
        await self._store.async_save({"entries": self.entries})

    def _add(self, call: dict[str, Any]) -> None:
        self.entries.insert(0, call)
        del self.entries[MAX_ENTRIES:]
        self._store.async_delay_save(lambda: {"entries": self.entries}, SAVE_DELAY_SECONDS)
        self._on_change()
