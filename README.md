Version : Alpha 1.0

# AI Assistant

A powerful desktop AI assistant built with Python, Ollama, Computer Vision, Speech Recognition, and Desktop Automation.

AI Assistant combines conversational AI, voice control, computer vision, local memory, application control, and operating system automation into a single desktop experience.

---

# Features

## AI Conversations

* Powered by Ollama
* Uses Gemma 3 4B for intelligent conversations
* Maintains conversation history
* Stores long-term memory
* Learns user facts over time
* Context-aware responses

---

## Voice Assistant

Supports natural voice interaction.

### Wake Words

* Jarvis
* Nova
* Assistant
* Computer
* Friday

### Voice Features

* Speech Recognition
* Wake-word activation
* Voice commands
* Text-to-Speech responses
* Continuous listening mode

---

## Memory System

The assistant remembers information across sessions.

Examples:

* User name
* Age
* Favorite game
* Personal preferences

Memory is automatically stored and loaded using:

```text
memory.json
```

### Stability Features

* Thread-safe memory access
* Atomic file saving
* Corruption protection
* Automatic recovery handling

---

# Computer Vision

## Camera Analysis

Uses:

* OpenCV
* MediaPipe
* LLaVA Vision Model

Capabilities:

* Face detection
* Hand detection
* Face tracking
* Camera scene analysis
* Real-time vision processing

---

## Smart Eye Tracking

Animated AI eyes follow detected faces.

Features:

* Real-time face tracking
* Eye movement simulation
* Idle animations
* Speaking animations

---

## Screen Reading

Reads text visible on the screen using OCR.

Powered by:

* Tesseract OCR
* PyAutoGUI

Capabilities:

* Read screen text
* Extract visible information
* Assist with desktop workflows

---

# Desktop Automation

## Application Control

Open applications using natural language.

Examples:

```text
open chrome
launch spotify
start roblox
open calculator
```

Supports:

* Traditional Windows applications
* Start Menu shortcuts
* Store applications
* Custom installed software

---

## Application Closing

Close running programs intelligently.

Examples:

```text
close chrome
exit spotify
close discord
```

---

## Website Control

Open websites directly.

Examples:

```text
open youtube
open github
open gmail
```

---

## Google Search

Examples:

```text
search google for python tutorials
google latest ai news
```

---

## YouTube Search

Examples:

```text
search youtube for coding tutorials
find minecraft videos
```

---

# System Controls

## Audio Control

Supports:

* Set volume
* Increase volume
* Decrease volume
* Mute
* Unmute

---

## Brightness Control

Examples:

```text
brightness 80
set brightness 50
```

---

## Media Controls

Supports:

* Play/Pause
* Next Track
* Previous Track

Works with most media players.

---

## Power Controls

Supports:

* Shutdown PC
* Restart PC
* Lock Computer

---

# Mouse Automation

Supports:

* Mouse movement
* Mouse clicking
* Screen interaction

Examples:

```text
move mouse
click mouse
```

---

# Keyboard Automation

Supports:

* Key presses
* Automatic typing
* Shortcut execution

Examples:

```text
press enter
type hello world
```

---

# Clipboard Access

Read clipboard contents directly.

Example:

```text
what is in my clipboard
```

---

# Notes System

Save personal notes.

Stored locally in:

```text
notes.txt
```

---

# File Search

Search local files from natural language requests.

Examples:

```text
find report
search files for homework
```

---

# Document Reading

## PDF Reader

Powered by:

* pypdf

Capabilities:

* Read PDF text
* Extract content
* Summarize documents

---

## DOCX Reader

Powered by:

* python-docx

Capabilities:

* Read Word documents
* Extract text
* Process content

---

# Website Summarization

The assistant can:

* Download webpage content
* Extract text
* Generate summaries using Ollama

---

# User Interface

Built with:

* CustomTkinter
* Tkinter

Features:

* Animated AI face
* Eye tracking
* Speaking animation
* Chat interface
* Voice controls
* Camera toggle
* System tray integration

---

# System Tray Support

The assistant can run in the background.

Features:

* Hide to system tray
* Restore from tray
* Toggle camera from tray
* Quit safely from tray menu

---

# Stability Improvements

Implemented fixes include:

* Atomic memory saving
* Thread-safe memory operations
* Camera frame locking
* Resource cleanup
* Camera shutdown handling
* Vision exception handling
* Improved application launching
* Background worker threads
* Safe TTS queue processing

---

# Technology Stack

## Artificial Intelligence

* Ollama
* Gemma 3 4B
* LLaVA 7B

## GUI

* CustomTkinter
* Tkinter

## Computer Vision

* OpenCV
* MediaPipe

## OCR

* Tesseract OCR

## Voice

* SpeechRecognition
* Windows SAPI
* Pyttsx3

## Automation

* PyAutoGUI
* Keyboard
* Pyperclip
* Psutil

---

# Requirements

Python 3.11+ recommended.

Install dependencies:

```bash
pip install -r requirements.txt
```

---

# Ollama Models

Required models:

```bash
ollama pull gemma3:4b
```

```bash
ollama pull llava:7b
```

---

# Installation

Clone repository:

```bash
git clone https://github.com/Samedh-Bhargava/AI-Assistant.git
```

Move into project:

```bash
cd AI-Assistant
```

Create virtual environment:

```bash
python -m venv .venv
```

Activate environment:

### Windows

```bash
.venv\Scripts\activate
```

### Linux

```bash
source .venv/bin/activate
```

Install requirements:

```bash
pip install -r requirements.txt
```

---

# Running

```bash
python assistant.py
```

---

# Building EXE

Example:

```bash
pyinstaller --noconfirm --onefile --windowed assistant.py
```

---

# Platform Support

Tested:

* Windows 10
* Windows 11

Supported:

* Linux

---

# Repository Structure

```text
AI-Assistant/
│
├── assistant.py
├── requirements.txt
├── README.md
├── memory.json
├── notes.txt
├── .gitignore
└── assets/
```

---

# .gitignore

Recommended:

```gitignore
.venv/
venv/
env/

__pycache__/
*.pyc
*.pyo

build/
dist/

*.spec

memory.json
notes.txt

screen.png
screenshot.png
camera_view.jpg

.idea/
.vscode/

*.log
```

---

# Disclaimer

This project performs local automation and system control operations.

Users should review commands carefully before enabling automation features that interact with the operating system.

---

# Author

**Samedh Bhargava**

GitHub Repository:

https://github.com/Samedh-Bhargava/AI-Assistant
