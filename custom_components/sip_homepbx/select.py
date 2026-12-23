"""Auswahl: Welche Ansage der Anrufbeantworter abspielt."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PbxConfigEntry
from .voicemail import GREETING_MODES, VoicemailEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PbxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([VoicemailGreeting(entry.runtime_data, entry.entry_id)])


class VoicemailGreeting(VoicemailEntity, SelectEntity):
    """Standardansage (gesprochener Text) oder eigene Aufnahme (*99 am Telefon)."""

    _attr_translation_key = "voicemail_greeting"
    _attr_icon = "mdi:account-voice"
    _attr_options = GREETING_MODES

    def __init__(self, coordinator, entry_id: str) -> None:
        super().__init__(coordinator, entry_id, "greeting")

    @property
    def current_option(self) -> str:
        return self.coordinator.voicemail.greeting

    async def async_select_option(self, option: str) -> None:
        self.coordinator.voicemail.greeting = option
        await self._changed(regreet=True)
