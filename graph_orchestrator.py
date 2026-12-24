from typing import TypedDict, Annotated, Optional
from langgraph.graph import StateGraph, START, END
try:
    from langgraph.types import RetryPolicy
except ImportError:
    try:
        from langgraph.pregel.types import RetryPolicy
    except ImportError:
        RetryPolicy = None
# P5/LEAK-03: SqliteSaver moves checkpoints off-heap → RAM stays flat over long sessions
try:
    from langgraph.checkpoint.sqlite import SqliteSaver
    _USE_SQLITE_SAVER = True
except ImportError:
    from langgraph.checkpoint.memory import MemorySaver
    _USE_SQLITE_SAVER = False
import re
import difflib
import subprocess
import os
import threading

from commands_db import EXIT_COMMANDS, WEB_APPS, WIN_APPS, MACRO_CMDS
from local_engine import LocalEngine
from cloud_engine import CloudEngine
from logger_service import log_security

local_engine = LocalEngine()
cloud_engine = CloudEngine()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _bounded_chunks(left: list, right: list) -> list:
    """Bounded reducer: keeps only the last 100 stream chunks to prevent MemorySaver RAM leak."""
    return (left + right)[-100:]

# Keywords that signal the user wants the cloud AI to use a dangerous tool.
# When matched, cloud_safety_check routes to cloud_requires_approval_node (ARCH-01).
_CLOUD_DANGEROUS_KEYWORDS = {
    "run command", "execute", "terminal", "cmd", "powershell", "bash",
    "delete", "remove", "rm ", "format", "kill ", "terminate",
    "uninstall", "write file", "modify file", "edit file", "update file",
    "create file", "run script", "run code", "run sandboxed", "run test",
    "launch server", "start server", "dev server",
    "install ", "download ", "pip install", "playwright", "dependency",
}

# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------

class AgentState(TypedDict):
    command: str
    user_image_path: Optional[str]
    safe_mode: bool

    intent_action: Optional[str]
    intent_target: Optional[str]

    # Local-path HITL
    requires_approval: bool
    is_dangerous: bool

    # Cloud-path HITL (ARCH-01)
    cloud_requires_approval: bool
    cloud_is_dangerous: bool
    dangerous_approved: Optional[bool]

    final_response: str
    streamed_chunks: Annotated[list[str], _bounded_chunks]

# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------


_embedding_model = None
_intent_emb_cache = {}

def _get_fastembed_similarity(cmd, intents):
    try:
        from fastembed import TextEmbedding
        import numpy as np
    except ImportError:
        return None, 0.0

    global _embedding_model
    if _embedding_model is None:
        _embedding_model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")

    # Batch-embed and cache normalized intent vectors so each intent is embedded only once
    missing = [i for i in intents if i not in _intent_emb_cache]
    if missing:
        for text, vec in zip(missing, _embedding_model.embed(missing)):
            norm = np.linalg.norm(vec)
            _intent_emb_cache[text] = vec / norm if norm else vec

    cmd_vec = next(_embedding_model.embed([cmd]))
    cmd_norm = np.linalg.norm(cmd_vec)
    cmd_emb = cmd_vec / cmd_norm if cmd_norm else cmd_vec

    best_match = None
    best_score = -1.0
    for intent in intents:
        score = float(np.dot(cmd_emb, _intent_emb_cache[intent]))
        if score > best_score:
            best_score = score
            best_match = intent

    return best_match, best_score

_LAST_VOLUME_TS = 0.0
_VOLUME_CONTEXT_WINDOW_S = 60.0

def _mark_volume_context():
    global _LAST_VOLUME_TS
    import time
    _LAST_VOLUME_TS = time.monotonic()

def _in_volume_context() -> bool:
    import time
    return _LAST_VOLUME_TS > 0.0 and (time.monotonic() - _LAST_VOLUME_TS) <= _VOLUME_CONTEXT_WINDOW_S

def nlp_router(state: AgentState):
    cmd_lower = state["command"].lower().strip()

    # 3-layer token canonicalization + negation guard (safe, zero-latency)
    _toks = set(re.findall(r"[a-z']+", cmd_lower))
    _has_negation = bool(_toks & {"don't", "dont", "not", "never", "why"})
    _canon = cmd_lower
    for _src, _dst in (
        ("laptop", "pc"), ("computer", "pc"), ("machine", "pc"),
        ("desktop", "pc"), ("system", "pc"),
        ("sound", "volume"), ("audio", "volume"), ("awaz", "volume"),
    ):
        _canon = re.sub(rf"\b{_src}\b", _dst, _canon)
    _ctoks = set(re.findall(r"[a-z']+", _canon))

    if not _has_negation and (
        cmd_lower in EXIT_COMMANDS
        or any(p in cmd_lower for p in ("close jarvis", "exit jarvis", "quit jarvis", "quaid jarvis", "quate jarvis", "stop jarvis", "shut down jarvis", "shutdown jarvis"))
    ):
        return {"intent_action": "TERMINATE", "intent_target": "Jarvis", "is_dangerous": True}

    # 0. Instant (<1ms) local fast-path for lone wake-word bleed, date, time, and PC stats
    _stripped = re.sub(r"[^a-z\s]", "", cmd_lower).strip()
    if _stripped in (
        "jarvis", "hey jarvis", "he jarvis", "hi jarvis", "ei jarvis",
        "ok jarvis", "okay jarvis", "yo jarvis", "hello jarvis",
    ):
        return {"intent_action": "NATIVE_INFO", "intent_target": "greeting", "is_dangerous": False}
    if any(p in cmd_lower for p in ("what time", "time right now", "current time", "what's the time", "whats the time")):
        return {"intent_action": "NATIVE_INFO", "intent_target": "time", "is_dangerous": False}
    if any(p in cmd_lower for p in ("what is the day", "what is that day", "what day is it", "what day", "day today", "today's date", "todays date", "today date", "what is the date", "current date")):
        return {"intent_action": "NATIVE_INFO", "intent_target": "date", "is_dangerous": False}
    # Two-slot PC/laptop health check (canonicalized: laptop/computer/machine/desktop/system -> pc)
    if not _has_negation and "pc" in _ctoks and bool(_ctoks & {"state", "status", "health", "stats", "specs", "usage", "cpu", "ram", "memory", "disk", "storage", "battery"}):
        return {"intent_action": "NATIVE_INFO", "intent_target": "pc_stats", "is_dangerous": False}
    if not _has_negation and "volume" in _ctoks and bool(_ctoks & {"what", "what's", "whats", "current", "check", "level"}):
        _mark_volume_context()
        return {"intent_action": "NATIVE_INFO", "intent_target": "get_volume", "is_dangerous": False}

    # 1. Deterministic Fast-Path (Exact macros, volume, and app launches: <1ms latency)
    for key in MACRO_CMDS.keys():
        if key in cmd_lower:
            return {"intent_action": "NATIVE_MACRO", "intent_target": key, "is_dangerous": False}

    if "volume" in cmd_lower:
        # Prefer explicit target ("to 30", "make it 30", "at 30") over delta numbers ("down by 20")
        target_match = re.search(r'(?:to|make\s+it|set\s+it\s+to|at)\s*(\d+)', cmd_lower)
        if target_match:
            _mark_volume_context()
            return {"intent_action": "NATIVE_VOLUME", "intent_target": target_match.group(1), "is_dangerous": False}
        nums = re.findall(r'\d+', cmd_lower)
        if nums:
            _mark_volume_context()
            return {"intent_action": "NATIVE_VOLUME", "intent_target": nums[-1], "is_dangerous": False}

    # Rolling 60s follow-up context for volume ("make it 60", "set it to 55", "change it to 30")
    if _in_volume_context():
        followup_match = re.match(
            r'^(?:ok\s+|okay\s+)?(?:make\s+it|set\s+(?:it\s+)?to|change\s+(?:it\s+)?to|put\s+it\s+at|go\s+to)\s*(\d{1,3})\s*%?$',
            cmd_lower.strip(" .!?"),
        )
        if followup_match:
            _mark_volume_context()
            return {"intent_action": "NATIVE_VOLUME", "intent_target": followup_match.group(1), "is_dangerous": False}

    if cmd_lower.startswith("close ") or cmd_lower.startswith("quit "):
        close_target = re.sub(r'[^a-zA-Z0-9 ]', '', cmd_lower.split(None, 1)[1]).strip()
        # Strip articles Whisper adds ("close the note pad" -> "notepad")
        for art in ("the ", "a ", "an ", "my "):
            if close_target.startswith(art):
                close_target = close_target[len(art):].strip()
        if close_target in ("note pad", "notpad"):
            close_target = "notepad"
        if close_target and close_target not in ("jarvis", "this", "app", "window", "this window", "it", "that"):
            return {"intent_action": "NATIVE_CLOSE", "intent_target": close_target, "is_dangerous": False}
    if any(p in cmd_lower for p in ("close it", "close that")):
        return {"intent_action": "NATIVE_MACRO", "intent_target": "close this window", "is_dangerous": False}

    is_open_cmd = False
    app_name = ""
    if cmd_lower.startswith("open ") or cmd_lower.startswith("launch "):
        is_open_cmd = True
        app_name = cmd_lower.replace("open ", "").replace("launch ", "").strip()
        app_name = re.sub(r'[^a-zA-Z0-9 ]', '', app_name).strip()

    if is_open_cmd and app_name:
        import difflib
        all_apps = list(WEB_APPS.keys()) + list(WIN_APPS.keys()) + list(MACRO_CMDS.keys())
        matches = difflib.get_close_matches(app_name, all_apps, n=1, cutoff=0.55)
        if matches:
            app_name = matches[0]

        if ' in ' in app_name or ' with ' in app_name or '.' in app_name:
            is_open_cmd = False
        else:
            return {"intent_action": "NATIVE_OPEN", "intent_target": app_name, "is_dangerous": False}

    # 1a. Strict opt-in TaskFlow delegation — NEVER runs unless user explicitly specifies 'taskflow'
    from taskflow_bridge import is_explicit_taskflow_request
    is_tf, tf_prompt = is_explicit_taskflow_request(state["command"])
    if is_tf:
        return {"intent_action": "TASKFLOW_EXEC", "intent_target": tf_prompt, "is_dangerous": False}

    # 1b. Coding-task offload to Antigravity CLI (agy.exe) — preserves LLM API tokens & context limits
    coding_prefixes = ("/code ", "code:", "coding:", "agy:")
    coding_keywords = (
        "write a script", "write script", "write code", "write a python", "python script",
        "python code", "build a script", "fix this bug", "fix bug",
        "fix the bug", "debug this", "refactor ", "unit test", "write tests",
        "review code", "code review", "create a function", "implement ",
        "build an app", "create a python", "in python", "in javascript", "in typescript",
        "in rust", "in c#", "patch the", "edit the file",
    )
    if cmd_lower.startswith(coding_prefixes) or any(k in cmd_lower for k in coding_keywords):
        clean_prompt = cmd_lower
        for pfx in coding_prefixes:
            if cmd_lower.startswith(pfx):
                clean_prompt = state["command"][len(pfx):].strip()
                break
        else:
            clean_prompt = state["command"].strip()
        return {"intent_action": "AGY_CODING", "intent_target": clean_prompt, "is_dangerous": False}

    # 2. Semantic Classifier Tier (FastEmbed)
    hardcoded_intents = ["turn up the volume", "mute the sound", "shut down", "open browser", "open terminal"]
    try:
        match, score = _get_fastembed_similarity(cmd_lower, hardcoded_intents)
        if score > 0.85:
            if "volume" in match or "mute" in match:
                return {"intent_action": "NATIVE_VOLUME", "intent_target": "50", "is_dangerous": False}
            elif "browser" in match:
                return {"intent_action": "NATIVE_OPEN", "intent_target": "chrome", "is_dangerous": False}
            elif "shut down" in match or "stop" in match:
                return {"intent_action": "TERMINATE", "is_dangerous": True}
    except Exception as e:
        print("FastEmbed Error:", e)

    cloud_triggers = [
        "look", "screen", "see", "code", "search", "online", "who", "what",
        "where", "when", "why", "how", "price", "tell me", "what is this", "image",
        "choose", "select", "click", "type", "tap", "press", "profile", "account",
        "login", "button", "fill", "enter", "textbox", "input", "form", "field",
        "prompt", "chatbox", "gemini", "box", "first name", "last name", "full name",
        "setup profile", "update profile", "my profile"
    ]
    if state.get("user_image_path") and ("copy" in cmd_lower or "paste" in cmd_lower or "clipboard" in cmd_lower):
        return {"intent_action": "NATIVE_CLIPBOARD", "intent_target": cmd_lower, "is_dangerous": False}

    if state.get("user_image_path") or any(trigger in cmd_lower for trigger in cloud_triggers):
        return {"intent_action": "CLOUD_BRAIN", "is_dangerous": False}

    # Route OS-control phrases to LOCAL_NLP; default casual conversation straight to CLOUD_BRAIN
    local_os_triggers = (
        "open ", "launch ", "start ", "close ", "quit ", "kill ", "terminate ",
        "find ", "locate ", "folder", "file ", "directory", "restart", "reboot",
        "hibernate", "sleep ", "brightness", "mute", "unmute", "wifi", "bluetooth",
        "uninstall", "minimize", "maximize", "window", "task manager",
    )
    if any(trigger in cmd_lower for trigger in local_os_triggers):
        return {"intent_action": "LOCAL_NLP", "is_dangerous": False}

    return {"intent_action": "CLOUD_BRAIN", "is_dangerous": False}


def cloud_safety_check(state: AgentState):
    """
    ARCH-01 — Pre-flight gate between nlp_router and cloud_agent.

    Scans the user command for keywords that indicate a request to invoke
    a dangerous cloud tool (terminal, file write, kill, delete, etc.).
    Sets cloud_is_dangerous=True if found, causing route_after_cloud_safety
    to pause at cloud_requires_approval_node before the cloud engine runs.

    If safe_mode is active, cloud_engine already strips dangerous tools,
    so the gate is skipped.
    """
    if state.get("safe_mode", False):
        return {"cloud_is_dangerous": False, "cloud_requires_approval": False, "dangerous_approved": False}

    cmd_lower = state["command"].lower()
    is_dangerous = any(keyword in cmd_lower for keyword in _CLOUD_DANGEROUS_KEYWORDS)
    if is_dangerous:
        log_security("DANGEROUS_COMMAND_FLAGGED", f"Command '{cmd_lower}' flagged for HITL user confirmation.")
    return {"cloud_is_dangerous": is_dangerous, "cloud_requires_approval": False, "dangerous_approved": False}


def cloud_requires_approval_node(state: AgentState):
    """Mirror of requires_approval_node for the cloud execution path. Exists to be interrupted."""
    return {"cloud_requires_approval": True}


def requires_approval_node(state: AgentState):
    """Exists to be interrupted before dangerous local/native actions."""
    return {"requires_approval": True}


def native_executor(state: AgentState):
    action = state.get("intent_action")
    target = state.get("intent_target")
    response = ""

    if action == "NATIVE_OPEN":
        if target in WEB_APPS:
            import webbrowser
            webbrowser.open(WEB_APPS[target])          # no subprocess needed — no CMD flash
            response = f"[EN] I have opened {target}."
        elif target in WIN_APPS:
            # CREATE_NO_WINDOW suppresses the CMD window that shell=True used to spawn
            subprocess.Popen(
                WIN_APPS[target],
                shell=False,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            response = f"[EN] I have opened {target}."
        else:
            from system_tools import find_and_launch_app
            success = find_and_launch_app(target)
            if success:
                response = f"[EN] I have opened {target}."
            else:
                return {"intent_action": "CLOUD_BRAIN"}

    elif action == "NATIVE_VOLUME":
        vol = max(0, min(100, int(target)))
        vol_ok = False
        actual_vol = None
        try:
            # Fast direct Windows Core Audio control via pycaw (~1ms vs 100 pyautogui keystrokes)
            try:
                import comtypes
                comtypes.CoInitialize()
            except Exception:
                pass
            from pycaw.pycaw import AudioUtilities
            endpoint = AudioUtilities.GetSpeakers().EndpointVolume
            endpoint.SetMute(0, None)
            endpoint.SetMasterVolumeLevelScalar(vol / 100.0, None)
            actual_vol = round(endpoint.GetMasterVolumeLevelScalar() * 100)
            vol_ok = True
        except Exception as pycaw_err:
            print(f"[NATIVE_VOLUME] pycaw fallback ({pycaw_err})")
            try:
                import pyautogui
                pyautogui.FAILSAFE = False
                pyautogui.press('volumemute'); pyautogui.press('volumemute')
                for _ in range(50): pyautogui.press('volumedown')
                for _ in range(vol // 2): pyautogui.press('volumeup')
                vol_ok = True
                actual_vol = vol
            except Exception as e:
                print(f"[NATIVE_VOLUME] Error: {e}")
        if vol_ok:
            response = f"[EN] Volume set to {actual_vol}%."
        else:
            response = f"[EN] I failed to change the volume to {vol}%."

    elif action == "NATIVE_MACRO":
        action_tuple = MACRO_CMDS[target]
        try:
            import pyautogui
            pyautogui.FAILSAFE = False
            if action_tuple[0] == "hotkey":
                pyautogui.hotkey(*action_tuple[1])
            elif action_tuple[0] == "press":
                pyautogui.press(action_tuple[1][0])
        except Exception as e:
            print(f"[NATIVE_MACRO] Error: {e}")
        response = f"[EN] Executed shortcut for {target}."

    elif action == "NATIVE_CLOSE":
        close_map = {
            "notepad": "notepad.exe",
            "chrome": "chrome.exe",
            "google chrome": "chrome.exe",
            "edge": "msedge.exe",
            "calculator": "CalculatorApp.exe",
            "calc": "CalculatorApp.exe",
            "paint": "mspaint.exe",
            "vs code": "Code.exe",
            "vscode": "Code.exe",
            "spotify": "Spotify.exe",
            "task manager": "Taskmgr.exe",
            "word": "WINWORD.EXE",
            "excel": "EXCEL.EXE",
            "powerpoint": "POWERPNT.EXE",
            "cmd": "cmd.exe",
            "terminal": "WindowsTerminal.exe",
        }
        exe_name = close_map.get(target.lower(), f"{target.replace(' ', '')}.exe")
        try:
            res = subprocess.run(
                ["taskkill", "/IM", exe_name, "/F"],
                shell=False,
                capture_output=True,
                text=True,
                timeout=5,
            )
            if res.returncode == 0:
                response = f"[EN] Closed {target}."
            else:
                response = f"[EN] {target} is not currently running."
        except Exception as e:
            response = f"[EN] Could not close {target}: {e}"

    elif action == "NATIVE_INFO":
        from datetime import datetime
        if target == "greeting":
            response = "[EN] Yes, I'm listening!"
        elif target == "time":
            now = datetime.now()
            response = f"[EN] It is {now.strftime('%I:%M %p')} on {now.strftime('%A, %B %d, %Y')}."
        elif target == "date":
            now = datetime.now()
            response = f"[EN] Today is {now.strftime('%A, %B %d, %Y')}."
        elif target == "get_volume":
            try:
                from pycaw.pycaw import AudioUtilities
                vol = int(round(AudioUtilities.GetSpeakers().EndpointVolume.GetMasterVolumeLevelScalar() * 100))
                response = f"[EN] Current volume is {vol}%."
            except Exception as e:
                response = f"[EN] Could not read volume: {e}"
        elif target == "pc_stats":
            try:
                import psutil
                cpu = psutil.cpu_percent(interval=0.1)
                mem = psutil.virtual_memory()
                disk = psutil.disk_usage(os.path.splitdrive(os.getcwd())[0] + os.sep)
                response = (
                    f"[EN] PC status: CPU {cpu:.1f}%, RAM {mem.percent:.1f}% "
                    f"({mem.used/(1024**3):.1f}/{mem.total/(1024**3):.1f} GB), "
                    f"Disk free {disk.free/(1024**3):.1f} GB."
                )
            except Exception as e:
                response = f"[EN] Could not read PC stats: {e}"
        else:
            response = "[EN] I'm ready."

    elif action == "TASKFLOW_EXEC":
        import json
        from taskflow_bridge import compile_remote, abort_remote, get_status
        tf_cmd = (target or "").strip()
        if not tf_cmd or tf_cmd.lower() == "status":
            res = get_status()
            response = json.dumps(res, indent=2) if res.get("ok", True) and not res.get("error") else res.get("error", str(res))
        elif tf_cmd.lower() == "abort":
            res = abort_remote()
            response = res.get("error") or f"[EN] TaskFlow abort sent: {res}"
        else:
            mode = "Staging" if state.get("safe_mode", False) else "Staging"
            res = compile_remote(tf_cmd, mode=mode)
            if res.get("offline") or res.get("error"):
                response = f"[EN] {res.get('error')}"
            else:
                steps = res.get("steps") or []
                response = (
                    f"[EN] TaskFlow compiled {len(steps)} step(s) in {res.get('mode', mode)} mode "
                    f"(plan_id={res.get('planId', 'n/a')}). Use 'jarvis taskflow' to review & execute."
                )

    elif action == "AGY_CODING":
        import shutil
        agy_path = shutil.which("agy") or os.path.join(
            os.environ.get("LOCALAPPDATA", ""), "agy", "bin", "agy.exe"
        )
        if not os.path.exists(agy_path):
            response = "[EN] Antigravity CLI (agy.exe) was not found. Falling back is disabled to save your API tokens."
        else:
            mode = "plan" if state.get("safe_mode", False) else "accept-edits"
            try:
                from win32_job import run_in_job
                rc, stdout, stderr, timed_out = run_in_job(
                    [agy_path, "-p", target, "--mode", mode, "--output-format", "text"],
                    timeout_sec=300,
                    max_ram_mb=1536,
                )
                if timed_out:
                    response = "[EN] Antigravity CLI timed out after 5 minutes (job tree terminated)."
                else:
                    out = (stdout or stderr or "").strip()
                    response = out if out else f"[EN] Antigravity CLI finished (exit {rc})."
            except Exception as e:
                response = f"[EN] Antigravity CLI error: {e}"

    elif action == "TERMINATE":
        response = "Shutting down Jarvis. Goodbye sir."
        def kill():
            import time; time.sleep(2)
            import signal; os.kill(os.getpid(), signal.SIGTERM)
        threading.Thread(target=kill).start()

    return {"final_response": response, "requires_approval": False}


def cloud_agent(state: AgentState):
    cmd = state["command"]
    cmd_lower = cmd.lower().strip()
    img_path = state.get('user_image_path')
    img = None
    if img_path and os.path.exists(img_path):
        with open(img_path, 'rb') as f:
            img = f.read()
    safe_mode = state.get("safe_mode", False)

    # De-conflict web search: Commands asking to type, write, or enter text on the PC
    # should NOT trigger an external DuckDuckGo research query just because they mention "search".
    is_typing_action = (
        any(cmd_lower.startswith(prefix) for prefix in ["type", "write", "enter", "input", "paste", "fill"])
        or "in search" in cmd_lower or "into search" in cmd_lower or "fill" in cmd_lower
        or "form" in cmd_lower or "profile" in cmd_lower
    )

    search_triggers = ["price", "rank", "news", "weather", "search", "find", "top",
                       "look up", "online", "today", "current"]
    use_search = (not is_typing_action) and any(trigger in cmd_lower for trigger in search_triggers)

    # P4/PERF-SCR: Capture screen for visual queries AND for UI actions (choose, click, type, select)
    screen_triggers = [
        "screen", "look", "see", "what is on", "what's on", "show me",
        "read this", "analyse", "analyze", "image", "photo", "webcam",
        "my desktop", "current window", "what does this",
        "choose", "select", "click", "type", "tap", "profile", "account",
        "button", "login", "fill", "enter", "form", "textbox", "input", "field",
        "prompt", "chatbox", "gemini", "box", "first name", "last name", "full name",
        "setup profile", "update profile", "my profile"
    ]
    needs_screen = bool(img) or any(t in cmd_lower for t in screen_triggers)

    full_text = ""
    try:
        # dangerous_approved is True only when the user explicitly approved it via HITL
        # This flag is forwarded to cloud_engine to allow dangerous tool calls.
        dangerous_approved = bool(state.get("dangerous_approved", False) or state.get("cloud_is_dangerous", False))
        effective_cmd = cmd
        try:
            from jarvis_knowledge import get_self_knowledge_context
            kb_block = get_self_knowledge_context(cmd)
            if kb_block:
                effective_cmd = cmd + kb_block
        except Exception:
            pass
        for chunk in cloud_engine.process_multimodal(effective_cmd, use_search=use_search,
                                                     include_screen=needs_screen,
                                                     user_image=img, stream=True,
                                                     safe_mode=safe_mode,
                                                     dangerous_approved=dangerous_approved):
            if "I am sorry, we have hit our cloud rate limit" in chunk:
                raise Exception("Cloud Rate Limit Hit")
            full_text += chunk

        if "I am sorry, we have hit our cloud rate limit" in full_text:
            raise Exception("Cloud Rate Limit Hit")
    except Exception as e:
        print("Cloud failed, falling back to Local Engine for answer...")
        intent = local_engine.parse_intent(cmd)
        if intent.action == "CONVERSATION":
            full_text = intent.target
        else:
            full_text = "[EN] I could not execute this because the Cloud API is rate limited, and my local model could not parse it."

    return {
        "final_response": full_text,
        "dangerous_approved": False,
        "cloud_is_dangerous": False,
        "cloud_requires_approval": False
    }


def local_agent(state: AgentState):
    cmd = state["command"]
    intent = local_engine.parse_intent(cmd)

    if "offline" in intent.target.lower():
        # P4/PERF-SCR: same conditional screen logic as cloud_agent
        _screen_triggers = ["screen", "look", "see", "what is on", "what's on", "show me",
                            "read this", "analyse", "analyze", "image", "photo",
                            "choose", "select", "click", "type", "tap", "profile", "account",
                            "button", "login", "fill", "enter", "form", "textbox", "input", "field",
                            "prompt", "chatbox", "gemini", "box", "first name", "last name", "full name",
                            "setup profile", "update profile", "my profile"]
        needs_screen = any(t in cmd.lower() for t in _screen_triggers)
        full_text = ""
        for chunk in cloud_engine.process_multimodal(cmd, use_search=False,
                                                     include_screen=needs_screen,
                                                     stream=True, safe_mode=state.get("safe_mode", False)):
            full_text += chunk
        return {"final_response": full_text}

    action = intent.action
    target = intent.target

    if action == "TERMINATE":
        return {"intent_action": "TERMINATE", "is_dangerous": True}
    elif action == "CONVERSATION":
        return {"final_response": target}
    elif action == "LAUNCH_APP":
        return {"intent_action": "NATIVE_OPEN", "intent_target": target}
    elif action == "FIND_FILE":
        from system_tools import find_file
        path = find_file(target)
        if path != "File not found.":
            import subprocess
            subprocess.Popen(f'explorer /select,"{path}"')
            return {"final_response": "I found the file."}
        else:
            return {"final_response": "I could not find that file."}
    elif action == "OS_COMMAND":
        return {"intent_action": "OS_COMMAND", "intent_target": target, "is_dangerous": False}

    return {"final_response": "Command completed."}

# ---------------------------------------------------------------------------
# Routing functions
# ---------------------------------------------------------------------------

def route_after_nlp(state: AgentState):
    if state.get("is_dangerous"):
        return "requires_approval_node"

    action = state.get("intent_action")
    if action in ["NATIVE_OPEN", "NATIVE_CLOSE", "NATIVE_VOLUME", "NATIVE_MACRO", "NATIVE_INFO", "AGY_CODING", "TASKFLOW_EXEC"]:
        return "native_executor"
    elif action == "CLOUD_BRAIN":
        return "cloud_safety_check"    # ARCH-01: all cloud commands pass through safety gate
    elif action == "LOCAL_NLP":
        return "local_agent"
    return END


def route_after_cloud_safety(state: AgentState):
    """ARCH-01: Pause for approval if dangerous keyword found; else go straight to cloud_agent."""
    if state.get("cloud_is_dangerous"):
        return "cloud_requires_approval_node"
    return "cloud_agent"


def route_after_native(state: AgentState):
    if state.get("intent_action") == "CLOUD_BRAIN":
        return "cloud_safety_check"
    return END


def route_after_local(state: AgentState):
    action = state.get("intent_action")
    if action in ["NATIVE_OPEN", "OS_COMMAND", "TERMINATE"]:
        if state.get("is_dangerous") or action == "OS_COMMAND":
            return "requires_approval_node"
        return "native_executor"
    return END

# ---------------------------------------------------------------------------
# Graph assembly
# ---------------------------------------------------------------------------

workflow = StateGraph(AgentState)

# Register all nodes
workflow.add_node("nlp_router",                   nlp_router)
workflow.add_node("cloud_safety_check",           cloud_safety_check)           # ARCH-01
workflow.add_node("cloud_requires_approval_node", cloud_requires_approval_node) # ARCH-01
workflow.add_node("requires_approval_node",       requires_approval_node)
workflow.add_node("native_executor",              native_executor)
if RetryPolicy:
    workflow.add_node("cloud_agent",                  cloud_agent, retry=RetryPolicy(max_attempts=3, initial_interval=1))
else:
    workflow.add_node("cloud_agent",                  cloud_agent)
workflow.add_node("local_agent",                  local_agent)

# Wire edges
workflow.add_edge(START, "nlp_router")
workflow.add_conditional_edges("nlp_router",            route_after_nlp)
workflow.add_conditional_edges("cloud_safety_check",    route_after_cloud_safety)   # ARCH-01
workflow.add_edge("cloud_requires_approval_node",       "cloud_agent")              # ARCH-01: on resume → cloud_agent
workflow.add_edge("requires_approval_node",             "native_executor")
workflow.add_conditional_edges("native_executor",       route_after_native)
workflow.add_edge("cloud_agent",                        END)
workflow.add_conditional_edges("local_agent",           route_after_local)

# Compile — interrupt BEFORE both approval gate nodes (local path + cloud path)
if _USE_SQLITE_SAVER:
    import sqlite3 as _sqlite3
    import atexit as _atexit
    _db_path = os.path.join(os.path.dirname(__file__), "jarvis_checkpoints.db")
    _ckpt_conn = _sqlite3.connect(_db_path, check_same_thread=False)
    _atexit.register(_ckpt_conn.close)
    memory = SqliteSaver(_ckpt_conn)   # P5/LEAK-03: off-heap checkpoints (v3+ compatible)
    try:
        # Retention policy: keep only the latest 200 checkpoints so jarvis_checkpoints.db stays bounded
        _ckpt_conn.execute(
            "DELETE FROM checkpoints WHERE rowid NOT IN ("
            "  SELECT rowid FROM checkpoints ORDER BY rowid DESC LIMIT 200"
            ")"
        )
        _ckpt_conn.commit()
    except Exception:
        pass
    print("[SYSTEM] LangGraph using SqliteSaver — checkpoints stored in jarvis_checkpoints.db (retention: last 200)")
else:
    memory = MemorySaver()
    print("[SYSTEM] LangGraph using MemorySaver (SqliteSaver not available in this version)")

jarvis_graph = workflow.compile(
    checkpointer=memory,
    interrupt_before=["requires_approval_node", "cloud_requires_approval_node"]  # ARCH-01
)
