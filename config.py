"""Paths, defaults and settings storage for the assistant.

Settings live in a small JSON file in the user's data folder. The NVIDIA API
key is read from the environment first, then from that file.
"""

from __future__ import annotations

import json
import os
import stat
import sys
from pathlib import Path

APP_NAME = "AIAssistant"

NIM_BASE_URL = "https://integrate.api.nvidia.com/v1"
DEFAULT_NIM_MODEL = "meta/llama-3.1-8b-instruct"
DEFAULT_NIM_VISION_MODEL = "meta/llama-3.2-11b-vision-instruct"
DEFAULT_OLLAMA_MODEL = "gemma3:4b"


def _data_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")

    path = base / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


DATA_DIR = _data_dir()
SETTINGS_FILE = DATA_DIR / "settings.json"
MEMORY_FILE = DATA_DIR / "memory.json"
NOTES_FILE = DATA_DIR / "notes.txt"

DEFAULTS = {
    "provider": "nim",  # "nim" or "ollama"
    "nim_key": "",
    "nim_base_url": NIM_BASE_URL,
    "nim_model": DEFAULT_NIM_MODEL,
    "nim_vision_model": DEFAULT_NIM_VISION_MODEL,
    "ollama_host": "http://127.0.0.1:11434",
    "ollama_model": DEFAULT_OLLAMA_MODEL,
    "ollama_vision_model": "llava:7b",
    "speak_replies": False,
    "temperature": 0.4,
    "max_tokens": 400,
    "confirm_actions": True,
    "auto_fallback": True,
    "custom_commands": {},
    "screenshot_hotkey": "ctrl+alt+s",
    "selection_hotkey": "ctrl+alt+a",
}


def api_key(settings: dict) -> str:
    """Return the NVIDIA key. Environment wins over the saved value."""
    for name in ("NVIDIA_API_KEY", "NIM_API_KEY"):
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return str(settings.get("nim_key", "")).strip()


def ollama_url(settings: dict) -> str:
    host = str(settings.get("ollama_host") or DEFAULTS["ollama_host"]).strip()
    if not host.startswith(("http://", "https://")):
        host = "http://" + host
    return host.rstrip("/")


def load_settings() -> dict:
    data = dict(DEFAULTS)
    try:
        saved = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        if isinstance(saved, dict):
            data.update({k: v for k, v in saved.items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass

    if data.get("provider") not in ("nim", "ollama"):
        data["provider"] = "nim"
    if not isinstance(data.get("custom_commands"), dict):
        data["custom_commands"] = {}
    return data


def save_settings(settings: dict) -> None:
    payload = {key: settings.get(key, value) for key, value in DEFAULTS.items()}
    temp = SETTINGS_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    os.replace(temp, SETTINGS_FILE)
    try:
        os.chmod(SETTINGS_FILE, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass
