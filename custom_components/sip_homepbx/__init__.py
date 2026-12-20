"""SIP HomePBX: Haus-Telefonanlage für Home Assistant."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import AriClient
from .calls import CallTracker
from .const import (
    CONF_NOTIFY_SERVICE,
    EVENT_CALL,
    EVENTS_APP,
    NOTIFY_TAG,
    PLATFORMS,
)
from .coordinator import PbxCoordinator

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
        service = entry.options.get(CONF_NOTIFY_SERVICE)
        if service:
            hass.async_create_task(_async_notify(hass, service, kind, call))

    tracker = CallTracker(on_call)
    entry.async_create_background_task(
        hass,
        client.async_listen_events(EVENTS_APP, tracker.handle),
        "sip_homepbx_events",
    )
    return True


async def _async_notify(
    hass: HomeAssistant, service: str, kind: str, call: dict[str, Any]
) -> None:
    """Schicke eine Meldung zu einem Anruf an den gewählten Benachrichtigungsdienst."""
    who = call["number"]
    if call.get("name"):
        who = f"{call['name']} ({who})"
    mobile = service.startswith("mobile_app_")
    if kind == "answered":
        if not mobile:
            return
        payload: dict[str, Any] = {
            "message": "clear_notification",
            "data": {"tag": NOTIFY_TAG},
        }
    elif kind in ("incoming", "missed"):
        payload = {
            "title": "Eingehender Anruf" if kind == "incoming" else "Verpasster Anruf",
            "message": who,
        }
        if mobile:
            payload["data"] = {
                "tag": NOTIFY_TAG,
                "channel": "Anrufe",
                "importance": "high",
                "ttl": 0,
                "priority": "high",
            }
    else:
        return
    try:
        await hass.services.async_call("notify", service, payload)
    except HomeAssistantError as err:
        _LOGGER.warning("Meldung über notify.%s fehlgeschlagen: %s", service, err)


async def async_unload_entry(hass: HomeAssistant, entry: PbxConfigEntry) -> bool:
    """Entlade die Integration."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
