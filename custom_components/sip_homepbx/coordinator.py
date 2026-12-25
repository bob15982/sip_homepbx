"""Zentrale Datenabfrage für SIP HomePBX."""

from __future__ import annotations

from datetime import timedelta
import logging
import time
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from . import diagnose
from .notifier import async_notify_text
from .app_setup import async_get_extensions
from .calllog import CallLog
from .livecalls import LiveCalls
from .phonebook import Phonebook, normalize
from .callrules import BLOCK_LIST_VARIABLE, DND_VARIABLE, CallRules
from .voicemail import AnsweringMachine, describe
from .blocks import BLOCK_VARIABLES, HIDE_VARIABLE, BlockSettings
from .dial import DialSettings
from .forward import ForwardSettings
from .api import AriAuthError, AriClient, AriConnectionError, AriError
from .const import (
    APP_VERSION_VARIABLE,
    BOOT_SECONDS,
    PUSH_APP_VERSION,
    PUSH_VARIABLE,
    WEB_APP_VERSION,
    REQUIRED_APP_VERSION,
    DIAL_FAIL_VARIABLE,
    DIAL_LOCK_LIMIT,
    DIAL_VARIABLE,
    DOMAIN,
    CONF_TTS_ENTITY,
    EVENT_VOICEMAIL,
    FORWARD_VARIABLE,
    REFRESH_DELAY_SECONDS,
    VOICEMAIL_TAG,
    VOICEMAIL_VARIABLE,
    WEB_EXT_VARIABLE,
    WEB_KEY_VARIABLE,
    SCAN_INTERVAL_SECONDS,
    STATE_IDLE,
    STATE_IN_CALL,
    STATE_OFFLINE,
    TRUNK_PREFIX,
    TRUNK_PROVIDER_VARIABLE,
    TRUNK_REG_VARIABLE,
)

_LOGGER = logging.getLogger(__name__)

# So oft wird nachgesehen, ob die Einstellungen wirklich noch in der Anlage stehen
RECHECK_SECONDS = 600


class PbxCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fragt die Anlage regelmäßig ab."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, client: AriClient
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=SCAN_INTERVAL_SECONDS),
            request_refresh_debouncer=Debouncer(
                hass, _LOGGER, cooldown=REFRESH_DELAY_SECONDS, immediate=False
            ),
        )
        self.client = client
        self.forward = ForwardSettings(hass, entry.entry_id)
        self.dial = DialSettings(hass, entry.entry_id)
        self.blocks = BlockSettings(hass, entry.entry_id)
        self.calllog = CallLog(
            hass, entry.entry_id, self.async_update_listeners, self._is_forward
        )
        self.phonebook = Phonebook(hass, entry.entry_id, self.async_update_listeners)
        self.rules = CallRules(hass, entry.entry_id, self.async_update_listeners)
        self.voicemail = AnsweringMachine(hass, entry.entry_id, self.async_update_listeners)
        self.live = LiveCalls(self.async_update_listeners)
        self.hub_device_id: str | None = None
        self._trunk_alerts: set[str] = set()
        self._last_provider: dict[str, str | None] = {}
        self.labels: dict[str, str] = {}
        self._labels_for: set[str] | None = None
        self._label_age = 0
        self.app_version: tuple[int, ...] = ()
        self._app_checked: str | None = None
        # Nebenstelle für das Telefonieren im Dashboard: (Nummer, Passwort)
        self.web: tuple[str, str] | None = None
        # Werte, die sicher in der Anlage stehen (nach ihrem Neustart sind sie weg)
        self._confirmed: dict[str, str] = {}
        self._confirmed_for: str | None = None
        self._confirmed_at = 0.0

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            info = await self.client.async_get_info()
        except AriAuthError as err:
            raise ConfigEntryAuthFailed from err
        except AriConnectionError:
            # Keine Ausnahme: "nicht erreichbar" ist ein gültiger Zustand.
            return {"connected": False, "version": None, "extensions": {}, "trunks": {}, "trunk_reg": {}, "calls": 0}
        version = (info.get("system") or {}).get("version") or info.get(
            "build", {}
        ).get("version")
        try:
            endpoints = await self.client.async_get_endpoints()
            channels = await self.client.async_get_channels()
        except AriAuthError as err:
            raise ConfigEntryAuthFailed from err
        except AriConnectionError:
            return {"connected": False, "version": version, "extensions": {}, "trunks": {}, "trunk_reg": {}, "calls": 0}
        started = (info.get("status") or {}).get("startup_time")
        if started != self._confirmed_for or time.monotonic() - self._confirmed_at > RECHECK_SECONDS:
            self._confirmed.clear()
            self._confirmed_for = started
            self._confirmed_at = time.monotonic()
        await self._async_check_app(started)
        if not self.app_version and self._booting(started):
            # Die Anlage lädt noch ihre Konfiguration: beim nächsten Mal wieder fragen
            return {"connected": False, "version": version, "extensions": {}, "trunks": {}, "trunk_reg": {}, "calls": 0}
        await self.async_sync_forward()
        await self.async_sync_voicemail()
        await self.async_sync_rules()
        await self.async_sync_dial()
        await self.async_sync_blocks()
        extensions: dict[str, str] = {}
        trunks: dict[str, bool] = {}
        for endpoint in endpoints:
            ext = endpoint["resource"]
            if ext.startswith(TRUNK_PREFIX):
                trunks[ext.removeprefix(TRUNK_PREFIX)] = (
                    endpoint.get("state") == "online"
                )
                continue
            if self.web and ext == self.web[0]:
                continue  # offene Dashboards sind keine festen Telefone
            if endpoint.get("state") != "online":
                extensions[ext] = STATE_OFFLINE
            elif endpoint.get("channel_ids"):
                extensions[ext] = STATE_IN_CALL
            else:
                extensions[ext] = STATE_IDLE
        trunk_reg = await self._async_read_trunk_registrations(trunks)
        await self._async_refresh_labels(set(extensions))
        return {
            "connected": True,
            "version": version,
            "extensions": extensions,
            "trunks": trunks,
            "trunk_reg": trunk_reg,
            # Platzhalter der Anlage (Local) sind keine Gespräche
            "calls": sum(not str(c.get("name")).startswith("Local/") for c in channels),
            "started": started,
        }

    async def _async_check_app(self, started: str | None) -> None:
        """Lies nach jedem Start der Anlage die App-Version und melde eine zu alte App."""
        if started is not None and started == self._app_checked:
            return
        try:
            value = await self.client.async_get_global(APP_VERSION_VARIABLE)
        except AriError:
            return
        # Ohne Antwort (alte App oder Anlage noch im Start) beim nächsten Mal wieder fragen
        self._app_checked = started if value else None
        try:
            self.app_version = tuple(int(p) for p in (value or "").split("."))
        except ValueError:
            self.app_version = ()
        if self.has_app(WEB_APP_VERSION):
            try:
                await self.async_read_web()
            except AriError:
                self._app_checked = None
                return
        if self.has_app(REQUIRED_APP_VERSION):
            ir.async_delete_issue(self.hass, DOMAIN, "app_outdated")
        elif "hassio" in self.hass.config.components:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                "app_outdated",
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="app_outdated",
                translation_placeholders={"version": REQUIRED_APP_VERSION},
            )

    async def async_read_web(self) -> tuple[str, str] | None:
        """Zugang für den Hörer frisch aus der Anlage lesen (neu nach jedem Start der App)."""
        ext = await self.client.async_get_global(WEB_EXT_VARIABLE)
        key = await self.client.async_get_global(WEB_KEY_VARIABLE)
        self.web = (ext, key) if ext and key else None
        return self.web

    @property
    def push_active(self) -> bool:
        """Klingelt der Platzhalter für den Hörer im Browser mit?"""
        return bool(self.web) and self.has_app(PUSH_APP_VERSION) and self.rules.push_wire_value(
            set((self.data or {}).get("extensions") or ())
        ) == "1"

    @staticmethod
    def _booting(started: str | None) -> bool:
        since = dt_util.parse_datetime(started) if started else None
        return bool(since) and (dt_util.utcnow() - since).total_seconds() < BOOT_SECONDS

    def has_app(self, version: str) -> bool:
        """Hat die App mindestens diese Version?"""
        return self.app_version >= tuple(int(p) for p in version.split("."))

    async def _async_refresh_labels(self, current: set[str]) -> None:
        """Bezeichnungen der Nebenstellen aus der App lesen (bei Änderung, sonst alle 5 Minuten)."""
        self._label_age += 1
        if current == self._labels_for and self._label_age < 20:
            return
        self._label_age = 0
        try:
            exts = await async_get_extensions(self.hass)
        except Exception:  # noqa: BLE001
            return  # Ohne Supervisor gibt es keine Bezeichnungen, die Nummer genügt
        self.labels = {
            str(e.get("name")): str(e.get("label") or "") for e in exts if e.get("name")
        }
        self._labels_for = current

    async def _async_read_trunk_registrations(
        self, trunks: dict[str, bool]
    ) -> dict[str, dict[str, str | None]]:
        """Lies den echten Anmeldestatus je Anschluss (ab App 0.9.0)."""
        result: dict[str, dict[str, str | None]] = {}
        for name in trunks:
            try:
                status = await self.client.async_get_global(
                    f"{TRUNK_REG_VARIABLE}{name}"
                )
                provider = await self.client.async_get_global(
                    f"{TRUNK_PROVIDER_VARIABLE}{name}"
                )
            except AriError:
                status, provider = None, None
            if status in ("", "Unknown"):
                status = None
            result[name] = {"status": status, "provider": provider or None}
            self._last_provider[name] = provider or None
            self._notify_trunk(name, status)
        return result

    def _notify_trunk(self, name: str, status: str | None) -> None:
        """Melde eine abgelehnte Anmeldung einmal und räume die Meldung wieder weg."""
        notification_id = f"{DOMAIN}_trunk_{name}"
        if status == "Rejected":
            if notification_id in self._trunk_alerts:
                return
            self._trunk_alerts.add(notification_id)
            provider = (self._last_provider or {}).get(name)
            text = diagnose.hint(status, provider, self.hass.config.language)
            persistent_notification.async_create(
                self.hass,
                f"Anschluss {name}: {text}",
                title="SIP HomePBX",
                notification_id=notification_id,
            )
        elif status == "Registered" and notification_id in self._trunk_alerts:
            self._trunk_alerts.discard(notification_id)
            persistent_notification.async_dismiss(self.hass, notification_id)

    async def _async_put(self, variable: str, wanted: str) -> None:
        """Setze einen Wert in der Anlage, falls er dort noch nicht steht."""
        if self._confirmed.get(variable) == wanted:
            return
        self._confirmed.pop(variable, None)
        if await self.client.async_get_global(variable) != wanted:
            await self.client.async_set_global(variable, wanted)
        self._confirmed[variable] = wanted

    async def async_sync_forward(self) -> None:
        """Bringe die Rufumleitung der Anlage auf den Stand in Home Assistant."""
        wanted = self.forward.wire_value()
        try:
            await self._async_put(FORWARD_VARIABLE, wanted)
        except AriError as err:
            _LOGGER.debug("Rufumleitung konnte nicht gemeldet werden: %s", err)

    def _is_forward(self, number: str) -> bool:
        """Ist das die Zielnummer der eingeschalteten Rufumleitung?"""
        return self.forward.enabled and normalize(number) == normalize(self.forward.number)

    def is_screened(self, number: str) -> bool:
        """Gesperrte Anrufer und Anrufer der Fernwahl zählen nicht als verpasst."""
        return self.rules.is_blocked(number) or (
            self.dial.enabled and normalize(number) in self.dial.numbers
        )

    def tts_entity(self) -> str | None:
        return (self.config_entry.options or {}).get(CONF_TTS_ENTITY)

    async def async_sync_voicemail(self) -> None:
        """Bringe den Anrufbeantworter der Anlage auf den Stand in Home Assistant und melde neue Nachrichten."""
        wanted = await self.hass.async_add_executor_job(self.voicemail.wire_value)
        try:
            await self._async_put(VOICEMAIL_VARIABLE, wanted)
        except AriError as err:
            _LOGGER.debug("Anrufbeantworter konnte nicht gemeldet werden: %s", err)
        for message in await self.voicemail.async_scan():
            message["name"] = self.phonebook.name_for(message["nummer"]) or ""
            self.hass.bus.async_fire(EVENT_VOICEMAIL, message)
            await async_notify_text(
                self.hass,
                self.config_entry,
                "Neue Nachricht",
                describe(message),
                f"{VOICEMAIL_TAG}_{message['id']}",
            )

    async def async_sync_rules(self) -> None:
        """Bringe Nicht-stören und Sperrliste der Anlage auf den Stand in Home Assistant."""
        try:
            for variable, wanted in (
                (DND_VARIABLE, self.rules.dnd_wire_value()),
                (BLOCK_LIST_VARIABLE, self.rules.block_wire_value()),
                (PUSH_VARIABLE, self.rules.push_wire_value(set((self.data or {}).get("extensions") or ()))),
            ):
                await self._async_put(variable, wanted)
        except AriError as err:
            _LOGGER.debug("Regeln konnten nicht gemeldet werden: %s", err)

    async def async_sync_dial(self) -> None:
        """Bringe die Fernwahl der Anlage auf den Stand in Home Assistant."""
        wanted = self.dial.wire_value()
        try:
            raw = await self.client.async_get_global(DIAL_FAIL_VARIABLE)
            try:
                fails = int(raw or 0)
            except ValueError:
                fails = 0
            if raw is None or raw == "" or fails >= DIAL_LOCK_LIMIT:
                await self.client.async_set_global(DIAL_FAIL_VARIABLE, "0")
            if fails >= DIAL_LOCK_LIMIT and self.dial.enabled:
                # Zu viele falsche PINs: Fernwahl ausschalten und Bescheid geben
                self.dial.enabled = False
                await self.dial.async_save()
                wanted = "0"
                persistent_notification.async_create(
                    self.hass,
                    "Die Fernwahl wurde ausgeschaltet, weil mehrfach eine falsche PIN "
                    "eingegeben wurde. Bitte ändere die PIN und schalte sie wieder ein.",
                    title="SIP HomePBX",
                    notification_id=f"{DOMAIN}_dial_locked",
                )
            await self._async_put(DIAL_VARIABLE, wanted)
        except AriError as err:
            _LOGGER.debug("Fernwahl konnte nicht gemeldet werden: %s", err)

    async def async_sync_blocks(self) -> None:
        """Bringe die Sperren der Anlage auf den Stand in Home Assistant."""
        try:
            for key, variable in BLOCK_VARIABLES.items():
                wanted = self.blocks.wire_value(key)
                await self._async_put(variable, wanted)
            wanted = self.blocks.hide_wire_value()
            await self._async_put(HIDE_VARIABLE, wanted)
        except AriError as err:
            _LOGGER.debug("Sperren konnten nicht gemeldet werden: %s", err)
