"""Zahlenfeld: Wartezeit bis zur Rufumleitung."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PbxConfigEntry
from .const import FORWARD_MAX_SECONDS, FORWARD_MIN_SECONDS
from .forward import ForwardEntity
from .voicemail import AB_MAX_SECONDS, AB_MIN_SECONDS, KEEP_MAX_DAYS, VoicemailEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PbxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(
        [
            ForwardAfter(entry.runtime_data, entry.entry_id),
            VoicemailAfter(entry.runtime_data, entry.entry_id),
            VoicemailKeep(entry.runtime_data, entry.entry_id),
        ]
    )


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


class VoicemailAfter(VoicemailEntity, NumberEntity):
    """Sekunden, die es klingelt, bevor der Anrufbeantworter drangeht."""

    _attr_translation_key = "voicemail_after"
    _attr_icon = "mdi:timer-outline"
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = AB_MIN_SECONDS
    _attr_native_max_value = AB_MAX_SECONDS
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS

    def __init__(self, coordinator, entry_id: str) -> None:
        super().__init__(coordinator, entry_id, "after")

    @property
    def native_value(self) -> float:
        return self.coordinator.voicemail.after

    async def async_set_native_value(self, value: float) -> None:
        self.coordinator.voicemail.after = int(value)
        await self._changed()


class VoicemailKeep(VoicemailEntity, NumberEntity):
    """Tage, nach denen Nachrichten von selbst gelöscht werden (0 = nie)."""

    _attr_translation_key = "voicemail_keep"
    _attr_icon = "mdi:delete-clock-outline"
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0
    _attr_native_max_value = KEEP_MAX_DAYS
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.DAYS

    def __init__(self, coordinator, entry_id: str) -> None:
        super().__init__(coordinator, entry_id, "keep")

    @property
    def native_value(self) -> float:
        return self.coordinator.voicemail.keep_days

    async def async_set_native_value(self, value: float) -> None:
        self.coordinator.voicemail.keep_days = int(value)
        await self._changed()
