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

    async def async_get_info(self) -> dict[str, Any]:
        """Hole die Systeminfos der Anlage (dient auch als Verbindungstest)."""
        try:
            async with self._session.get(
                f"{self._base}/asterisk/info",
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
