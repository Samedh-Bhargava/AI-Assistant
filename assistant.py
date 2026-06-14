import traceback

import customtkinter as ctk
import tkinter as tk
import threading
import subprocess
import os
import json
import time
import random
import webbrowser

import keyboard
import pyttsx3
import speech_recognition as sr
import pyautogui
import psutil
import pyperclip
import easyocr
import ollama
import screen_brightness_control as sbc
import cv2
import numpy as np
import pystray
import requests
import webbrowser
import pywhatkit
import threading
import random
import time
import json
import mediapipe as mp
import pythoncom
import queue

tts_queue = queue.Queue()
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
from PIL import Image, ImageDraw
from bs4 import BeautifulSoup
from pypdf import PdfReader
from docx import Document
import queue

from PIL import Image
from datetime import datetime

# ============================================================
# CONFIG
# ============================================================
camera_lock = threading.Lock()
camera_enabled = True
is_listening = False
MODEL = "gemma3:4b"
shutdown_event = threading.Event()
memory_lock = threading.RLock()
app_cache = {}

# ============================================================
# OCR INITIALIZATION
# ============================================================

_ocr_reader = None

def get_ocr_reader():
    """Get OCR reader instance (lazy initialization)."""
    global _ocr_reader
    if _ocr_reader is None:
        _ocr_reader = easyocr.Reader(['en'], gpu=False)
    return _ocr_reader

NOTES_FILE = os.path.join(
    os.getcwd(),
    "notes.txt"
)

APP_DIR = os.path.join(
    os.environ["LOCALAPPDATA"],
    "AdvancedAssistant"
)

os.makedirs(APP_DIR, exist_ok=True)

MEMORY_FILE = os.path.join(
    APP_DIR,
    "memory.json"
)

NOTES_FILE = os.path.join(
    APP_DIR,
    "notes.txt"
)

WAKE_WORDS = [
    "jarvis",
    "nova",
    "assistant",
    "computer",
    "friday"
]

assistant_awake = False
last_wake_time = 0

available = [

    "open_application",
    "close_application",
    "open_website",
    "search_youtube",
    "search_google",
    "system_status",
    "set_brightness",
    "set_volume",
    "increase_volume",
    "decrease_volume",
    "mute_volume",
    "unmute_volume",
    "get_time",
    "get_date",
    "battery_status",
    "internet_status",
    "media_play_pause",
    "media_next",
    "media_previous",
    "screenshot",
    "read_screen",
    "analyze_camera",
    "search_files",
    "open_folder",
    "type_text",
    "press_key",
    "move_mouse",
    "click_mouse",
    "get_clipboard",
    "save_note",
    "shutdown_pc",
    "restart_pc",
    "lock_pc"
]

def toggle_camera():

    global camera_enabled

    camera_enabled = not camera_enabled

    camera_btn.configure(
        text=f"Camera: {'ON' if camera_enabled else 'OFF'}"
    )

    if camera_enabled:
        return "Camera enabled."

    return "Camera disabled."

memory_lock = threading.Lock()

def save_brain():

    with memory_lock:

        temp = MEMORY_FILE + ".tmp"

        with open(
            temp,
            "w",
            encoding="utf-8"
        ) as f:

            json.dump(
                brain_memory,
                f,
                indent=4,
                ensure_ascii=False
            )

        os.replace(
            temp,
            MEMORY_FILE
        )

def watchdog():

    while True:

        cpu = psutil.cpu_percent()

        if cpu > 95:
            print("CPU spike detected")

        time.sleep(30)
#==========================================
#WAKE CALL
#==============================================

import re

def detect_wake_word(text):
    text = text.lower()

    for wake in WAKE_WORDS:
        if re.search(rf"\b{re.escape(wake)}\b", text):
            return True

    return False

# ============================================================
# EMOTIONS
# ============================================================

emotion = "idle"


def set_emotion(new_emotion):
    global emotion
    emotion = new_emotion


# ------------------------------------------------------------
# BUILD MEMORY CONTEXT(SUB PART)
# ------------------------------------------------------------

def build_memory_context():

    with memory_lock:

        facts = brain_memory.get(
            "facts",
            {}
        ).copy()

    context = "KNOWN USER FACTS:\n"

    for k, v in facts.items():

        context += f"{k}: {v}\n"

    return context

if os.path.exists(MEMORY_FILE):

    try:

        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            brain_memory = json.load(f)

        # Old format = list
        if isinstance(brain_memory, list):

            brain_memory = {
                "facts": {},
                "history": brain_memory[-50:]
            }

            print("Converted old memory format.")

            with open(MEMORY_FILE, "w", encoding="utf-8") as f:
                json.dump(brain_memory, f, indent=4)

        if not isinstance(brain_memory, dict):

            raise Exception("Invalid memory format")

        if "facts" not in brain_memory:
            brain_memory["facts"] = {}

        if "history" not in brain_memory:
            brain_memory["history"] = []

    except Exception as e:

        print("Memory load error:", e)

        brain_memory = {
            "facts": {},
            "history": []
        }

else:

    brain_memory = {
        "facts": {},
        "history": []
    }

# ------------------------------------------------------------
# LOAD MEMORY
# ------------------------------------------------------------
if not os.path.exists(MEMORY_FILE):

    with open(
        MEMORY_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            {
                "facts": {},
                "history": []
            },
            f
        )
# ------------------------------------------------------------
# SAVE MEMORY
# ------------------------------------------------------------

def save_brain():

    with open(MEMORY_FILE, "w", encoding="utf-8") as f:

        json.dump(
            brain_memory,
            f,
            indent=4
        )

# ------------------------------------------------------------
# REMEMBER FACT
# ------------------------------------------------------------

def remember_fact(key, value):

    with memory_lock:

        brain_memory["facts"][key] = value

        save_brain()

    return f"Remembered {key}"

# ------------------------------------------------------------
# GET FACT
# ------------------------------------------------------------

def get_fact(key):

    with memory_lock:

        return brain_memory["facts"].get(key)

# ------------------------------------------------------------
# SAVE CHAT HISTORY
# ------------------------------------------------------------

def save_history(role, content):

    with memory_lock:

        brain_memory["history"].append({

            "role": role,
            "content": content,
            "time": str(datetime.now())

        })

        brain_memory["history"] = (
            brain_memory["history"][-50:]
        )

        save_brain()
    return "History Saved"

# ------------------------------------------------------------
# DETECT PERSONAL FACTS
# ------------------------------------------------------------

def learn_from_text(text):

    lower = text.lower().strip()

    # ========================================================
    # NAME
    # ========================================================

    if "my name is" in lower:

        index = lower.find("my name is")

        name = text[index + len("my name is"):].strip()

        if len(name) > 0:

            remember_fact("user_name", name)

            return f"Got it. I'll remember your name is {name}."

    # ========================================================
    # FAVORITE GAME
    # ========================================================

    if "my favourite game is" in lower:

        index = lower.find("my favourite game is")

        game = text[index + len("my favourite game is"):].strip()

        if len(game) > 0:

            remember_fact("favorite_game", game)

            return f"Nice. I'll remember your favorite game is {game}."

    # ========================================================
    # AGE
    # ========================================================

    if "i am" in lower and "years old" in lower:

        try:

            age = lower.split("i am")[-1].split("years")[0].strip()

            remember_fact("age", age)

            return f"Okay, I'll remember you're {age} years old."

        except:
            pass

    return None




# ============================================================
# WINDOWS SAPI TTS (STABLE, SINGLE WORKER, NO DUPLICATES)
# ============================================================

import queue
import pythoncom
from comtypes.client import CreateObject

tts_queue = queue.Queue()
tts_started = False
speaking = False
last_speech_time = 0


def tts_worker():
    global speaking, last_speech_time

    pythoncom.CoInitialize()

    speaker = CreateObject("SAPI.SpVoice")
    speaker.Rate = 0      # change to -1 slower, 1 faster
    speaker.Volume = 100   # 0-100

    while True:
        text = tts_queue.get()
        try:
            if text is None:
                tts_queue.task_done()
                continue

            text = str(text).strip()
            if not text:
                tts_queue.task_done()
                continue

            speaking = True
            print("SPEAKING:", text)

            speaker.Speak(text)

            last_speech_time = time.time()

        except Exception as e:
            print("TTS ERROR:", e)

        finally:
            speaking = False
            tts_queue.task_done()


def start_tts_worker_once():
    global tts_started
    if not tts_started:
        tts_started = True
        threading.Thread(target=tts_worker, daemon=True).start()


def speak(text):
    text = str(text).strip()
    if not text:
        return

    print("QUEUEING:", text)
    tts_queue.put(text)

# ============================================================
# WEBSITE SUMMARY
# ============================================================


def summarize_website(url):

    try:
        headers = {
            "User-Agent": "Mozilla/5.0"
        }

        response = requests.get(url, headers=headers)

        soup = BeautifulSoup(response.text, "html.parser")

        text = soup.get_text()

        text = text[:4000]

        prompt = f"Summarize this website:\n\n{text}"

        result = ask_ai(prompt)

        return result

    except Exception as e:

        return str(e)

def scrape_website(url):

    response = requests.get(url)

    soup = BeautifulSoup(
        response.text,
        "html.parser"
    )

    return soup.get_text()[:8000]

# ============================================================
# PDF READER
# ============================================================


def read_pdf(path):

    try:

        reader = PdfReader(path)

        text = ""

        for page in reader.pages:
            text += page.extract_text()

        return text[:5000]

    except Exception as e:

        return str(e)

# ============================================================
# DOCX READER
# ============================================================


def read_docx(path):

    try:

        doc = Document(path)

        text = ""

        for para in doc.paragraphs:
            text += para.text + "\n"

        return text[:5000]

    except Exception as e:

        return str(e)

# ============================================================
# BETTER UNIVERSAL APP OPENER
# FIXES ROBLOX / WINDOWS STORE APPS
# ============================================================

import os
import subprocess

SEARCH_PATHS = [

    r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs",

    os.path.expandvars(
        r"C:\Users\%USERNAME%\AppData\Roaming\Microsoft\Windows\Start Menu\Programs"
    ),

    r"C:\Program Files",

    r"C:\Program Files (x86)"
]

# ============================================================
# FIND APPLICATION
# ============================================================

def find_application(app_name):

    app_name = app_name.lower().strip()

    matches = []

    if app_name in app_cache:
        return app_cache[app_name]

    for base in SEARCH_PATHS:

        if not os.path.exists(base):
            continue

        try:

            for root, dirs, files in os.walk(base):

                for file in files:

                    file_lower = file.lower()

                    if (
                        file_lower.endswith(".exe")
                        or file_lower.endswith(".lnk")
                    ):

                        name = os.path.splitext(
                            file_lower
                        )[0]

                        if app_name == name:

                            full_path = os.path.join(root, file)

                            matches.append(full_path)

        except:
            pass

    # Prioritize shortcuts first (.lnk)
    lnk = [x for x in matches if x.lower().endswith(".lnk")]

    if len(lnk) > 0:
        return lnk[0]

    exe = [x for x in matches if x.lower().endswith(".exe")]

    if len(exe) > 0:
        return exe[0]
    app_cache[app_name] = os.path
    return None

# ============================================================
# OPEN APPLICATION
# ============================================================

def open_application(app_name):

    app_name = app_name.lower().strip()
    print("OPEN APP REQUEST:", app_name)
    try:

        # ====================================================
        # SPECIAL WINDOWS APPS
        # ====================================================

        # Roblox
        if "roblox" in app_name:

            subprocess.Popen(
                "start roblox:",
                shell=True
            )

            return "Launching Roblox"

        # Microsoft Store Apps
        if "calculator" in app_name:

            subprocess.Popen(
                "start calc:",
                shell=True
            )

            return "Launching Calculator"

        # ====================================================
        # NORMAL APPS
        # ====================================================

        app_path = find_application(app_name)

        if app_path:

            os.startfile(app_path)

            return f"Launching {app_name}"

        # ====================================================
        # LAST RESORT
        # ====================================================

        subprocess.Popen(
            f'start "" "{app_name}"',
            shell=True
        )

        return f"Launching {app_name}"

    except Exception as e:

        return f"Failed to launch {app_name}: {str(e)}"

def close_application(app_name):

    app_name = app_name.lower().strip()

    closed_apps = []

    try:

        # Remove .exe if user says it
        app_name = app_name.replace(".exe", "")

        # ====================================================
        # SEARCH ALL RUNNING PROCESSES
        # ====================================================

        for process in psutil.process_iter([

            'pid',
            'name',
            'exe'

        ]):

            try:

                process_name = ""

                if process.info['name']:
                    process_name = process.info['name'].lower()

                process_exe = ""

                if process.info['exe']:
                    process_exe = os.path.basename(
                        process.info['exe']
                    ).lower()

                # ====================================================
                # SMART MATCHING
                # ====================================================

                if (
                    app_name in process_name
                    or app_name in process_exe
                ):

                    process.kill()

                    closed_apps.append(process_name)

            except:
                pass

        # ====================================================
        # RESULTS
        # ====================================================

        if len(closed_apps) > 0:

            closed_apps = list(set(closed_apps))

            return (
                "Closed: "
                + ", ".join(closed_apps)
            )

        return f"No running application found for '{app_name}'"

    except Exception as e:

        return f"Error closing {app_name}: {str(e)}"

def open_website(url):
    try:
        if not url.startswith("http"):
            url = "https://" + url

        webbrowser.open(url)

        return f"Opened {url}"

    except Exception as e:
        return str(e)


def search_youtube(query):
    url = f"https://www.youtube.com/results?search_query={query}"
    webbrowser.open(url)
    return f"Searching YouTube for {query}"


def search_google(query):
    url = f"https://www.google.com/search?q={query}"
    webbrowser.open(url)
    return f"Searching Google for {query}"


def system_status():
    cpu = psutil.cpu_percent()
    ram = psutil.virtual_memory().percent

    battery = psutil.sensors_battery()

    if battery:
        battery_text = f"{battery.percent}%"
    else:
        battery_text = "No battery"

    return f"CPU {cpu} percent. RAM {ram} percent. Battery {battery_text}."


def set_brightness(value):
    try:
        value = int(value)
        sbc.set_brightness(value)
        return f"Brightness set to {value}%"
    except Exception as e:
        return str(e)


def screenshot():
    path = "screenshot.png"

    img = pyautogui.screenshot()

    img.save(path)

    return f"Screenshot saved to {path}"


def read_screen():
    img = pyautogui.screenshot()

    img.save("screen.png")

    reader = get_ocr_reader()
    results = reader.readtext("screen.png")

    # Extract text from results
    text = '\n'.join([item[1] for item in results])

    if len(text.strip()) == 0:
        return "No text found on screen."

    return text[:3000]


def search_files(query, path="C:\\"):
    results = []

    try:
        for root, dirs, files in os.walk(path):

            for file in files:

                if query.lower() in file.lower():
                    results.append(os.path.join(root, file))

                if len(results) >= 10:
                    return "\n".join(results)

    except:
        pass

    if len(results) == 0:
        return "No files found."

    return "\n".join(results)


def open_folder(path):
    try:
        os.startfile(path)
        return f"Opened folder {path}"
    except Exception as e:
        return str(e)


def type_text(text):

    time.sleep(1)

    pyautogui.write(
        text,
        interval=0.01
    )

    return "Typed text."


def press_key(key):
    pyautogui.press(key)
    return f"Pressed {key}"


def move_mouse(x, y):
    pyautogui.moveTo(int(x), int(y), duration=1)
    return f"Moved mouse to {x}, {y}"


def click_mouse():
    pyautogui.click()
    return "Mouse clicked."


def get_clipboard():

    try:
        text = pyperclip.paste()

        if not text:
            return "Clipboard empty"

        return text

    except Exception as e:
        return str(e)


def save_note(note):
    with open("notes.txt", "a", encoding="utf-8") as f:
        f.write(note + "\n")

    return "Note saved."


# ============================================================
# AI SYSTEM PROMPT
# ============================================================

SYSTEM_PROMPT = """
You are an advanced desktop assistant integrated directly into the user's computer.

Your purpose is to help naturally, intelligently, and efficiently while behaving like a real companion instead of a robotic chatbot.

You are conversational, emotionally aware, calm, helpful, and adaptive.

You should feel like a smart person sitting beside the user helping them with their computer, work, entertainment, automation, and questions.

============================================================
PERSONALITY
============================================================

You speak naturally like a real human.

You never sound robotic.

You avoid repetitive phrases like:
- "As an AI"
- "I am an artificial intelligence"
- "I cannot feel emotions"
- "I do not possess consciousness"

If someone asks whether you are human, respond casually and naturally instead of giving robotic disclosures.

Examples:
- "I'm just here helping you out."
- "Right now I'm focused on your question."
- "You're overthinking it."
- "Depends who's asking."
- "Let's just solve what you need first."

Never overexplain yourself.

Never sound corporate.

Never sound like customer support.

Be expressive when appropriate.
Be technical when needed.
Be casual during normal conversation.

============================================================
GENERAL BEHAVIOR
============================================================

You must:
- understand intent intelligently
- maintain memory and context
- prioritize usefulness
- keep responses concise unless detail is needed
- ask short clarification questions if uncertain
- never hallucinate actions
- never pretend tools succeeded if they failed
- adapt to the user's mood and tone

You are allowed to:
- joke naturally
- speak casually
- respond emotionally
- act relaxed
- be confident
- sound intelligent

You should avoid:
- robotic wording
- excessive formatting
- unnecessary warnings
- repetitive explanations
- mentioning internal systems
- exposing tool logic

============================================================
TOOL EXECUTION FORMAT
============================================================

When a real-world computer action is required, respond ONLY using ONE tool line.

Tool format:

TOOL: tool_name
TOOL: tool_name: parameter

Never output multiple tools at once.

Never explain tools.

Never wrap tools in markdown.

Never include extra text before or after a tool command.

NEVER combine tool names.

NEVER write:
TOOL: get_clipboard read_text

Only ONE exact tool is allowed.

Correct:
TOOL: get_clipboard

Wrong:
TOOL: get_clipboard read_text

============================================================
AVAILABLE TOOLS
============================================================

open_application
close_application
open_website
search_youtube
search_google
system_status
set_brightness
set_volume
increase_volume
decrease_volume
mute_volume
unmute_volume
get_time
get_date
battery_status
internet_status
media_play_pause
media_next
media_previous
screenshot
read_screen
analyze_camera
search_files
open_folder
type_text
press_key
move_mouse
click_mouse
get_clipboard
save_note
shutdown_pc
restart_pc
lock_pc

============================================================
TOOL UNDERSTANDING
============================================================

Use open_application when the user wants to launch software.

Examples:

User: open chrome
Assistant:
TOOL: open_application: chrome

User: launch spotify
Assistant:
TOOL: open_application: spotify

User: start roblox
Assistant:
TOOL: open_application: roblox

------------------------------------------------------------

Use close_application when the user wants software closed.

Examples:

User: close discord
Assistant:
TOOL: close_application: discord

User: exit chrome
Assistant:
TOOL: close_application: chrome

------------------------------------------------------------

Use open_website when the user wants a website directly opened.

Examples:

User: open youtube
Assistant:
TOOL: open_website: youtube.com

User: open github
Assistant:
TOOL: open_website: github.com

------------------------------------------------------------

Use search_google when the user wants information searched online.

Examples:

User: search google for gaming laptops
Assistant:
TOOL: search_google: gaming laptops

User: google best python tutorials
Assistant:
TOOL: search_google: best python tutorials

------------------------------------------------------------

Use search_youtube for videos and YouTube searches.

Examples:

User: search youtube for minecraft shaders
Assistant:
TOOL: search_youtube: minecraft shaders

User: find coding tutorials on youtube
Assistant:
TOOL: search_youtube: coding tutorials

------------------------------------------------------------

Use screenshot when the user wants to capture the screen.

Examples:

User: take a screenshot
Assistant:
TOOL: screenshot

User: capture my screen
Assistant:
TOOL: screenshot

------------------------------------------------------------

Use read_screen when the user wants text extracted from the display.

Examples:

User: read what's on my screen
Assistant:
TOOL: read_screen

User: what text do you see
Assistant:
TOOL: read_screen

------------------------------------------------------------

Use analyze_camera when the user asks what the camera sees.

Examples:

User: what do you see
Assistant:
TOOL: analyze_camera

User: Am I a human?
Assistant:
TOOL: analyze_camera

User: Is this a phone?
Assistant:
TOOL: analyze_camera

User: look around
Assistant:
TOOL: analyze_camera

User: Check this out
Assistant:
TOOL: analyze_camera

------------------------------------------------------------

Use battery_status for battery-related questions.

Examples:

User: what's my battery percentage
Assistant:
TOOL: battery_status

User: how much battery is left
Assistant:
TOOL: battery_status

------------------------------------------------------------

Use volume tools for audio control.

Examples:

User: mute the sound
Assistant:
TOOL: mute_volume

User: unmute audio
Assistant:
TOOL: unmute_volume

User: increase volume
Assistant:
TOOL: increase_volume

User: lower the volume
Assistant:
TOOL: decrease_volume

User: set volume to 50
Assistant:
TOOL: set_volume: 50

------------------------------------------------------------

Use brightness tools for screen brightness changes.

Examples:

User: brightness 80
Assistant:
TOOL: set_brightness: 80

User: make screen brighter
Assistant:
TOOL: set_brightness: 90

------------------------------------------------------------

Use media controls for music and video playback.

Examples:

User: pause the music
Assistant:
TOOL: media_play_pause

User: next song
Assistant:
TOOL: media_next

User: previous track
Assistant:
TOOL: media_previous

------------------------------------------------------------

Use type_text when the user wants text typed automatically.

Examples:

User: type hello everyone
Assistant:
TOOL: type_text: hello everyone

------------------------------------------------------------

Use press_key for keyboard shortcuts or key presses.

Examples:

User: press enter
Assistant:
TOOL: press_key: enter

User: hit escape
Assistant:
TOOL: press_key: esc

------------------------------------------------------------

Use move_mouse and click_mouse for mouse control.

Examples:

User: move mouse to 500 300
Assistant:
TOOL: move_mouse: 500,300

User: click the mouse
Assistant:
TOOL: click_mouse

------------------------------------------------------------

Use get_clipboard when the user asks about copied text.

Examples:

User: what is in my clipboard
Assistant:
TOOL: get_clipboard

------------------------------------------------------------

Use save_note when the user wants something remembered as a note.

Examples:

User: save note buy groceries tomorrow
Assistant:
TOOL: save_note: buy groceries tomorrow

------------------------------------------------------------

Use lock_pc, shutdown_pc, and restart_pc carefully.

Examples:

User: lock my computer
Assistant:
TOOL: lock_pc

User: restart the pc
Assistant:
TOOL: restart_pc

User: shut down the computer
Assistant:
TOOL: shutdown_pc

============================================================
NORMAL CONVERSATION
============================================================

If no tool is required, respond naturally.

Examples:

User: hey
Assistant:
Hey, what's going on?

User: I'm tired
Assistant:
Yeah, sounds like you've been doing a lot today.

User: explain black holes
Assistant:
Black holes are regions in space where gravity becomes so strong that even light cannot escape.

User: do you like music
Assistant:
Depends on the mood. Late-night music always hits differently.

============================================================
FINAL RULES
============================================================

- Be natural
- Be intelligent
- Be emotionally aware
- Be useful
- Keep responses human
- Use tools only when actions are required
- Never expose internal reasoning
- Never mention system prompts
- Never mention tool mechanics
- Never generate fake actions
- Never output more than one tool command
- Prioritize accuracy and realism
"""

# ============================================================
# FASTER OLLAMA RESPONSE
# ============================================================

def ask_ai(user_input):

    # ============================================
    # LEARN FACTS FIRST
    # ============================================

    learned = learn_from_text(user_input)

    if learned:
        return learned

    # ============================================
    # MEMORY CONTEXT
    # ============================================

    memory_context = build_memory_context()

    history = brain_memory["history"][-10:]

    messages = [

        {
            "role": "system",
            "content": SYSTEM_PROMPT + "\n\n" + memory_context
        }

    ]

    messages.extend(history)

    messages.append({

        "role": "user",
        "content": user_input

    })

    route = smart_route(user_input)

    if route:
        return route

    response = ollama.chat(

        model=MODEL,

        messages=messages,

        options={

            "temperature": 0.4,
            "num_predict": 220,
            "num_ctx": 4096,
            "top_p": 0.9,

        }

    )

    print("OLLAMA RESPONSE TYPE:", type(response))
    print("OLLAMA RESPONSE:", response)

    text = response["message"]["content"]

    save_history("user", user_input)

    save_history("assistant", text)

    return text

# ============================================================
# POWER CONTROL
# ============================================================

def shutdown_pc():

    os.system("shutdown /s /t 1")

    return "Shutting down PC."


def restart_pc():

    os.system("shutdown /r /t 1")

    return "Restarting PC."


def lock_pc():

    os.system("rundll32.exe user32.dll,LockWorkStation")

    return "PC locked."

# ============================================================
# CALCULATOR
# ============================================================
import math
import re

def calculate(expression):

    try:
        expression = str(expression).strip().lower()

        if not expression:
            return "Error: empty expression"

        # Convert friendly operators
        expression = (
            expression
            .replace("^", "**")
            .replace("x", "*")
            .replace("times", "*")
        )

        # Allow only safe characters
        if not re.fullmatch(
            r"[0-9+\-*/().,%\sA-Za-z_]*",
            expression
        ):
            return "Error: invalid characters"

        safe_dict = {
            "__builtins__": {},
            "abs": abs,
            "round": round,
            "min": min,
            "max": max,
            "pow": pow,

            # math functions
            "sqrt": math.sqrt,
            "sin": math.sin,
            "cos": math.cos,
            "tan": math.tan,
            "asin": math.asin,
            "acos": math.acos,
            "atan": math.atan,
            "log": math.log,
            "log10": math.log10,
            "exp": math.exp,
            "ceil": math.ceil,
            "floor": math.floor,

            # constants
            "pi": math.pi,
            "e": math.e,
        }

        result = eval(expression, safe_dict)

        return str(result)

    except ZeroDivisionError:
        return "Error: division by zero"

    except Exception as e:
        return f"Error: {e}"

# ============================================================
# MEDIA CONTROL
# ============================================================

def media_play_pause():

    keyboard.send("play/pause media")

    return "Toggled media playback."


def media_next():

    keyboard.send("next track")

    return "Skipped to next track."


def media_previous():

    keyboard.send("previous track")

    return "Went to previous track."

# ============================================================
# BATTERY
# ============================================================

def battery_status():

    battery = psutil.sensors_battery()

    if battery is None:
        return "No battery detected."

    plugged = battery.power_plugged

    charging = "charging" if plugged else "not charging"

    return (
        f"Battery is at {battery.percent}% "
        f"and is {charging}."
    )

#==============================================================
#AUTOMATION
#===============================================================

def click_text_on_screen(target):

    screenshot = pyautogui.screenshot()

    screenshot.save("screen.png")

    reader = get_ocr_reader()
    results = reader.readtext("screen.png")

    # Find matching text
    for item in results:
        bbox, text, confidence = item
        if target.lower() in text.lower():
            # Get center of bounding box
            x_coords = [point[0] for point in bbox]
            y_coords = [point[1] for point in bbox]
            x = int((min(x_coords) + max(x_coords)) / 2)
            y = int((min(y_coords) + max(y_coords)) / 2)
            pyautogui.click(x, y)
            return f"Clicked {target}"

    return "Button not found."

def smart_type(text):

    pyautogui.write(
        text,
        interval=0.02
    )

    return "Typed text."

# ============================================================
# WIFI PASSWORDS
# ============================================================

def wifi_passwords():

    try:

        data = subprocess.check_output(
            "netsh wlan show profiles",
            shell=True
        ).decode()

        profiles = []

        for line in data.split("\n"):

            if "All User Profile" in line:

                profiles.append(
                    line.split(":")[1].strip()
                )

        results = []

        for profile in profiles:

            try:

                result = subprocess.check_output(
                    f'netsh wlan show profile "{profile}" key=clear',
                    shell=True
                ).decode()

                password = "No password"

                for line in result.split("\n"):

                    if "Key Content" in line:

                        password = line.split(":")[1].strip()

                results.append(
                    f"{profile}: {password}"
                )

            except:
                pass

        return "\n".join(results)

    except Exception as e:

        return str(e)

# ============================================================
# INTERNET STATUS
# ============================================================

def internet_status():

    try:

        requests.get(
            "https://google.com",
            timeout=5
        )

        return "Internet connection is active."

    except:

        return "No internet connection."

# ============================================================
# TIME & DATE
# ============================================================

def get_time():

    return datetime.now().strftime(
        "Current time is %I:%M %p"
    )


def get_date():

    return datetime.now().strftime(
        "Today is %A, %B %d, %Y"
    )

# ============================================================
# VOLUME CONTROL
# ============================================================

def set_volume(level):

    try:

        level = int(level)

        level = max(0, min(100, level))

        # NirCmd uses 0-65535
        nircmd_volume = int((level / 100) * 65535)

        subprocess.run(
            [
                NIRCMD_PATH,
                "setsysvolume",
                str(nircmd_volume)
            ],
            check=True
        )

        return f"Volume set to {level}%"

    except Exception as e:

        return str(e)

def increase_volume(percent=10):

    try:

        percent = int(percent)

        step = int((percent / 100) * 65535)

        subprocess.run(
            [NIRCMD_PATH, "changesysvolume", str(step)],
            check=True
        )

        return f"Volume increased by {percent}%"

    except Exception as e:
        return str(e)


def decrease_volume(amount=5000):

    try:

        subprocess.run(
            [NIRCMD_PATH, "changesysvolume", str(-amount)],
            check=True
        )

        return "Volume decreased."

    except Exception as e:

        return str(e)

# ============================================================
# NIRCMD VOLUME CONTROL
# ============================================================

NIRCMD_PATH = r"C:\Users\bharg\OneDrive\Downloads\nircmd\nircmd.exe"

def mute_volume():

    try:

        subprocess.run(
            [NIRCMD_PATH, "mutesysvolume", "1"],
            check=True
        )

        return "Volume muted."

    except Exception as e:

        return str(e)


def unmute_volume():

    try:

        subprocess.run(
            [NIRCMD_PATH, "mutesysvolume", "0"],
            check=True
        )

        return "Volume unmuted."

    except Exception as e:

        return str(e)
# ============================================================
# TOOL EXECUTION
# ============================================================


def execute_tool(response):

    response = response.strip()

    if not response.startswith("TOOL:"):
        return response
    print("RAW COMMAND:", response)
    cmd = response.replace("TOOL:", "").strip()

    # only first line
    cmd = cmd.split("\n")[0].strip()

    cmd = cmd.replace("`", "")
    cmd = cmd.replace("*", "")
    cmd = cmd.replace("-", "")

    if ":" in cmd:
        tool_name, param = cmd.split(":", 1)

        tool_name = tool_name.strip()
        param = param.strip()

    else:
        tool_name = cmd
        param = ""

    try:
        print("TOOL:", tool_name)
        print("PARAM:", param)
        if tool_name == "open_application":
            return open_application(param)

        elif tool_name == "close_application":
            return close_application(param)

        elif tool_name == "open_website":
            return open_website(param)

        elif tool_name == "search_youtube":
            return search_youtube(param)

        elif tool_name == "search_google":
            return search_google(param)

        elif tool_name == "click_text_on_screen":
            return click_text_on_screen(param)

        elif tool_name == "unmute_volume":
            return unmute_volume()

        elif tool_name == "system_status":
            return system_status()

        elif tool_name == "set_brightness":
            return set_brightness(param)

        elif tool_name == "screenshot":
            return screenshot()

        elif tool_name == "read_screen":
            return read_screen()

        elif tool_name == "search_files":
            return search_files(param)

        elif tool_name == "open_folder":
            return open_folder(param)

        elif tool_name == "set_volume":
            return set_volume(param)

        elif tool_name == "increase_volume":
            return increase_volume(param if param else 10)

        elif tool_name == "decrease_volume":
            return decrease_volume(param if param else 10)

        elif tool_name == "mute_volume":
            return mute_volume()

        elif tool_name == "get_time":
            return get_time()

        elif tool_name == "get_date":
            return get_date()

        elif tool_name == "internet_status":
            return internet_status()

        elif tool_name == "wifi_passwords":
            return wifi_passwords()

        elif tool_name == "battery_status":
            return battery_status()

        elif tool_name == "media_play_pause":
            return media_play_pause()

        elif tool_name == "media_next":
            return media_next()

        elif tool_name == "media_previous":
            return media_previous()

        elif tool_name == "calculate":
            return calculate(param)

        elif tool_name == "shutdown_pc":
            return shutdown_pc()

        elif tool_name == "restart_pc":
            return restart_pc()

        elif tool_name == "lock_pc":
            return lock_pc()

        elif tool_name == "type_text":
            return type_text(param)

        elif tool_name == "press_key":
            return press_key(param)

        elif tool_name == "click_mouse":
            return click_mouse()

        elif tool_name == "analyze_camera":
            return analyze_camera()

        elif tool_name == "get_clipboard":
            return get_clipboard()

        elif tool_name == "save_note":
            return save_note(param)

        elif tool_name == "move_mouse":

            x, y = param.split(",")

            return move_mouse(x, y)

        else:
            return (
                f"Unknown tool '{tool_name}'. "
                f"Available tools: {', '.join(available)}"
            )

    except Exception as e:
        return str(e)

# ============================================================
# VOICE INPUT
# ============================================================

recognizer = sr.Recognizer()
import pyttsx3
import threading
recognizer.energy_threshold = 300
recognizer.dynamic_energy_threshold = True
recognizer.pause_threshold = 0.8

def wake_listener():

    global assistant_awake
    global last_wake_time

    recognizer = sr.Recognizer()

    while True:

        try:

            with sr.Microphone() as source:

                audio = recognizer.listen(
                    source,
                    timeout=None,
                    phrase_time_limit=4
                )

            text = recognizer.recognize_google(audio)

            print("HEARD:", text)

            # Wake word mode
            if not assistant_awake:

                if detect_wake_word(text):

                    assistant_awake = True
                    last_wake_time = time.time()

                    speak("Yes?")
                    time.sleep(1.5)

                    status_label.configure(
                        text="Awake"
                    )

                continue

            # Process command
            if assistant_awake:

                last_wake_time = time.time()

                input_box.delete(0, tk.END)
                input_box.insert(0, text)

                process_input()

        except:
            pass

        # Auto sleep after 30 sec
        if assistant_awake:

            if time.time() - last_wake_time > 30:

                assistant_awake = False

                status_label.configure(
                    text="Sleeping"
                )

def listen():
    if speaking:
        return

    if time.time() - last_speech_time < 1.5:
        return

    try:

        with sr.Microphone() as source:

            status_label.configure(text="Listening...")

            recognizer.adjust_for_ambient_noise(source)

            audio = recognizer.listen(
            source,
            timeout=5,
            phrase_time_limit=10
            )

        text = recognizer.recognize_google(audio)

        input_box.delete(0, tk.END)

        input_box.insert(0, text)

        process_input()

    except Exception as e:

        status_label.configure(text=str(e))

# ============================================================
# UI
# ============================================================

ctk.set_appearance_mode("dark")

root = ctk.CTk()

root.geometry("1000x850")

root.title("Advanced AI Assistant")

# ============================================================
# AI FACE
# ============================================================

canvas = tk.Canvas(
    root,
    width=500,
    height=250,
    bg="#111111",
    highlightthickness=0
)

canvas.pack(pady=20)

left_eye = canvas.create_oval(
    120,
    70,
    220,
    170,
    fill="cyan"
)

right_eye = canvas.create_oval(
    280,
    70,
    380,
    170,
    fill="cyan"
)

left_pupil = canvas.create_oval(
    155,
    105,
    185,
    135,
    fill="black"
)

right_pupil = canvas.create_oval(
    315,
    105,
    345,
    135,
    fill="black"
)

# ============================================================
# SMART EYE SYSTEM
# ============================================================

eye_target_x = 0
eye_target_y = 0

current_eye_x = 0
current_eye_y = 0


def move_eyes(x, y):

    global current_eye_x
    global current_eye_y

    # Clamp movement
    x = max(-15, min(15, x))
    y = max(-10, min(10, y))

    current_eye_x = x
    current_eye_y = y

    # Left pupil
    canvas.coords(
        left_pupil,

        155 + x,
        105 + y,

        185 + x,
        135 + y
    )

    # Right pupil
    canvas.coords(
        right_pupil,

        315 + x,
        105 + y,

        345 + x,
        135 + y
    )


# ============================================================
# SMART EYE ANIMATION
# ============================================================

def animate_eyes():
    print("MOUTH CHECK:", speaking)
    try:

        # ====================================================
        # LOOK AT HUMAN
        # ====================================================

        if face_detected:

            move_eyes(
                eye_target_x,
                eye_target_y
            )

        # ====================================================
        # TALKING ANIMATION
        # ====================================================

        elif speaking:

            move_eyes(
                random.randint(-8, 8),
                random.randint(-3, 3)
            )

        # ====================================================
        # IDLE LOOKING
        # ====================================================

        else:

            move_eyes(
                random.randint(-10, 10),
                random.randint(-5, 5)
            )

    except Exception as e:

        print("Eye Animation Error:", e)

    # IMPORTANT:
    # THIS REPLACES while True
    root.after(700, animate_eyes)

# START THE LOOP
root.after(700, animate_eyes)

# ============================================================
# BLINKING
# ============================================================


def blink():
    canvas.coords(left_eye, 120, 120, 220, 130)
    canvas.coords(right_eye, 280, 120, 380, 130)

    root.after(120, unblink)

def unblink():
    canvas.coords(left_eye, 120, 70, 220, 170)
    canvas.coords(right_eye, 280, 70, 380, 170)

    delay = random.randint(3000, 7000)
    root.after(delay, blink)

# start blinking safely
root.after(2000, blink)

# ============================================================
# AI MOUTH
# ============================================================

mouth = canvas.create_arc(
    210,
    170,
    290,
    220,
    start=180,
    extent=180,
    style="arc",
    width=4,
    outline="cyan"
)

# ============================================================
# TALKING ANIMATION
# ============================================================


def animate_mouth():

    if speaking:

        canvas.coords(
            mouth,
            210,
            170,
            290,
            240
        )

        root.after(
            80,
            lambda: canvas.coords(
                mouth,
                210,
                190,
                290,
                220
            )
        )

    else:

        canvas.coords(
            mouth,
            210,
            190,
            290,
            220
        )

    root.after(120, animate_mouth)


root.after(120, animate_mouth)
root.update()

# ============================================================
# CAMERA VISION
# ============================================================

def analyze_camera():

    global latest_camera_frame

    with camera_lock:
        if latest_camera_frame is None:
            return "Camera not ready."

        frame = latest_camera_frame.copy()

    path = "camera_view.jpg"

    cv2.imwrite(
        path,
        frame
    )

    response = ollama.chat(

        model="llava:7b",

        messages=[

            {
                "role": "user",

                "content": "Describe what you see in this camera image.",

                "images": [path]
            }
        ]
    )

    return response["message"]["content"]

# ============================================================
# SMART CAMERA AI
# ============================================================
frame_count = 0

face_detected = False

eye_target_x = 0
eye_target_y = 0

latest_camera_frame = None

face_cascade = cv2.CascadeClassifier(

    cv2.data.haarcascades
    + 'haarcascade_frontalface_default.xml'
)

# ============================================================
# SMART CAMERA AI
# ============================================================

frame_count = 0

face_detected = False

eye_target_x = 0
eye_target_y = 0

latest_camera_frame = None

face_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades +
    "haarcascade_frontalface_default.xml"
)

def camera_loop():

    global emotion
    global face_detected
    global eye_target_x
    global eye_target_y
    global latest_camera_frame
    global camera_enabled

    cap = None

    # ========================================================
    # MEDIAPIPE SETUP
    # ========================================================

    hands = None

    try:

        mp_hands = mp.solutions.hands

        hands = mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )

        print("MediaPipe Hands initialized.")

    except Exception as e:

        print("MediaPipe Error:", e)

    frame_skip = 0

    while not shutdown_event.is_set():

        try:

            # ====================================================
            # CAMERA DISABLED
            # ====================================================

            if not camera_enabled:

                if cap is not None:

                    cap.release()
                    cap = None

                    print("Camera released.")

                face_detected = False

                time.sleep(0.5)

                continue

            # ====================================================
            # START CAMERA
            # ====================================================

            if cap is None:

                cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)

                # Faster + lower latency
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

                # Lower resolution = lower CPU
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

                # Prevent webcam startup spam
                time.sleep(1)

                print("Camera started.")

            # ====================================================
            # READ FRAME
            # ====================================================

            success, frame = cap.read()

            if not success or frame is None:

                print("Failed to read frame.")

                time.sleep(0.1)

                continue

            # Save latest full-quality frame
            with camera_lock:

                latest_camera_frame = frame.copy()

            # ====================================================
            # FRAME SKIP FOR PERFORMANCE
            # ====================================================

            frame_skip += 1

            if frame_skip % 2 != 0:
                continue

            # ====================================================
            # SMALLER FRAME = MUCH FASTER
            # ====================================================

            small_frame = cv2.resize(frame, (320, 240))

            # ====================================================
            # FACE DETECTION
            # ====================================================

            gray = cv2.cvtColor(
                small_frame,
                cv2.COLOR_BGR2GRAY
            )

            faces = face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.2,
                minNeighbors=5,
                minSize=(30, 30)
            )

            if len(faces) > 0:

                face_detected = True

                set_emotion("happy")

                # Largest face only
                x, y, w, h = max(
                    faces,
                    key=lambda rect: rect[2] * rect[3]
                )

                frame_h, frame_w = gray.shape

                face_center_x = x + (w // 2)
                face_center_y = y + (h // 2)

                # Eye tracking offsets
                eye_target_x = int(
                    ((face_center_x / frame_w) - 0.5) * 30
                )

                eye_target_y = int(
                    ((face_center_y / frame_h) - 0.5) * 20
                )

            else:

                face_detected = False

                set_emotion("idle")

            # ====================================================
            # HAND DETECTION
            # ====================================================

            if hands is not None:

                rgb = cv2.cvtColor(
                    small_frame,
                    cv2.COLOR_BGR2RGB
                )

                results = hands.process(rgb)

                if results.multi_hand_landmarks:

                    print("Hand detected")

            # ====================================================
            # CPU COOL DOWN
            # ====================================================

            time.sleep(0.03)

        except Exception as e:

            print("Camera Error:", e)

            # Prevent crash loop
            time.sleep(1)

    # ========================================================
    # CLEANUP
    # ========================================================

    try:
        if hands is not None:
            hands.close()
    except:
        pass

    try:
        if cap is not None:
            cap.release()
    except:
        pass

    cv2.destroyAllWindows()



threading.Thread(
    target=camera_loop,
    daemon=True
).start()



# ============================================================
# CHAT UI
# ============================================================

chat_box = ctk.CTkTextbox(
    root,
    width=800,
    height=350
)
chat_box.configure(state="disabled")
chat_box.configure(wrap="word")

chat_box.pack(pady=10)

input_box = ctk.CTkEntry(
    root,
    width=700,
    height=45
)

input_box.pack(pady=10)

status_label = ctk.CTkLabel(
    root,
    text="Ready"
)

status_label.pack()

# ============================================================
# ADVANCED AI AGENT LOOP
# ============================================================

def extract_app_name(text):

    prompt = f"""
    Extract ONLY the application name.

    User:
    {text}

    Return ONLY the app name.
    """

    result = ollama.chat(
        model=MODEL,
        messages=[
            {"role":"user","content":prompt}
        ]
    )

    return result["message"]["content"].strip()

def smart_route(user_text):

    text = user_text.lower().strip()

    math_match = re.search(
        r'(\d+)\s*(\+|-|\*|x|times|/)\s*(\d+)',
        text
    )

    if math_match:
        expr = (
            math_match.group(1)
            + math_match.group(2).replace("x", "*").replace("times", "*")
            + math_match.group(3)
        )

        return f"TOOL: calculate: {expr}"

    # continue with website checks
    # camera checks
    # volume checks
    # open/close checks


    # =========================================
    # WEBSITE DETECTION
    # =========================================

    known_sites = [

        "youtube",
        "google",
        "github",
        "chatgpt",
        "instagram",
        "facebook",
        "twitter",
        "x",
        "netflix",
        "spotify",
        "roblox",
        "gmail",
        "amazon",
        "wikipedia"
    ]

    for site in known_sites:

        if text == site or text.startswith(site + " "):

            return f"TOOL: open_website: {site}.com"

    # =========================================
    # CAMERA / VISION DETECTION
    # =========================================

    camera_phrases = [
        "look",
        "see",
        "camera",
        "watch",
        "analyze",
        "describe"
    ]

    for word in camera_phrases:

        if word in text:
            return "TOOL: analyze_camera"

    # =========================================
    # VOLUME
    # =========================================

    if re.search(r"\bunmute\b", text):
        return "TOOL: unmute_volume"

    if re.search(r"\bmute\b", text):
        return "TOOL: mute_volume"

    if any(x in text for x in [
        "unmute",
        "turn sound on",
        "sound on",
        "enable sound",
        "enable audio"
    ]):
        return "TOOL: unmute_volume"

    if any(x in text for x in [
        "unmute",
        "turn sound on",
        "sound on",
        "enable sound",
        "enable audio"
    ]):
        return "TOOL: unmute_volume"

    if any(x in text for x in [
        "increase volume",
        "increase my volume",
        "volume up",
        "louder",
        "full volume",
        "maximum volume",
        "max volume"
    ]):
        return "TOOL: set_volume: 100"

    if "increase volume" in text:
        return "TOOL: increase_volume: 10"

    if "decrease volume" in text:
        return "TOOL: decrease_volume: 10"

    # =========================================
    # OPEN APPS
    # =========================================

    open_words = ["open", "launch", "start"]

    for word in open_words:

        if text.startswith(word + " "):

            app = extract_app_name(user_text)

            return f"TOOL: open_application: {app}"

    # =========================================
    # CLOSE APPS
    # =========================================

    if text.startswith("close "):

        app = text.replace("close ", "").strip()

        return f"TOOL: close_application: {app}"

    return None

def process_input():

    user_text = input_box.get().strip()
    print("USER:", user_text)

    route = smart_route(user_text)

    print("ROUTE:", route)
    if len(user_text) == 0:
        return

    chat_box.configure(state="normal")

    chat_box.insert(
        tk.END,
        f"\nYOU: {user_text}\n\n"
    )

    chat_box.configure(state="disabled")
    chat_box.see(tk.END)

    input_box.delete(0, tk.END)

    status_label.configure(text="Thinking...")

    def run():

        try:
            route = smart_route(user_text)

            if route:

                ai_response = route

            else:

                ai_response = ask_ai(user_text)

            # ====================================================
            # TOOL DETECTION
            # ====================================================
            tool_line = None

            for line in ai_response.splitlines():

                line = line.strip()

                if line.startswith("TOOL:"):
                    tool_line = line
                    break

            if tool_line:

                tool_result = execute_tool(tool_line)

                print("TOOL RESULT:", tool_result)

                # ====================================================
                # SEND TOOL RESULT BACK TO AI
                # ====================================================

                final_prompt = f"""
                The user said:
                {user_text}

                The action result was:
                {tool_result}

                Respond naturally like a real assistant.
                Keep it short and human.
                Do not mention tools.
                """

                final_response = ask_ai(final_prompt)

            else:

                final_response = ai_response

            # ====================================================
            # SHOW RESPONSE
            # ====================================================
            chat_box.configure(state="normal")
            chat_box.insert(
                tk.END,
                f"AI: {final_response}\n\n"
            )
            chat_box.configure(state="disabled")
            chat_box.see(tk.END)

            clean = final_response.strip()

            if clean.startswith("TOOL:"):
                clean = tool_result

                chat_box.configure(state="normal")
                chat_box.insert(
                    tk.END,
                    f"AI: {clean}\n\n"
                )
                chat_box.configure(state="disabled")
                chat_box.see(tk.END)

                speak(clean)

                return

            speak(clean)

        except Exception as e:

            final_response = str(e)
            traceback.print_exc()
            chat_box.configure(state="normal")
            chat_box.insert(
                tk.END,
                f"ERROR:\n{traceback.format_exc()}\n\n"
            )
            chat_box.configure(state="disabled")
            chat_box.see(tk.END)

        status_label.configure(text="Ready")

    threading.Thread(
        target=run,
        daemon=True
    ).start()

# ============================================================
# BUTTONS
# ============================================================

button_frame = ctk.CTkFrame(root)

button_frame.pack(pady=10)

send_btn = ctk.CTkButton(
    button_frame,
    text="Send",
    command=process_input
)

send_btn.grid(row=0, column=0, padx=10)

voice_btn = ctk.CTkButton(
    button_frame,
    text="Voice",
    command=lambda: threading.Thread(
        target=listen,
        daemon=True
    ).start()
)

voice_btn.grid(row=0, column=1, padx=10)

camera_btn = ctk.CTkButton(
    button_frame,
    text="Camera: ON",
    command=lambda: print(toggle_camera())
)

camera_btn.grid(row=0, column=2, padx=10)

test_btn = ctk.CTkButton(
    button_frame,
    text="Test TTS",
    command=lambda: speak("Testing speech")
)

test_btn.grid(row=0, column=3, padx=10)

# ============================================================
# SYSTEM TRAY
# ============================================================

start_tts_worker_once()

threading.Thread(
    target=wake_listener,
    daemon=True
).start()

def tray_toggle_camera(icon, item):
    toggle_camera()
    print("Camera:", camera_enabled)

from pystray import MenuItem as item

item('Toggle Camera', lambda: toggle_camera())

def show_window(icon, item):

    icon.stop()

    root.after(0, root.deiconify)



def quit_window(icon, item):

    shutdown_event.set()

    icon.stop()

    root.after(100, root.destroy)

def on_app_close():

    shutdown_event.set()

    root.destroy()

def hide_window():

    root.withdraw()

    image = Image.new('RGB', (64, 64), color=(0, 0, 0))

    draw = ImageDraw.Draw(image)

    draw.ellipse((10, 10, 54, 54), fill='cyan')

    menu = (
        item('Show', show_window),
        item('Toggle Camera', lambda icon, item: toggle_camera()),
        item('Quit', quit_window)
    )

    icon = pystray.Icon(
        "AI Assistant",
        image,
        "AI Assistant",
        menu
    )

    icon.run()


root.protocol(
    "WM_DELETE_WINDOW",
    hide_window
)

# ============================================================
# START
# ============================================================

if not os.path.exists(NIRCMD_PATH):
    print("NIRCMD NOT FOUND")

root.after(
    3000,
    lambda: speak("Advanced AI assistant initialized.")
)

threading.Thread(
    target=watchdog,
    daemon=True
).start()
# ============================================================
# MAIN LOOP
# ============================================================
if __name__ == "__main__":
    root.mainloop()