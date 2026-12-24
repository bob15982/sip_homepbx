"""Meldung auf den Handys wiederholen, solange es wirklich klingelt."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import timedelta
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later, async_track_time_interval

REPEAT_SECONDS = 8
# Sicherheitsnetz, falls das Ende eines Anrufs nie gemeldet wird
MAX_SECONDS = 150
# Zwischen zwei Klingelrunden (Seite zum Annehmen) vergeht nur ein Moment
HUSH_SECONDS = 1

Notify = Callable[[str, dict[str, Any], bool], Awaitable[None]]


class RingRepeater:
    """Ein Anruf klingelt, verstummt (zum Beispiel am Anrufbeantworter) oder endet."""

    def __init__(self, hass: HomeAssistant, notify: Notify) -> None:
        self._hass = hass
        self._notify = notify
        self._calls: dict[str, dict[str, Any]] = {}
        self._repeat: dict[str, CALLBACK_TYPE] = {}
        self._limit: dict[str, CALLBACK_TYPE] = {}
        self._hush: dict[str, CALLBACK_TYPE] = {}

    @callback
    def start(self, channel: str, call: dict[str, Any]) -> None:
        self.stop(channel)
        self._calls[channel] = call
        self._limit[channel] = async_call_later(
            self._hass, MAX_SECONDS, callback(lambda _now: self.stop(channel))
        )
        self._start_repeat(channel)

    @callback
    def _start_repeat(self, channel: str) -> None:
        async def again(_now: Any) -> None:
            if call := self._calls.get(channel):
                await self._notify("incoming", call, True)

        self._repeat[channel] = async_track_time_interval(
            self._hass, again, timedelta(seconds=REPEAT_SECONDS)
        )

    @callback
    def silent(self, channel: str) -> None:
        """Es klingelt nirgends mehr, der Anruf besteht aber noch."""
        if channel not in self._calls or channel in self._hush:
            return

        @callback
        def hush(_now: Any) -> None:
            self._hush.pop(channel, None)
            if stop := self._repeat.pop(channel, None):
                stop()
            if call := self._calls.get(channel):
                self._hass.async_create_task(self._notify("answered", call, True))

        self._hush[channel] = async_call_later(self._hass, HUSH_SECONDS, hush)

    @callback
    def ringing(self, channel: str) -> None:
        """Es klingelt wieder."""
        if stop := self._hush.pop(channel, None):
            stop()
        if channel in self._calls and channel not in self._repeat:
            self._start_repeat(channel)

    @callback
    def stop(self, channel: str) -> None:
        self._calls.pop(channel, None)
        for timers in (self._repeat, self._limit, self._hush):
            if stop := timers.pop(channel, None):
                stop()

    @callback
    def stop_all(self) -> None:
        for channel in list(self._calls):
            self.stop(channel)
