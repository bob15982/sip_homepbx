"""Zentrale Datenabfrage für SIP HomePBX."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .forward import ForwardSettings
from .api import AriAuthError, AriClient, AriConnectionError
from .const import (
    DOMAIN,
    FORWARD_VARIABLE,
    SCAN_INTERVAL_SECONDS,
    STATE_IDLE,
    STATE_IN_CALL,
    STATE_OFFLINE,
    TRUNK_PREFIX,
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
        self.forward = ForwardSettings(hass, entry.entry_id)

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            info = await self.client.async_get_info()
        except AriAuthError as err:
            raise ConfigEntryAuthFailed from err
        except AriConnectionError:
            # Keine Ausnahme: "nicht erreichbar" ist ein gültiger Zustand.
            return {"connected": False, "version": None, "extensions": {}, "trunks": {}, "calls": 0}
        version = (info.get("system") or {}).get("version") or info.get(
            "build", {}
        ).get("version")
        try:
            endpoints = await self.client.async_get_endpoints()
            channels = await self.client.async_get_channels()
        except AriAuthError as err:
            raise ConfigEntryAuthFailed from err
        except AriConnectionError:
            return {"connected": False, "version": version, "extensions": {}, "trunks": {}, "calls": 0}
        await self.async_sync_forward()
        extensions: dict[str, str] = {}
        trunks: dict[str, bool] = {}
        for endpoint in endpoints:
            ext = endpoint["resource"]
            if ext.startswith(TRUNK_PREFIX):
                trunks[ext.removeprefix(TRUNK_PREFIX)] = (
                    endpoint.get("state") == "online"
                )
                continue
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
            "trunks": trunks,
            "calls": len(channels),
        }

    async def async_sync_forward(self) -> None:
        """Bringe die Rufumleitung der Anlage auf den Stand in Home Assistant."""
        wanted = self.forward.wire_value()
        try:
            if await self.client.async_get_global(FORWARD_VARIABLE) != wanted:
                await self.client.async_set_global(FORWARD_VARIABLE, wanted)
        except AriAuthError:
            raise
        except AriConnectionError as err:
            _LOGGER.debug("Rufumleitung konnte nicht gemeldet werden: %s", err)
