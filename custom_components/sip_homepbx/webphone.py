"""Telefonieren im Dashboard: Zugangsdaten für die Karte und Weiterleitung zur Anlage.

Der Browser darf aus einer https-Seite nicht direkt mit der Anlage im Heimnetz sprechen.
Deshalb läuft die Signalisierung über Home Assistant (nur für angemeldete Benutzer).
Der Ton geht verschlüsselt direkt zwischen Browser und Anlage.
"""

from __future__ import annotations

import asyncio
import contextlib
from datetime import timedelta
import logging
from pathlib import Path
import re
import secrets
import time
from typing import TYPE_CHECKING, Any

import aiohttp
from aiohttp import WSMsgType, web
import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.http import HomeAssistantView
from homeassistant.components.http.auth import async_sign_path
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.network import NoURLAvailableError, get_url

from .api import AriError
from .const import DOMAIN, LATE_OPEN_VARIABLE

if TYPE_CHECKING:
    from .coordinator import PbxCoordinator

_LOGGER = logging.getLogger(__name__)
CARD_VERSION = "0.32.0"
FRONTEND = Path(__file__).parent / "frontend"
FRONTEND_FILES = ("sip-homepbx-card.js", "sip-homepbx-phone.js", "sip-homepbx-en.js", "jssip.min.js")
PROTOCOL = "sip"
MAX_MESSAGE = 65536


def external_url(hass: HomeAssistant) -> str | None:
    """Sichere Adresse, unter der Browser das Mikrofon freigeben."""
    try:
        return get_url(hass, allow_internal=False, allow_ip=False, require_ssl=True, prefer_external=True)
    except NoURLAvailableError:
        return None


class AnswerLinks:
    """Einmalige Links zum Annehmen. Sie gelten nur, solange der Anruf besteht."""

    def __init__(self) -> None:
        self._links: dict[str, tuple[str, dict[str, Any]]] = {}
        self._steps: dict[str, tuple[float, list[str]]] = {}
        self._answered: set[str] = set()

    def create(self, channel: str, call: dict[str, Any]) -> str:
        token = secrets.token_urlsafe(32)
        self._links[token] = (channel, {"name": call.get("name") or "", "number": call["number"]})
        self._steps[channel] = (time.monotonic(), [])
        return token

    def get(self, token: str) -> tuple[str, dict[str, Any]] | None:
        """(Kanal, Anrufer) zu einem gültigen Link."""
        for known, link in self._links.items():
            if secrets.compare_digest(known.encode(), token.encode()):
                return link
        return None

    def note(self, channel: str, step: str) -> None:
        """Merke, wie weit die Seite gekommen ist (für die Fehlersuche)."""
        if channel in self._steps and re.fullmatch(r"[a-z-]{2,20}", step):
            started, steps = self._steps[channel]
            if len(steps) < 25:
                steps.append(f"{step} {time.monotonic() - started:.1f}s")

    def answered(self, channel: str) -> None:
        self._answered.add(channel)

    def is_answered(self, channel: str) -> bool:
        return channel in self._answered

    def remove(self, channel: str) -> None:
        _started, steps = self._steps.pop(channel, (0, []))
        if steps:
            # Nur wenn das Annehmen nicht geklappt hat, im Protokoll von Home Assistant zeigen
            text = " ".join(steps)
            good = "ton " in text or ("abgelehnt " in text and "fehler " not in text) or (channel in self._answered and "annehmen " not in text)
            level = logging.DEBUG if good else logging.WARNING
            _LOGGER.log(level, "Seite zum Annehmen, Zeiten seit dem Klingeln: %s", ", ".join(steps))
        self._answered.discard(channel)
        self._links = {t: v for t, v in self._links.items() if v[0] != channel}


def answer_url(hass: HomeAssistant, call: dict[str, Any]) -> str | None:
    base = external_url(hass)
    if not base or not call.get("token"):
        return None
    return f"{base}/{DOMAIN}/annehmen?v={CARD_VERSION}#t={call['token']}"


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
    hass.http.register_view(AnswerPageView())
    hass.http.register_view(AnswerInfoView())


async def _async_web(coordinator: PbxCoordinator | None) -> tuple[str, str] | None:
    """Zugang der Dashboard-Nebenstelle, immer frisch von der Anlage."""
    if not coordinator or not coordinator.web:
        return None
    try:
        return await coordinator.async_read_web()
    except AriError:
        return None


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/webphone"})
@websocket_api.async_response
async def _ws_webphone(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Zugangsdaten der Dashboard-Nebenstelle (gelten bis zum nächsten Start der App)."""
    web_ext = await _async_web(_coordinator(hass))
    if not web_ext:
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


class AnswerPageView(HomeAssistantView):
    """Schlanke Seite zum Annehmen: lädt schneller als das ganze Dashboard."""

    url = f"/{DOMAIN}/annehmen"
    name = f"{DOMAIN}:answer"
    requires_auth = False

    async def get(self, request: web.Request) -> web.StreamResponse:
        return web.FileResponse(
            FRONTEND / "annehmen.html",
            headers={
                "Cache-Control": "no-cache",
                "Content-Type": "text/html; charset=utf-8",
                "Referrer-Policy": "no-referrer",
            },
        )


class AnswerInfoView(HomeAssistantView):
    """Zugangsdaten für die Seite zum Annehmen, nur mit gültigem Link."""

    url = f"/api/{DOMAIN}/answer"
    name = f"api:{DOMAIN}:answer"
    requires_auth = False

    async def post(self, request: web.Request) -> web.Response:
        hass: HomeAssistant = request.app["hass"]
        try:
            data = await request.json()
            token, step = data["token"], data.get("step")
        except (ValueError, KeyError, TypeError, AttributeError):
            return self.json({"available": False}, 400)
        links: AnswerLinks | None = hass.data.get(DOMAIN, {}).get("links")
        link = links.get(token) if links and isinstance(token, str) else None
        if link and isinstance(step, str):
            links.note(link[0], step)
            return self.json({"available": True, "answered": links.is_answered(link[0])})
        coordinator = _coordinator(hass)
        web_ext = await _async_web(coordinator) if link else None
        if link is None or not coordinator or not web_ext:
            return self.json({"available": False}, headers={"Cache-Control": "no-store"})
        # Der Anrufbeantworter wartet noch, weil gerade jemand annehmen will
        with contextlib.suppress(AriError):
            await coordinator.client.async_set_global(LATE_OPEN_VARIABLE, link[0])
        return self.json(
            {
                "available": True,
                "extension": web_ext[0],
                "password": web_ext[1],
                "version": CARD_VERSION,
                "call": link[1],
                "path": async_sign_path(
                    hass, SipProxyView.url, timedelta(seconds=60), use_content_user=True
                ),
            },
            headers={"Cache-Control": "no-store"},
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
