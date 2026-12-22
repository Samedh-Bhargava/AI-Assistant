"""Fast local routing for common commands.

These answers need no model call, which keeps replies instant and saves
requests. Everything else goes to the model.
"""

from __future__ import annotations

import re

SITES = {
    "youtube": "youtube.com",
    "google": "google.com",
    "github": "github.com",
    "gmail": "mail.google.com",
    "chatgpt": "chatgpt.com",
    "spotify": "open.spotify.com",
    "netflix": "netflix.com",
    "instagram": "instagram.com",
    "reddit": "reddit.com",
}

SIMPLE = {
    "mute": ("mute_volume", ""),
    "mute volume": ("mute_volume", ""),
    "mute sound": ("mute_volume", ""),
    "unmute": ("unmute_volume", ""),
    "unmute volume": ("unmute_volume", ""),
    "unmute sound": ("unmute_volume", ""),
    "what time is it": ("get_time", ""),
    "time": ("get_time", ""),
    "what is the date": ("get_date", ""),
    "what's the date": ("get_date", ""),
    "date": ("get_date", ""),
    "today's date": ("get_date", ""),
    "battery": ("battery_status", ""),
    "battery status": ("battery_status", ""),
    "internet": ("internet_status", ""),
    "internet status": ("internet_status", ""),
    "am i online": ("internet_status", ""),
    "system status": ("system_status", ""),
    "cpu usage": ("system_status", ""),
    "how is my pc": ("system_status", ""),
    "screenshot": ("screenshot", ""),
    "take a screenshot": ("screenshot", ""),
    "lock": ("lock_pc", ""),
    "lock the pc": ("lock_pc", ""),
    "lock my pc": ("lock_pc", ""),
}


def fast_route(text: str, custom: dict | None = None) -> tuple[str, str] | None:
    lower = (text or "").lower().strip().rstrip("?.!")

    if custom:
        phrase = lower.removeprefix("run ").strip()
        spec = custom.get(lower) or custom.get(phrase)
        if spec:
            name, _, param = str(spec).partition(":")
            if name.strip():
                return name.strip(), param.strip()

    for site, url in SITES.items():
        if lower in (site, f"open {site}"):
            return "open_website", url

    if lower in SIMPLE:
        return SIMPLE[lower]

    match = re.fullmatch(r"(?:set\s+)?volume\s+(?:to\s+)?(\d{1,3})\s*%?", lower)
    if match:
        return "set_volume", match.group(1)

    match = re.fullmatch(r"(?:set\s+)?brightness\s+(?:to\s+)?(\d{1,3})\s*%?", lower)
    if match:
        return "set_brightness", match.group(1)

    if re.search(r"\d\s*[+\-*/^]\s*\d", lower):
        return "calculate", lower

    return None
