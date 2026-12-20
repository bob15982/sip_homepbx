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
from .const import DOMAIN, SCAN_INTERVAL_SECONDS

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
            return {"connected": False, "version": None}
        version = (info.get("system") or {}).get("version") or info.get(
            "build", {}
        ).get("version")
        return {"connected": True, "version": version}
