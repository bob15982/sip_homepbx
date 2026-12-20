"""Binärsensor: Ist die Telefonanlage erreichbar?"""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import PbxConfigEntry
from .const import DOMAIN
from .coordinator import PbxCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PbxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Lege die Binärsensoren an."""
    async_add_entities([PbxConnectedSensor(entry.runtime_data, entry)])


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
