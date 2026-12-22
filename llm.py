"""Chat completion client for NVIDIA NIM and Ollama.

Both providers are reached over HTTP. No model library is imported, so the
process stays small. Replies can be streamed token by token.
"""

from __future__ import annotations

import base64
import json
from typing import Callable

import requests

import config


class LLMError(RuntimeError):
    """A problem the user can read and act on."""


def _nim_headers(key: str) -> dict:
    return {
        "Authorization": f"Bearer {key}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }


def _text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(part.get("text", "") for part in content if isinstance(part, dict))
    return ""


def _nim_chat(
    settings: dict,
    messages: list,
    on_delta: Callable[[str], None] | None,
    temperature: float,
    max_tokens: int,
    timeout: int,
    stop: Callable[[], bool] | None = None,
) -> str:
    key = config.api_key(settings)
    if not key:
        raise LLMError(
            "No NVIDIA API key. Set NVIDIA_API_KEY, or paste a key under the "
            "NVIDIA NIM settings in this window."
        )

    url = str(settings.get("nim_base_url") or config.NIM_BASE_URL).rstrip("/") + "/chat/completions"
    payload = {
        "model": settings.get("nim_model") or config.DEFAULT_NIM_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": on_delta is not None,
    }

    try:
        response = requests.post(
            url, headers=_nim_headers(key), json=payload,
            stream=on_delta is not None, timeout=timeout,
        )
    except requests.RequestException as exc:
        raise LLMError(f"Cannot reach NVIDIA NIM: {exc}") from exc

    with response:
        if response.status_code != 200:
            raise LLMError(_nim_error(response))

        if on_delta is None:
            data = response.json()
            choices = data.get("choices") or []
            if not choices:
                raise LLMError("NVIDIA NIM returned an empty reply.")
            return _text_of(choices[0].get("message", {}).get("content")).strip()

        parts: list[str] = []
        for line in response.iter_lines(decode_unicode=True):
            if stop is not None and stop():
                break
            if not line or not line.startswith("data:"):
                continue
            chunk = line[5:].strip()
            if chunk == "[DONE]":
                break
            try:
                event = json.loads(chunk)
            except ValueError:
                continue
            choices = event.get("choices") or []
            piece = _text_of((choices[0].get("delta") or {}).get("content")) if choices else ""
            if piece:
                parts.append(piece)
                on_delta(piece)
        return "".join(parts).strip()


def _nim_error(response) -> str:
    detail = ""
    try:
        body = response.json()
        detail = body.get("detail") or body.get("message") or ""
        if isinstance(detail, list):
            detail = " ".join(str(item) for item in detail[:2])
    except ValueError:
        detail = response.text[:300]

    if response.status_code in (401, 403):
        return f"NVIDIA NIM rejected the API key ({response.status_code}). {detail}".strip()
    if response.status_code == 404:
        return f"Model not found on NVIDIA NIM. Pick another model. {detail}".strip()
    if response.status_code == 429:
        return "NVIDIA NIM rate limit reached. Wait a moment and try again."
    return f"NVIDIA NIM error {response.status_code}: {detail}".strip()


def _ollama_chat(
    settings: dict,
    messages: list,
    on_delta: Callable[[str], None] | None,
    temperature: float,
    max_tokens: int,
    timeout: int,
    stop: Callable[[], bool] | None = None,
) -> str:
    url = config.ollama_url(settings) + "/api/chat"
    payload = {
        "model": settings.get("ollama_model") or config.DEFAULT_OLLAMA_MODEL,
        "messages": messages,
        "stream": on_delta is not None,
        "options": {"temperature": temperature, "num_predict": max_tokens, "num_ctx": 4096},
    }

    try:
        response = requests.post(url, json=payload, stream=on_delta is not None, timeout=timeout)
    except requests.RequestException as exc:
        raise LLMError(
            f"Cannot reach Ollama at {config.ollama_url(settings)}. Is `ollama serve` running? ({exc})"
        ) from exc

    with response:
        if response.status_code != 200:
            raise LLMError(f"Ollama error {response.status_code}: {response.text[:300]}")

        if on_delta is None:
            return str(response.json().get("message", {}).get("content", "")).strip()

        parts: list[str] = []
        for line in response.iter_lines(decode_unicode=True):
            if stop is not None and stop():
                break
            if not line:
                continue
            try:
                event = json.loads(line)
            except ValueError:
                continue
            piece = event.get("message", {}).get("content", "")
            if piece:
                parts.append(piece)
                on_delta(piece)
            if event.get("done"):
                break
        return "".join(parts).strip()


class StreamGuard:
    """Keeps the first streamed characters back, so a tool call stays hidden."""

    def __init__(self, put: Callable[[tuple], None]):
        self.put = put
        self.buffer: list[str] = []
        self.shown = False

    def reset(self) -> None:
        self.buffer = []
        self.shown = False

    def __call__(self, piece: str) -> None:
        if self.shown:
            self.put(("delta", piece))
            return

        self.buffer.append(piece)
        prefix = "".join(self.buffer).lstrip().lower()
        if prefix.startswith("tool:") or (len(prefix) < 5 and "tool:".startswith(prefix)):
            return

        self.shown = True
        self.put(("delta", "".join(self.buffer)))


class Client:
    """One chat client for the provider chosen in the settings."""

    def __init__(self, settings: dict):
        self.settings = settings

    @property
    def provider(self) -> str:
        return self.settings.get("provider", "nim")

    def chat(
        self,
        messages: list,
        on_delta: Callable[[str], None] | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        timeout: int = 120,
        stop: Callable[[], bool] | None = None,
    ) -> str:
        temperature = float(self.settings.get("temperature", 0.4)) if temperature is None else temperature
        max_tokens = int(self.settings.get("max_tokens", 400)) if max_tokens is None else max_tokens

        if self.provider == "ollama":
            return _ollama_chat(self.settings, messages, on_delta, temperature, max_tokens, timeout, stop)
        return _nim_chat(self.settings, messages, on_delta, temperature, max_tokens, timeout, stop)

    def vision(self, image_bytes: bytes, prompt: str, timeout: int = 120) -> str:
        image = base64.b64encode(image_bytes).decode("ascii")

        if self.provider == "ollama":
            messages = [{"role": "user", "content": prompt, "images": [image]}]
            settings = dict(self.settings)
            settings["ollama_model"] = (
                self.settings.get("ollama_vision_model")
                or self.settings.get("ollama_model")
            )
            return _ollama_chat(settings, messages, None, 0.2, 300, timeout)

        model = self.settings.get("nim_vision_model") or config.DEFAULT_NIM_VISION_MODEL
        messages = [{
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image}"}},
            ],
        }]
        key = config.api_key(self.settings)
        if not key:
            raise LLMError("No NVIDIA API key. Set NVIDIA_API_KEY or paste a key in this window.")

        url = str(self.settings.get("nim_base_url") or config.NIM_BASE_URL).rstrip("/") + "/chat/completions"
        try:
            response = requests.post(
                url, headers=_nim_headers(key),
                json={"model": model, "messages": messages, "max_tokens": 300, "temperature": 0.2},
                timeout=timeout,
            )
        except requests.RequestException as exc:
            raise LLMError(f"Cannot reach NVIDIA NIM: {exc}") from exc

        if response.status_code != 200:
            raise LLMError(_nim_error(response))

        choices = response.json().get("choices") or []
        if not choices:
            raise LLMError("NVIDIA NIM returned an empty reply.")
        return _text_of(choices[0].get("message", {}).get("content")).strip()

    def list_models(self, timeout: int = 20) -> list[str]:
        if self.provider == "ollama":
            try:
                response = requests.get(config.ollama_url(self.settings) + "/api/tags", timeout=timeout)
            except requests.RequestException as exc:
                raise LLMError(f"Cannot reach Ollama: {exc}") from exc
            if response.status_code != 200:
                raise LLMError(f"Ollama error {response.status_code}.")
            names = [m.get("name", "") for m in response.json().get("models", [])]
            return sorted(name for name in names if name)

        key = config.api_key(self.settings)
        if not key:
            raise LLMError("Add an NVIDIA API key first.")
        url = str(self.settings.get("nim_base_url") or config.NIM_BASE_URL).rstrip("/") + "/models"
        try:
            response = requests.get(url, headers=_nim_headers(key), timeout=timeout)
        except requests.RequestException as exc:
            raise LLMError(f"Cannot reach NVIDIA NIM: {exc}") from exc
        if response.status_code != 200:
            raise LLMError(_nim_error(response))
        return sorted(item.get("id", "") for item in response.json().get("data", []) if item.get("id"))

    def check(self) -> str:
        """Return a short status text. Raise LLMError when unusable."""
        if self.provider == "ollama":
            url = config.ollama_url(self.settings)
            try:
                response = requests.get(url + "/api/tags", timeout=8)
            except requests.RequestException as exc:
                raise LLMError(f"Cannot reach Ollama at {url}. Is `ollama serve` running?") from exc
            if response.status_code != 200:
                raise LLMError(f"Ollama answered {response.status_code}.")
            return f"Ollama ready at {url}"

        models = self.list_models(timeout=10)
        return f"NVIDIA NIM ready ({len(models)} models)"
