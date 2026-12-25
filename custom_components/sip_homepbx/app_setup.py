"""Anschlüsse in der App SIP HomePBX einrichten (über den Supervisor)."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
import functools
import logging
import secrets
from typing import Any

from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

APP_NAME = "SIP HomePBX (Asterisk)"


# Lesen, ändern, schreiben: nie zwei Änderungen gleichzeitig, sonst geht eine verloren
_SAVE_LOCK = asyncio.Lock()


def _one_at_a_time[**P, T](func: Callable[P, Awaitable[T]]) -> Callable[P, Awaitable[T]]:
    @functools.wraps(func)
    async def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
        async with _SAVE_LOCK:
            return await func(*args, **kwargs)

    return wrapper


class AppSetupError(Exception):
    """Die App ist nicht erreichbar oder lässt sich nicht einstellen."""


async def _manager(hass: HomeAssistant):
    """Liefere den AddonManager der App oder wirf AppSetupError."""
    if "hassio" not in hass.config.components:
        raise AppSetupError("no_supervisor")
    try:
        from homeassistant.components.hassio import AddonManager  # noqa: PLC0415
        from homeassistant.components.hassio.handler import (  # noqa: PLC0415
            get_supervisor_client,
        )
    except ImportError as err:
        raise AppSetupError("no_supervisor") from err
    try:
        apps = await get_supervisor_client(hass).addons.list()
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("App-Liste nicht lesbar: %s", err)
        raise AppSetupError("app_unreachable") from err
    slug = next(
        (
            a.slug
            for a in apps
            if a.slug == "sip_homepbx" or a.slug.endswith("_sip_homepbx")
        ),
        None,
    )
    if slug is None:
        raise AppSetupError("app_missing")
    return AddonManager(hass, _LOGGER, APP_NAME, slug)


async def async_get_trunks(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Lies die Anschlüsse der App (ohne Passwörter)."""
    manager = await _manager(hass)
    try:
        info = await manager.async_get_addon_info()
    except Exception as err:  # noqa: BLE001
        raise AppSetupError("app_unreachable") from err
    trunks = (info.options or {}).get("trunks") or []
    return [{k: v for k, v in t.items() if k != "password"} for t in trunks]


@_one_at_a_time
async def async_save_trunk(hass: HomeAssistant, trunk: dict[str, Any]) -> None:
    """Lege einen Anschluss an oder ändere ihn, dann die App neu starten.

    Bleibt das Passwort leer, bleibt das bisherige erhalten.
    """
    manager = await _manager(hass)
    try:
        info = await manager.async_get_addon_info()
        options = dict(info.options or {})
        trunks = [dict(t) for t in options.get("trunks") or []]
        old = next((t for t in trunks if t.get("name") == trunk["name"]), None)
        new = {k: v for k, v in trunk.items() if v not in (None, "")}
        if "password" not in new:
            if old is None or not old.get("password"):
                raise AppSetupError("password_missing")
            new["password"] = old["password"]
        if old is None:
            trunks.append(new)
        else:
            trunks[trunks.index(old)] = new
        options["trunks"] = trunks
        await manager.async_set_addon_options(options)
        await manager.async_restart_addon()
    except AppSetupError:
        raise
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("Anschluss konnte nicht gespeichert werden: %s", err)
        raise AppSetupError("save_failed") from err


@_one_at_a_time
async def async_remove_trunk(hass: HomeAssistant, name: str) -> None:
    """Entferne einen Anschluss aus der App und starte sie neu."""
    manager = await _manager(hass)
    try:
        info = await manager.async_get_addon_info()
        options = dict(info.options or {})
        options["trunks"] = [
            t for t in options.get("trunks") or [] if t.get("name") != name
        ]
        await manager.async_set_addon_options(options)
        await manager.async_restart_addon()
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("Anschluss konnte nicht entfernt werden: %s", err)
        raise AppSetupError("save_failed") from err


async def async_get_extensions(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Lies die Nebenstellen der App (ohne Passwörter)."""
    manager = await _manager(hass)
    try:
        info = await manager.async_get_addon_info()
    except Exception as err:  # noqa: BLE001
        raise AppSetupError("app_unreachable") from err
    exts = (info.options or {}).get("extensions") or []
    return [{k: v for k, v in e.items() if k != "password"} for e in exts]


@_one_at_a_time
async def async_save_extension(
    hass: HomeAssistant, ext: dict[str, Any], create_only: bool = False
) -> None:
    """Lege eine Nebenstelle an oder ändere sie, dann die App neu starten.

    Bleibt das Passwort leer, bleibt das bisherige erhalten. Gibt es keines,
    wird eines erzeugt. Mit create_only wird keine vorhandene überschrieben.
    """
    manager = await _manager(hass)
    try:
        info = await manager.async_get_addon_info()
        options = dict(info.options or {})
        exts = [dict(e) for e in options.get("extensions") or []]
        old = next((e for e in exts if e.get("name") == ext["name"]), None)
        if create_only and old is not None:
            raise AppSetupError("extension_exists")
        new = {k: v for k, v in ext.items() if v not in (None, "")}
        if "password" not in new and old is not None and old.get("password"):
            new["password"] = old["password"]
        if old is None:
            # Ohne Passwort eines erzeugen, sonst gäbe es keinen QR-Code
            new.setdefault("password", secrets.token_urlsafe(16))
            exts.append(new)
        else:
            exts[exts.index(old)] = new
        options["extensions"] = exts
        await manager.async_set_addon_options(options)
        await manager.async_restart_addon()
    except AppSetupError:
        raise
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("Nebenstelle konnte nicht gespeichert werden: %s", err)
        raise AppSetupError("save_failed") from err


@_one_at_a_time
async def async_add_person_extensions(
    hass: HomeAssistant, names: list[str]
) -> list[tuple[str, str]]:
    """Lege für mehrere Personen je eine Nebenstelle an (nur ein Neustart der App).

    Vergeben werden die nächsten freien Zehnernummern. Wer schon eine Nebenstelle
    mit seinem Namen hat, wird übersprungen.
    """
    manager = await _manager(hass)
    try:
        info = await manager.async_get_addon_info()
        options = dict(info.options or {})
        exts = [dict(e) for e in options.get("extensions") or []]
        used = {str(e.get("name")) for e in exts}
        labels = {str(e.get("label") or "").casefold() for e in exts}
        free = (str(n) for n in (*range(10, 100, 10), *range(11, 100), *range(200, 1000)))
        created: list[tuple[str, str]] = []
        for name in names:
            if name.casefold() in labels:
                continue
            number = next(n for n in free if n not in used)
            used.add(number)
            labels.add(name.casefold())
            exts.append(
                {"name": number, "label": name, "password": secrets.token_urlsafe(16)}
            )
            created.append((number, name))
        if created:
            options["extensions"] = exts
            await manager.async_set_addon_options(options)
            await manager.async_restart_addon()
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("Nebenstellen konnten nicht gespeichert werden: %s", err)
        raise AppSetupError("save_failed") from err
    return created


@_one_at_a_time
async def async_remove_extension(hass: HomeAssistant, name: str) -> None:
    """Entferne eine Nebenstelle aus der App und starte sie neu."""
    manager = await _manager(hass)
    try:
        info = await manager.async_get_addon_info()
        options = dict(info.options or {})
        options["extensions"] = [
            e for e in options.get("extensions") or [] if e.get("name") != name
        ]
        await manager.async_set_addon_options(options)
        await manager.async_restart_addon()
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("Nebenstelle konnte nicht entfernt werden: %s", err)
        raise AppSetupError("save_failed") from err


@_one_at_a_time
async def async_renew_ari_password(hass: HomeAssistant) -> str:
    """Erzeuge ein neues Passwort für die interne Schnittstelle und starte die App neu."""
    manager = await _manager(hass)
    password = secrets.token_hex(24)
    try:
        info = await manager.async_get_addon_info()
        options = {**(info.options or {}), "ari_password": password}
        await manager.async_set_addon_options(options)
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("Internes Passwort konnte nicht gespeichert werden: %s", type(err).__name__)
        raise AppSetupError("save_failed") from err
    try:
        await manager.async_restart_addon()
    except Exception as err:  # noqa: BLE001
        # Das neue Passwort ist gespeichert und gilt ab dem nächsten Start der App
        _LOGGER.warning("App konnte nicht neu gestartet werden: %s", type(err).__name__)
    return password


async def async_get_debug(hass: HomeAssistant) -> bool:
    """Lies, ob das SIP-Protokoll der App an ist."""
    manager = await _manager(hass)
    try:
        info = await manager.async_get_addon_info()
    except Exception as err:  # noqa: BLE001
        raise AppSetupError("app_unreachable") from err
    return bool((info.options or {}).get("sip_debug"))


@_one_at_a_time
async def async_set_debug(hass: HomeAssistant, enabled: bool) -> None:
    """Schalte das SIP-Protokoll der App um und starte sie neu."""
    manager = await _manager(hass)
    try:
        info = await manager.async_get_addon_info()
        options = dict(info.options or {})
        if bool(options.get("sip_debug")) == enabled:
            return
        options["sip_debug"] = enabled
        await manager.async_set_addon_options(options)
        await manager.async_restart_addon()
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("SIP-Protokoll konnte nicht umgestellt werden: %s", err)
        raise AppSetupError("save_failed") from err


async def async_get_extension_login(hass: HomeAssistant, name: str) -> dict[str, Any]:
    """Lies Zugangsdaten einer Nebenstelle für die Handy-Einrichtung (nur im Speicher nutzen)."""
    manager = await _manager(hass)
    try:
        info = await manager.async_get_addon_info()
    except Exception as err:  # noqa: BLE001
        raise AppSetupError("app_unreachable") from err
    options = info.options or {}
    ext = next(
        (e for e in options.get("extensions") or [] if str(e.get("name")) == name),
        None,
    )
    if ext is None:
        raise AppSetupError("extension_missing")
    if not ext.get("password"):
        raise AppSetupError("extension_password_missing")
    return {
        "name": str(ext["name"]),
        "label": str(ext.get("label") or ""),
        "password": str(ext["password"]),
        "sip_port": int(options.get("sip_port") or 5060),
    }
