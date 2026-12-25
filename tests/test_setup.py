"""Einrichtung, Rechte, Aufbewahrung und Passwort."""

from __future__ import annotations

import json
from pathlib import Path
import re
import time
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockUser

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context
from homeassistant.exceptions import Unauthorized

ROOT = Path(__file__).parent.parent / "custom_components" / "sip_homepbx"


async def test_reload(hass, pbx) -> None:
    assert await hass.config_entries.async_reload(pbx.entry.entry_id)
    assert pbx.entry.state is ConfigEntryState.LOADED


@pytest.mark.parametrize(
    ("service", "data"),
    [
        ("add_extension", {"number": "55"}),
        ("create_qr", {"extension": "10"}),
        ("remove_extension", {"extension": "10", "confirm": True}),
    ],
)
async def test_admin_only(hass, pbx, service: str, data: dict) -> None:
    user = MockUser(is_owner=False).add_to_hass(hass)
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            "sip_homepbx", service, data, blocking=True, context=Context(user_id=user.id)
        )


async def test_keep_days(hass, pbx) -> None:
    now = int(time.time())
    old, new = f"{now - 10 * 86400}-0302312501.wav", f"{now - 3600}-0302312501.wav"
    for name in (old, new):
        (pbx.messages / name).write_bytes(b"0" * 100)
    machine = pbx.entry.runtime_data.voicemail
    with patch("custom_components.sip_homepbx.voicemail.RECORDING_SECONDS", 0):
        await machine.async_scan()
        assert len(machine.messages) == 2  # ab Werk wird nichts gelöscht
        machine.keep_days = 7
        await machine.async_scan()
    assert [m["id"] for m in machine.messages] == [new]
    assert not (pbx.messages / old).exists()


@pytest.mark.parametrize(
    ("host", "reason"), [("172.30.32.1", None), ("192.0.2.5", "not_app"), ("pbx.example", "not_app")]
)
async def test_renew_only_own_app(hass, pbx, host, reason) -> None:
    options = hass.config_entries.options
    hass.config_entries.async_update_entry(pbx.entry, data={**pbx.entry.data, "host": host})
    flow = await options.async_init(pbx.entry.entry_id)
    flow = await options.async_configure(flow["flow_id"], {"next_step_id": "renew_key"})
    assert flow.get("reason") == reason


async def test_renew_password(hass, pbx) -> None:
    entry = pbx.entry

    async def renew(_hass) -> str:
        assert entry.state is ConfigEntryState.NOT_LOADED
        return "neu-nur-ein-test"

    options = hass.config_entries.options
    flow = await options.async_init(entry.entry_id)
    flow = await options.async_configure(flow["flow_id"], {"next_step_id": "renew_key"})
    with patch("custom_components.sip_homepbx.config_flow.async_renew_ari_password", renew):
        flow = await options.async_configure(flow["flow_id"], {})
    assert flow["reason"] == "key_renewed"
    assert entry.data["password"] == "neu-nur-ein-test"
    assert entry.state is ConfigEntryState.LOADED


def test_versions_match() -> None:
    version = json.loads((ROOT / "manifest.json").read_text())["version"]
    assert f'CARD_VERSION = "{version}"' in (ROOT / "webphone.py").read_text()
    assert f'VERSION = "{version}"' in (ROOT / "frontend" / "sip-homepbx-card.js").read_text()
    assert f"## {version}\n" in (ROOT.parent.parent / "CHANGELOG.md").read_text()


def test_translations_complete() -> None:
    def keys(data: dict, path: str = "") -> set[str]:
        return {
            k
            for name, value in data.items()
            for k in (keys(value, f"{path}/{name}") if isinstance(value, dict) else {f"{path}/{name}"})
        }

    de, en = (json.loads((ROOT / "translations" / f"{x}.json").read_text()) for x in ("de", "en"))
    assert keys(de) == keys(en)


def test_card_texts_translated() -> None:
    front = ROOT / "frontend"
    english = (front / "sip-homepbx-en.js").read_text()
    used = set(re.findall(r'\bt\("((?:[^"\\]|\\.)*)"', (front / "sip-homepbx-card.js").read_text()))
    assert len(used) > 150
    assert not [text for text in used if f'"{text}": ' not in english]
