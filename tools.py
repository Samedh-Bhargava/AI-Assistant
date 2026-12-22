"""Desktop tools the assistant can call.

Heavy libraries (opencv, pyautogui, easyocr, pycaw) are imported inside the
functions that need them, so the app starts with a small memory footprint.
"""

from __future__ import annotations

import ast
import difflib
import os
import platform
import re
import shutil
import socket
import subprocess
import time
from datetime import datetime
from pathlib import Path

import psutil

import config

IS_WINDOWS = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"
HOME = Path.home()

# name -> one-line description handed to the language model
TOOL_HELP = {
    "open_application": "open_application: <app name>",
    "close_application": "close_application: <app name>",
    "open_website": "open_website: <url or site name>",
    "search_google": "search_google: <query>",
    "search_youtube": "search_youtube: <query>",
    "system_status": "system_status",
    "battery_status": "battery_status",
    "internet_status": "internet_status",
    "get_time": "get_time",
    "get_date": "get_date",
    "set_brightness": "set_brightness: <0-100>",
    "set_volume": "set_volume: <0-100>",
    "mute_volume": "mute_volume",
    "unmute_volume": "unmute_volume",
    "media_play_pause": "media_play_pause",
    "media_next": "media_next",
    "media_previous": "media_previous",
    "screenshot": "screenshot",
    "read_screen": "read_screen",
    "search_files": "search_files: <name>",
    "open_folder": "open_folder: <path>",
    "type_text": "type_text: <text>",
    "press_key": "press_key: <key>",
    "get_clipboard": "get_clipboard",
    "save_note": "save_note: <text>",
    "calculate": "calculate: <expression>",
    "shutdown_pc": "shutdown_pc",
    "restart_pc": "restart_pc",
    "lock_pc": "lock_pc",
    "read_pdf": "read_pdf: <path>",
    "read_docx": "read_docx: <path>",
}

TOOL_LINES = "\n".join(f"- {line}" for line in TOOL_HELP.values())
TOOL_NAMES = set(TOOL_HELP)

_SAFE_MATH = {
    "abs": abs, "min": min, "max": max, "round": round, "sum": sum,
    "pow": pow, "int": int, "float": float,
}


def _fail(message: str, exc: Exception | None = None) -> str:
    return f"{message}: {exc}" if exc else message


# --------------------------------------------------------------------------
# applications and web
# --------------------------------------------------------------------------

def _start_menu_shortcuts() -> list[Path]:
    roots = []
    if IS_WINDOWS:
        program_data = os.environ.get("ProgramData")
        app_data = os.environ.get("APPDATA")
        if program_data:
            roots.append(Path(program_data) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
        if app_data:
            roots.append(Path(app_data) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
    return [root for root in roots if root.exists()]


_APP_CACHE: dict = {"time": 0.0, "apps": {}}


def _registry_apps() -> dict[str, Path]:
    """Apps listed under App Paths in the Windows registry."""
    apps: dict[str, Path] = {}
    try:
        import winreg
    except ImportError:
        return apps

    path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            key = winreg.OpenKey(hive, path)
        except OSError:
            continue
        with key:
            index = 0
            while True:
                try:
                    sub_name = winreg.EnumKey(key, index)
                except OSError:
                    break
                index += 1
                try:
                    with winreg.OpenKey(key, sub_name) as sub:
                        executable, _kind = winreg.QueryValueEx(sub, "")
                except OSError:
                    continue
                if executable and Path(executable).exists():
                    apps.setdefault(Path(sub_name).stem.lower(), Path(executable))
    return apps


def _installed_apps() -> dict[str, Path]:
    """Every app we can find, cached for two minutes."""
    cached = _APP_CACHE["apps"]
    if cached and time.time() - _APP_CACHE["time"] < 120:
        return cached

    apps: dict[str, Path] = {}
    for root in _start_menu_shortcuts():
        try:
            for shortcut in root.rglob("*.lnk"):
                apps.setdefault(shortcut.stem.lower(), shortcut)
        except OSError:
            pass

    if IS_WINDOWS:
        local = os.environ.get("LOCALAPPDATA")
        if local:
            aliases = Path(local) / "Microsoft" / "WindowsApps"
            if aliases.exists():
                try:
                    for alias in aliases.glob("*.exe"):
                        apps.setdefault(alias.stem.lower(), alias)
                except OSError:
                    pass
        apps.update({name: path for name, path in _registry_apps().items() if name not in apps})

    _APP_CACHE.update(time=time.time(), apps=apps)
    return apps


def _find_application(app_name: str) -> Path | None:
    """Find an installed app by name, with a fuzzy match as a fallback."""
    query = re.sub(r"[^a-z0-9 ]", "", app_name.lower()).replace(" ", "").strip()
    if not query:
        return None

    for attempt in range(2):
        if attempt:
            _APP_CACHE.update(time=0.0, apps={})
        apps = _installed_apps()

        if query in apps:
            return apps[query]

        matches = difflib.get_close_matches(query, list(apps), n=1, cutoff=0.55)
        if matches:
            return apps[matches[0]]

        for name, path in apps.items():
            compact = name.replace(" ", "")
            if query in compact or (len(compact) > 3 and compact in query):
                return path
    return None


def open_application(app_name: str) -> str:
    app_name = (app_name or "").strip()
    if not app_name:
        return "No application name given."

    try:
        if IS_WINDOWS:
            target = _find_application(app_name)
            if target:
                os.startfile(str(target))  # type: ignore[attr-defined]
                return f"Opened {target.stem}."
            if shutil.which(app_name):
                subprocess.Popen([app_name], close_fds=True)
                return f"Opened {app_name}."
            os.startfile(app_name)  # type: ignore[attr-defined]
            return f"Opened {app_name}."

        if IS_MAC:
            subprocess.Popen(["open", "-a", app_name], close_fds=True)
            return f"Opened {app_name}."

        binary = shutil.which(app_name.lower().replace(" ", "-")) or shutil.which(app_name)
        if not binary:
            return f"I could not find {app_name}."
        subprocess.Popen([binary], close_fds=True)
        return f"Opened {app_name}."
    except Exception as exc:
        return _fail(f"I could not open {app_name}", exc)


def close_application(app_name: str) -> str:
    app_name = (app_name or "").strip().lower()
    if not app_name:
        return "No application name given."

    closed = []
    for process in psutil.process_iter(["pid", "name"]):
        name = (process.info.get("name") or "").lower()
        if app_name in name and process.pid != os.getpid():
            try:
                process.terminate()
                closed.append(name)
            except (psutil.Error, OSError):
                pass

    if not closed:
        return f"No running process matched {app_name}."
    return f"Closed {', '.join(sorted(set(closed)))}."


def _with_scheme(url: str) -> str:
    url = url.strip()
    if not url:
        return ""
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    return url


def open_website(url: str) -> str:
    target = _with_scheme(url)
    if not target:
        return "No website given."
    try:
        import webbrowser

        webbrowser.open(target)
        return f"Opened {target}."
    except Exception as exc:
        return _fail("I could not open the website", exc)


def search_google(query: str) -> str:
    import urllib.parse
    import webbrowser

    webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote_plus(query or ""))
    return f"Searching Google for {query}."


def search_youtube(query: str) -> str:
    import urllib.parse
    import webbrowser

    webbrowser.open("https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query or ""))
    return f"Searching YouTube for {query}."


# --------------------------------------------------------------------------
# system information and controls
# --------------------------------------------------------------------------

def system_status() -> str:
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage(str(Path.home()))
    return (
        f"CPU {psutil.cpu_percent(interval=0.2):.0f}%, "
        f"memory {memory.percent:.0f}% used, "
        f"disk {disk.percent:.0f}% used"
    )


def battery_status() -> str:
    battery = psutil.sensors_battery()
    if battery is None:
        return "This device has no battery."
    state = "charging" if battery.power_plugged else "on battery"
    return f"Battery {battery.percent:.0f}%, {state}."


def internet_status() -> str:
    try:
        socket.create_connection(("1.1.1.1", 53), timeout=2).close()
        return "Internet is reachable."
    except OSError:
        return "No internet connection."


def get_time() -> str:
    return "The time is " + datetime.now().strftime("%H:%M") + "."


def get_date() -> str:
    return "Today is " + datetime.now().strftime("%A, %d %B %Y") + "."


def set_brightness(value: str) -> str:
    try:
        level = max(0, min(100, int(float(str(value).strip().rstrip("%")))))
    except ValueError:
        return "Give a brightness from 0 to 100."

    try:
        import screen_brightness_control as sbc

        sbc.set_brightness(level)
        return f"Brightness set to {level}%."
    except Exception as exc:
        return _fail("I could not change the brightness", exc)


def _volume_interface():
    from ctypes import POINTER, cast

    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

    device = AudioUtilities.GetSpeakers()
    if hasattr(device, "EndpointVolume"):
        return device.EndpointVolume
    interface = device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return cast(interface, POINTER(IAudioEndpointVolume))


def set_volume(value: str) -> str:
    if not IS_WINDOWS:
        return "Volume control is only available on Windows."
    try:
        level = max(0, min(100, int(float(str(value).strip().rstrip("%")))))
        _volume_interface().SetMasterVolumeLevelScalar(level / 100, None)
        return f"Volume set to {level}%."
    except Exception as exc:
        return _fail("I could not change the volume", exc)


def mute_volume() -> str:
    if not IS_WINDOWS:
        return "Volume control is only available on Windows."
    try:
        _volume_interface().SetMute(1, None)
        return "Volume muted."
    except Exception as exc:
        return _fail("I could not mute the volume", exc)


def unmute_volume() -> str:
    if not IS_WINDOWS:
        return "Volume control is only available on Windows."
    try:
        _volume_interface().SetMute(0, None)
        return "Volume unmuted."
    except Exception as exc:
        return _fail("I could not unmute the volume", exc)


def _media_key(key: str) -> str:
    try:
        import keyboard

        keyboard.send(key)
        return "Done."
    except Exception as exc:
        return _fail("I could not reach the media keys", exc)


def media_play_pause() -> str:
    return _media_key("play/pause media")


def media_next() -> str:
    return _media_key("next track")


def media_previous() -> str:
    return _media_key("previous track")


def screenshot() -> str:
    try:
        import pyautogui

        path = config.DATA_DIR / "screenshot.png"
        pyautogui.screenshot(str(path))
        return f"Saved a screenshot to {path}."
    except Exception as exc:
        return _fail("I could not take a screenshot", exc)


def read_screen() -> str:
    try:
        import pyautogui
        import easyocr

        path = config.DATA_DIR / "screen_ocr.png"
        pyautogui.screenshot(str(path))
        lines = easyocr.Reader(["en"], gpu=False).readtext(str(path), detail=0)
        text = " ".join(lines).strip()
        return text[:2000] or "I found no text on the screen."
    except ImportError:
        return "Screen reading needs the optional easyocr package (pip install easyocr)."
    except Exception as exc:
        return _fail("I could not read the screen", exc)


def type_text(text: str) -> str:
    try:
        import pyautogui

        pyautogui.typewrite(str(text), interval=0.01)
        return "Typed the text."
    except Exception as exc:
        return _fail("I could not type the text", exc)


def press_key(key: str) -> str:
    try:
        import pyautogui

        pyautogui.press(str(key).strip())
        return f"Pressed {key}."
    except Exception as exc:
        return _fail(f"I could not press {key}", exc)


def get_clipboard() -> str:
    try:
        import pyperclip

        text = pyperclip.paste()
        return ("Clipboard: " + text[:2000]) if text else "The clipboard is empty."
    except Exception as exc:
        return _fail("I could not read the clipboard", exc)


def save_note(note: str) -> str:
    note = (note or "").strip()
    if not note:
        return "There was no note to save."
    try:
        with open(config.NOTES_FILE, "a", encoding="utf-8") as handle:
            handle.write(f"[{datetime.now():%Y-%m-%d %H:%M}] {note}\n")
        return "Note saved."
    except OSError as exc:
        return _fail("I could not save the note", exc)


def calculate(expression: str) -> str:
    expression = (expression or "").strip().lower().replace("^", "**").replace("x", "*")
    if not expression:
        return "No expression to calculate."

    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError:
        return "That expression is not valid."

    for node in ast.walk(tree):
        if isinstance(node, (ast.Call, ast.Attribute, ast.Subscript)):
            return "That expression is not allowed."
        if isinstance(node, ast.Name) and node.id not in _SAFE_MATH:
            return "That expression is not allowed."

    try:
        return str(eval(compile(tree, "<calc>", "eval"), {"__builtins__": {}}, _SAFE_MATH))  # noqa: S307
    except Exception as exc:
        return _fail("I could not calculate that", exc)


def shutdown_pc() -> str:
    if not IS_WINDOWS:
        return "Power control is only available on Windows."
    os.system("shutdown /s /t 3")
    return "Shutting down in a few seconds."


def restart_pc() -> str:
    if not IS_WINDOWS:
        return "Power control is only available on Windows."
    os.system("shutdown /r /t 3")
    return "Restarting in a few seconds."


def lock_pc() -> str:
    if not IS_WINDOWS:
        return "Locking is only available on Windows."
    os.system("rundll32.exe user32.dll,LockWorkStation")
    return "Locked the PC."


# --------------------------------------------------------------------------
# files and documents
# --------------------------------------------------------------------------

def search_files(query: str) -> str:
    query = (query or "").strip().lower()
    if not query:
        return "Give me a file name to look for."

    skip = {"node_modules", ".git", "__pycache__", "venv", ".venv", "AppData"}
    found: list[str] = []
    root = HOME
    start = time.time()

    for current, folders, files in os.walk(root):
        folders[:] = [name for name in folders if name not in skip and not name.startswith(".")]
        for name in files:
            if query in name.lower():
                found.append(os.path.join(current, name))
                if len(found) >= 15:
                    break
        if len(found) >= 15 or time.time() - start > 8:
            break

    if not found:
        return f"I found no files matching {query}."
    return "Found:\n" + "\n".join(found)


def open_folder(path: str) -> str:
    target = Path(os.path.expanduser(str(path).strip() or "~"))
    if not target.exists():
        return f"{target} does not exist."
    try:
        if IS_WINDOWS:
            os.startfile(str(target))  # type: ignore[attr-defined]
        elif IS_MAC:
            subprocess.Popen(["open", str(target)], close_fds=True)
        else:
            subprocess.Popen(["xdg-open", str(target)], close_fds=True)
        return f"Opened {target}."
    except Exception as exc:
        return _fail("I could not open the folder", exc)


def read_pdf(path: str) -> str:
    try:
        from pypdf import PdfReader

        reader = PdfReader(os.path.expanduser(str(path).strip()))
        text = "\n".join((page.extract_text() or "") for page in reader.pages[:10])
        return text[:5000] or "That PDF has no readable text."
    except Exception as exc:
        return _fail("I could not read the PDF", exc)


def read_docx(path: str) -> str:
    try:
        from docx import Document

        document = Document(os.path.expanduser(str(path).strip()))
        text = "\n".join(paragraph.text for paragraph in document.paragraphs)
        return text[:5000] or "That document has no text."
    except Exception as exc:
        return _fail("I could not read the document", exc)


# --------------------------------------------------------------------------
# camera
# --------------------------------------------------------------------------

def capture_screen() -> bytes | None:
    """Grab the whole screen as JPEG bytes, scaled down for the model."""
    try:
        import io

        import pyautogui

        image = pyautogui.screenshot().convert("RGB")
        if image.width > 1400:
            height = round(image.height * 1400 / image.width)
            image = image.resize((1400, height))
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=80)
        return buffer.getvalue()
    except Exception as exc:
        print("Screen capture failed:", exc)
        return None


def capture_frame() -> bytes | None:
    """Grab one JPEG frame. Returns None when no camera or no opencv."""
    try:
        import cv2
    except ImportError:
        return None

    capture = None
    try:
        capture = cv2.VideoCapture(0)
        if not capture.isOpened():
            return None
        for _ in range(3):
            ok, frame = capture.read()
            if ok and frame is not None:
                break
        else:
            return None
        ok, buffer = cv2.imencode(".jpg", frame)
        return buffer.tobytes() if ok else None
    finally:
        if capture is not None:
            capture.release()


# --------------------------------------------------------------------------
# dispatch
# --------------------------------------------------------------------------

FUNCTIONS = {
    "open_application": open_application,
    "close_application": close_application,
    "open_website": open_website,
    "search_google": search_google,
    "search_youtube": search_youtube,
    "system_status": system_status,
    "battery_status": battery_status,
    "internet_status": internet_status,
    "get_time": get_time,
    "get_date": get_date,
    "set_brightness": set_brightness,
    "set_volume": set_volume,
    "mute_volume": mute_volume,
    "unmute_volume": unmute_volume,
    "media_play_pause": media_play_pause,
    "media_next": media_next,
    "media_previous": media_previous,
    "screenshot": screenshot,
    "read_screen": read_screen,
    "search_files": search_files,
    "open_folder": open_folder,
    "type_text": type_text,
    "press_key": press_key,
    "get_clipboard": get_clipboard,
    "save_note": save_note,
    "calculate": calculate,
    "shutdown_pc": shutdown_pc,
    "restart_pc": restart_pc,
    "lock_pc": lock_pc,
    "read_pdf": read_pdf,
    "read_docx": read_docx,
}


def parse_tool_call(text: str) -> tuple[str, str] | None:
    """Read `TOOL: name: param` from a model reply."""
    for line in (text or "").splitlines():
        line = line.strip().strip("`*").strip()
        if not line.upper().startswith("TOOL:"):
            continue
        body = line[5:].strip()
        name, _, param = body.partition(":")
        name = name.strip().lower()
        if name in TOOL_NAMES:
            return name, param.strip()
    return None


def run_tool(name: str, param: str = "") -> str:
    function = FUNCTIONS.get(name)
    if function is None:
        return f"Unknown tool: {name}"
    try:
        return str(function(param) if param else function())
    except TypeError:
        try:
            return str(function())
        except Exception as exc:
            return _fail(f"{name} failed", exc)
    except Exception as exc:
        return _fail(f"{name} failed", exc)
