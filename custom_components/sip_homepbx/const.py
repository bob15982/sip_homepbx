"""Konstanten für SIP HomePBX."""

from homeassistant.const import Platform

DOMAIN = "sip_homepbx"

DEFAULT_PORT = 8088
SCAN_INTERVAL_SECONDS = 30

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR]
