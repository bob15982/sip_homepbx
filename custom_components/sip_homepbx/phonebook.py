"""Telefonbuch: Name zu Rufnummer, für Anrufliste und Meldungen."""

from __future__ import annotations

from collections.abc import Callable
import re

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN

STORAGE_VERSION = 1
MAX_ENTRIES = 500
MAX_NAME = 40


def normalize(number: str | None) -> str:
    """Vergleichsform einer Rufnummer: nur Ziffern, +49 und 0049 werden zu 0."""
    n = re.sub(r"[^\d+]", "", number or "")
    for prefix in ("+49", "0049"):
        if n.startswith(prefix):
            rest = n[len(prefix) :].lstrip("+")
            return "0" + rest.removeprefix("0")  # "+49 (0) 2568" hat eine doppelte 0
    if n.startswith("+"):
        return "00" + n[1:]
    return n


class Phonebook:
    """Speichert Name und Rufnummer, Suche nach Rufnummer unabhängig von der Schreibweise."""

    def __init__(
        self, hass: HomeAssistant, entry_id: str, on_change: Callable[[], None]
    ) -> None:
        self._store: Store[dict] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.phonebook_{entry_id}")
        self._on_change = on_change
        self._entries: dict[str, dict[str, str]] = {}

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        for item in data.get("entries") or []:
            key = normalize(item.get("nummer"))
            if key and item.get("name"):
                self._entries[key] = {"name": item["name"], "nummer": item["nummer"]}

    @property
    def entries(self) -> list[dict[str, str]]:
        """Alle Einträge, nach Name sortiert."""
        return sorted(self._entries.values(), key=lambda e: e["name"].casefold())

    def name_for(self, number: str | None) -> str:
        entry = self._entries.get(normalize(number)) if number else None
        return entry["name"] if entry else ""

    def _save(self) -> None:
        self._store.async_delay_save(lambda: {"entries": self.entries}, 2)
        self._on_change()

    async def async_flush(self) -> None:
        """Sofort speichern (vor dem Neuladen)."""
        await self._store.async_save({"entries": self.entries})

    def set(self, name: str, number: str) -> bool:
        """Speichere einen Eintrag (überschreibt die gleiche Nummer). False bei ungültiger Eingabe."""
        name = " ".join(name.split())[:MAX_NAME]
        key = normalize(number)
        if not name or not re.fullmatch(r"[0-9]{2,20}", key):
            return False
        if key not in self._entries and len(self._entries) >= MAX_ENTRIES:
            return False
        self._entries[key] = {"name": name, "nummer": number.strip()}
        self._save()
        return True

    def remove(self, query: str) -> bool:
        """Entferne einen Eintrag nach Rufnummer oder genauem Namen."""
        query = query.strip()
        key = normalize(query)
        if key not in self._entries:
            key = next(
                (k for k, e in self._entries.items() if e["name"].casefold() == query.casefold()),
                "",
            )
        if not key:
            return False
        del self._entries[key]
        self._save()
        return True
