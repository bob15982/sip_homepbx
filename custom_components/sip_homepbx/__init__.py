"""SIP HomePBX: Haus-Telefonanlage für Home Assistant."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import AriClient
from .calls import CallTracker
from .const import EVENT_CALL, EVENTS_APP, PLATFORMS
from .coordinator import PbxCoordinator
from .notifier import async_notify_call
from .watcher import ExtensionWatcher

_LOGGER = logging.getLogger(__name__)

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

    def on_call(kind: str, call: dict[str, Any]) -> None:
        hass.bus.async_fire(EVENT_CALL, {"type": kind, **call})
        hass.async_create_task(async_notify_call(hass, entry, kind, call))

    watcher = ExtensionWatcher(hass, entry)
    entry.async_on_unload(
        coordinator.async_add_listener(lambda: watcher.update(coordinator.data))
    )

    tracker = CallTracker(on_call)
    entry.async_create_background_task(
        hass,
        client.async_listen_events(EVENTS_APP, tracker.handle),
        "sip_homepbx_events",
    )
    return True
