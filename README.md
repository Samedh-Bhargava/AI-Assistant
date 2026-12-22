# AI Assistant

A light desktop assistant for Windows, with a switch between **NVIDIA NIM**
(cloud models) and **Ollama** (local models).

The assistant can talk, remember simple facts, and control the desktop:
open apps, open sites, set volume and brightness, take screenshots, read
files, and more.

---

## What changed in this version

The app is now four small modules instead of one 3,000-line file:

```text
assistant.py   window, chat flow, provider switch
llm.py         NVIDIA NIM and Ollama chat client (streaming)
tools.py       desktop actions, loaded only when used
memory.py      facts and short chat history
config.py      settings and data paths
```

Resource use is much lower:

- No always-on camera loop. The camera opens only when you press **Look**.
- No always-on microphone loop. Voice runs only when you press **Mic**.
- Heavy libraries (opencv, pyautogui, easyocr, pycaw, speech) load on first use.
- Speech output is off by default.
- No model SDK, no `mediapipe`, no `easyocr`, no `customtkinter`.
- Chat replies stream, so you see the answer as it is written.

---

## Install

Python 3.10 or newer.

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
source .venv/bin/activate     # Linux or macOS
pip install -r requirements.txt
```

## NVIDIA NIM setup

1. Make an API key at <https://build.nvidia.com/settings>.
2. Save the key as an environment variable:

   ```bash
   setx NVIDIA_API_KEY "nvapi-..."
   ```

   You can also paste the key into the **API key** box in the window. The app
   saves it in its own settings file with user-only permissions.

The default model is `meta/llama-3.1-8b-instruct`. Press **Load models** to get
the list of models your key can use, and pick one. The Look button uses
`nim_vision_model`, which defaults to `meta/llama-3.2-11b-vision-instruct`.
Change it in `settings.json` if you prefer another vision model.

## Ollama setup

1. Install Ollama from <https://ollama.com>.
2. Pull a model:

   ```bash
   ollama pull gemma3:4b
   ollama pull llava:7b
   ```

3. The Look button uses `ollama_vision_model` from `settings.json`. It defaults
   to `llava:7b`; change it if your local vision model has another name.

Ollama answers at `http://127.0.0.1:11434` by default. Change it with the
`ollama_host` value in `settings.json`.

## Run

```bash
python assistant.py
```

## Switch provider

The switch in the top right moves between **NVIDIA NIM** and **Ollama**. The
choice is saved. The status text under the title shows whether the provider
answers.

If NVIDIA NIM fails before it sends any text, the app tries Ollama and says so
in the chat. Turn this off with `"auto_fallback": false` in `settings.json`.

## Features of the window

| Control | What it does |
| --- | --- |
| Send | Asks the assistant |
| Stop | Stops a reply that is still running |
| Mic | Listens once and sends what you say |
| Look | Sends one camera picture to the vision model |
| Screen | Sends one screen picture to the vision model |
| Commands | Saves your own commands |
| Speak replies | Reads answers out loud (off by default) |

**Keyboard keys**

- `Ctrl+Alt+S` sends the screen to the vision model.
- `Ctrl+Alt+A` sends the text you selected in any app.

Change the keys with `screenshot_hotkey` and `selection_hotkey` in
`settings.json`. Set a key to an empty string to turn it off.

**Safety prompt**

The app asks before it shuts down the PC, restarts it, or closes an app. Turn
this off with `"confirm_actions": false`.

**Your own commands**

Press **Commands** and write one line per command:

```text
open work => open_application: code
take a break => open_website: youtube.com
```

The phrase on the left runs the tool on the right. Run it by typing the phrase,
or `run` and the phrase.

## Where files are kept

```text
Windows  %LOCALAPPDATA%\AIAssistant\
Linux    ~/.config/AIAssistant/
macOS    ~/Library/Application Support/AIAssistant/
```

The folder holds `settings.json`, `memory.json`, `notes.txt` and screenshots.

## Commands

Talk in normal language, or use these directly:

```text
open chrome
close spotify
open youtube
search youtube for lo-fi music
mute / unmute / volume 40
brightness 70
screenshot
time / date / battery / system status
lock
2 + 2 * 5
```

The model decides when to use a tool. Simple commands skip the model and run
at once.

## Notes

- Volume, brightness, power and speech controls need Windows.
- `read_screen` needs the optional `easyocr` package. It is large, so it is not
  in `requirements.txt`.
- `pycaw` needs `comtypes`, both listed for Windows.
