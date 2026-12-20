"""Einrichtung über die Oberfläche (Config Flow)."""

from __future__ import annotations

from collections.abc import Mapping
import logging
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

from .api import AriAuthError, AriClient, AriConnectionError
from .const import (
    CONF_NOTIFY_ENTITIES,
    CONF_NOTIFY_OFFLINE,
    CONF_NOTIFY_SERVICE,
    CONF_NOTIFY_SERVICES,
    CONF_SPEAKERS,
    CONF_TTS_ENTITY,
    DEFAULT_PORT,
    DOMAIN,
)
from .notifier import notify_services

_LOGGER = logging.getLogger(__name__)

APP_UNIQUE_ID = "homepbx_app"
APP_HOSTS = {"127.0.0.1", "localhost"}

PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


class SipHomePbxOptionsFlow(OptionsFlowWithReload):
    """Einstellungen: Meldung bei eingehenden Anrufen."""

    async def async_step_init(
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
            step_id="init",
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
                    entry, data_updates=data, reason="already_configured"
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
