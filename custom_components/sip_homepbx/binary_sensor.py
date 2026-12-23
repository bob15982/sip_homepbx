"""Binärsensor: Ist die Telefonanlage erreichbar?"""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import PbxConfigEntry
from . import diagnose
from .const import DOMAIN, STATE_OFFLINE
from .coordinator import PbxCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PbxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Lege die Binärsensoren an."""
    coordinator = entry.runtime_data
    async_add_entities([PbxConnectedSensor(coordinator, entry)])

    known: set[str] = set()

    @callback
    def _add_new() -> None:
        new = set(coordinator.data["extensions"]) - known
        if new:
            known.update(new)
            async_add_entities(
                [ExtensionRegisteredSensor(coordinator, entry, ext) for ext in sorted(new)]
            )

    known_trunks: set[str] = set()

    @callback
    def _add_new_trunks() -> None:
        new = set(coordinator.data["trunks"]) - known_trunks
        if new:
            known_trunks.update(new)
            async_add_entities(
                [TrunkConnectedSensor(coordinator, entry, name) for name in sorted(new)]
            )

    _add_new()
    _add_new_trunks()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))
    entry.async_on_unload(coordinator.async_add_listener(_add_new_trunks))


class PbxConnectedSensor(CoordinatorEntity[PbxCoordinator], BinarySensorEntity):
    """Zeigt, ob Home Assistant die Anlage erreicht."""

    _attr_has_entity_name = True
    _attr_translation_key = "connected"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coordinator: PbxCoordinator, entry: PbxConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_connected"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="HomePBX",
            manufacturer="SIP HomePBX",
            model="Asterisk",
        )

    @property
    def is_on(self) -> bool:
        """Anlage erreichbar?"""
        return bool(self.coordinator.data["connected"])


class ExtensionRegisteredSensor(CoordinatorEntity[PbxCoordinator], BinarySensorEntity):
    """Zeigt, ob ein Telefon an dieser Nebenstelle angemeldet ist."""

    _attr_has_entity_name = True
    _attr_translation_key = "extension_registered"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(
        self, coordinator: PbxCoordinator, entry: PbxConfigEntry, ext: str
    ) -> None:
        super().__init__(coordinator)
        self._ext = ext
        self._attr_unique_id = f"{entry.entry_id}_{ext}_registered"
        self._attr_translation_placeholders = {"ext": ext}
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_{ext}")},
            name=f"Nebenstelle {ext}",
            manufacturer="SIP HomePBX",
            via_device_id=coordinator.hub_device_id,
        )

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.data["connected"]

    @property
    def is_on(self) -> bool:
        return self.coordinator.data["extensions"].get(self._ext, STATE_OFFLINE) != STATE_OFFLINE


class TrunkConnectedSensor(CoordinatorEntity[PbxCoordinator], BinarySensorEntity):
    """Zeigt, ob der Anschluss beim Anbieter angemeldet ist (sonst: ob er antwortet)."""

    _attr_has_entity_name = True
    _attr_translation_key = "trunk_connected"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(
        self, coordinator: PbxCoordinator, entry: PbxConfigEntry, name: str
    ) -> None:
        super().__init__(coordinator)
        self._name = name
        self._attr_unique_id = f"{entry.entry_id}_trunk_{name}_connected"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_trunk_{name}")},
            name=f"Anschluss {name}",
            manufacturer="SIP HomePBX",
            via_device_id=coordinator.hub_device_id,
        )

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.data["connected"]

    def _registration(self) -> dict[str, str | None]:
        return (self.coordinator.data.get("trunk_reg") or {}).get(self._name) or {}

    @property
    def is_on(self) -> bool:
        status = self._registration().get("status")
        if status is not None:
            # Echte Anmeldung beim Anbieter (App ab 0.9.0)
            return status == diagnose.REGISTERED
        return bool(self.coordinator.data["trunks"].get(self._name))

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        reg = self._registration()
        status = reg.get("status")
        return {
            "registration": status,
            "provider": reg.get("provider"),
            "hint": diagnose.hint(
                status, reg.get("provider"), self.hass.config.language
            ),
        }
