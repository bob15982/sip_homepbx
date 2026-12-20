"""Zentrale Datenabfrage für SIP HomePBX."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .blocks import BLOCK_VARIABLES, BlockSettings
from .dial import DialSettings
from .forward import ForwardSettings
from .api import AriAuthError, AriClient, AriConnectionError
from .const import (
    DIAL_FAIL_VARIABLE,
    DIAL_LOCK_LIMIT,
    DIAL_VARIABLE,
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
        self.dial = DialSettings(hass, entry.entry_id)
        self.blocks = BlockSettings(hass, entry.entry_id)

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
        await self.async_sync_dial()
        await self.async_sync_blocks()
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

    async def async_sync_dial(self) -> None:
        """Bringe die Fernwahl der Anlage auf den Stand in Home Assistant."""
        wanted = self.dial.wire_value()
        try:
            raw = await self.client.async_get_global(DIAL_FAIL_VARIABLE)
            try:
                fails = int(raw or 0)
            except ValueError:
                fails = 0
            if raw is None or raw == "" or fails >= DIAL_LOCK_LIMIT:
                await self.client.async_set_global(DIAL_FAIL_VARIABLE, "0")
            if fails >= DIAL_LOCK_LIMIT and self.dial.enabled:
                # Zu viele falsche PINs: Fernwahl ausschalten und Bescheid geben
                self.dial.enabled = False
                await self.dial.async_save()
                wanted = "0"
                persistent_notification.async_create(
                    self.hass,
                    "Die Fernwahl wurde ausgeschaltet, weil mehrfach eine falsche PIN "
                    "eingegeben wurde. Bitte ändere die PIN und schalte sie wieder ein.",
                    title="SIP HomePBX",
                    notification_id=f"{DOMAIN}_dial_locked",
                )
            if await self.client.async_get_global(DIAL_VARIABLE) != wanted:
                await self.client.async_set_global(DIAL_VARIABLE, wanted)
        except AriAuthError:
            raise
        except AriConnectionError as err:
            _LOGGER.debug("Fernwahl konnte nicht gemeldet werden: %s", err)

    async def async_sync_blocks(self) -> None:
        """Bringe die Sperren der Anlage auf den Stand in Home Assistant."""
        try:
            for key, variable in BLOCK_VARIABLES.items():
                wanted = self.blocks.wire_value(key)
                if await self.client.async_get_global(variable) != wanted:
                    await self.client.async_set_global(variable, wanted)
        except AriAuthError:
            raise
        except AriConnectionError as err:
            _LOGGER.debug("Sperren konnten nicht gemeldet werden: %s", err)
