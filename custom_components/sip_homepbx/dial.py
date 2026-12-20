"""Fernwahl: Einstellungen merken und an die Anlage melden."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.storage import Store

from .const import DOMAIN

if TYPE_CHECKING:
    from .coordinator import PbxCoordinator

STORAGE_VERSION = 1
PIN_MIN_LENGTH = 4
PIN_MAX_LENGTH = 12


def clean_pin(value: str) -> str:
    """Nur Ziffern behalten."""
    return re.sub(r"\D", "", value)


def clean_numbers(value: str) -> list[str]:
    """Nummernliste (getrennt durch Komma, Semikolon oder Zeilenumbruch) vereinheitlichen.

    +49 und 0049 werden zu 0, andere Länder zu 00. Es bleiben nur Ziffern.
    """
    result: list[str] = []
    for part in re.split(r"[,;\n]+", value):
        part = part.strip()
        if not part:
            continue
        if part.startswith("+49"):
            part = "0" + part[3:]
        elif part.startswith("+"):
            part = "00" + part[1:]
        digits = re.sub(r"\D", "", part)
        if digits.startswith("0049"):
            digits = "0" + digits[4:]
        if len(digits) >= 5 and digits not in result:
            result.append(digits)
    return result


class DialSettings:
    """Schalter, PIN und erlaubte Nummern der Fernwahl."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.dial_{entry_id}")
        self.enabled = False
        self.pin = ""
        self.numbers: list[str] = []

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.enabled = bool(data.get("enabled", False))
        self.pin = clean_pin(str(data.get("pin", "")))
        self.numbers = clean_numbers(",".join(data.get("numbers", [])))
        if not self.ready:
            self.enabled = False

    async def async_save(self) -> None:
        await self._store.async_save(
            {"enabled": self.enabled, "pin": self.pin, "numbers": self.numbers}
        )

    @property
    def ready(self) -> bool:
        return len(self.pin) >= PIN_MIN_LENGTH and bool(self.numbers)

    def wire_value(self) -> str:
        """Wert für die Anlage: "0" (aus) oder "1/PIN/Nummer&Nummer"."""
        if self.enabled and self.ready:
            return f"1/{self.pin}/{'&'.join(self.numbers)}"
        return "0"


class DialEntity(Entity):
    """Gemeinsame Basis der Entitäten zur Fernwahl."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, coordinator: PbxCoordinator, entry_id: str, key: str) -> None:
        self.coordinator = coordinator
        self._attr_unique_id = f"{entry_id}_dial_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry_id)})

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )

    async def _changed(self) -> None:
        await self.coordinator.dial.async_save()
        await self.coordinator.async_sync_dial()
        self.coordinator.async_update_listeners()
