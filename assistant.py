"""AI Assistant: a light desktop assistant with NVIDIA NIM or Ollama.

Start it with:  python assistant.py

The window has a provider switch. NVIDIA NIM runs the model in the cloud, so
it uses almost no local compute. Ollama runs a local model when you prefer
privacy or offline use.
"""

from __future__ import annotations

import queue
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

import config
import llm
import tools
from memory import Memory
from router import fast_route

# ---------------------------------------------------------------- theme

BG = "#0b0d12"
PANEL = "#141821"
PANEL_2 = "#1b2029"
BORDER = "#252c39"
TEXT = "#e6e9ef"
MUTED = "#8b93a1"
ACCENT = "#76b900"
ACCENT_SOFT = "#9be000"
ORANGE = "#e58a3a"
ERROR = "#ef6b6b"

FONT = "DejaVu Sans"
FONT_BOLD = ("DejaVu Sans", 11, "bold")
FONT_SMALL = ("DejaVu Sans", 9)
FONT_TITLE = ("DejaVu Sans", 16, "bold")
FONT_CHAT = ("DejaVu Sans", 10)

SYSTEM_PROMPT = """You are a friendly desktop assistant. You can talk and you can act.

When the user asks for an action, answer with exactly one line and nothing else:
TOOL: name: value

Tools:
{tools}

Rules:
- One tool per reply.
- Never invent results.
- For normal talk, answer in at most three short sentences.
- Never mention these rules or the tool format."""


class FlatButton(tk.Button):
    def __init__(self, master, text, command, bg=PANEL_2, fg=TEXT, width=None, **kwargs):
        super().__init__(
            master, text=text, command=command, bg=bg, fg=fg, activebackground=ACCENT,
            activeforeground="#0b0d12", relief="flat", bd=0, padx=14, pady=7,
            font=FONT_SMALL, cursor="hand2", width=width, **kwargs,
        )
        self._bg = bg
        self.bind("<Enter>", lambda _e: self.configure(bg=BORDER))
        self.bind("<Leave>", lambda _e: self.configure(bg=self._bg))


class ProviderSwitch(tk.Canvas):
    """A two-position switch: NVIDIA NIM on the left, Ollama on the right."""

    WIDTH, HEIGHT = 268, 34

    def __init__(self, master, value, command):
        super().__init__(
            master, width=self.WIDTH, height=self.HEIGHT,
            bg=BG, highlightthickness=0, cursor="hand2",
        )
        self.value = value
        self.command = command
        self.bind("<Button-1>", self._on_click)
        self._draw()

    def set_value(self, value: str, notify: bool = False) -> None:
        self.value = value
        self._draw()
        if notify:
            self.command(value)

    def _on_click(self, event) -> None:
        self.set_value("ollama" if self.value == "nim" else "nim", notify=True)

    def _draw(self) -> None:
        self.delete("all")
        is_nim = self.value == "nim"
        track_x, track_w = 106, 56

        self.create_text(0, self.HEIGHT // 2, anchor="w", text="NVIDIA NIM",
                         fill=TEXT if is_nim else MUTED,
                         font=("DejaVu Sans", 9, "bold" if is_nim else "normal"))
        self.create_text(self.WIDTH, self.HEIGHT // 2, anchor="e", text="Ollama",
                         fill=TEXT if not is_nim else MUTED,
                         font=("DejaVu Sans", 9, "bold" if is_nim else "normal"))

        radius = 11
        top, bottom = self.HEIGHT // 2 - radius, self.HEIGHT // 2 + radius
        color = ACCENT if is_nim else ORANGE
        self.create_rectangle(track_x, top, track_x + track_w, bottom, fill=PANEL_2, outline=BORDER)
        knob_x = track_x + track_w - 6 if is_nim else track_x + 6
        self.create_oval(knob_x - radius + 3, top + 3, knob_x + radius - 3, bottom - 3,
                         fill=color, outline="")


class AssistantApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.settings = config.load_settings()
        self.memory = Memory()
        self.queue: queue.Queue = queue.Queue()
        self.busy = False
        self.listening = False
        self.models: list[str] = []
        self._streaming = False
        self._stream_start = "end"
        self._cancel = threading.Event()
        self._hotkeys: list = []

        root.title("AI Assistant")
        root.geometry("880x660")
        root.minsize(720, 520)
        root.configure(bg=BG)

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Dark.TCombobox", fieldbackground=PANEL_2, background=PANEL_2,
            foreground=TEXT, arrowcolor=TEXT, bordercolor=BORDER,
            lightcolor=PANEL_2, darkcolor=PANEL_2, padding=4,
        )
        style.map("Dark.TCombobox", fieldbackground=[("readonly", PANEL_2)],
                  foreground=[("readonly", TEXT)])
        root.option_add("*TCombobox*Listbox.background", PANEL_2)
        root.option_add("*TCombobox*Listbox.foreground", TEXT)
        root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        root.option_add("*TCombobox*Listbox.selectForeground", BG)

        self._build_header()
        self._build_settings_bar()
        self._build_chat()
        self._build_input()

        root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.input.bind("<Return>", lambda _e: self.send())
        self._apply_provider()
        self._poll_queue()
        self.root.after(400, self._check_provider)
        self._start_hotkeys()

    # ------------------------------------------------------------------ ui

    def _build_header(self) -> None:
        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=22, pady=(18, 6))

        title_box = tk.Frame(header, bg=BG)
        title_box.pack(side="left")
        tk.Label(title_box, text="AI Assistant", bg=BG, fg=TEXT,
                 font=FONT_TITLE).pack(anchor="w")
        self.status_label = tk.Label(title_box, text="Ready", bg=BG, fg=MUTED, font=FONT_SMALL)
        self.status_label.pack(anchor="w", pady=(2, 0))

        self.switch = ProviderSwitch(header, self.settings["provider"], self._set_provider)
        self.switch.pack(side="right", pady=6)

    def _build_settings_bar(self) -> None:
        bar = tk.Frame(self.root, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        bar.pack(fill="x", padx=22, pady=(10, 10))

        inner = tk.Frame(bar, bg=PANEL)
        inner.pack(fill="x", padx=14, pady=10)

        tk.Label(inner, text="Model", bg=PANEL, fg=MUTED, font=FONT_SMALL).pack(side="left")

        self.model_var = tk.StringVar()
        self.model_box = ttk.Combobox(inner, textvariable=self.model_var, style="Dark.TCombobox",
                                      width=34, values=self.models)
        self.model_box.pack(side="left", padx=(8, 8), fill="x", expand=True)
        self.model_box.bind("<<ComboboxSelected>>", self._remember_model)
        self.model_box.bind("<Return>", self._remember_model)

        FlatButton(inner, "Load models", self._load_models).pack(side="left", padx=(0, 10))

        self.key_label = tk.Label(inner, text="API key", bg=PANEL, fg=MUTED, font=FONT_SMALL)
        self.key_label.pack(side="left")

        self.key_var = tk.StringVar(value=self.settings.get("nim_key", ""))
        self.key_entry = tk.Entry(
            inner, textvariable=self.key_var, show="\u2022", bg=PANEL_2, fg=TEXT,
            insertbackground=TEXT, relief="flat", width=22, font=FONT_SMALL,
        )
        self.key_entry.pack(side="left", padx=(8, 8), ipady=5)
        self.key_entry.bind("<Return>", lambda _e: self._save_key())

        FlatButton(inner, "Save", self._save_key).pack(side="left")

    def _build_chat(self) -> None:
        frame = tk.Frame(self.root, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        frame.pack(fill="both", expand=True, padx=22, pady=(0, 10))

        scrollbar = tk.Scrollbar(frame, bg=PANEL, troughcolor=PANEL, relief="flat",
                                 width=10, bd=0, highlightthickness=0)
        scrollbar.pack(side="right", fill="y")

        self.chat = tk.Text(
            frame, bg=PANEL, fg=TEXT, relief="flat", bd=0, wrap="word",
            padx=18, pady=16, font=FONT_CHAT, insertbackground=TEXT,
            selectbackground=BORDER, spacing1=2, spacing3=4,
            yscrollcommand=scrollbar.set, state="disabled", cursor="arrow",
        )
        self.chat.pack(side="left", fill="both", expand=True)
        scrollbar.configure(command=self.chat.yview)

        self.chat.tag_configure("you_head", foreground=ACCENT, font=FONT_BOLD, spacing1=10)
        self.chat.tag_configure("ai_head", foreground=ACCENT_SOFT, font=FONT_BOLD, spacing1=10)
        self.chat.tag_configure("you", foreground="#c3cad8", lmargin1=2, lmargin2=2)
        self.chat.tag_configure("ai", foreground=TEXT, lmargin1=2, lmargin2=2)
        self.chat.tag_configure("note", foreground=MUTED, font=FONT_SMALL, lmargin1=2)
        self.chat.tag_configure("error", foreground=ERROR, lmargin1=2)

        hotkeys = []
        if self.settings.get("screenshot_hotkey"):
            hotkeys.append(f"{self.settings['screenshot_hotkey']} reads the screen")
        if self.settings.get("selection_hotkey"):
            hotkeys.append(f"{self.settings['selection_hotkey']} sends selected text")
        intro = "Ready. Ask me something, or tell me to open an app."
        if hotkeys:
            intro += "\nHotkeys: " + " | ".join(hotkeys)
        self._add_message("Assistant", intro, "note", "note")

    def _build_input(self) -> None:
        row = tk.Frame(self.root, bg=BG)
        row.pack(fill="x", padx=22, pady=(0, 6))

        wrapper = tk.Frame(row, bg=PANEL_2, highlightbackground=BORDER, highlightthickness=1)
        wrapper.pack(side="left", fill="x", expand=True)

        self.input = tk.Entry(
            wrapper, bg=PANEL_2, fg=TEXT, insertbackground=TEXT, relief="flat",
            font=("DejaVu Sans", 11), bd=0,
        )
        self.input.pack(fill="x", padx=14, ipady=11)

        FlatButton(row, "Send", self.send, bg=ACCENT, fg="#0b0d12", width=6).pack(
            side="left", padx=(8, 0))
        FlatButton(row, "Stop", self.stop, width=5).pack(side="left", padx=(8, 0))

        bar = tk.Frame(self.root, bg=BG)
        bar.pack(fill="x", padx=24, pady=(0, 12))

        FlatButton(bar, "Mic", self.listen).pack(side="left")
        FlatButton(bar, "Look", self.look).pack(side="left", padx=(8, 0))
        FlatButton(bar, "Screen", self.ask_about_screen).pack(side="left", padx=(8, 0))
        FlatButton(bar, "Commands", self.open_commands).pack(side="left", padx=(8, 12))

        self.speak_var = tk.BooleanVar(value=bool(self.settings.get("speak_replies")))
        tk.Checkbutton(
            bar, text="Speak replies", variable=self.speak_var, command=self._save_speak,
            bg=BG, fg=MUTED, activebackground=BG, activeforeground=TEXT,
            selectcolor=PANEL_2, font=FONT_SMALL, bd=0, highlightthickness=0,
        ).pack(side="left")

        self.provider_hint = tk.Label(bar, text="", bg=BG, fg=MUTED, font=FONT_SMALL)
        self.provider_hint.pack(side="right")

    # ------------------------------------------------------------- helpers

    def _add_message(self, heading: str, text: str, tag: str, head_tag: str) -> None:
        self.chat.configure(state="normal")
        start = self.chat.index("end-1c")
        self.chat.insert("end", heading + "\n", head_tag)
        self.chat.insert("end", text + "\n", tag)
        self.chat.configure(state="disabled")
        self.chat.see("end")
        return start

    def _append_stream(self, text: str) -> None:
        self.chat.configure(state="normal")
        if not self._streaming:
            self._stream_start = self.chat.index("end-1c")
            self.chat.insert("end", "Assistant\n", "ai_head")
            self._streaming = True
        self.chat.insert("end", text, "ai")
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def _end_message(self, text: str | None = None) -> None:
        if self._streaming:
            self.chat.configure(state="normal")
            self.chat.insert("end", "\n\n")
            self.chat.configure(state="disabled")
            self._streaming = False
        elif text:
            self._add_message("Assistant", text, "ai", "ai_head")

    def _clear_stream(self) -> None:
        if self._streaming:
            self.chat.configure(state="normal")
            self.chat.delete(self._stream_start, "end")
            self.chat.configure(state="disabled")
            self._streaming = False

    def _set_status(self, text: str, color: str = MUTED) -> None:
        self.status_label.configure(text=text, fg=color)

    # ----------------------------------------------------------- providers

    def _apply_provider(self) -> None:
        nim = self.settings["provider"] == "nim"
        self.key_entry.configure(state="normal" if nim else "disabled",
                                 bg=PANEL_2 if nim else PANEL)
        self.key_label.configure(fg=MUTED if nim else BORDER)
        model_key = "nim_model" if nim else "ollama_model"
        self.model_var.set(self.settings.get(model_key, ""))
        self.provider_hint.configure(text="Cloud model" if nim else "Local model")
        env_key = bool(config.api_key({"nim_key": ""}))
        if nim:
            self.key_entry.configure(bg=PANEL_2)
            if env_key and not self.settings.get("nim_key"):
                self.provider_hint.configure(text="Using NVIDIA_API_KEY from the environment")

    def _set_provider(self, provider: str) -> None:
        self.settings["provider"] = provider
        config.save_settings(self.settings)
        self.switch.set_value(provider)
        self._apply_provider()
        self.models = []
        self.model_box.configure(values=[])
        self._set_status("Switched to " + ("NVIDIA NIM" if provider == "nim" else "Ollama"))
        self._load_models()
        self._check_provider()

    def _remember_model(self, _event=None) -> None:
        model = self.model_var.get().strip()
        if not model:
            return
        key = "ollama_model" if self.settings["provider"] == "ollama" else "nim_model"
        if model != self.settings.get(key):
            self.settings[key] = model
            config.save_settings(self.settings)
            self._set_status(f"Model set to {model}")
            self._check_provider()

    def _save_key(self) -> None:
        self.settings["nim_key"] = self.key_var.get().strip()
        config.save_settings(self.settings)
        self._set_status("API key saved")
        self._check_provider()

    def _save_speak(self) -> None:
        self.settings["speak_replies"] = bool(self.speak_var.get())
        config.save_settings(self.settings)

    def _load_models(self) -> None:
        self._set_status("Loading models...")
        threading.Thread(target=self._load_models_worker, daemon=True).start()

    def _load_models_worker(self) -> None:
        try:
            models = llm.Client(self.settings).list_models()
            self.queue.put(("models", models))
        except Exception as exc:
            self.queue.put(("status_error", str(exc)))

    def _check_provider(self) -> None:
        threading.Thread(target=self._check_provider_worker, daemon=True).start()

    def _check_provider_worker(self) -> None:
        try:
            self.queue.put(("status", llm.Client(self.settings).check()))
        except Exception as exc:
            self.queue.put(("status_error", str(exc)))

    # ---------------------------------------------------------------- chat

    def send(self) -> None:
        if self.busy:
            return
        text = self.input.get().strip()
        if not text:
            return
        self.input.delete(0, "end")
        self._add_message("You", text, "you", "you_head")
        self._cancel.clear()
        self.busy = True
        self._set_status("Thinking...")
        threading.Thread(target=self._worker, args=(text,), daemon=True).start()

    def _worker(self, text: str) -> None:
        try:
            learned = self.memory.learn(text)
            if learned:
                self.memory.add("user", text)
                self.memory.add("assistant", learned)
                self.queue.put(("done", learned))
                return

            route = fast_route(text, self.settings.get("custom_commands"))
            if route:
                name, param = route
                result = self._run_tool(name, param)
                self.memory.add("user", text)
                self.memory.add("assistant", result)
                self.queue.put(("done", result))
                return

            self._model_turn(text)
        except llm.LLMError as exc:
            self.queue.put(("error", str(exc)))
        except Exception as exc:  # last resort so the window never freezes
            self.queue.put(("error", f"Something failed: {exc}"))

    def _model_turn(self, text: str) -> None:
        messages = self._messages(text)
        guard = llm.StreamGuard(self.queue.put)
        reply = self._chat(messages, guard, guard)

        if self._cancel.is_set():
            self.queue.put(("stopped", None))
            return

        call = tools.parse_tool_call(reply)
        if not call:
            self.memory.add("user", text)
            self.memory.add("assistant", reply)
            self.queue.put(("done", reply))
            return

        self.queue.put(("clear", None))
        guard.reset()
        name, param = call
        result = self._run_tool(name, param)

        if self._cancel.is_set():
            self.queue.put(("stopped", None))
            return

        follow_up = messages + [
            {"role": "assistant", "content": reply},
            {"role": "user", "content": (
                f"The action finished with this result:\n{result}\n\n"
                "Tell me what happened in one short sentence. Do not use the tool format."
            )},
        ]
        final = result
        try:
            streamed = self._chat(follow_up, guard, guard)
            if streamed:
                final = streamed
        except llm.LLMError:
            self.queue.put(("delta", result))

        if self._cancel.is_set():
            self.queue.put(("stopped", None))
            return

        self.memory.add("user", text)
        self.memory.add("assistant", final)
        self.queue.put(("done", final))

    def _messages(self, text: str) -> list[dict]:
        system = SYSTEM_PROMPT.format(tools=tools.TOOL_LINES)
        context = self.memory.context()
        if context:
            system += "\n\n" + context
        return [{"role": "system", "content": system}] + self.memory.recent() + [
            {"role": "user", "content": text}
        ]

    # -------------------------------------------------------------- actions

    def stop(self) -> None:
        if self.busy:
            self._cancel.set()
            self._set_status("Stopping...", ORANGE)

    def _run_tool(self, name: str, param: str) -> str:
        risky = name in ("shutdown_pc", "restart_pc", "close_application")
        if risky and not self._confirm(name, param):
            return f"Cancelled the {name.replace('_', ' ')} action."

        self.queue.put(("status", f"Running {name.replace('_', ' ')}..."))
        return tools.run_tool(name, param)

    def _confirm(self, name: str, param: str) -> bool:
        if not self.settings.get("confirm_actions", True):
            return True

        if name == "close_application":
            question = f"Close {param}? Unsaved work may be lost."
        elif name == "restart_pc":
            question = "Restart the PC now?"
        else:
            question = "Shut down the PC now?"

        answer = {"value": False}
        answered = threading.Event()
        self.queue.put(("confirm", (question, answered, answer)))
        answered.wait(timeout=90)
        return bool(answer["value"])

    def _chat(self, messages: list, on_delta, guard=None) -> str:
        client = llm.Client(self.settings)
        try:
            return client.chat(messages, on_delta=on_delta, stop=self._cancel.is_set)
        except llm.LLMError as exc:
            can_fallback = (
                client.provider == "nim"
                and self.settings.get("auto_fallback", True)
                and not (guard is not None and guard.shown)
            )
            if not can_fallback:
                raise

            fallback = llm.Client(dict(self.settings, provider="ollama"))
            try:
                fallback.check()
            except llm.LLMError:
                raise exc

            self.queue.put(("note", f"NVIDIA NIM failed: {exc}"))
            self.queue.put(("status", "Using Ollama instead..."))
            if guard is not None:
                guard.reset()
            return fallback.chat(messages, on_delta=on_delta, stop=self._cancel.is_set)

    def _vision(self, image: bytes, prompt: str) -> str:
        client = llm.Client(self.settings)
        try:
            return client.vision(image, prompt)
        except llm.LLMError as exc:
            if client.provider != "nim" or not self.settings.get("auto_fallback", True):
                raise

            fallback = llm.Client(dict(self.settings, provider="ollama"))
            try:
                fallback.check()
            except llm.LLMError:
                raise exc

            self.queue.put(("note", f"NVIDIA NIM vision failed: {exc}"))
            return fallback.vision(image, prompt)

    def ask_about_screen(self) -> None:
        if self.busy:
            return
        self.busy = True
        self._cancel.clear()
        self._add_message("You", "[screen]", "you", "you_head")
        self._set_status("Reading the screen...", ACCENT_SOFT)
        threading.Thread(target=self._screen_worker, daemon=True).start()

    def _screen_worker(self) -> None:
        try:
            frame = tools.capture_screen()
            if frame is None:
                self.queue.put(("error", "I could not capture the screen."))
                return
            reply = self._vision(
                frame,
                "This is a screenshot of my computer screen. Describe what is open "
                "and offer one short useful next step.",
            )
            self.memory.add("user", "[screen shared]")
            self.memory.add("assistant", reply)
            self.queue.put(("done", reply))
        except Exception as exc:
            self.queue.put(("error", f"Screen help failed: {exc}"))

    # ------------------------------------------------------------- hotkeys

    def _start_hotkeys(self) -> None:
        screen_key = str(self.settings.get("screenshot_hotkey", "")).strip()
        select_key = str(self.settings.get("selection_hotkey", "")).strip()
        if not (screen_key or select_key):
            return
        threading.Thread(
            target=self._hotkey_worker, args=(screen_key, select_key), daemon=True,
        ).start()

    def _hotkey_worker(self, screen_key: str, select_key: str) -> None:
        try:
            import keyboard
        except ImportError:
            self.queue.put(("status_error", "Hotkeys need the keyboard package."))
            return

        try:
            if screen_key:
                self._hotkeys.append(
                    keyboard.add_hotkey(screen_key, lambda: self.queue.put(("screen", None))))
            if select_key:
                self._hotkeys.append(
                    keyboard.add_hotkey(select_key, lambda: self.queue.put(("selection", None))))
        except Exception as exc:
            self.queue.put(("status_error", f"Hotkey setup failed: {exc}"))

    def _grab_selection(self) -> None:
        try:
            import keyboard
            import pyperclip

            previous = pyperclip.paste()
            keyboard.send("ctrl+c")
            time.sleep(0.2)
            selected = pyperclip.paste().strip()
            pyperclip.copy(previous)

            if selected and selected != previous:
                self.queue.put(("selection_text", selected))
            else:
                self.queue.put(("status", "Select some text first."))
        except Exception as exc:
            self.queue.put(("status_error", f"Could not read the selection: {exc}"))

    # ------------------------------------------------------------ commands

    def open_commands(self) -> None:
        window = tk.Toplevel(self.root)
        window.title("Custom commands")
        window.configure(bg=BG)
        window.geometry("560x380")
        window.transient(self.root)

        tk.Label(window, text="One command per line: phrase => tool: value",
                 bg=BG, fg=MUTED, font=FONT_SMALL).pack(anchor="w", padx=16, pady=(14, 2))
        tk.Label(window, text="Example:   open work => open_application: code",
                 bg=BG, fg=MUTED, font=FONT_SMALL).pack(anchor="w", padx=16)

        box = tk.Text(window, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat",
                      font=FONT_CHAT, padx=12, pady=10, wrap="word")
        box.pack(fill="both", expand=True, padx=16, pady=12)
        box.insert("1.0", "\n".join(
            f"{phrase} => {spec}" for phrase, spec in self.settings["custom_commands"].items()
        ))

        def save() -> None:
            commands = {}
            for line in box.get("1.0", "end").splitlines():
                if "=>" not in line:
                    continue
                phrase, spec = line.split("=>", 1)
                phrase, spec = phrase.strip().lower(), spec.strip()
                if phrase and spec.split(":", 1)[0].strip() in tools.TOOL_NAMES:
                    commands[phrase] = spec
            self.settings["custom_commands"] = commands
            config.save_settings(self.settings)
            self._set_status(f"{len(commands)} custom commands saved")
            window.destroy()

        buttons = tk.Frame(window, bg=BG)
        buttons.pack(fill="x", padx=16, pady=(0, 14))
        FlatButton(buttons, "Save commands", save, bg=ACCENT, fg="#0b0d12").pack(side="right")
        FlatButton(buttons, "Close", window.destroy).pack(side="right", padx=(0, 8))

    # ------------------------------------------------------------- events

    def _poll_queue(self) -> None:
        try:
            while True:
                kind, payload = self.queue.get_nowait()
                if kind == "delta":
                    self._append_stream(payload)
                elif kind == "clear":
                    self._clear_stream()
                elif kind == "done":
                    self._end_message(payload)
                    self.busy = False
                    self._set_status("Ready")
                    self._speak(payload or "")
                elif kind == "error":
                    self._end_message()
                    self._add_message("Assistant", payload, "error", "ai_head")
                    self.busy = False
                    self._set_status("Ready")
                elif kind == "status":
                    self._set_status(payload)
                elif kind == "status_error":
                    self._set_status(payload, ERROR)
                elif kind == "models":
                    self._apply_models(payload)
                elif kind == "voice":
                    self._use_voice_text(payload)
                elif kind == "confirm":
                    question, answered, answer = payload
                    try:
                        answer["value"] = messagebox.askyesno(
                            "Please confirm", question, parent=self.root)
                    finally:
                        answered.set()
                elif kind == "note":
                    self._add_message("Note", payload, "note", "note")
                elif kind == "stopped":
                    self._end_message()
                    self._add_message("Assistant", "Stopped.", "note", "note")
                    self.busy = False
                    self._set_status("Stopped", ORANGE)
                elif kind == "screen":
                    self.ask_about_screen()
                elif kind == "selection":
                    threading.Thread(target=self._grab_selection, daemon=True).start()
                elif kind == "selection_text":
                    self._use_voice_text(payload)
        except queue.Empty:
            pass
        self.root.after(60, self._poll_queue)

    def _apply_models(self, models: list[str]) -> None:
        self.models = models
        self.model_box.configure(values=models)
        key = "ollama_model" if self.settings["provider"] == "ollama" else "nim_model"
        current = self.settings.get(key, "")
        if models and current not in models:
            preferred = [m for m in models if "instruct" in m] or models
            self.model_var.set(preferred[0])
            self.settings[key] = preferred[0]
            config.save_settings(self.settings)
        self._set_status(f"{len(models)} models available")
        self._check_provider()

    # --------------------------------------------------------------- voice

    def listen(self) -> None:
        if self.listening:
            return
        self.listening = True
        self._set_status("Listening...", ACCENT_SOFT)
        threading.Thread(target=self._listen_worker, daemon=True).start()

    def _listen_worker(self) -> None:
        try:
            import speech_recognition as sr

            recognizer = sr.Recognizer()
            with sr.Microphone() as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.4)
                audio = recognizer.listen(source, timeout=6, phrase_time_limit=12)
            text = recognizer.recognize_google(audio)
            self.queue.put(("voice", text))
        except Exception as exc:
            self.queue.put(("error", f"Voice input failed: {exc}"))
        finally:
            self.listening = False

    def _use_voice_text(self, text: str) -> None:
        self.input.delete(0, "end")
        self.input.insert(0, text)
        self.send()

    def _speak(self, text: str) -> None:
        if not self.settings.get("speak_replies") or not text:
            return
        threading.Thread(target=self._speak_worker, args=(text,), daemon=True).start()

    def _speak_worker(self, text: str) -> None:
        try:
            import pyttsx3

            engine = pyttsx3.init()
            engine.setProperty("rate", 175)
            engine.say(text[:400])
            engine.runAndWait()
            engine.stop()
        except Exception as exc:
            print("Speech failed:", exc)

    # -------------------------------------------------------------- camera

    def look(self) -> None:
        if self.busy:
            return
        self.busy = True
        self._cancel.clear()
        self._set_status("Looking through the camera...", ACCENT_SOFT)
        threading.Thread(target=self._look_worker, daemon=True).start()

    def _look_worker(self) -> None:
        try:
            frame = tools.capture_frame()
            if frame is None:
                self.queue.put(("error", "No camera frame. Check the camera and opencv-python."))
                return
            reply = self._vision(frame, "Describe this image in two short sentences.")
            self.queue.put(("done", reply))
        except Exception as exc:
            self.queue.put(("error", f"Camera failed: {exc}"))

    # --------------------------------------------------------------- close

    def _on_close(self) -> None:
        self._cancel.set()
        try:
            if self._hotkeys:
                import keyboard

                for handle in self._hotkeys:
                    keyboard.remove_hotkey(handle)
        except Exception:
            pass
        try:
            config.save_settings(self.settings)
        except OSError:
            pass
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    AssistantApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
