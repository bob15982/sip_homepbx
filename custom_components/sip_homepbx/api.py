"""Schlanker Client für die Asterisk REST Interface (ARI)."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
import json
import logging
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

RECONNECT_MIN_SECONDS = 1
RECONNECT_MAX_SECONDS = 30


class AriError(Exception):
    """Basisfehler des ARI-Clients."""


class AriConnectionError(AriError):
    """Die Anlage ist nicht erreichbar."""


class AriAuthError(AriError):
    """Benutzername oder Passwort sind falsch."""


class AriClient:
    """Spricht mit der ARI einer Asterisk-Anlage."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        port: int,
        username: str,
        password: str,
    ) -> None:
        self._session = session
        self._base = f"http://{host}:{port}/ari"
        self.sip_ws_url = f"http://{host}:{port}/ws"
        self._auth = aiohttp.BasicAuth(username, password)

    async def _get(self, path: str) -> Any:
        try:
            async with self._session.get(
                f"{self._base}{path}",
                auth=self._auth,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as response:
                if response.status in (401, 403):
                    raise AriAuthError
                if response.status != 200:
                    raise AriConnectionError(f"HTTP {response.status}")
                return await response.json()
        except AriError:
            raise
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise AriConnectionError(str(err)) from err

    async def async_get_global(self, name: str) -> str | None:
        """Lies eine globale Variable der Anlage (None, wenn nicht gesetzt)."""
        try:
            async with self._session.get(
                f"{self._base}/asterisk/variable",
                params={"variable": name},
                auth=self._auth,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as response:
                if response.status in (401, 403):
                    raise AriAuthError
                if response.status != 200:
                    return None
                data = await response.json()
                return data.get("value")
        except AriError:
            raise
        except (aiohttp.ClientError, TimeoutError) as err:
            raise AriConnectionError(str(err)) from err

    async def async_set_global(self, name: str, value: str) -> None:
        """Setze eine globale Variable der Anlage."""
        try:
            async with self._session.post(
                f"{self._base}/asterisk/variable",
                params={"variable": name, "value": value},
                auth=self._auth,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as response:
                if response.status in (401, 403):
                    raise AriAuthError
                if response.status >= 300:
                    raise AriConnectionError(f"HTTP {response.status}")
        except AriError:
            raise
        except (aiohttp.ClientError, TimeoutError) as err:
            raise AriConnectionError(str(err)) from err

    async def async_originate(
        self,
        endpoint: str,
        context: str,
        extension: str,
        variables: dict[str, str] | None = None,
        caller_id: str | None = None,
        timeout: int = 30,
    ) -> None:
        """Lass eine Nebenstelle klingeln und führe nach dem Abnehmen den Wählplan aus."""
        params: dict[str, Any] = {
            "endpoint": endpoint,
            "context": context,
            "extension": extension,
            "priority": 1,
            "timeout": timeout,
        }
        if caller_id:
            params["callerId"] = caller_id
        try:
            async with self._session.post(
                f"{self._base}/channels",
                params=params,
                json={"variables": variables or {}},
                auth=self._auth,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as response:
                if response.status in (401, 403):
                    raise AriAuthError
                if response.status >= 300:
                    raise AriConnectionError(f"HTTP {response.status}")
        except AriError:
            raise
        except (aiohttp.ClientError, TimeoutError) as err:
            raise AriConnectionError(str(err)) from err

    async def async_hangup(self, channel_id: str) -> None:
        """Lege einen Gesprächskanal auf."""
        try:
            async with self._session.delete(
                f"{self._base}/channels/{channel_id}",
                auth=self._auth,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as response:
                if response.status in (401, 403):
                    raise AriAuthError
                if response.status >= 300 and response.status != 404:
                    raise AriConnectionError(f"HTTP {response.status}")
        except AriError:
            raise
        except (aiohttp.ClientError, TimeoutError) as err:
            raise AriConnectionError(str(err)) from err

    async def async_get_info(self) -> dict[str, Any]:
        """Hole die Systeminfos der Anlage (dient auch als Verbindungstest)."""
        return await self._get("/asterisk/info")

    async def async_get_endpoints(self) -> list[dict[str, Any]]:
        """Hole alle Nebenstellen (PJSIP-Endpunkte)."""
        data = await self._get("/endpoints")
        return [e for e in data if e.get("technology") == "PJSIP"]

    async def async_get_channels(self) -> list[dict[str, Any]]:
        """Hole alle aktuell aktiven Gesprächskanäle."""
        return await self._get("/channels")

    async def async_listen_events(
        self,
        app: str,
        handler: Callable[[dict[str, Any]], None],
        on_connect: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        """Höre dauerhaft auf die Ereignisse der Anlage (Websocket, mit Wiederverbindung).

        Ereignisse während einer Unterbrechung sind verloren. on_connect gleicht
        deshalb nach jedem Verbinden den Stand mit der Anlage ab.
        """
        delay = RECONNECT_MIN_SECONDS
        while True:
            try:
                async with self._session.ws_connect(
                    f"{self._base}/events",
                    params={"app": app, "subscribeAll": "true"},
                    auth=self._auth,
                    heartbeat=30,
                ) as ws:
                    _LOGGER.debug("Ereignisverbindung zur Anlage steht")
                    delay = RECONNECT_MIN_SECONDS
                    if on_connect:
                        try:
                            await on_connect()
                        except AriError as err:
                            _LOGGER.debug("Abgleich nach dem Verbinden nicht möglich: %s", err)
                    async for msg in ws:
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            try:
                                handler(json.loads(msg.data))
                            except Exception:  # noqa: BLE001
                                _LOGGER.exception("Fehler bei der Verarbeitung eines Ereignisses")
                        elif msg.type in (
                            aiohttp.WSMsgType.CLOSED,
                            aiohttp.WSMsgType.ERROR,
                        ):
                            break
            except asyncio.CancelledError:
                raise
            except (aiohttp.ClientError, TimeoutError, OSError) as err:
                _LOGGER.debug("Ereignisverbindung unterbrochen: %s", err)
            except Exception:
                # Sonst wäre die Verbindung bis zum nächsten Neustart weg
                _LOGGER.exception("Unerwarteter Fehler in der Ereignisverbindung")
            await asyncio.sleep(delay)
            delay = min(delay * 2, RECONNECT_MAX_SECONDS)
