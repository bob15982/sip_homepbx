"""Schalter: Rufumleitung an oder aus."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PbxConfigEntry
from .const import DOMAIN
from .blocks import BLOCK_VARIABLES, BlockEntity
from .dial import PIN_MIN_LENGTH, DialEntity
from .forward import ForwardEntity
from .notifier import notify_services
from .webphone import external_url
from .voicemail import VoicemailEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PbxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(
        [
            ForwardSwitch(entry.runtime_data, entry.entry_id),
            VoicemailSwitch(entry.runtime_data, entry.entry_id),
            DialSwitch(entry.runtime_data, entry.entry_id),
            HideNumberSwitch(entry.runtime_data, entry.entry_id),
            PushSwitch(entry),
            *(
                BlockSwitch(entry.runtime_data, entry.entry_id, key)
                for key in BLOCK_VARIABLES
            ),
        ]
    )

    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def _add_new() -> None:
        new = set(coordinator.data["extensions"]) - known
        if new:
            known.update(new)
            async_add_entities(
                [DndSwitch(coordinator, entry.entry_id, ext) for ext in sorted(new)]
            )

    _add_new()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))


class ForwardSwitch(ForwardEntity, SwitchEntity):
    """Rufumleitung an/aus. Zielnummer und Wartezeit bleiben beim Ausschalten erhalten."""

    _attr_translation_key = "forward"
    _attr_icon = "mdi:phone-forward"

    def __init__(self, coordinator, entry_id: str) -> None:
        super().__init__(coordinator, entry_id, "enabled")

    @property
    def is_on(self) -> bool:
        return self.coordinator.forward.enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        if not self.coordinator.forward.number:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="forward_number_missing"
            )
        self.coordinator.forward.enabled = True
        await self._changed()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.coordinator.forward.enabled = False
        await self._changed()


class DialSwitch(DialEntity, SwitchEntity):
    """Fernwahl an/aus. PIN und erlaubte Nummern bleiben beim Ausschalten erhalten."""

    _attr_translation_key = "dial"
    _attr_icon = "mdi:phone-dial"

    def __init__(self, coordinator, entry_id: str) -> None:
        super().__init__(coordinator, entry_id, "enabled")

    @property
    def is_on(self) -> bool:
        return self.coordinator.dial.enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        dial = self.coordinator.dial
        if len(dial.pin) < PIN_MIN_LENGTH:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="dial_pin_missing"
            )
        if not dial.numbers:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="dial_numbers_missing"
            )
        dial.enabled = True
        await self._changed()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.coordinator.dial.enabled = False
        await self._changed()


BLOCK_ICONS = {
    "international": "mdi:earth",
    "premium": "mdi:currency-eur",
    "emergency": "mdi:phone-alert",
}


class BlockSwitch(BlockEntity, SwitchEntity):
    """Erlaubt (an) oder sperrt (aus) eine Art von Zielnummern."""

    def __init__(self, coordinator, entry_id: str, key: str) -> None:
        super().__init__(coordinator, entry_id, key)
        self._attr_translation_key = f"allow_{key}"
        self._attr_icon = BLOCK_ICONS[key]

    @property
    def is_on(self) -> bool:
        return self.coordinator.blocks.allowed[self.key]

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.coordinator.blocks.allowed[self.key] = True
        await self._changed()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.coordinator.blocks.allowed[self.key] = False
        await self._changed()


class HideNumberSwitch(BlockEntity, SwitchEntity):
    """Rufnummer unterdrücken: Ausgehende Anrufe gehen ohne Absendernummer raus."""

    _attr_translation_key = "hide_number"
    _attr_icon = "mdi:phone-hangup"

    def __init__(self, coordinator, entry_id: str) -> None:
        super().__init__(coordinator, entry_id, "hide_number")
        self._attr_unique_id = f"{entry_id}_hide_number"

    @property
    def is_on(self) -> bool:
        return self.coordinator.blocks.hide_number

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.coordinator.blocks.hide_number = True
        await self._changed()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.coordinator.blocks.hide_number = False
        await self._changed()


class PushSwitch(CoordinatorEntity, SwitchEntity):
    """Annehmen per Benachrichtigung: Antippen öffnet den Hörer im Browser."""

    _attr_has_entity_name = True
    _attr_translation_key = "push"
    _attr_icon = "mdi:cellphone-message"

    def __init__(self, entry: PbxConfigEntry) -> None:
        super().__init__(entry.runtime_data)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_push"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def is_on(self) -> bool:
        return self.coordinator.rules.push

    async def async_turn_on(self, **kwargs: Any) -> None:
        if not any(s.startswith("mobile_app_") for s in notify_services(self._entry)):
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="push_no_phone")
        if not external_url(self.hass):
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="push_no_url")
        self.coordinator.rules.set_push(True)
        await self.coordinator.async_sync_rules()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.coordinator.rules.set_push(False)
        await self.coordinator.async_sync_rules()


class VoicemailSwitch(VoicemailEntity, SwitchEntity):
    """Anrufbeantworter an/aus."""

    _attr_translation_key = "voicemail"
    _attr_icon = "mdi:voicemail"

    def __init__(self, coordinator, entry_id: str) -> None:
        super().__init__(coordinator, entry_id, "enabled")

    @property
    def is_on(self) -> bool:
        return self.coordinator.voicemail.enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        machine = self.coordinator.voicemail
        machine.enabled = True
        await self._changed(regreet=True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.coordinator.voicemail.enabled = False
        await self._changed()


class DndSwitch(CoordinatorEntity, SwitchEntity):
    """Nicht stören für eine Nebenstelle: Sie klingelt bei Anrufen von außen nicht."""

    _attr_has_entity_name = True
    _attr_translation_key = "dnd"
    _attr_icon = "mdi:bell-off"

    def __init__(self, coordinator, entry_id: str, ext: str) -> None:
        super().__init__(coordinator)
        self._ext = ext
        self._attr_unique_id = f"{entry_id}_{ext}_dnd"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry_id}_{ext}")},
            name=f"Nebenstelle {ext}",
            manufacturer="SIP HomePBX",
            via_device_id=coordinator.hub_device_id,
        )

    @property
    def is_on(self) -> bool:
        return self._ext in self.coordinator.rules.dnd

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.coordinator.rules.set_dnd(self._ext, True)
        await self.coordinator.async_sync_rules()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.coordinator.rules.set_dnd(self._ext, False)
        await self.coordinator.async_sync_rules()
