"""Aufräumen, nachdem eine Nebenstelle in der App gelöscht wurde."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN


async def async_forget_extension(
    hass: HomeAssistant, entry: ConfigEntry, ext: str, remove_device: bool = True
) -> None:
    """Vergiss QR-Code, "Nicht stören" und Gerät einer Nebenstelle und lade neu.

    Das Neuladen sorgt dafür, dass eine später mit gleicher Nummer angelegte
    Nebenstelle ihre Entitäten wieder bekommt.
    """
    store = hass.data[DOMAIN]["provision"]
    if store.ext == ext:
        store.clear()
    coordinator = getattr(entry, "runtime_data", None)
    if coordinator and ext in coordinator.rules.dnd:
        coordinator.rules.set_dnd(ext, False)
    if remove_device:
        devices = dr.async_get(hass)
        for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
            if (DOMAIN, f"{entry.entry_id}_{ext}") in device.identifiers:
                devices.async_remove_device(device.id)
    hass.config_entries.async_schedule_reload(entry.entry_id)
