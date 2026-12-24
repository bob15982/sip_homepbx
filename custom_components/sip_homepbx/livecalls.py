"""Laufende Gespräche je Nebenstelle: klingelt, wählt oder verbunden."""

from __future__ import annotations

from collections.abc import Callable
import time
from typing import Any

from homeassistant.util import dt as dt_util

from .calllog import _dialed
from .calls import UNKNOWN_NUMBER, _endpoint_kind

RINGING = "klingelt"
DIALING = "waehlt"
TALKING = "verbunden"
_ORDER = {RINGING: 0, DIALING: 1, TALKING: 2}

# So lange gilt eine über Home Assistant gewählte Nummer als "gleich klingelt es"
EXPECT_SECONDS = 60


class LiveCalls:
    """Leitet den Stand der Gespräche aus den Wahl-Ereignissen der Anlage ab.

    klingelt: das Telefon der Nebenstelle klingelt. waehlt: dort wurde abgenommen
    oder gewählt, die Gegenstelle noch nicht erreicht. verbunden: beide sprechen.
    """

    def __init__(self, on_change: Callable[[], None]) -> None:
        self._on_change = on_change
        self._calls: dict[str, dict[str, Any]] = {}
        self._expected: dict[str, tuple[str, float]] = {}

    def expect(self, ext: str, number: str) -> None:
        """Merke die Nummer, die nach dem Abnehmen an dieser Nebenstelle gewählt wird."""
        self._expected[ext] = (number, time.monotonic())

    @property
    def channels(self) -> set[str]:
        return set(self._calls)

    def for_extension(self, ext: str) -> dict[str, Any] | None:
        """Das Gespräch einer Nebenstelle (bei mehreren das am weitesten fortgeschrittene)."""
        calls = [c for c in self._calls.values() if c["_ext"] == ext]
        if not calls:
            return None
        best = max(calls, key=lambda c: _ORDER[c["phase"]])
        return {k: v for k, v in best.items() if not k.startswith("_")}

    def handle(self, event: dict[str, Any]) -> None:
        """Verarbeite ein Ereignis der Anlage."""
        kind = event.get("type")
        if kind == "ChannelDestroyed":
            if self._calls.pop((event.get("channel") or {}).get("id"), None):
                self._on_change()
        elif kind == "Dial" and self._dial(event):
            self._on_change()

    def _dial(self, event: dict[str, Any]) -> bool:
        caller, peer = event.get("caller") or {}, event.get("peer") or {}
        c_kind, p_kind = _endpoint_kind(caller), _endpoint_kind(peer)
        status = event.get("dialstatus") or ""
        changed = False
        # Seite, die angerufen wird
        if p_kind and p_kind[0] == "ext" and p_kind[1] and peer.get("id"):
            if caller:
                changed |= self._peer(peer["id"], p_kind[1], caller, c_kind, status)
            else:
                changed |= self._originated(peer["id"], p_kind[1], status)
        # Seite, die wählt
        if c_kind and c_kind[0] == "ext" and c_kind[1] and caller.get("id"):
            number = _dialed(event) if p_kind and p_kind[0] == "trunk" else (p_kind or ("", ""))[1]
            changed |= self._caller(caller["id"], c_kind[1], number, status)
        return changed

    def _new(self, ext: str, phase: str, direction: str, number: str) -> dict[str, Any]:
        return {"phase": phase, "richtung": direction, "nummer": number, "seit": None, "_ext": ext}

    def _peer(
        self, cid: str, ext: str, caller: dict[str, Any], c_kind: tuple[str, str] | None, status: str
    ) -> bool:
        call = self._calls.get(cid)
        if call is None:
            if status not in ("", "RINGING", "PROGRESS"):
                return False
            number = str((caller.get("caller") or {}).get("number") or "").strip()
            if c_kind and c_kind[0] == "ext" and c_kind[1]:
                number = c_kind[1]
            if number.lower() in ("", "anonymous", "unknown"):
                number = UNKNOWN_NUMBER
            self._calls[cid] = self._new(ext, RINGING, "eingehend", number)
            return True
        return self._talk(call) if status == "ANSWER" else False

    def _originated(self, cid: str, ext: str, status: str) -> bool:
        call = self._calls.get(cid)
        if call is None:
            number, at = self._expected.pop(ext, ("", 0.0))
            if not number or time.monotonic() - at > EXPECT_SECONDS:
                return False  # zum Beispiel eine Ansage
            self._calls[cid] = self._new(ext, RINGING, "ausgehend", number)
            return True
        if status == "ANSWER" and call["phase"] == RINGING:
            call["phase"] = DIALING
            return True
        return False

    def _caller(self, cid: str, ext: str, number: str, status: str) -> bool:
        call = self._calls.get(cid)
        if call is None:
            call = self._calls[cid] = self._new(ext, DIALING, "ausgehend", number)
            if status == "ANSWER":
                self._talk(call)
            return True
        if status == "ANSWER":
            return self._talk(call)
        if call["phase"] == RINGING:
            call["phase"] = DIALING
            return True
        return False

    @staticmethod
    def _talk(call: dict[str, Any]) -> bool:
        if call["phase"] == TALKING:
            return False
        call["phase"] = TALKING
        call["seit"] = dt_util.utcnow().isoformat(timespec="seconds")
        return True
