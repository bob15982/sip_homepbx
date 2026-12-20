"""Konstanten für SIP HomePBX."""

from homeassistant.const import Platform

DOMAIN = "sip_homepbx"

DEFAULT_PORT = 8088
SCAN_INTERVAL_SECONDS = 30

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.SENSOR]

STATE_OFFLINE = "offline"
STATE_IDLE = "idle"
STATE_IN_CALL = "in_call"

TRUNK_PREFIX = "trunk-"
