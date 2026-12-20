"""Zentrale Datenabfrage für SIP HomePBX."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .api import AriAuthError, AriClient, AriConnectionError
from .const import (
    DOMAIN,
    SCAN_INTERVAL_SECONDS,
    STATE_IDLE,
    STATE_IN_CALL,
    STATE_OFFLINE,
)

_LOGGER = logging.getLogger(__name__)


class PbxCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fragt die Anlage regelmäßig ab."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, client: AriClient
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=SCAN_INTERVAL_SECONDS),
        )
        self.client = client

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            info = await self.client.async_get_info()
        except AriAuthError as err:
            raise ConfigEntryAuthFailed from err
        except AriConnectionError:
            # Keine Ausnahme: "nicht erreichbar" ist ein gültiger Zustand.
            return {"connected": False, "version": None, "extensions": {}, "calls": 0}
        version = (info.get("system") or {}).get("version") or info.get(
            "build", {}
        ).get("version")
        try:
            endpoints = await self.client.async_get_endpoints()
            channels = await self.client.async_get_channels()
        except AriAuthError as err:
            raise ConfigEntryAuthFailed from err
        except AriConnectionError:
            return {"connected": False, "version": version, "extensions": {}, "calls": 0}
        extensions: dict[str, str] = {}
        for endpoint in endpoints:
            ext = endpoint["resource"]
            if endpoint.get("state") != "online":
                extensions[ext] = STATE_OFFLINE
            elif endpoint.get("channel_ids"):
                extensions[ext] = STATE_IN_CALL
            else:
                extensions[ext] = STATE_IDLE
        return {
            "connected": True,
            "version": version,
            "extensions": extensions,
            "calls": len(channels),
        }
