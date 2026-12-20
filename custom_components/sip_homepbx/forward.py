"""Rufumleitung: Einstellungen merken und an die Anlage melden."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.storage import Store

from .const import (
    DOMAIN,
    FORWARD_DEFAULT_SECONDS,
    FORWARD_MAX_SECONDS,
    FORWARD_MIN_SECONDS,
)

if TYPE_CHECKING:
    from .coordinator import PbxCoordinator

STORAGE_VERSION = 1


def clean_number(value: str) -> str:
    """Nur Ziffern und ein führendes Plus behalten."""
    value = value.strip()
    plus = "+" if value.startswith("+") else ""
    return plus + re.sub(r"\D", "", value)


class ForwardSettings:
    """Schalter, Zielnummer und Wartezeit. Bleiben auch nach dem Ausschalten erhalten."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.forward_{entry_id}")
        self.enabled = False
        self.number = ""
        self.after = FORWARD_DEFAULT_SECONDS

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.enabled = bool(data.get("enabled", False))
        self.number = clean_number(str(data.get("number", "")))
        try:
            after = int(data.get("after", FORWARD_DEFAULT_SECONDS))
        except (TypeError, ValueError):
            after = FORWARD_DEFAULT_SECONDS
        self.after = min(max(after, FORWARD_MIN_SECONDS), FORWARD_MAX_SECONDS)
        if not self.number:
            self.enabled = False

    async def async_save(self) -> None:
        await self._store.async_save(
            {"enabled": self.enabled, "number": self.number, "after": self.after}
        )

    def wire_value(self) -> str:
        """Wert für die Anlage: "0" (aus) oder "1/Nummer/Sekunden"."""
        if self.enabled and self.number:
            return f"1/{self.number}/{self.after}"
        return "0"


class ForwardEntity(Entity):
    """Gemeinsame Basis der drei Entitäten zur Rufumleitung."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, coordinator: PbxCoordinator, entry_id: str, key: str) -> None:
        self.coordinator = coordinator
        self._attr_unique_id = f"{entry_id}_forward_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry_id)})

    async def async_added_to_hass(self) -> None:
        """Bei jeder Änderung der Einstellungen den Anzeigezustand erneuern."""
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )

    async def _changed(self) -> None:
        await self.coordinator.forward.async_save()
        await self.coordinator.async_sync_forward()
        self.coordinator.async_update_listeners()
