"""SIP HomePBX: Haus-Telefonanlage für Home Assistant."""

from __future__ import annotations

from datetime import timedelta
import logging
import re
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http.auth import async_sign_path
from homeassistant.helpers.network import get_url
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.helpers.typing import ConfigType
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import AriClient, AriError
from .app_setup import AppSetupError, async_remove_extension, async_save_extension
from .calllog import KINDS
from .calls import CallTracker, UnrungCalls
from .cleanup import async_forget_extension
from .const import (
    DOMAIN,
    DOOR_USER_EVENT,
    EVENT_CALL,
    EVENT_DOORBELL,
    EVENTS_APP,
    PLATFORMS,
    REFRESH_EVENTS,
    RESERVED_NUMBERS,
    RING_APP_VERSION,
    STATE_IDLE,
    STATE_OFFLINE,
)
from .coordinator import PbxCoordinator
from .notifier import async_notify_call
from .provision import ProvisionStore, ProvisionView, async_create_qr
from .ringing import RingRepeater
from .voicemail import VoicemailView, async_speech_file
from .webphone import CARD_VERSION, AnswerLinks, async_register as async_register_webphone
from .watcher import ExtensionWatcher

_LOGGER = logging.getLogger(__name__)

type PbxConfigEntry = ConfigEntry[PbxCoordinator]


SERVICE_ADD_EXTENSION = "add_extension"
SERVICE_CREATE_QR = "create_qr"
SERVICE_CLEAR_QR = "clear_qr"
SERVICE_REMOVE_EXTENSION = "remove_extension"
SERVICE_PHONEBOOK_SET = "phonebook_set"
SERVICE_PHONEBOOK_REMOVE = "phonebook_remove"
SERVICE_CALL = "call"
SERVICE_HANGUP = "hangup"
SERVICE_ANNOUNCE = "announce"
SERVICE_DOORBELL = "doorbell"
SERVICE_BLOCK_ADD = "block_add"
SERVICE_BLOCK_REMOVE = "block_remove"
SERVICE_CALL_LOG_DELETE = "call_log_delete"
SERVICE_VOICEMAIL_PLAY = "voicemail_play"
SERVICE_VOICEMAIL_DELETE = "voicemail_delete"

# Klingelt auf allen Geräten der Nebenstellen in RING (App ab 0.14.0)
RING_ENDPOINT = "Local/s@homepbx-ring"

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Registriere den Dienst zum Anlegen einer Nebenstelle (für den Dashboard-Wizard)."""

    async def add_extension(call: ServiceCall) -> None:
        number = str(call.data.get("number", "")).strip()
        label = str(call.data.get("label", "")).strip()
        password = str(call.data.get("password", ""))
        if not re.fullmatch(r"[0-9]{2,6}", number):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="invalid_extension"
            )
        if number in RESERVED_NUMBERS:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="extension_reserved"
            )
        if password and len(password) < 8:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="password_short"
            )
        try:
            await async_save_extension(
                hass,
                {"name": number, "label": label, "password": password},
                create_only=True,
            )
        except AppSetupError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key=str(err)
            ) from err
        if call.data.get("show_qr", True):
            # Neue Nebenstelle: gleich den QR-Code zum Einrichten des Handys zeigen.
            try:
                await async_create_qr(hass, number)
            except ServiceValidationError as err:
                _LOGGER.debug("QR-Code nach dem Anlegen nicht erzeugt: %s", err)

    def _extension_from_call(call: ServiceCall) -> str:
        ext = str(call.data.get("extension", "")).strip()
        entity_id = call.data.get("entity_id")
        if not ext and entity_id:
            reg = er.async_get(hass).async_get(str(entity_id))
            uid = reg.unique_id if reg and reg.platform == DOMAIN else ""
            if uid.endswith("_phone_setup"):
                ext = uid.removesuffix("_phone_setup").rsplit("_", 1)[-1]
        if not re.fullmatch(r"[0-9]{2,6}", ext):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="invalid_extension"
            )
        return ext

    async def create_qr(call: ServiceCall) -> None:
        await async_create_qr(
            hass, _extension_from_call(call), str(call.data.get("validity") or "10m")
        )

    async def remove_extension(call: ServiceCall) -> None:
        ext = _extension_from_call(call)
        if call.data.get("confirm") is not True:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="confirm_missing"
            )
        try:
            await async_remove_extension(hass, ext)
        except AppSetupError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key=str(err)
            ) from err
        for entry in hass.config_entries.async_entries(DOMAIN):
            await async_forget_extension(hass, entry, ext)

    def _phonebook():
        for entry in hass.config_entries.async_entries(DOMAIN):
            if getattr(entry, "runtime_data", None):
                return entry.runtime_data.phonebook
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="not_loaded"
        )

    async def phonebook_set(call: ServiceCall) -> None:
        if not _phonebook().set(
            str(call.data.get("name", "")), str(call.data.get("number", ""))
        ):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="phonebook_invalid"
            )

    async def phonebook_remove(call: ServiceCall) -> None:
        if not _phonebook().remove(str(call.data.get("name_or_number", ""))):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="phonebook_not_found"
            )

    async def clear_qr(call: ServiceCall) -> None:
        hass.data[DOMAIN]["provision"].clear()

    # Zugänge anlegen, zeigen und löschen dürfen nur Administratoren
    async_register_admin_service(hass, DOMAIN, SERVICE_ADD_EXTENSION, add_extension, schema=None)
    async_register_admin_service(hass, DOMAIN, SERVICE_CREATE_QR, create_qr, schema=None)
    async_register_admin_service(hass, DOMAIN, SERVICE_REMOVE_EXTENSION, remove_extension, schema=None)
    hass.services.async_register(DOMAIN, SERVICE_CLEAR_QR, clear_qr)

    def _machine():
        for entry in hass.config_entries.async_entries(DOMAIN):
            if getattr(entry, "runtime_data", None):
                return entry.runtime_data.voicemail
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="not_loaded"
        )

    async def voicemail_play(call: ServiceCall) -> None:
        machine = _machine()
        message = machine.resolve(str(call.data.get("message") or ""))
        if message is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="voicemail_not_found"
            )
        path = async_sign_path(
            hass,
            f"/api/{DOMAIN}/voicemail/{message['id']}",
            timedelta(minutes=10),
        )
        await hass.services.async_call(
            "media_player",
            "play_media",
            {
                "entity_id": call.data["media_player"],
                "media_content_id": f"{get_url(hass)}{path}",
                "media_content_type": "music",
            },
            blocking=True,
        )

    async def voicemail_delete(call: ServiceCall) -> None:
        machine = _machine()
        wanted = str(call.data.get("message") or "").strip()
        if wanted != "all":
            message = machine.resolve(wanted)
            if message is None:
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="voicemail_not_found"
                )
            wanted = message["id"]
        elif not call.data.get("confirm"):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="confirm_needed"
            )
        await machine.async_delete(wanted)

    def _coordinator() -> PbxCoordinator:
        for entry in hass.config_entries.async_entries(DOMAIN):
            if getattr(entry, "runtime_data", None):
                return entry.runtime_data
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="not_loaded"
        )

    def _extension(value: Any, coordinator: PbxCoordinator) -> str:
        ext = str(value or "").strip()
        if ext not in coordinator.data["extensions"]:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="extension_unknown"
            )
        return ext

    async def call_service(call: ServiceCall) -> None:
        coordinator = _coordinator()
        ext = _extension(call.data.get("extension"), coordinator)
        if coordinator.data["extensions"][ext] == STATE_OFFLINE:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="extension_offline"
            )
        number = re.sub(r"[^\d+*#]", "", str(call.data.get("number", "")))
        if not number:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="number_invalid"
            )
        coordinator.live.expect(ext, number)
        try:
            await coordinator.client.async_originate(
                f"PJSIP/{ext}", "from-internal", number, caller_id=number
            )
        except AriError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="pbx_unreachable"
            ) from err

    async def hangup_service(call: ServiceCall) -> None:
        coordinator = _coordinator()
        ext = _extension(call.data.get("extension"), coordinator)
        try:
            for channel in await coordinator.client.async_get_channels():
                if str(channel.get("name", "")).startswith(f"PJSIP/{ext}-"):
                    await coordinator.client.async_hangup(channel["id"])
        except AriError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="pbx_unreachable"
            ) from err

    async def announce_service(call: ServiceCall) -> None:
        coordinator = _coordinator()
        text = str(call.data.get("message", "")).strip()[:300]
        if not text:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="message_missing"
            )
        wanted = re.findall(r"\d+", str(call.data.get("extension") or ""))
        online = [
            e for e, st in coordinator.data["extensions"].items() if st == "idle"
        ]
        targets = [e for e in wanted if e in online] if wanted else online
        if not targets:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="no_target"
            )
        file = await async_speech_file(hass, coordinator.tts_entity(), text)
        if file is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="tts_failed"
            )
        all_devices = coordinator.has_app(RING_APP_VERSION)
        try:
            for ext in targets:
                variables = {"ANN_FILE": file}
                if all_devices:
                    variables |= {
                        "RING": f"PJSIP/{ext}",
                        "RING_ALL": "1",
                        "RING_NAME": "Ansage",
                        "RING_NUM": ext,
                        "RING_TIME": "30",
                    }
                await coordinator.client.async_originate(
                    RING_ENDPOINT if all_devices else f"PJSIP/{ext}",
                    "homepbx-announce",
                    "s",
                    variables=variables,
                    timeout=30,
                )
        except AriError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="pbx_unreachable"
            ) from err

    async def doorbell_service(call: ServiceCall) -> None:
        """Türklingel: Telefone klingeln lassen, Text abspielen, gedrückte Ziffer melden."""
        coordinator = _coordinator()
        if not coordinator.has_app(RING_APP_VERSION):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="app_outdated",
                translation_placeholders={"version": RING_APP_VERSION},
            )
        wanted = re.findall(r"\d+", str(call.data.get("extension") or ""))
        ignore_dnd = bool(call.data.get("ignore_dnd"))
        targets = [
            e
            for e, st in coordinator.data["extensions"].items()
            if st == STATE_IDLE
            and (not wanted or e in wanted)
            and (ignore_dnd or e not in coordinator.rules.dnd)
        ]
        if not targets:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="no_target"
            )
        text = str(call.data.get("message") or "").strip()[:300]
        file = (
            await async_speech_file(hass, coordinator.tts_entity(), text) if text else None
        )
        door_id = re.sub(r"[^\w-]", "", str(call.data.get("door_id") or "")) or "door"
        name = re.sub(r"[^\w .-]", "", str(call.data.get("name") or "")) or "Türklingel"
        try:
            await coordinator.client.async_originate(
                RING_ENDPOINT,
                "homepbx-door",
                "s",
                variables={
                    "RING": "&".join(f"PJSIP/{e}" for e in targets),
                    "RING_ALL": "1" if ignore_dnd else "",
                    "RING_NAME": name[:30],
                    "RING_NUM": "0",
                    "RING_TIME": "30",
                    "DOOR_ID": door_id[:30],
                    "ANN_FILE": file or "",
                },
                timeout=35,
            )
        except AriError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="pbx_unreachable"
            ) from err

    async def block_add(call: ServiceCall) -> None:
        coordinator = _coordinator()
        if not coordinator.rules.block(str(call.data.get("number", ""))):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="number_invalid"
            )
        await coordinator.async_sync_rules()

    async def call_log_delete(call: ServiceCall) -> None:
        """Anrufe aus der Anrufliste löschen: eine Art oder einzelne Einträge."""
        coordinator = _coordinator()
        kind = str(call.data.get("type") or "").strip() or None
        times = {t.strip() for t in str(call.data.get("time") or "").split(",") if t.strip()}
        if (kind is None and not times) or (kind and kind != "all" and kind not in KINDS):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="call_log_choice"
            )
        if kind and not call.data.get("confirm"):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="call_log_confirm"
            )
        coordinator.calllog.delete(kind, times)

    async def block_remove(call: ServiceCall) -> None:
        coordinator = _coordinator()
        if not coordinator.rules.unblock(str(call.data.get("number", ""))):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="number_not_blocked"
            )
        await coordinator.async_sync_rules()

    hass.services.async_register(DOMAIN, SERVICE_CALL, call_service)
    hass.services.async_register(DOMAIN, SERVICE_HANGUP, hangup_service)
    hass.services.async_register(DOMAIN, SERVICE_ANNOUNCE, announce_service)
    hass.services.async_register(DOMAIN, SERVICE_DOORBELL, doorbell_service)
    hass.services.async_register(DOMAIN, SERVICE_BLOCK_ADD, block_add)
    hass.services.async_register(DOMAIN, SERVICE_BLOCK_REMOVE, block_remove)
    hass.services.async_register(DOMAIN, SERVICE_CALL_LOG_DELETE, call_log_delete)
    hass.services.async_register(DOMAIN, SERVICE_VOICEMAIL_PLAY, voicemail_play)
    hass.services.async_register(DOMAIN, SERVICE_VOICEMAIL_DELETE, voicemail_delete)
    hass.http.register_view(VoicemailView())
    hass.services.async_register(DOMAIN, SERVICE_PHONEBOOK_SET, phonebook_set)
    hass.services.async_register(DOMAIN, SERVICE_PHONEBOOK_REMOVE, phonebook_remove)
    hass.data.setdefault(DOMAIN, {})["provision"] = ProvisionStore()
    hass.http.register_view(ProvisionView())

    # Telefon-Karte für das Dashboard (wird auf jeder Seite nachgeladen, keine Ressource nötig)
    async_register_webphone(hass)
    add_extra_js_url(hass, f"/{DOMAIN}/sip-homepbx-card.js?v={CARD_VERSION}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: PbxConfigEntry) -> bool:
    """Richte die Integration aus einem Konfigurationseintrag ein."""
    client = AriClient(
        async_get_clientsession(hass),
        entry.data[CONF_HOST],
        entry.data[CONF_PORT],
        entry.data[CONF_USERNAME],
        entry.data[CONF_PASSWORD],
    )
    coordinator = PbxCoordinator(hass, entry, client)
    await coordinator.forward.async_load()
    await coordinator.dial.async_load()
    await coordinator.blocks.async_load()
    await coordinator.calllog.async_load()
    await coordinator.phonebook.async_load()
    await coordinator.voicemail.async_load()
    await coordinator.rules.async_load()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    # Anlage als Gerät vorab anlegen: Nebenstellen und Anschlüsse hängen daran (via_device_id).
    hub = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        name="HomePBX",
        manufacturer="SIP HomePBX",
        model="Asterisk",
    )
    coordinator.hub_device_id = hub.id

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    links = hass.data[DOMAIN]["links"] = AnswerLinks()

    async def notify(kind: str, call: dict[str, Any], repeat: bool = False) -> None:
        await async_notify_call(hass, entry, kind, call, repeat=repeat)

    repeater = RingRepeater(hass, notify)
    entry.async_on_unload(repeater.stop_all)

    def on_call(kind: str, call: dict[str, Any]) -> None:
        channel = call.pop("id", "")
        if kind == "silent":
            repeater.silent(channel)
            return
        if kind == "ringing":
            repeater.ringing(channel)
            return
        known = coordinator.phonebook.name_for(call.get("number"))
        if known:
            call["name"] = known
        repeater.stop(channel)
        if kind == "answered":
            links.answered(channel)
        if kind in ("ended", "missed"):
            links.remove(channel)
        hass.bus.async_fire(EVENT_CALL, {"type": kind, **call})
        if kind == "incoming" and channel and coordinator.push_active:
            call["token"] = links.create(channel, call)
            repeater.start(channel, call)
        hass.async_create_task(notify(kind, call))

    # Bleibt beim Neuladen erhalten, sonst ginge verloren, wer schon einmal angemeldet war
    watchers: dict[str, ExtensionWatcher] = hass.data[DOMAIN].setdefault("watchers", {})
    watcher = watchers.setdefault(entry.entry_id, ExtensionWatcher(hass, entry))
    entry.async_on_unload(
        coordinator.async_add_listener(lambda: watcher.update(coordinator.data))
    )

    tracker = CallTracker(on_call)

    def on_unrung(call: dict[str, Any]) -> None:
        """Anruf, bei dem kein Telefon klingeln konnte (alle offline oder "Nicht stören")."""
        if coordinator.is_screened(call["number"]):
            return
        coordinator.calllog.add_missed(call["number"])
        on_call("missed", call)

    unrung = UnrungCalls(on_unrung)

    def on_event(event: dict[str, Any]) -> None:
        tracker.handle(event)
        coordinator.calllog.handle(event)
        coordinator.live.handle(event)
        unrung.handle(event)
        if (
            event.get("type") == "ChannelUserevent"
            and event.get("eventname") == DOOR_USER_EVENT
        ):
            data = event.get("userevent") or {}
            key = str(data.get("Key") or "").strip()
            if key:
                hass.bus.async_fire(
                    EVENT_DOORBELL,
                    {"door_id": str(data.get("DoorId") or "").strip(), "key": key},
                )
        if event.get("type") in REFRESH_EVENTS:
            # Anzeige sofort nachziehen, nicht erst bei der nächsten Abfrage
            hass.async_create_task(coordinator.async_request_refresh())

    async def on_connect() -> None:
        """Anrufe beenden, deren Ende während einer Unterbrechung verloren ging."""
        sources = (tracker, coordinator.calllog, coordinator.live, unrung)
        known = set().union(*(source.channels for source in sources))
        if known:
            alive = {channel.get("id") for channel in await client.async_get_channels()}
            for channel_id in known - alive:
                gone = {"type": "ChannelDestroyed", "channel": {"id": channel_id}}
                for source in sources:
                    source.handle(gone)
        await coordinator.async_request_refresh()

    entry.async_create_background_task(
        hass,
        client.async_listen_events(EVENTS_APP, on_event, on_connect),
        "sip_homepbx_events",
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PbxConfigEntry) -> bool:
    """Entlade die Integration (nötig zum Neuladen nach Einstellungen)."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        # Verzögert gespeicherte Änderungen sichern, bevor alles neu eingelesen wird
        coordinator = entry.runtime_data
        await coordinator.calllog.async_flush()
        await coordinator.phonebook.async_flush()
        await coordinator.rules.async_flush()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: PbxConfigEntry) -> None:
    """Integration entfernt: auch den Beobachter vergessen."""
    hass.data.get(DOMAIN, {}).get("watchers", {}).pop(entry.entry_id, None)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: PbxConfigEntry, device_entry: Any
) -> bool:
    """Gerät entfernen: Eine Nebenstelle wird dabei auch aus der App gelöscht."""
    for domain, ident in device_entry.identifiers:
        if domain != DOMAIN:
            continue
        if ident == entry.entry_id or ident.startswith(f"{entry.entry_id}_trunk_"):
            return False
        ext = ident.removeprefix(f"{entry.entry_id}_")
        coordinator = getattr(entry, "runtime_data", None)
        if coordinator and ext in coordinator.data["extensions"]:
            try:
                await async_remove_extension(hass, ext)
            except AppSetupError:
                return False
        await async_forget_extension(hass, entry, ext, remove_device=False)
    return True
