"""Gemeinsame Hilfen für die Tests."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import custom_components
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.setup import async_setup_component

custom_components.__path__.append(str(Path(__file__).parent.parent / "custom_components"))

GLOBALS = {"HOMEPBX_APP": "0.17.0", "HOMEPBX_WEB": "70", "HOMEPBX_WEB_KEY": "nur-ein-test"}


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations: None) -> None:
    """Eigene Integrationen laden."""


@pytest.fixture(autouse=True)
def mock_bluetooth_adapters() -> None:
    """Bluetooth wird hier nicht gebraucht."""


class FakePbx:
    """Spielt die Schnittstelle der Anlage nach."""

    def __init__(self) -> None:
        self.globals = dict(GLOBALS)
        self.endpoints: list[dict[str, Any]] = [
            {"resource": "10", "state": "online", "channel_ids": []},
            {"resource": "20", "state": "offline", "channel_ids": []},
            {"resource": "70", "state": "online", "channel_ids": []},
            {"resource": "trunk-test", "state": "online", "channel_ids": []},
        ]
        self.channels: list[dict[str, Any]] = []
        self.originate = AsyncMock()
        self.on_event = None
        self.on_connect = None

    async def listen(self, _app: str, on_event: Any, on_connect: Any = None) -> None:
        self.on_event, self.on_connect = on_event, on_connect


@pytest.fixture
async def pbx(hass, tmp_path):
    """Eine eingerichtete Integration mit nachgespielter Anlage."""
    fake = FakePbx()
    base = "custom_components.sip_homepbx"

    async def get_global(_self: Any, name: str) -> str | None:
        return fake.globals.get(name)

    async def set_global(_self: Any, name: str, value: str) -> None:
        fake.globals[name] = value

    async def info(_self: Any) -> dict[str, Any]:
        return {"system": {"version": "22"}, "status": {"startup_time": "2020-01-01T00:00:00+00:00"}}

    async def endpoints(_self: Any) -> list[dict[str, Any]]:
        return fake.endpoints

    async def channels(_self: Any) -> list[dict[str, Any]]:
        return fake.channels

    async def listen(_self: Any, *args: Any) -> None:
        await fake.listen(*args)

    client = f"{base}.api.AriClient"
    hass.config.components.add("frontend")
    hass.data["frontend_extra_module_url"] = set()
    assert await async_setup_component(hass, "http", {"http": {}})
    fake.messages = tmp_path / "messages"
    fake.messages.mkdir()
    with (
        patch(f"{client}.async_get_global", get_global),
        patch(f"{client}.async_set_global", set_global),
        patch(f"{client}.async_get_info", info),
        patch(f"{client}.async_get_endpoints", endpoints),
        patch(f"{client}.async_get_channels", channels),
        patch(f"{client}.async_listen_events", listen),
        patch(f"{client}.async_originate", fake.originate),
        patch(f"{base}.voicemail.MESSAGES_DIR", str(fake.messages)),
    ):
        entry = MockConfigEntry(
            domain="sip_homepbx",
            data={"host": "127.0.0.1", "port": 8088, "username": "test", "password": "nur-ein-test"},
        )
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        fake.entry = entry
        yield fake
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
