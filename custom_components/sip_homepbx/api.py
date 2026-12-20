"""Schlanker Client für die Asterisk REST Interface (ARI)."""

from __future__ import annotations

from typing import Any

import aiohttp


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
