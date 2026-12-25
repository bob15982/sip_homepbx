"""Anrufliste und Gründe für gescheiterte Anrufe."""

from __future__ import annotations

import pytest

from .events import NUMBER, TRUNK, channel, dial, gone


@pytest.mark.parametrize(
    ("status", "cause", "reason"),
    [
        ("BUSY", 17, "besetzt"),
        ("NOANSWER", 19, "keine_antwort"),
        ("NOANSWER", 1, "falsche_nummer"),
        ("NOANSWER", 21, "abgelehnt"),
        ("CONGESTION", 34, "nicht_erreichbar"),
        ("CHANUNAVAIL", 0, "nicht_erreichbar"),
        ("CANCEL", 16, "aufgelegt"),
        ("", 16, "aufgelegt"),
    ],
)
async def test_reason(hass, pbx, status: str, cause: int, reason: str) -> None:
    log = pbx.entry.runtime_data.calllog
    phone, out = channel("10"), channel("trunk-test")
    pbx.on_event(dial(phone, out, "", f"{NUMBER}@trunk-test"))
    if status:
        pbx.on_event(dial(phone, out, status))
    pbx.on_event(gone(out, cause))
    pbx.on_event(gone(phone))
    entry = log.entries[0]
    assert (entry["richtung"], entry["nummer"], entry["dauer"]) == ("ausgehend", NUMBER, 0)
    assert entry["grund"] == reason
    assert not log._peers and not log.channels


async def test_answered_has_no_reason(hass, pbx) -> None:
    phone, out = channel("10"), channel("trunk-test")
    pbx.on_event(dial(phone, out, "", f"{NUMBER}@trunk-test"))
    pbx.on_event(dial(phone, out, "ANSWER"))
    pbx.on_event(gone(out))
    pbx.on_event(gone(phone))
    assert "grund" not in pbx.entry.runtime_data.calllog.entries[0]


async def test_missed(hass, pbx) -> None:
    phone = channel("10")
    pbx.on_event(dial(TRUNK, phone))
    pbx.on_event(dial(TRUNK, phone, "CANCEL"))
    pbx.on_event(gone(phone))
    pbx.on_event(gone(TRUNK))
    entry = pbx.entry.runtime_data.calllog.entries[0]
    assert entry["richtung"] == "verpasst"
    assert "grund" not in entry


async def test_blocked(hass, pbx) -> None:
    event = {"type": "ChannelUserevent", "eventname": "HomePBXBlocked", "channel": channel("10")}
    pbx.on_event({**event, "userevent": {"Reason": "ausland", "Number": "0041000"}})
    pbx.on_event({**event, "userevent": {"Reason": "quatsch", "Number": "1"}})
    entries = pbx.entry.runtime_data.calllog.entries
    assert [e["grund"] for e in entries] == ["gesperrt", "gesperrt_ausland"]
    assert entries[1]["nebenstelle"] == "10"
