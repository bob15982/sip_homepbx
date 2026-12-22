"""Bild: QR-Code zur Handy-Einrichtung."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import PbxConfigEntry
from .const import DOMAIN
from .provision import ProvisionStore, qr_svg

BLANK = (
    b'<svg xmlns="http://www.w3.org/2000/svg" width="240" height="240" viewBox="0 0 240 240">'
    b'<rect width="240" height="240" fill="#ffffff"/>'
    b'<text x="120" y="115" text-anchor="middle" font-family="sans-serif" font-size="16" fill="#555">'
    b'Kein QR-Code aktiv</text>'
    b'<text x="120" y="140" text-anchor="middle" font-family="sans-serif" font-size="13" fill="#555">'
    b'Knopf "Handy einrichten" dr\xc3\xbccken</text></svg>'
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PbxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([SetupQrImage(hass, entry)])


class SetupQrImage(ImageEntity):
    """Zeigt den QR-Code, solange der Einrichtungs-Link gültig ist (10 Minuten)."""

    _attr_has_entity_name = True
    _attr_translation_key = "setup_qr"
    _attr_content_type = "image/svg+xml"
    _attr_icon = "mdi:qrcode"

    def __init__(self, hass: HomeAssistant, entry: PbxConfigEntry) -> None:
        super().__init__(hass)
        self._store: ProvisionStore = hass.data[DOMAIN]["provision"]
        self._attr_unique_id = f"{entry.entry_id}_setup_qr"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})
        self._attr_image_last_updated = dt_util.utcnow()
        self._unsub_timer = None

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._store.add_listener(self._changed))

    @callback
    def _changed(self) -> None:
        self._attr_image_last_updated = dt_util.utcnow()
        if self._unsub_timer:
            self._unsub_timer()
            self._unsub_timer = None
        if self._store.active:
            from homeassistant.helpers.event import async_track_point_in_utc_time  # noqa: PLC0415

            @callback
            def _expire(_now: datetime) -> None:
                self._unsub_timer = None
                self._store.clear()

            self._unsub_timer = async_track_point_in_utc_time(
                self.hass, _expire, dt_util.utc_from_timestamp(self._store.expires)
            )
        self.async_write_ha_state()

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        ext = self._store.ext if self._store.active else None
        return {"nebenstelle": ext}

    async def async_image(self) -> bytes | None:
        if self._store.active and self._store.url:
            return await self.hass.async_add_executor_job(qr_svg, self._store.url)
        return BLANK

    async def async_will_remove_from_hass(self) -> None:
        if self._unsub_timer:
            self._unsub_timer()
