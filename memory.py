"""Long-term facts and a short chat history, saved in one JSON file."""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime

import config

MAX_HISTORY = 40
MAX_CONTEXT_MESSAGES = 8


class Memory:
    def __init__(self, path=config.MEMORY_FILE):
        self.path = path
        self.lock = threading.RLock()
        self.facts: dict[str, str] = {}
        self.history: list[dict] = []
        self._load()

    def _load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return

        if isinstance(data, list):
            self.history = data[-MAX_HISTORY:]
        elif isinstance(data, dict):
            facts = data.get("facts")
            history = data.get("history")
            if isinstance(facts, dict):
                self.facts = {str(k): str(v) for k, v in facts.items()}
            if isinstance(history, list):
                self.history = history[-MAX_HISTORY:]

    def _save(self) -> None:
        payload = {"facts": self.facts, "history": self.history[-MAX_HISTORY:]}
        temp = str(self.path) + ".tmp"
        try:
            with open(temp, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=2, ensure_ascii=False)
            os.replace(temp, self.path)
        except OSError as exc:
            print("Memory save failed:", exc)

    def remember(self, key: str, value: str) -> None:
        with self.lock:
            self.facts[key] = value
            self._save()

    def add(self, role: str, content: str) -> None:
        with self.lock:
            self.history.append({
                "role": role,
                "content": content,
                "time": datetime.now().isoformat(timespec="seconds"),
            })
            self.history = self.history[-MAX_HISTORY:]
            self._save()

    def context(self) -> str:
        with self.lock:
            facts = dict(self.facts)

        if not facts:
            return ""
        lines = "\n".join(f"- {key}: {value}" for key, value in facts.items())
        return "Known facts about the user:\n" + lines

    def recent(self, limit: int = MAX_CONTEXT_MESSAGES) -> list[dict]:
        with self.lock:
            history = list(self.history)[-limit:]
        return [{"role": item["role"], "content": item["content"]} for item in history]

    def learn(self, text: str) -> str | None:
        """Pick up simple personal facts from what the user said."""
        lower = text.lower().strip()

        patterns = (
            ("my name is", "user_name", "Got it, I will remember your name is {}."),
            ("my favourite game is", "favourite_game", "Noted, your favourite game is {}."),
            ("my favorite game is", "favourite_game", "Noted, your favorite game is {}."),
            ("i live in", "location", "Noted, you live in {}."),
        )

        for marker, key, reply in patterns:
            index = lower.find(marker)
            if index == -1:
                continue
            value = text[index + len(marker):].strip(" .!")
            if value:
                self.remember(key, value)
                return reply.format(value)

        if "i am" in lower and "years old" in lower:
            value = lower.split("i am")[-1].split("years")[0].strip(" .!")
            if value.isdigit():
                self.remember("age", value)
                return f"Okay, I will remember you are {value} years old."

        return None
