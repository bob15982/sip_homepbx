"""Handy-Einrichtung per QR-Code (Linphone, Fernkonfiguration)."""

from __future__ import annotations

import io
import secrets
import time
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse
from xml.sax.saxutils import escape

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant
from homeassistant.helpers.network import NoURLAvailableError, get_url

from .app_setup import AppSetupError, async_get_extension_login
from .const import DOMAIN

VALID_SECONDS = 600
MAX_FETCHES = 3
VIEW_PATH = "/api/sip_homepbx/provision"


class ProvisionStore:
    """Merkt sich den gerade gültigen Einrichtungs-Link (einer zugleich)."""

    def __init__(self) -> None:
        self.token: str | None = None
        self.ext: str | None = None
        self.expires = 0.0
        self.fetches = 0
        self.url: str | None = None
        self._listeners: list[Callable[[], None]] = []

    def add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    def _notify(self) -> None:
        for cb in list(self._listeners):
            cb()

    @property
    def active(self) -> bool:
        return bool(self.token) and time.time() < self.expires

    def create(self, ext: str, base_url: str) -> str:
        self.token = secrets.token_urlsafe(24)
        self.ext = ext
        self.expires = time.time() + VALID_SECONDS
        self.fetches = 0
        self.url = f"{base_url}{VIEW_PATH}/{self.token}"
        self._notify()
        return self.url

    def clear(self) -> None:
        self.token = self.ext = self.url = None
        self.expires = 0.0
        self._notify()

    def use(self, token: str) -> str | None:
        """Liefere die Nebenstelle zum Token oder None (ungültig, abgelaufen, zu oft)."""
        if (
            not self.active
            or not self.token
            or not secrets.compare_digest(token, self.token)
            or self.fetches >= MAX_FETCHES
        ):
            return None
        self.fetches += 1
        return self.ext


def internal_base_url(hass: HomeAssistant) -> str:
    """Adresse von Home Assistant im Heimnetz (für den QR-Code)."""
    try:
        return get_url(hass, allow_external=False, allow_cloud=False, prefer_external=False)
    except NoURLAvailableError as err:
        raise AppSetupError("no_internal_url") from err


def build_xml(login: dict[str, Any], host: str) -> str:
    """Linphone-Konfiguration mit einem Konto für die Nebenstelle."""
    num = escape(login["name"])
    label = login["label"]
    display = escape(f"{label} ({login['name']})" if label else f"Nebenstelle {login['name']}")
    domain = escape(host)
    proxy = escape(f"sip:{host}:{login['sip_port']};transport=udp")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<config xmlns="http://www.linphone.org/xsds/lpconfig.xsd">\n'
        '  <section name="proxy_0">\n'
        f'    <entry name="reg_proxy" overwrite="true">{proxy}</entry>\n'
        f'    <entry name="reg_route" overwrite="true">{proxy}</entry>\n'
        f'    <entry name="reg_identity" overwrite="true">&quot;{display}&quot; &lt;sip:{num}@{domain}&gt;</entry>\n'
        '    <entry name="reg_expires" overwrite="true">300</entry>\n'
        '    <entry name="reg_sendregister" overwrite="true">1</entry>\n'
        '    <entry name="publish" overwrite="true">0</entry>\n'
        '  </section>\n'
        '  <section name="auth_info_0">\n'
        f'    <entry name="username" overwrite="true">{num}</entry>\n'
        f'    <entry name="userid" overwrite="true">{num}</entry>\n'
        f'    <entry name="passwd" overwrite="true">{escape(login["password"])}</entry>\n'
        f'    <entry name="domain" overwrite="true">{domain}</entry>\n'
        '  </section>\n'
        '</config>\n'
    )


def qr_svg(text: str) -> bytes:
    """QR-Code als SVG."""
    import segno  # noqa: PLC0415

    out = io.BytesIO()
    segno.make(text, error="m").save(
        out, kind="svg", scale=8, border=2, dark="#000000", light="#ffffff"
    )
    return out.getvalue()


class ProvisionView(HomeAssistantView):
    """Liefert die Linphone-Konfiguration zu einem gültigen Einrichtungs-Link."""

    url = VIEW_PATH + "/{token}"
    name = "api:sip_homepbx:provision"
    requires_auth = False

    async def get(self, request: web.Request, token: str) -> web.Response:
        hass: HomeAssistant = request.app["hass"]
        store: ProvisionStore | None = hass.data.get(DOMAIN, {}).get("provision")
        ext = store.use(token) if store else None
        if ext is None:
            return web.Response(status=404, text="Link ungültig oder abgelaufen")
        try:
            login = await async_get_extension_login(hass, ext)
            host = urlparse(internal_base_url(hass)).hostname or ""
        except AppSetupError:
            return web.Response(status=404, text="Nebenstelle nicht verfügbar")
        return web.Response(
            body=build_xml(login, host),
            content_type="application/xml",
            headers={"Cache-Control": "no-store"},
        )
