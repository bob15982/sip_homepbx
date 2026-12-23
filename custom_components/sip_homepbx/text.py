"""Textfeld: Zielnummer der Rufumleitung."""

from __future__ import annotations

from homeassistant.components.text import TextEntity, TextMode
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PbxConfigEntry
from .const import DOMAIN
from .dial import PIN_MAX_LENGTH, PIN_MIN_LENGTH, DialEntity, clean_numbers, clean_pin
from .forward import ForwardEntity, clean_number
from .voicemail import MAX_TEXT, VoicemailEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PbxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(
        [
            ForwardNumber(entry.runtime_data, entry.entry_id),
            DialPin(entry.runtime_data, entry.entry_id),
            DialNumbers(entry.runtime_data, entry.entry_id),
            VoicemailText(entry.runtime_data, entry.entry_id),
        ]
    )


class ForwardNumber(ForwardEntity, TextEntity):
    """Nummer, an die weitergeleitet wird."""

    _attr_translation_key = "forward_number"
    _attr_icon = "mdi:phone-outgoing"
    _attr_mode = TextMode.TEXT
    _attr_native_min = 0
    _attr_native_max = 30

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


class DialPin(DialEntity, TextEntity):
    """PIN der Fernwahl. Der Zustand zeigt die PIN nie, nur ob eine gesetzt ist."""

    _attr_translation_key = "dial_pin"
    _attr_icon = "mdi:lock"
    _attr_mode = TextMode.PASSWORD
    _attr_native_min = 0
    _attr_native_max = PIN_MAX_LENGTH

    def __init__(self, coordinator, entry_id: str) -> None:
        super().__init__(coordinator, entry_id, "pin")

    @property
    def native_value(self) -> str:
        return "******" if self.coordinator.dial.pin else ""

    async def async_set_value(self, value: str) -> None:
        dial = self.coordinator.dial
        if not value:
            dial.pin = ""
            dial.enabled = False
        else:
            pin = clean_pin(value)
            if not pin:
                return  # die Anzeige "******" wurde unverändert zurückgeschickt
            if len(pin) < PIN_MIN_LENGTH:
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="dial_pin_short"
                )
            dial.pin = pin
        await self._changed()


class DialNumbers(DialEntity, TextEntity):
    """Handynummern, die die Fernwahl nutzen dürfen (getrennt durch Komma)."""

    _attr_translation_key = "dial_numbers"
    _attr_icon = "mdi:cellphone-check"
    _attr_mode = TextMode.TEXT
    _attr_native_min = 0
    _attr_native_max = 255

    def __init__(self, coordinator, entry_id: str) -> None:
        super().__init__(coordinator, entry_id, "numbers")

    @property
    def native_value(self) -> str:
        return ", ".join(self.coordinator.dial.numbers)

    async def async_set_value(self, value: str) -> None:
        dial = self.coordinator.dial
        dial.numbers = clean_numbers(value)
        if not dial.numbers:
            dial.enabled = False
        await self._changed()


class VoicemailText(VoicemailEntity, TextEntity):
    """Text der Standardansage."""

    _attr_translation_key = "voicemail_text"
    _attr_icon = "mdi:text-to-speech"
    _attr_mode = TextMode.TEXT
    _attr_native_min = 5
    _attr_native_max = MAX_TEXT

    def __init__(self, coordinator, entry_id: str) -> None:
        super().__init__(coordinator, entry_id, "text")

    @property
    def native_value(self) -> str:
        return self.coordinator.voicemail.text

    async def async_set_value(self, value: str) -> None:
        self.coordinator.voicemail.text = value.strip()
        await self._changed(regreet=True)
