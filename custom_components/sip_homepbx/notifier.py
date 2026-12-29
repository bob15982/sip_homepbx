"""Meldungen bei Anrufen: Handys, Alexa und andere Geräte, Lautsprecher mit Ansage."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .const import (
    CONF_NOTIFY_ENTITIES,
    CONF_NOTIFY_LINK,
    CONF_NOTIFY_SERVICE,
    CONF_NOTIFY_SERVICES,
    CONF_SPEAKERS,
    CONF_TTS_ENTITY,
    NOTIFY_TAG,
)
from .voicemail import tts_language
from .webphone import answer_url

_LOGGER = logging.getLogger(__name__)


def notify_services(entry: ConfigEntry) -> list[str]:
    """Gewählte Benachrichtigungsdienste (kennt auch die alte Einzelwahl)."""
    services = list(entry.options.get(CONF_NOTIFY_SERVICES) or [])
    old = entry.options.get(CONF_NOTIFY_SERVICE)
    if old and old not in services:
        services.append(old)
    return services


def link_data(entry: ConfigEntry) -> dict[str, str]:
    """Seite, die beim Antippen aufgeht (Android: clickAction, iPhone: url). Leer: nur die App."""
    link = (entry.options.get(CONF_NOTIFY_LINK) or "").strip()
    return {"clickAction": link, "url": link} if link else {}


def _who(call: dict[str, Any]) -> str:
    if call.get("name"):
        return f"{call['name']} ({call['number']})"
    return call["number"]


async def async_notify_call(
    hass: HomeAssistant, entry: ConfigEntry, kind: str, call: dict[str, Any], repeat: bool = False
) -> None:
    """Melde ein Anruf-Ereignis an alle gewählten Ziele (Wiederholung nur an Handys)."""
    who = _who(call)
    link = answer_url(hass, call) if kind == "incoming" else None
    title = "Eingehender Anruf" if kind == "incoming" else "Verpasster Anruf"

    for service in notify_services(entry):
        mobile = service.startswith("mobile_app_")
        if repeat and not mobile:
            continue
        if kind == "answered":  # angenommen, oder es klingelt nirgends mehr
            if mobile:
                await _call(
                    hass,
                    service,
                    {"message": "clear_notification", "data": {"tag": NOTIFY_TAG}},
                )
            continue
        if kind not in ("incoming", "missed"):
            continue
        payload: dict[str, Any] = {"title": title, "message": who}
        if mobile:
            payload["data"] = {
                "tag": NOTIFY_TAG,
                "channel": "Anrufe",
                "importance": "high",
                "ttl": 0,
                "priority": "high",
                **link_data(entry),
            }
            if link:
                payload["message"] = f"{who} · Antippen zum Annehmen"
                payload["data"].update(
                    {
                        "channel": "Telefon klingelt",
                        "vibrationPattern": "0, 800, 400, 800, 400, 800",
                        "timeout": 60,
                        "clickAction": link,
                        "url": link,
                        "push": {"interruption-level": "time-sensitive"},
                        "actions": [{"action": "URI", "title": "Annehmen", "uri": f"{link}&auto=1"}],
                    }
                )
        await _call(hass, service, payload)

    if repeat:
        return
    entities = entry.options.get(CONF_NOTIFY_ENTITIES) or []
    if entities and kind in ("incoming", "missed"):
        # Alexa liest nur den Text vor, nicht den Titel: ganzen Satz sprechen
        if who == "Unbekannt":
            spoken_text = f"{title} von einer unbekannten Nummer"
        else:
            spoken_text = f"{title} von {call.get('name') or who}"
        try:
            await hass.services.async_call(
                "notify",
                "send_message",
                {"entity_id": entities, "title": title, "message": spoken_text},
                blocking=False,
            )
        except HomeAssistantError as err:
            _LOGGER.warning("Meldung an %s fehlgeschlagen: %s", entities, err)

    speakers = entry.options.get(CONF_SPEAKERS) or []
    tts_entity = entry.options.get(CONF_TTS_ENTITY)
    if speakers and tts_entity and kind == "incoming":
        spoken = call["name"] or call["number"]
        if spoken == "Unbekannt":
            message = "Eingehender Anruf von einer unbekannten Nummer"
        else:
            message = f"Eingehender Anruf von {spoken}"
        payload = {
            "entity_id": tts_entity,
            "media_player_entity_id": speakers,
            "message": message,
        }
        if language := tts_language(hass, tts_entity):
            payload["language"] = language
        try:
            await hass.services.async_call("tts", "speak", payload, blocking=False)
        except HomeAssistantError as err:
            _LOGGER.warning("Ansage auf %s fehlgeschlagen: %s", speakers, err)


async def _call(hass: HomeAssistant, service: str, payload: dict[str, Any]) -> None:
    try:
        await hass.services.async_call("notify", service, payload, blocking=False)
    except HomeAssistantError as err:
        _LOGGER.warning("Meldung über notify.%s fehlgeschlagen: %s", service, err)


async def async_notify_text(
    hass: HomeAssistant,
    entry: ConfigEntry,
    title: str,
    message: str,
    tag: str,
    clear: bool = False,
) -> None:
    """Schicke eine allgemeine Meldung (zum Beispiel "Nebenstelle abgemeldet")."""
    for service in notify_services(entry):
        mobile = service.startswith("mobile_app_")
        if clear:
            if mobile:
                await _call(
                    hass,
                    service,
                    {"message": "clear_notification", "data": {"tag": tag}},
                )
            continue
        payload: dict[str, Any] = {"title": title, "message": message}
        if mobile:
            payload["data"] = {
                "tag": tag,
                "channel": "Telefonanlage",
                **link_data(entry),
            }
        await _call(hass, service, payload)
    entities = entry.options.get(CONF_NOTIFY_ENTITIES) or []
    if entities and not clear:
        try:
            await hass.services.async_call(
                "notify",
                "send_message",
                {"entity_id": entities, "title": title, "message": message},
                blocking=False,
            )
        except HomeAssistantError as err:
            _LOGGER.warning("Meldung an %s fehlgeschlagen: %s", entities, err)
