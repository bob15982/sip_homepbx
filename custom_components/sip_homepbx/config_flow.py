"""Einrichtung über die Oberfläche (Config Flow)."""

from __future__ import annotations

from collections.abc import Mapping
from ipaddress import ip_address, ip_network
import logging
import re
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.hassio import HassioServiceInfo
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .app_setup import (
    AppSetupError,
    async_add_person_extensions,
    async_get_debug,
    async_get_extensions,
    async_get_trunks,
    async_remove_extension,
    async_remove_trunk,
    async_renew_ari_password,
    async_save_extension,
    async_save_trunk,
    async_set_debug,
)
from .api import AriAuthError, AriClient, AriConnectionError
from .cleanup import async_forget_extension
from .const import (
    CONF_NOTIFY_ENTITIES,
    CONF_NOTIFY_LINK,
    CONF_NOTIFY_OFFLINE,
    CONF_NOTIFY_SERVICE,
    CONF_NOTIFY_SERVICES,
    CONF_SPEAKERS,
    CONF_TTS_ENTITY,
    DEFAULT_PORT,
    DOMAIN,
    RESERVED_NUMBERS,
)
from .notifier import notify_services
from .providers import NEEDS_HOST, PROVIDERS, provider_hint

_LOGGER = logging.getLogger(__name__)

APP_UNIQUE_ID = "homepbx_app"
APP_HOSTS = {"127.0.0.1", "localhost"}
# Internes Netz von Home Assistant OS: Mit dieser Adresse meldet sich die App selbst
APP_NETWORK = ip_network("172.30.32.0/23")


def _is_own_app(entry: ConfigEntry) -> bool:
    """Läuft die Anlage in der mitgelieferten App auf diesem Home Assistant?"""
    host = str(entry.data.get(CONF_HOST))
    if entry.unique_id == APP_UNIQUE_ID or host in APP_HOSTS:
        return True
    try:
        return ip_address(host) in APP_NETWORK
    except ValueError:
        return False

PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


class SipHomePbxOptionsFlow(OptionsFlowWithReload):
    """Einstellungen: Meldung bei eingehenden Anrufen."""

    _trunk: dict[str, Any]

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Menü: Meldungen, Anschluss einrichten, Anschluss entfernen."""
        return self.async_show_menu(
            step_id="init",
            menu_options=["notify", "ext_data", "persons", "ext_remove", "trunk_provider", "trunk_remove", "debug", "renew_key"],
        )

    async def async_step_renew_key(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Passwort zwischen Integration und App erneuern."""
        entry = self.config_entry
        if not _is_own_app(entry):
            return self.async_abort(reason="not_app")
        errors: dict[str, str] = {}
        if user_input is not None:
            # Erst entladen, damit niemand mehr mit dem alten Passwort anklopft
            entries = self.hass.config_entries
            await entries.async_unload(entry.entry_id)
            try:
                password = await async_renew_ari_password(self.hass)
                entries.async_update_entry(entry, data={**entry.data, CONF_PASSWORD: password})
            except AppSetupError as err:
                errors["base"] = str(err)
            await entries.async_setup(entry.entry_id)
            if not errors:
                return self.async_abort(reason="key_renewed")
        return self.async_show_form(step_id="renew_key", data_schema=vol.Schema({}), errors=errors)

    async def async_step_trunk_provider(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Anschluss: Anbieter und Name wählen."""
        errors: dict[str, str] = {}
        if user_input is not None:
            name = user_input["name"].strip().lower()
            if not re.fullmatch(r"[a-z0-9]{2,16}", name):
                errors["name"] = "invalid_name"
            else:
                self._trunk = {"name": name, "type": user_input["provider"]}
                return await self.async_step_trunk_data()
        return self.async_show_form(
            step_id="trunk_provider",
            data_schema=vol.Schema(
                {
                    vol.Required("provider", default="deutsche_glasfaser"): SelectSelector(
                        SelectSelectorConfig(
                            options=list(PROVIDERS),
                            translation_key="trunk_provider",
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    vol.Required("name", default="dg"): str,
                }
            ),
            errors=errors,
        )

    async def async_step_trunk_data(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Anschluss: Zugangsdaten eingeben und in der App speichern."""
        errors: dict[str, str] = {}
        provider = self._trunk["type"]
        if user_input is not None:
            host = (user_input.get("host") or "").strip()
            if provider in NEEDS_HOST and not host:
                errors["host"] = "host_required"
            else:
                trunk = {
                    **self._trunk,
                    "host": host,
                    "username": user_input["username"].strip(),
                    "password": user_input.get("password") or "",
                    "number": (user_input.get("number") or "").strip(),
                }
                try:
                    await async_save_trunk(self.hass, trunk)
                except AppSetupError as err:
                    errors["base"] = str(err)
                else:
                    return self.async_create_entry(data=dict(self.config_entry.options))
        schema: dict[Any, Any] = {}
        if provider in NEEDS_HOST:
            schema[vol.Required("host")] = str
        schema[vol.Required("username")] = str
        schema[vol.Optional("password")] = PASSWORD_SELECTOR
        schema[vol.Optional("number")] = str
        return self.async_show_form(
            step_id="trunk_data",
            data_schema=vol.Schema(schema),
            description_placeholders={
                "hint": provider_hint(provider, self.hass.config.language),
                "name": self._trunk["name"],
            },
            errors=errors,
        )

    async def async_step_trunk_remove(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Anschluss entfernen."""
        try:
            names = [t["name"] for t in await async_get_trunks(self.hass)]
        except AppSetupError as err:
            return self.async_abort(reason=str(err))
        if not names:
            return self.async_abort(reason="no_trunks")
        if user_input is not None:
            try:
                await async_remove_trunk(self.hass, user_input["name"])
            except AppSetupError as err:
                return self.async_abort(reason=str(err))
            return self.async_create_entry(data=dict(self.config_entry.options))
        return self.async_show_form(
            step_id="trunk_remove",
            data_schema=vol.Schema(
                {
                    vol.Required("name"): SelectSelector(
                        SelectSelectorConfig(options=names, mode=SelectSelectorMode.DROPDOWN)
                    )
                }
            ),
        )

    async def async_step_ext_data(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Nebenstelle anlegen oder ändern."""
        errors: dict[str, str] = {}
        if user_input is not None:
            name = user_input["name"].strip()
            if not re.fullmatch(r"[0-9]{2,6}", name):
                errors["name"] = "invalid_ext"
            elif name in RESERVED_NUMBERS:
                errors["name"] = "extension_reserved"
            else:
                try:
                    await async_save_extension(
                        self.hass,
                        {
                            "name": name,
                            "label": (user_input.get("label") or "").strip(),
                            "password": user_input.get("password") or "",
                        },
                    )
                except AppSetupError as err:
                    errors["base"] = str(err)
                else:
                    return self.async_create_entry(data=dict(self.config_entry.options))
        return self.async_show_form(
            step_id="ext_data",
            data_schema=vol.Schema(
                {
                    vol.Required("name"): str,
                    vol.Optional("label"): str,
                    vol.Optional("password"): PASSWORD_SELECTOR,
                }
            ),
            errors=errors,
        )

    async def async_step_persons(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Für ausgewählte Personen aus Home Assistant je eine Nebenstelle anlegen."""
        try:
            exts = await async_get_extensions(self.hass)
        except AppSetupError as err:
            return self.async_abort(reason=str(err))
        labels = {str(e.get("label") or "").casefold() for e in exts}
        names = sorted(
            {
                state.name
                for state in self.hass.states.async_all("person")
                if state.name.casefold() not in labels
            }
        )
        if not names:
            return self.async_abort(reason="no_persons")
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input.get("persons"):
                errors["base"] = "persons_missing"
            else:
                try:
                    await async_add_person_extensions(self.hass, user_input["persons"])
                except AppSetupError as err:
                    errors["base"] = str(err)
                else:
                    return self.async_create_entry(data=dict(self.config_entry.options))
        return self.async_show_form(
            step_id="persons",
            data_schema=vol.Schema(
                {
                    vol.Required("persons"): SelectSelector(
                        SelectSelectorConfig(
                            options=names, multiple=True, mode=SelectSelectorMode.LIST
                        )
                    )
                }
            ),
            errors=errors,
        )

    async def async_step_ext_remove(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Nebenstelle entfernen."""
        try:
            names = [e["name"] for e in await async_get_extensions(self.hass)]
        except AppSetupError as err:
            return self.async_abort(reason=str(err))
        if not names:
            return self.async_abort(reason="no_extensions")
        if user_input is not None:
            try:
                await async_remove_extension(self.hass, user_input["name"])
            except AppSetupError as err:
                return self.async_abort(reason=str(err))
            await async_forget_extension(
                self.hass, self.config_entry, user_input["name"]
            )
            return self.async_create_entry(data=dict(self.config_entry.options))
        return self.async_show_form(
            step_id="ext_remove",
            data_schema=vol.Schema(
                {
                    vol.Required("name"): SelectSelector(
                        SelectSelectorConfig(options=names, mode=SelectSelectorMode.DROPDOWN)
                    )
                }
            ),
        )

    async def async_step_debug(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """SIP-Protokoll (Fehlersuche) der App ein- oder ausschalten."""
        errors: dict[str, str] = {}
        try:
            current = await async_get_debug(self.hass)
        except AppSetupError as err:
            return self.async_abort(reason=str(err))
        if user_input is not None:
            try:
                await async_set_debug(self.hass, bool(user_input["sip_debug"]))
            except AppSetupError as err:
                errors["base"] = str(err)
            else:
                return self.async_create_entry(data=dict(self.config_entry.options))
        return self.async_show_form(
            step_id="debug",
            data_schema=vol.Schema({vol.Required("sip_debug", default=current): bool}),
            errors=errors,
        )

    async def async_step_notify(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            # Die alte Einzelwahl ist in der Liste aufgegangen.
            return self.async_create_entry(
                data={k: v for k, v in user_input.items() if k != CONF_NOTIFY_SERVICE}
            )
        services = sorted(
            name
            for name in self.hass.services.async_services_for_domain("notify")
            if name != "send_message"
        )
        service_selector = SelectSelector(
            SelectSelectorConfig(
                options=services,
                multiple=True,
                custom_value=True,
                mode=SelectSelectorMode.DROPDOWN,
            )
        )
        options = self.config_entry.options
        return self.async_show_form(
            step_id="notify",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_NOTIFY_SERVICES,
                        description={"suggested_value": notify_services(self.config_entry)},
                    ): service_selector,
                    vol.Optional(
                        CONF_NOTIFY_ENTITIES,
                        description={"suggested_value": options.get(CONF_NOTIFY_ENTITIES)},
                    ): EntitySelector(EntitySelectorConfig(domain="notify", multiple=True)),
                    vol.Optional(
                        CONF_NOTIFY_OFFLINE,
                        default=options.get(CONF_NOTIFY_OFFLINE, True),
                    ): bool,
                    vol.Optional(
                        CONF_NOTIFY_LINK,
                        description={"suggested_value": options.get(CONF_NOTIFY_LINK)},
                    ): TextSelector(),
                    vol.Optional(
                        CONF_SPEAKERS,
                        description={"suggested_value": options.get(CONF_SPEAKERS)},
                    ): EntitySelector(
                        EntitySelectorConfig(domain="media_player", multiple=True)
                    ),
                    vol.Optional(
                        CONF_TTS_ENTITY,
                        description={"suggested_value": options.get(CONF_TTS_ENTITY)},
                    ): EntitySelector(EntitySelectorConfig(domain="tts")),
                }
            ),
        )


class SipHomePbxConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config Flow für SIP HomePBX."""

    VERSION = 1
    _discovered: dict[str, Any]

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> SipHomePbxOptionsFlow:
        """Liefere die Einstellungen der Integration."""
        return SipHomePbxOptionsFlow()

    async def _async_test(
        self, host: str, port: int, username: str, password: str
    ) -> str | None:
        """Teste die Verbindung. Gibt einen Fehlerschlüssel oder None zurück."""
        client = AriClient(
            async_get_clientsession(self.hass), host, port, username, password
        )
        try:
            await client.async_get_info()
        except AriAuthError:
            return "invalid_auth"
        except AriConnectionError:
            return "cannot_connect"
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Unerwarteter Fehler beim Verbindungstest")
            return "unknown"
        return None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Erster Schritt: Verbindung zur Anlage."""
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(
                f"{user_input[CONF_HOST]}:{user_input[CONF_PORT]}"
            )
            self._abort_if_unique_id_configured()
            error = await self._async_test(
                user_input[CONF_HOST],
                user_input[CONF_PORT],
                user_input[CONF_USERNAME],
                user_input[CONF_PASSWORD],
            )
            if error is None:
                return self.async_create_entry(
                    title=f"HomePBX ({user_input[CONF_HOST]})", data=user_input
                )
            errors["base"] = error

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST): str,
                    vol.Required(CONF_PORT, default=DEFAULT_PORT): int,
                    vol.Required(CONF_USERNAME): str,
                    vol.Required(CONF_PASSWORD): PASSWORD_SELECTOR,
                }
            ),
            errors=errors,
        )

    async def async_step_hassio(
        self, discovery_info: HassioServiceInfo
    ) -> ConfigFlowResult:
        """Die Asterisk-App meldet sich selbst (Supervisor-Erkennung)."""
        config = discovery_info.config
        data = {
            CONF_HOST: config[CONF_HOST],
            CONF_PORT: config[CONF_PORT],
            CONF_USERNAME: config[CONF_USERNAME],
            CONF_PASSWORD: config[CONF_PASSWORD],
        }
        # Eine bereits von Hand eingerichtete Anlage derselben App übernehmen.
        for entry in self._async_current_entries():
            if entry.unique_id == APP_UNIQUE_ID or entry.data.get(CONF_HOST) in (
                APP_HOSTS | {data[CONF_HOST]}
            ):
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates=data,
                    reason="already_configured",
                    # Die App meldet sich bei jedem Start. Ohne Änderung nicht neu laden.
                    reload_even_if_entry_is_unchanged=False,
                )
        await self.async_set_unique_id(APP_UNIQUE_ID)
        self._abort_if_unique_id_configured(updates=data)
        error = await self._async_test(
            data[CONF_HOST], data[CONF_PORT], data[CONF_USERNAME], data[CONF_PASSWORD]
        )
        if error is not None:
            return self.async_abort(reason=error)
        self._discovered = data
        return await self.async_step_hassio_confirm()

    async def async_step_hassio_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Einrichtung der gefundenen App bestätigen."""
        if user_input is not None:
            return self.async_create_entry(title="HomePBX", data=self._discovered)
        return self.async_show_form(step_id="hassio_confirm")

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Anmeldung wurde abgelehnt: Passwort neu eingeben."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Neues Passwort abfragen."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            error = await self._async_test(
                entry.data[CONF_HOST],
                entry.data[CONF_PORT],
                entry.data[CONF_USERNAME],
                user_input[CONF_PASSWORD],
            )
            if error is None:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_PASSWORD: user_input[CONF_PASSWORD]}
                )
            errors["base"] = error

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): PASSWORD_SELECTOR}),
            errors=errors,
        )
