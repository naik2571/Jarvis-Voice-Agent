# commands_db.py
# This file stores all hardcoded overrides and macros to keep the brain clean.

EXIT_COMMANDS = [
    "stop", "exit", "quit", "shutdown", 
    "stop jarvis", "jarvis stop", 
    "band karo", "band ho jao"
]

WEB_APPS = {
    "youtube": "https://www.youtube.com",
    "yt": "https://www.youtube.com",
    "google": "https://www.google.com",
    "gmail": "https://mail.google.com",
    "github": "https://github.com",
    "my github": "https://github.com/naik2571",
    "browser": "https://www.google.com"
}

WIN_APPS = {
    "file explorer": "explorer",
    "explorer": "explorer",
    "sublime text": "subl",
    "sublime": "subl",
    "calculator": "calc",
    "calc": "calc",
    "clock": "ms-clock:",
    "settings": "ms-settings:",
    "paint": "mspaint",
    "notepad": "notepad.exe",
    "vs code": "code",
    "visual studio code": "code",
    "cmd": "cmd",
    "command prompt": "cmd",
    "terminal": "wt",
    "powershell": "powershell",
    "edge": "msedge",
    "task manager": "taskmgr",
    "word": "winword",
    "excel": "excel",
    "powerpoint": "powerpnt"
}

MACRO_CMDS = {
    "save this": ("hotkey", ["ctrl", "s"]),
    "save file": ("hotkey", ["ctrl", "s"]),
    "copy this": ("hotkey", ["ctrl", "c"]),
    "paste this": ("hotkey", ["ctrl", "v"]),
    "select all": ("hotkey", ["ctrl", "a"]),
    "close this window": ("hotkey", ["alt", "f4"]),
    "close app": ("hotkey", ["alt", "f4"]),
    "press enter": ("press", ["enter"]),
    "switch window": ("hotkey", ["alt", "tab"]),
    "go to desktop": ("hotkey", ["win", "d"]),
    "lock pc": ("hotkey", ["win", "l"]),
    "take screenshot": ("hotkey", ["win", "shift", "s"]),
    "take a screenshot": ("hotkey", ["win", "shift", "s"]),
    "screenshot": ("hotkey", ["win", "shift", "s"]),
    "snipping tool": ("hotkey", ["win", "shift", "s"]),
    "save screenshot": ("hotkey", ["win", "printscreen"])
}
