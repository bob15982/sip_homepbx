"""SIP HomePBX: Haus-Telefonanlage für Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import AriClient
from .const import PLATFORMS
from .coordinator import PbxCoordinator

type PbxConfigEntry = ConfigEntry[PbxCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: PbxConfigEntry) -> bool:
    """Richte die Integration aus einem Konfigurationseintrag ein."""
    client = AriClient(
        async_get_clientsession(hass),
        entry.data[CONF_HOST],
        entry.data[CONF_PORT],
        entry.data[CONF_USERNAME],
        entry.data[CONF_PASSWORD],
    )
    coordinator = PbxCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PbxConfigEntry) -> bool:
    """Entlade die Integration."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
