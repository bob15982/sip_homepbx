"""Telefonieren im Dashboard: Zugangsdaten für die Karte und Weiterleitung zur Anlage.

Der Browser darf aus einer https-Seite nicht direkt mit der Anlage im Heimnetz sprechen.
Deshalb läuft die Signalisierung über Home Assistant (nur für angemeldete Benutzer).
Der Ton geht verschlüsselt direkt zwischen Browser und Anlage.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

import aiohttp
from aiohttp import WSMsgType, web
import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.http import HomeAssistantView
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN

if TYPE_CHECKING:
    from .coordinator import PbxCoordinator

_LOGGER = logging.getLogger(__name__)
CARD_VERSION = "0.29.2"
FRONTEND = Path(__file__).parent / "frontend"
FRONTEND_FILES = ("sip-homepbx-card.js", "sip-homepbx-phone.js", "jssip.min.js")
PROTOCOL = "sip"
MAX_MESSAGE = 65536


def _coordinator(hass: HomeAssistant) -> PbxCoordinator | None:
    for entry in hass.config_entries.async_entries(DOMAIN):
        if coordinator := getattr(entry, "runtime_data", None):
            return coordinator
    return None


@callback
def async_register(hass: HomeAssistant) -> None:
    """Melde Befehl und Adresse einmalig an."""
    websocket_api.async_register_command(hass, _ws_webphone)
    hass.http.register_view(SipProxyView())
    hass.http.register_view(FrontendView())


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/webphone"})
@callback
def _ws_webphone(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Zugangsdaten der Dashboard-Nebenstelle (gelten bis zum nächsten Start der App)."""
    coordinator = _coordinator(hass)
    web_ext = coordinator.web if coordinator else None
    if not web_ext or not coordinator.data.get("connected"):
        connection.send_result(msg["id"], {"available": False})
        return
    connection.send_result(
        msg["id"],
        {"available": True, "extension": web_ext[0], "password": web_ext[1], "version": CARD_VERSION},
    )


class FrontendView(HomeAssistantView):
    """Dateien der Karte. Browser müssen jedes Mal nachfragen, damit Updates sofort ankommen."""

    url = f"/{DOMAIN}/{{name}}"
    name = f"{DOMAIN}:frontend"
    requires_auth = False

    async def get(self, request: web.Request, name: str) -> web.StreamResponse:
        if name not in FRONTEND_FILES:
            return web.Response(status=404)
        return web.FileResponse(
            FRONTEND / name,
            headers={"Cache-Control": "no-cache", "Content-Type": "text/javascript"},
        )


class SipProxyView(HomeAssistantView):
    """Reicht die SIP-Verbindung des Browsers an die Anlage weiter."""

    url = f"/api/{DOMAIN}/ws"
    name = f"api:{DOMAIN}:ws"
    requires_auth = True

    async def get(self, request: web.Request) -> web.StreamResponse:
        hass: HomeAssistant = request.app["hass"]
        coordinator = _coordinator(hass)
        if not coordinator or not coordinator.web:
            return web.Response(status=503)
        try:
            upstream = await async_get_clientsession(hass).ws_connect(
                coordinator.client.sip_ws_url,
                protocols=(PROTOCOL,),
                max_msg_size=MAX_MESSAGE,
                timeout=aiohttp.ClientWSTimeout(ws_close=5),
            )
        except (aiohttp.ClientError, TimeoutError) as err:
            _LOGGER.debug("Anlage nimmt keine Browser-Verbindung an: %s", err)
            return web.Response(status=502)

        browser = web.WebSocketResponse(
            protocols=(PROTOCOL,), heartbeat=30, max_msg_size=MAX_MESSAGE
        )

        async def close(_event: Event | None = None) -> None:
            await upstream.close()
            await browser.close()

        unsub = hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, close)
        tasks: list[asyncio.Task[None]] = []
        try:
            await browser.prepare(request)
            tasks = [
                asyncio.create_task(_pump(browser, upstream)),
                asyncio.create_task(_pump(upstream, browser)),
            ]
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            unsub()
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await close()
        return browser


async def _pump(source: Any, target: Any) -> None:
    """Leite Nachrichten weiter, bis eine Seite schließt."""
    async for message in source:
        if message.type is WSMsgType.TEXT:
            await target.send_str(message.data)
        elif message.type is WSMsgType.BINARY:
            await target.send_bytes(message.data)
        else:
            return
