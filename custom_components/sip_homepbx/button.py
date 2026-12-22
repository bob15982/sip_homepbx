"""Knopf je Nebenstelle: Handy einrichten (zeigt einen QR-Code)."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import PbxConfigEntry
from .app_setup import AppSetupError, async_get_extension_login
from .const import DOMAIN
from .coordinator import PbxCoordinator
from .provision import internal_base_url


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PbxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def _add_new() -> None:
        new = set(coordinator.data["extensions"]) - known
        if new:
            known.update(new)
            async_add_entities(
                [SetupButton(coordinator, entry, ext) for ext in sorted(new)]
            )

    _add_new()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))


class SetupButton(CoordinatorEntity[PbxCoordinator], ButtonEntity):
    """Erzeugt für zehn Minuten einen QR-Code zum Einrichten von Linphone."""

    _attr_has_entity_name = True
    _attr_translation_key = "phone_setup"
    _attr_icon = "mdi:qrcode"

    def __init__(self, coordinator: PbxCoordinator, entry: PbxConfigEntry, ext: str) -> None:
        super().__init__(coordinator)
        self._ext = ext
        self._attr_unique_id = f"{entry.entry_id}_{ext}_phone_setup"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_{ext}")},
            name=f"Nebenstelle {ext}",
            manufacturer="SIP HomePBX",
            via_device=(DOMAIN, entry.entry_id),
        )

    async def async_press(self) -> None:
        try:
            await async_get_extension_login(self.hass, self._ext)
            base = internal_base_url(self.hass)
        except AppSetupError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key=str(err)
            ) from err
        self.hass.data[DOMAIN]["provision"].create(self._ext, base)
