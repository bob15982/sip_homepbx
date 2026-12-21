"""Sperren für ausgehende Anrufe: Einstellungen merken und an die Anlage melden."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.storage import Store

from .const import DOMAIN

if TYPE_CHECKING:
    from .coordinator import PbxCoordinator

STORAGE_VERSION = 1

# Schlüssel -> globale Variable der Anlage. Wert "1" heißt erlaubt, sonst gesperrt.
BLOCK_VARIABLES: dict[str, str] = {
    "international": "HOMEPBX_ALLOW_INTL",
    "premium": "HOMEPBX_ALLOW_PREMIUM",
    "emergency": "HOMEPBX_ALLOW_EMERGENCY",
}

# Rufnummer unterdrücken: Wert "1" heißt, ausgehende Anrufe ohne Absendernummer.
HIDE_VARIABLE = "HOMEPBX_CLIR"


class BlockSettings:
    """Was nach außen gewählt werden darf. Standard: alles gesperrt."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.blocks_{entry_id}")
        self.allowed: dict[str, bool] = {key: False for key in BLOCK_VARIABLES}
        self.hide_number = False

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        for key in BLOCK_VARIABLES:
            self.allowed[key] = bool(data.get(key, False))
        self.hide_number = bool(data.get("hide_number", False))

    async def async_save(self) -> None:
        await self._store.async_save({**self.allowed, "hide_number": self.hide_number})

    def wire_value(self, key: str) -> str:
        return "1" if self.allowed[key] else "0"

    def hide_wire_value(self) -> str:
        return "1" if self.hide_number else "0"


class BlockEntity(Entity):
    """Basis der Schalter für die Sperren."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, coordinator: PbxCoordinator, entry_id: str, key: str) -> None:
        self.coordinator = coordinator
        self.key = key
        self._attr_unique_id = f"{entry_id}_allow_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry_id)})

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )

    async def _changed(self) -> None:
        await self.coordinator.blocks.async_save()
        await self.coordinator.async_sync_blocks()
        self.coordinator.async_update_listeners()
