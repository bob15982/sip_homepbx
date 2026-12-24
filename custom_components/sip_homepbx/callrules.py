"""Nicht stören je Nebenstelle und Sperrliste für Anrufer."""

from __future__ import annotations

import re
from collections.abc import Callable

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .phonebook import normalize

STORAGE_VERSION = 1
MAX_BLOCKED = 100
DND_VARIABLE = "HOMEPBX_DND"
BLOCK_LIST_VARIABLE = "HOMEPBX_BLOCK"


class CallRules:
    """Merkt sich, welche Nebenstellen nicht klingeln und welche Anrufer gesperrt sind."""

    def __init__(
        self, hass: HomeAssistant, entry_id: str, on_change: Callable[[], None]
    ) -> None:
        self._store: Store[dict] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.rules_{entry_id}")
        self._on_change = on_change
        self.dnd: set[str] = set()
        self.blocked: list[str] = []
        # Annehmen per Benachrichtigung (Hörer im Browser)
        self.push = False

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.dnd = {str(e) for e in data.get("dnd", []) if str(e).isdigit()}
        self.push = bool(data.get("push", False))
        self.blocked = [n for n in data.get("blocked", []) if re.fullmatch(r"[0-9]{2,20}", str(n))]

    def _save(self) -> None:
        self._store.async_delay_save(self._data, 1)
        self._on_change()

    def _data(self) -> dict:
        return {"dnd": sorted(self.dnd), "blocked": self.blocked, "push": self.push}

    async def async_flush(self) -> None:
        """Sofort speichern (vor dem Neuladen)."""
        await self._store.async_save(self._data())

    def is_blocked(self, number: str) -> bool:
        return normalize(number) in self.blocked

    def set_dnd(self, ext: str, on: bool) -> None:
        (self.dnd.add if on else self.dnd.discard)(ext)
        self._save()

    def set_push(self, on: bool) -> None:
        self.push = on
        self._save()

    def push_wire_value(self, extensions: set[str]) -> str:
        """Nicht mitklingeln, wenn alle Nebenstellen auf "Nicht stören" stehen."""
        return "1" if self.push and not (extensions and extensions <= self.dnd) else "0"

    def block(self, number: str) -> bool:
        key = normalize(number)
        if not re.fullmatch(r"[0-9]{2,20}", key):
            return False
        if key not in self.blocked:
            if len(self.blocked) >= MAX_BLOCKED:
                return False
            self.blocked.append(key)
            self._save()
        return True

    def unblock(self, number: str) -> bool:
        key = normalize(number)
        if key in self.blocked:
            self.blocked.remove(key)
            self._save()
            return True
        return False

    def dnd_wire_value(self) -> str:
        return "&" + "&".join(sorted(self.dnd)) + "&" if self.dnd else "-"

    def block_wire_value(self) -> str:
        return "&" + "&".join(self.blocked) + "&" if self.blocked else "-"
