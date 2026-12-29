"""Meldungen am Handy: Seite beim Antippen."""

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.sip_homepbx import notifier

PAGE = "/mein-dashboard/telefon"
CALL = {"name": "", "number": "123"}


def _entry(**options) -> MockConfigEntry:
    return MockConfigEntry(
        domain="sip_homepbx", options={"notify_services": ["mobile_app_test", "anderer"], **options}
    )


@pytest.mark.parametrize(
    ("options", "expected"),
    [({"notify_link": f" {PAGE} "}, PAGE), ({"notify_link": ""}, None), ({}, None)],
)
async def test_link(hass, options, expected) -> None:
    phone = async_mock_service(hass, "notify", "mobile_app_test")
    other = async_mock_service(hass, "notify", "anderer")
    entry = _entry(**options)
    await notifier.async_notify_text(hass, entry, "Titel", "Text", "tag")
    await notifier.async_notify_call(hass, entry, "missed", CALL)
    await hass.async_block_till_done()
    assert len(phone) == len(other) == 2
    for call in phone:
        assert call.data["data"].get("clickAction") == expected
        assert call.data["data"].get("url") == expected
    assert all("data" not in call.data for call in other)


async def test_answer_link_wins(hass, monkeypatch) -> None:
    phone = async_mock_service(hass, "notify", "mobile_app_test")
    monkeypatch.setattr(notifier, "answer_url", lambda *_: "/annehmen?x=1")
    await notifier.async_notify_call(hass, _entry(notify_link=PAGE), "incoming", CALL)
    await hass.async_block_till_done()
    assert phone[0].data["data"]["clickAction"] == "/annehmen?x=1"
    assert phone[0].data["data"]["url"] == "/annehmen?x=1"
