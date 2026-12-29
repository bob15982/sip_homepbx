"""Konstanten für SIP HomePBX."""

from homeassistant.const import Platform

DOMAIN = "sip_homepbx"

DEFAULT_PORT = 8088
SCAN_INTERVAL_SECONDS = 30

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.IMAGE,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TEXT,
]

STATE_OFFLINE = "offline"
STATE_IDLE = "idle"
STATE_IN_CALL = "in_call"

TRUNK_PREFIX = "trunk-"
TRUNK_REG_VARIABLE = "HOMEPBX_REG_"
TRUNK_PROVIDER_VARIABLE = "HOMEPBX_PROV_"

EVENTS_APP = "homepbx"
# Bei diesen Ereignissen der Anlage wird der Zustand sofort neu gelesen
REFRESH_EVENTS = {"ChannelCreated", "ChannelDestroyed", "EndpointStateChange"}
REFRESH_DELAY_SECONDS = 1
# Diese Nummern dürfen keine Nebenstelle sein
RESERVED_NUMBERS = {"110", "112", "115"}
CONF_NOTIFY_SERVICE = "notify_service"  # alt (0.5.0), einzelner Dienst
CONF_NOTIFY_SERVICES = "notify_services"
CONF_NOTIFY_ENTITIES = "notify_entities"
CONF_SPEAKERS = "speakers"
CONF_TTS_ENTITY = "tts_entity"
EVENT_CALL = f"{DOMAIN}_call"
EVENT_DOORBELL = f"{DOMAIN}_doorbell"
DOOR_USER_EVENT = "HomePBXDoor"
BLOCKED_USER_EVENT = "HomePBXBlocked"
APP_VERSION_VARIABLE = "HOMEPBX_APP"
REQUIRED_APP_VERSION = "0.17.0"
PUSH_APP_VERSION = "0.16.1"
LATE_OPEN_VARIABLE = "HOMEPBX_LATE_OPEN"
WEB_APP_VERSION = "0.15.0"
PUSH_VARIABLE = "HOMEPBX_PUSH"
LATE_CHANNEL_PREFIX = "Local/s@homepbx-late-"
RING_APP_VERSION = "0.14.0"
WEB_EXT_VARIABLE = "HOMEPBX_WEB"
WEB_KEY_VARIABLE = "HOMEPBX_WEB_KEY"
# So lange nach dem Start der Anlage kann die App-Version noch fehlen
BOOT_SECONDS = 60
TRUNK_CONTEXT_PREFIX = "from-trunk-"
NOTIFY_TAG = "sip_homepbx_call"

CONF_NOTIFY_OFFLINE = "notify_offline"
CONF_NOTIFY_LINK = "notify_link"
OFFLINE_AFTER_SECONDS = 120
# Nach einem Neustart der Anlage melden sich die Telefone erst nach bis zu 5 Minuten wieder an
RESTART_GRACE_SECONDS = 360
EVENT_EXTENSION = f"{DOMAIN}_extension"

FORWARD_VARIABLE = "HOMEPBX_FWD"
FORWARD_DEFAULT_SECONDS = 20
FORWARD_MIN_SECONDS = 1
FORWARD_MAX_SECONDS = 300

DIAL_VARIABLE = "HOMEPBX_DIAL"
DIAL_FAIL_VARIABLE = "HOMEPBX_DIALFAIL"
DIAL_LOCK_LIMIT = 6

VOICEMAIL_VARIABLE = "HOMEPBX_AB"
EVENT_VOICEMAIL = f"{DOMAIN}_voicemail"
VOICEMAIL_TAG = "sip_homepbx_voicemail"
