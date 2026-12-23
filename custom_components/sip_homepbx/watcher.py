"""Überwacht die Nebenstellen und meldet, wenn eine länger abgemeldet ist."""

from __future__ import annotations

import time
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import (
    CONF_NOTIFY_OFFLINE,
    EVENT_EXTENSION,
    OFFLINE_AFTER_SECONDS,
    RESTART_GRACE_SECONDS,
    STATE_OFFLINE,
)
from .notifier import async_notify_text


class ExtensionWatcher:
    """Merkt sich, seit wann eine Nebenstelle offline ist, und meldet es einmal."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self._hass = hass
        self._entry = entry
        self._offline_since: dict[str, float] = {}
        self._reported: set[str] = set()
        self._seen: set[str] = set()
        self._started: str | None = None
        self._quiet_until = 0.0

    def update(self, data: dict[str, Any]) -> None:
        """Wird bei jeder neuen Abfrage der Anlage aufgerufen."""
        if not data.get("connected"):
            return  # Anlage selbst nicht erreichbar: keine falschen Meldungen
        now = time.monotonic()
        started = data.get("started")
        if self._started is not None and started != self._started:
            # Anlage neu gestartet: Die Telefone melden sich gleich von selbst wieder an
            self._quiet_until = now + RESTART_GRACE_SECONDS
            self._offline_since.clear()
        self._started = started
        extensions: dict[str, str] = data.get("extensions", {})
        for ext, state in extensions.items():
            if state == STATE_OFFLINE:
                if ext not in self._seen or now < self._quiet_until:
                    continue  # seit dem Start nie angemeldet, oder Anlage gerade neu gestartet
                since = self._offline_since.setdefault(ext, now)
                if ext not in self._reported and now - since >= OFFLINE_AFTER_SECONDS:
                    self._reported.add(ext)
                    self._send(ext, offline=True)
            else:
                self._seen.add(ext)
                self._offline_since.pop(ext, None)
                if ext in self._reported:
                    self._reported.discard(ext)
                    self._send(ext, offline=False)

    def _send(self, ext: str, offline: bool) -> None:
        self._hass.bus.async_fire(
            EVENT_EXTENSION,
            {"type": "offline" if offline else "online", "extension": ext},
        )
        if not self._entry.options.get(CONF_NOTIFY_OFFLINE, True):
            return
        tag = f"sip_homepbx_offline_{ext}"
        if offline:
            self._hass.async_create_task(
                async_notify_text(
                    self._hass,
                    self._entry,
                    "Telefon nicht erreichbar",
                    f"Nebenstelle {ext} ist abgemeldet. Anrufe kommen dort nicht an.",
                    tag,
                )
            )
        else:
            self._hass.async_create_task(
                async_notify_text(
                    self._hass, self._entry, "", "", tag, clear=True
                )
            )
