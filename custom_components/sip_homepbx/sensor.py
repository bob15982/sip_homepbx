"""Sensoren: Status je Nebenstelle und Anzahl aktiver Gespräche."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import PbxConfigEntry
from .const import DOMAIN, STATE_IDLE, STATE_IN_CALL, STATE_OFFLINE
from .coordinator import PbxCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PbxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Lege die Sensoren an, auch für später hinzukommende Nebenstellen."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            ActiveCallsSensor(coordinator, entry),
            ExtensionsOfflineSensor(coordinator, entry),
            CallLogSensor(coordinator, entry),
            PhonebookSensor(coordinator, entry),
            VoicemailSensor(coordinator, entry),
            BlocklistSensor(coordinator, entry),
        ]
    )

    known: set[str] = set()

    @callback
    def _add_new() -> None:
        new = set(coordinator.data["extensions"]) - known
        if new:
            known.update(new)
            async_add_entities(
                [ExtensionStatusSensor(coordinator, entry, ext) for ext in sorted(new)]
            )

    _add_new()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))


class ActiveCallsSensor(CoordinatorEntity[PbxCoordinator], SensorEntity):
    """Anzahl der aktuell aktiven Gesprächskanäle."""

    _attr_has_entity_name = True
    _attr_translation_key = "active_calls"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: PbxCoordinator, entry: PbxConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_active_calls"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def native_value(self) -> int:
        return self.coordinator.data["calls"]


class ExtensionsOfflineSensor(CoordinatorEntity[PbxCoordinator], SensorEntity):
    """Wie viele Nebenstellen gerade nicht angemeldet sind (für Hinweise im Dashboard)."""

    _attr_has_entity_name = True
    _attr_translation_key = "extensions_offline"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:phone-off"

    def __init__(self, coordinator: PbxCoordinator, entry: PbxConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_extensions_offline"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    def _offline(self) -> list[str]:
        exts = self.coordinator.data["extensions"]
        return sorted(e for e, st in exts.items() if st == STATE_OFFLINE)

    @property
    def native_value(self) -> int:
        return len(self._offline())

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        labels = self.coordinator.labels
        return {
            "nebenstellen": ", ".join(
                f"{e} ({labels[e]})" if labels.get(e) else e for e in self._offline()
            )
        }


class CallLogSensor(CoordinatorEntity[PbxCoordinator], SensorEntity):
    """Anrufliste: Zustand ist der letzte Anruf, die letzten Anrufe stehen im Attribut."""

    _attr_has_entity_name = True
    _attr_translation_key = "call_log"
    _attr_icon = "mdi:phone-log"
    _unrecorded_attributes = frozenset({"anrufe"})

    def __init__(self, coordinator: PbxCoordinator, entry: PbxConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_call_log"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def native_value(self) -> str:
        entries = self.coordinator.calllog.entries
        if not entries:
            return "Keine Anrufe"
        last = entries[0]
        who = self.coordinator.phonebook.name_for(last["nummer"]) or last["nummer"]
        return f"{last['richtung'].capitalize()}: {who}"

    @property
    def extra_state_attributes(self) -> dict[str, list]:
        book = self.coordinator.phonebook
        return {
            "anrufe": [
                {**e, "name": book.name_for(e["nummer"])}
                for e in self.coordinator.calllog.entries
            ]
        }


class PhonebookSensor(CoordinatorEntity[PbxCoordinator], SensorEntity):
    """Telefonbuch: Zustand ist die Zahl der Einträge, die Einträge stehen im Attribut."""

    _attr_has_entity_name = True
    _attr_translation_key = "phonebook"
    _attr_icon = "mdi:book-account"
    _unrecorded_attributes = frozenset({"eintraege"})

    def __init__(self, coordinator: PbxCoordinator, entry: PbxConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_phonebook"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def native_value(self) -> int:
        return len(self.coordinator.phonebook.entries)

    @property
    def extra_state_attributes(self) -> dict[str, list]:
        return {"eintraege": self.coordinator.phonebook.entries}


class VoicemailSensor(CoordinatorEntity[PbxCoordinator], SensorEntity):
    """Nachrichten: Zustand ist die Zahl der Nachrichten, die Liste steht im Attribut."""

    _attr_has_entity_name = True
    _attr_translation_key = "voicemail_messages"
    _attr_icon = "mdi:message-voice"
    _unrecorded_attributes = frozenset({"nachrichten"})

    def __init__(self, coordinator: PbxCoordinator, entry: PbxConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_voicemail_messages"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def native_value(self) -> int:
        return len(self.coordinator.voicemail.messages)

    @property
    def extra_state_attributes(self) -> dict[str, list]:
        book = self.coordinator.phonebook
        return {
            "nachrichten": [
                {**m, "name": book.name_for(m["nummer"]) or ""}
                for m in self.coordinator.voicemail.messages
            ]
        }


class BlocklistSensor(CoordinatorEntity[PbxCoordinator], SensorEntity):
    """Sperrliste: Zustand ist die Zahl der gesperrten Nummern, die Liste steht im Attribut."""

    _attr_has_entity_name = True
    _attr_translation_key = "blocklist"
    _attr_icon = "mdi:phone-cancel"
    _unrecorded_attributes = frozenset({"nummern"})

    def __init__(self, coordinator: PbxCoordinator, entry: PbxConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_blocklist"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def native_value(self) -> int:
        return len(self.coordinator.rules.blocked)

    @property
    def extra_state_attributes(self) -> dict[str, list]:
        book = self.coordinator.phonebook
        return {
            "nummern": [
                {"nummer": n, "name": book.name_for(n)} for n in self.coordinator.rules.blocked
            ]
        }


class ExtensionStatusSensor(CoordinatorEntity[PbxCoordinator], SensorEntity):
    """Status einer Nebenstelle: offline, frei oder im Gespräch."""

    _attr_has_entity_name = True
    _attr_translation_key = "extension_status"
    _attr_name = None  # Anzeigename = Name der Nebenstelle, z. B. "Nebenstelle 20"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [STATE_OFFLINE, STATE_IDLE, STATE_IN_CALL]
    _unrecorded_attributes = frozenset({"gespraech"})

    def __init__(
        self, coordinator: PbxCoordinator, entry: PbxConfigEntry, ext: str
    ) -> None:
        super().__init__(coordinator)
        self._ext = ext
        self._attr_unique_id = f"{entry.entry_id}_{ext}_status"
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
    def native_value(self) -> str:
        return self.coordinator.data["extensions"].get(self._ext, STATE_OFFLINE)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attributes: dict[str, Any] = {
            "nummer": self._ext,
            "bezeichnung": self.coordinator.labels.get(self._ext, ""),
        }
        if call := self.coordinator.live.for_extension(self._ext):
            attributes["gespraech"] = {
                **call,
                "name": self.coordinator.phonebook.name_for(call["nummer"]) or "",
            }
        return attributes
