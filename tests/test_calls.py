"""Laufende Gespräche und Meldungen."""

from __future__ import annotations

from .events import NUMBER, TRUNK, channel, dial, gone


def _status(hass) -> dict:
    return next(
        s.attributes for s in hass.states.async_all("sensor") if s.attributes.get("nummer") == "10"
    )


async def test_call_from_home_assistant(hass, pbx) -> None:
    await hass.services.async_call(
        "sip_homepbx", "call", {"extension": "10", "number": NUMBER}, blocking=True
    )
    assert pbx.originate.await_count == 1
    phone, out = channel("10"), channel("trunk-test")
    pbx.on_event(dial(None, phone))
    assert _status(hass)["gespraech"]["phase"] == "klingelt"
    assert _status(hass)["gespraech"]["nummer"] == NUMBER
    pbx.on_event(dial(None, phone, "ANSWER"))
    assert _status(hass)["gespraech"]["phase"] == "waehlt"
    pbx.on_event(dial(phone, out, "", f"{NUMBER}@trunk-test"))
    pbx.on_event(dial(phone, out, "ANSWER"))
    call = _status(hass)["gespraech"]
    assert call["phase"] == "verbunden" and call["seit"]
    pbx.on_event(gone(phone))
    assert "gespraech" not in _status(hass)


async def test_call_events(hass, pbx) -> None:
    seen = []
    hass.bus.async_listen("sip_homepbx_call", lambda e: seen.append(e.data["type"]))
    phone = channel("10")
    for event in (dial(TRUNK, phone), dial(TRUNK, phone, "ANSWER"), gone(phone), gone(TRUNK)):
        pbx.on_event(event)
    await hass.async_block_till_done()
    assert seen == ["incoming", "answered", "ended"]


async def test_lost_end_after_reconnect(hass, pbx) -> None:
    """Endet ein Anruf während einer Unterbrechung, darf er nicht hängen bleiben."""
    seen = []
    hass.bus.async_listen("sip_homepbx_call", lambda e: seen.append(e.data["type"]))
    pbx.on_event(dial(TRUNK, channel("10")))
    pbx.channels = []
    await pbx.on_connect()
    await hass.async_block_till_done()
    assert seen == ["incoming", "missed"]


async def test_offline_extension(hass, pbx) -> None:
    import pytest
    from homeassistant.exceptions import ServiceValidationError

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "sip_homepbx", "call", {"extension": "20", "number": NUMBER}, blocking=True
        )
