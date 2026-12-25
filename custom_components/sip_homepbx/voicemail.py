"""Anrufbeantworter: Einstellungen, Ansage und aufgenommene Nachrichten."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import re
import time
from uuid import uuid4
from datetime import datetime
from typing import TYPE_CHECKING, Any, Callable

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN

if TYPE_CHECKING:
    from .coordinator import PbxCoordinator

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
BASE_DIR = "/share/sip_homepbx"
MESSAGES_DIR = f"{BASE_DIR}/messages"
GREETING_STANDARD = f"{BASE_DIR}/greeting_std"  # Asterisk hängt ".wav" selbst an
GREETING_OWN = f"{BASE_DIR}/greeting_own"
AB_DEFAULT_SECONDS = 30
AB_MIN_SECONDS = 5
AB_MAX_SECONDS = 120
KEEP_MAX_DAYS = 365  # 0 = nie automatisch löschen
GREETING_MODES = ["standard", "own"]
DEFAULT_TEXT = (
    "Sie sind mit dem Anrufbeantworter verbunden. "
    "Bitte hinterlassen Sie nach dem Signalton eine Nachricht."
)
MAX_MESSAGES = 200
SPEECH_PREFIX = "say_"
MAX_SPEECH = 20
CONVERT_SECONDS = 30
MAX_TEXT = 255  # mehr erlaubt Home Assistant als Zustand nicht
RECORDING_SECONDS = 6  # so lange unverändert: Aufnahme ist fertig (die Anlage schreibt alle 2 s)
_NAME = re.compile(r"^(\d+)-([\w+]+)\.wav$")


class AnsweringMachine:
    """Schalter, Wartezeit, Ansage und die Liste der Nachrichten."""

    def __init__(
        self, hass: HomeAssistant, entry_id: str, on_change: Callable[[], None]
    ) -> None:
        self.hass = hass
        self._store: Store[dict] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.voicemail_{entry_id}")
        self._on_change = on_change
        self.enabled = False
        self.after = AB_DEFAULT_SECONDS
        self.keep_days = 0
        self.greeting = "standard"
        self.text = DEFAULT_TEXT
        self.messages: list[dict[str, Any]] = []
        self._known: set[str] | None = None

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.enabled = bool(data.get("enabled", False))
        try:
            after = int(data.get("after", AB_DEFAULT_SECONDS))
        except (TypeError, ValueError):
            after = AB_DEFAULT_SECONDS
        self.after = min(max(after, AB_MIN_SECONDS), AB_MAX_SECONDS)
        try:
            self.keep_days = min(max(int(data.get("keep_days", 0)), 0), KEEP_MAX_DAYS)
        except (TypeError, ValueError):
            self.keep_days = 0
        self.greeting = data.get("greeting") if data.get("greeting") in GREETING_MODES else "standard"
        self.text = str(data.get("text") or DEFAULT_TEXT)[:MAX_TEXT]

    async def async_save(self) -> None:
        await self._store.async_save(
            {
                "enabled": self.enabled,
                "after": self.after,
                "keep_days": self.keep_days,
                "greeting": self.greeting,
                "text": self.text,
            }
        )

    def wire_value(self) -> str:
        """Wert für die Anlage: "0" (aus) oder "1/Sekunden/Ansage-Datei ohne Endung"."""
        if not self.enabled:
            return "0"
        file = GREETING_OWN if self.greeting == "own" else GREETING_STANDARD
        if not os.path.exists(f"{file}.wav"):
            file = ""
        return f"1/{self.after}/{file}"

    # --- Nachrichten -------------------------------------------------

    def _scan(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        try:
            names = os.listdir(MESSAGES_DIR)
        except OSError:
            return result
        for name in names:
            match = _NAME.match(name)
            if not match:
                continue
            try:
                info = os.stat(os.path.join(MESSAGES_DIR, name))
            except OSError:
                continue
            if 0 <= time.time() - info.st_mtime < RECORDING_SECONDS:
                continue  # wird gerade noch aufgenommen
            if self.keep_days and time.time() - int(match.group(1)) > self.keep_days * 86400:
                _remove(os.path.join(MESSAGES_DIR, name))
                continue
            size = info.st_size
            number = "" if match.group(2) == "unbekannt" else match.group(2)
            result.append(
                {
                    "id": name,
                    "zeit": dt_util.utc_from_timestamp(int(match.group(1))).isoformat(),
                    "nummer": number,
                    "sekunden": max(0, round((size - 44) / 16000)),
                }
            )
        result.sort(key=lambda m: m["zeit"], reverse=True)
        return result[:MAX_MESSAGES]

    async def async_scan(self) -> list[dict[str, Any]]:
        """Lies den Ordner neu ein und gib neu angekommene Nachrichten zurück."""
        found = await self.hass.async_add_executor_job(self._scan)
        for message in found:
            message["name"] = ""
        ids = {m["id"] for m in found}
        new: list[dict[str, Any]] = []
        if self._known is not None:
            new = [m for m in found if m["id"] not in self._known]
        changed = ids != {m["id"] for m in self.messages}
        self._known = ids
        self.messages = found
        if changed:
            self._on_change()
        return new

    def _delete(self, wanted: str) -> int:
        count = 0
        for message in self._scan():
            if wanted == "all" or message["id"] == wanted:
                try:
                    os.remove(os.path.join(MESSAGES_DIR, message["id"]))
                    count += 1
                except OSError:
                    pass
        return count

    async def async_delete(self, wanted: str) -> int:
        count = await self.hass.async_add_executor_job(self._delete, wanted)
        await self.async_scan()
        return count

    def resolve(self, wanted: str | None) -> dict[str, Any] | None:
        """Nachricht nach Datei-ID, Nummer in der Liste (1 = neueste) oder die neueste."""
        if not self.messages:
            return None
        if not wanted:
            return self.messages[0]
        for message in self.messages:
            if message["id"] == wanted:
                return message
        if wanted.isdigit() and 1 <= int(wanted) <= len(self.messages):
            return self.messages[int(wanted) - 1]
        return None

    # --- Standardansage ---------------------------------------------

    async def async_make_greeting(self, tts_entity: str | None) -> bool:
        """Erzeuge die Standardansage mit der Sprachausgabe und wandle sie fürs Telefon um."""
        return await async_tts_to_wav(self.hass, tts_entity, self.text, GREETING_STANDARD)


def _write(path: str, data: bytes) -> None:
    with open(path, "wb") as handle:
        handle.write(data)


def _remove(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


def describe(message: dict[str, Any]) -> str:
    """Kurzer Text für Meldungen."""
    who = message.get("name") or message.get("nummer") or "einer unbekannten Nummer"
    when = dt_util.as_local(datetime.fromisoformat(message["zeit"])).strftime("%d.%m. %H:%M")
    return f"Neue Nachricht von {who} ({when}, {message['sekunden']} s)"


from homeassistant.helpers.device_registry import DeviceInfo  # noqa: E402
from homeassistant.helpers.entity import Entity  # noqa: E402


class VoicemailEntity(Entity):
    """Gemeinsame Basis der Entitäten zum Anrufbeantworter."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, coordinator: PbxCoordinator, entry_id: str, key: str) -> None:
        self.coordinator = coordinator
        self._attr_unique_id = f"{entry_id}_voicemail_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry_id)})

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )

    async def _changed(self, regreet: bool = False) -> None:
        machine = self.coordinator.voicemail
        if regreet and machine.greeting == "standard":
            await machine.async_make_greeting(self.coordinator.tts_entity())
        await machine.async_save()
        await self.coordinator.async_sync_voicemail()
        self.coordinator.async_update_listeners()


from aiohttp import web  # noqa: E402
from homeassistant.components.http import HomeAssistantView  # noqa: E402


class VoicemailView(HomeAssistantView):
    """Liefert eine Nachricht als Audiodatei (mit signiertem Link)."""

    url = f"/api/{DOMAIN}/voicemail/{{name}}"
    name = f"api:{DOMAIN}:voicemail"
    requires_auth = True

    async def get(self, request: web.Request, name: str) -> web.StreamResponse:
        if not _NAME.match(name):
            return web.Response(status=404)
        path = os.path.join(MESSAGES_DIR, name)
        hass: HomeAssistant = request.app["hass"]
        if not await hass.async_add_executor_job(os.path.isfile, path):
            return web.Response(status=404)
        return web.FileResponse(path, headers={"Content-Type": "audio/wav"})


def tts_language(hass: HomeAssistant, tts_entity: str) -> str | None:
    """Sprache in der Schreibweise der Sprachausgabe (de, de-DE oder de_DE)."""
    entity = hass.states.get(tts_entity) and hass.data["tts"].get_entity(tts_entity)
    supported = list(getattr(entity, "supported_languages", None) or [])
    wanted = hass.config.language
    if not supported or wanted in supported:
        return wanted
    base = wanted.lower().replace("_", "-").split("-")[0]
    same = [s for s in supported if s.lower().replace("_", "-").split("-")[0] == base]
    country = (hass.config.country or base).lower()
    same.sort(key=lambda s: not s.lower().endswith((f"-{country}", f"_{country}")))
    return same[0] if same else None


def _prune_speech() -> None:
    """Behalte nur die zuletzt benutzten Ansagen."""
    try:
        files = [
            os.path.join(BASE_DIR, n)
            for n in os.listdir(BASE_DIR)
            if n.startswith(SPEECH_PREFIX) and n.endswith(".wav")
        ]
        files.sort(key=os.path.getmtime, reverse=True)
        for path in files[MAX_SPEECH:]:
            _remove(path)
    except OSError:
        pass


def _touch(path: str) -> bool:
    """Gibt es die Datei schon? Dann als gerade benutzt markieren."""
    try:
        os.utime(path)
    except OSError:
        return False
    return True


async def async_speech_file(
    hass: HomeAssistant, tts_entity: str | None, text: str
) -> str | None:
    """Datei (ohne Endung) mit dem gesprochenen Text. Gleicher Text wird wiederverwendet.

    Jeder Text hat eine eigene Datei, damit sich zwei Ansagen nicht überschreiben.
    """
    if not tts_entity:
        return None
    key = hashlib.sha256(f"{tts_entity}|{hass.config.language}|{text}".encode()).hexdigest()[:16]
    base = f"{BASE_DIR}/{SPEECH_PREFIX}{key}"
    if await hass.async_add_executor_job(_touch, f"{base}.wav"):
        return base
    if not await async_tts_to_wav(hass, tts_entity, text, base):
        return None
    await hass.async_add_executor_job(_prune_speech)
    return base


async def async_tts_to_wav(
    hass: HomeAssistant, tts_entity: str | None, text: str, base: str
) -> bool:
    """Erzeuge Sprache aus Text und speichere sie als Telefon-WAV (8 kHz) unter base + ".wav"."""
    if not tts_entity:
        return False
    from homeassistant.components import tts  # noqa: PLC0415

    try:
        source = tts.generate_media_source_id(
            hass, message=text, engine=tts_entity, language=tts_language(hass, tts_entity)
        )
        _ext, audio = await tts.async_get_media_source_audio(hass, source)
        await hass.async_add_executor_job(os.makedirs, BASE_DIR, 0o755, True)
        raw = f"{base}.{uuid4().hex[:8]}.src"
        await hass.async_add_executor_job(_write, raw, audio)
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg", "-y", "-loglevel", "error", "-i", raw,
            "-ar", "8000", "-ac", "1", "-acodec", "pcm_s16le", f"{base}.wav",
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            _out, err = await asyncio.wait_for(proc.communicate(), CONVERT_SECONDS)
        except TimeoutError:
            proc.kill()
            await proc.wait()
            raise
        finally:
            await hass.async_add_executor_job(_remove, raw)
        if proc.returncode != 0:
            _LOGGER.warning("Sprache konnte nicht umgewandelt werden: %s", err.decode()[:200])
            return False
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("Sprache konnte nicht erzeugt werden: %s", err)
        return False
    return True
