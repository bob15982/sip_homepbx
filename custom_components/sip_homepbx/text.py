"""Textfeld: Zielnummer der Rufumleitung."""

from __future__ import annotations

from homeassistant.components.text import TextEntity, TextMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PbxConfigEntry
from .forward import ForwardEntity, clean_number


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PbxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([ForwardNumber(entry.runtime_data, entry.entry_id)])


class ForwardNumber(ForwardEntity, TextEntity):
    """Nummer, an die weitergeleitet wird."""

    _attr_translation_key = "forward_number"
    _attr_icon = "mdi:phone-outgoing"
    _attr_mode = TextMode.TEXT
    _attr_native_min = 0
    _attr_native_max = 30
    _attr_pattern = r"^[0-9 +/()-]*$"

    def __init__(self, coordinator, entry_id: str) -> None:
        super().__init__(coordinator, entry_id, "number")

    @property
    def native_value(self) -> str:
        return self.coordinator.forward.number

    async def async_set_value(self, value: str) -> None:
        forward = self.coordinator.forward
        forward.number = clean_number(value)
        if not forward.number:
            forward.enabled = False
        await self._changed()
