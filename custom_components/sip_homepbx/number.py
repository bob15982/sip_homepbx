"""Zahlenfeld: Wartezeit bis zur Rufumleitung."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PbxConfigEntry
from .const import FORWARD_MAX_SECONDS, FORWARD_MIN_SECONDS
from .forward import ForwardEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PbxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([ForwardAfter(entry.runtime_data, entry.entry_id)])


class ForwardAfter(ForwardEntity, NumberEntity):
    """Sekunden, die es klingelt, bevor weitergeleitet wird."""

    _attr_translation_key = "forward_after"
    _attr_icon = "mdi:timer-outline"
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = FORWARD_MIN_SECONDS
    _attr_native_max_value = FORWARD_MAX_SECONDS
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS

    def __init__(self, coordinator, entry_id: str) -> None:
        super().__init__(coordinator, entry_id, "after")

    @property
    def native_value(self) -> float:
        return self.coordinator.forward.after

    async def async_set_native_value(self, value: float) -> None:
        self.coordinator.forward.after = int(value)
        await self._changed()
