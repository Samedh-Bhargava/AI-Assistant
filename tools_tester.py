# test_tools.py

import traceback
import time

from assistant import *

results = []

import inspect
import assistant

for name, obj in inspect.getmembers(assistant):

    if inspect.isfunction(obj):

        print(name)

def run_test(name, func):

    print("\n" + "=" * 70)
    print("TEST:", name)

    try:

        result = func()

        print("PASS")
        print("RESULT:", result)

        results.append(
            (name, "PASS", str(result))
        )

    except Exception as e:

        print("FAIL")
        print(e)

        results.append(
            (
                name,
                "FAIL",
                traceback.format_exc()
            )
        )

    if result is None:
        print("FAIL")

    if "WARNING" in str(result):
        print("FAIL")

    if "Error" in str(result):
        print("FAIL")

    if "Failed" in str(result):
        print("FAIL")

# =====================================================
# SYSTEM
# =====================================================

run_test(
    "system_status",
    lambda: system_status()
)

run_test(
    "battery_status",
    lambda: battery_status()
)

run_test(
    "internet_status",
    lambda: internet_status()
)

run_test(
    "get_time",
    lambda: get_time()
)

run_test(
    "get_date",
    lambda: get_date()
)

# =====================================================
# VOLUME
# =====================================================

run_test(
    "set_volume_50",
    lambda: set_volume(50)
)

time.sleep(1)

run_test(
    "increase_volume_10",
    lambda: increase_volume(10)
)

time.sleep(1)

run_test(
    "decrease_volume_10",
    lambda: decrease_volume(10)
)

time.sleep(1)

run_test(
    "mute_volume",
    lambda: mute_volume()
)

time.sleep(1)

run_test(
    "unmute_volume",
    lambda: unmute_volume()
)

# =====================================================
# BRIGHTNESS
# =====================================================

run_test(
    "set_brightness_50",
    lambda: set_brightness(50)
)

# =====================================================
# MEDIA
# =====================================================

run_test(
    "media_play_pause",
    lambda: media_play_pause()
)

run_test(
    "media_next",
    lambda: media_next()
)

run_test(
    "media_previous",
    lambda: media_previous()
)

# =====================================================
# CALCULATOR
# =====================================================

run_test(
    "calculate",
    lambda: calculate("25*25")
)

# =====================================================
# SCREEN
# =====================================================

run_test(
    "screenshot",
    lambda: screenshot()
)

run_test(
    "read_screen",
    lambda: read_screen()
)

# =====================================================
# CLIPBOARD
# =====================================================

run_test(
    "get_clipboard",
    lambda: get_clipboard()
)

# =====================================================
# NOTES
# =====================================================

run_test(
    "save_note",
    lambda: save_note("This is a test note")
)

# =====================================================
# WEB
# =====================================================

run_test(
    "open_website_google",
    lambda: open_website("google.com")
)

run_test(
    "search_google",
    lambda: search_google("python automation")
)

run_test(
    "search_youtube",
    lambda: search_youtube("python tutorial")
)

# =====================================================
# FILES
# =====================================================

run_test(
    "search_files",
    lambda: search_files("test")
)

run_test(
    "open_folder",
    lambda: open_folder("C:\\")
)

# =====================================================
# APPLICATIONS
# =====================================================

run_test(
    "open_notepad",
    lambda: open_application("notepad")
)

time.sleep(2)

run_test(
    "close_notepad",
    lambda: close_application("notepad")
)

# =====================================================
# KEYBOARD
# =====================================================

run_test(
    "press_enter",
    lambda: press_key("enter")
)

run_test(
    "type_text",
    lambda: type_text("AI Assistant Test")
)

# =====================================================
# MOUSE
# =====================================================

run_test(
    "move_mouse",
    lambda: move_mouse(500, 500)
)

run_test(
    "click_mouse",
    lambda: click_mouse()
)

# =====================================================
# CAMERA
# =====================================================

run_test(
    "analyze_camera",
    lambda: analyze_camera()
)

# =====================================================
# MEMORY
# =====================================================

run_test(
    "remember_fact",
    lambda: remember_fact(
        "test_key",
        "test_value"
    )
)

run_test(
    "get_fact",
    lambda: get_fact(
        "test_key"
    )
)

run_test(
    "save_history",
    lambda: save_history(
        "user",
        "test message"
    )
)

run_test(
    "build_memory_context",
    lambda: build_memory_context()
)

# =====================================================
# SMART ROUTER
# =====================================================

run_test(
    "smart_route_open",
    lambda: smart_route(
        "open chrome"
    )
)

run_test(
    "smart_route_close",
    lambda: smart_route(
        "close chrome"
    )
)

run_test(
    "smart_route_volume",
    lambda: smart_route(
        "increase volume"
    )
)

run_test(
    "smart_route_camera",
    lambda: smart_route(
        "look around"
    )
)

# =====================================================
# TOOL EXECUTOR
# =====================================================

run_test(
    "execute_tool_open",
    lambda: execute_tool(
        "TOOL: open_application: notepad"
    )
)

run_test(
    "execute_tool_volume",
    lambda: execute_tool(
        "TOOL: mute_volume"
    )
)

run_test(
    "execute_tool_calc",
    lambda: execute_tool(
        "TOOL: calculate: 5*5"
    )
)

# =====================================================
# FINAL REPORT
# =====================================================

print("\n")
print("=" * 70)
print("FINAL REPORT")
print("=" * 70)

passed = 0
failed = 0

for name, status, info in results:

    print(f"{status:<6} | {name}")

    if status == "PASS":
        passed += 1
    else:
        failed += 1

print("\n")
print("PASSED:", passed)
print("FAILED:", failed)
print("TOTAL :", len(results))

with open(
    "tool_test_report.txt",
    "w",
    encoding="utf-8"
) as f:

    f.write("AI ASSISTANT TEST REPORT\n")
    f.write("=" * 70 + "\n\n")

    for name, status, info in results:

        f.write(
            f"{status} | {name}\n"
        )

        f.write(
            str(info) + "\n\n"
        )

print(
    "\nSaved report to tool_test_report.txt"
)