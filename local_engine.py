import json
import os
import shutil
import subprocess
import threading
import time
import urllib.request
import ollama
from pydantic import BaseModel
from system_tools import get_installed_apps
from logger_service import log_activity

def ensure_ollama_running(timeout_seconds: float = 3.0) -> bool:
    """
    Checks if Ollama is responding on localhost:11434.
    If not, silently launches 'ollama serve' in the background as a detached process.
    Works only when needed; Ollama automatically unloads models when idle.
    """
    # 1. Quick probe to see if already running
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=0.8) as resp:
            if resp.status == 200:
                return True
    except Exception:
        pass

    # 2. Locate ollama executable
    ollama_path = shutil.which("ollama")
    if not ollama_path:
        user_p = os.environ.get("USERPROFILE", "")
        cand = os.path.join(user_p, "AppData", "Local", "Programs", "Ollama", "ollama.exe")
        if os.path.exists(cand):
            ollama_path = cand

    if not ollama_path:
        return False

    # 3. Spawn detached background process
    try:
        CREATE_NO_WINDOW = 0x08000000
        subprocess.Popen(
            [ollama_path, "serve"],
            shell=False,
            creationflags=CREATE_NO_WINDOW,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        # Wait up to timeout_seconds for port to bind
        start_time = time.time()
        while time.time() - start_time < timeout_seconds:
            time.sleep(0.4)
            try:
                with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=0.8) as resp:
                    if resp.status == 200:
                        log_activity("SYSTEM", "Ollama background service successfully auto-started.")
                        return True
            except Exception:
                pass
    except Exception as e:
        log_activity("SYSTEM", f"Could not auto-start Ollama: {e}", level="WARNING")

    return False

class OSCommandIntent(BaseModel):
    action: str
    target: str

class LocalEngine:
    def __init__(self):
        print("Initializing Ollama Local Engine...")
        self.model_name = os.environ.get("OLLAMA_MODEL", "llama3.2:1b")
        # Pre-cache installed apps so we don't scan registry on every request
        self.installed_apps = get_installed_apps()
        # Auto-activate Ollama in background thread at boot if needed
        threading.Thread(target=ensure_ollama_running, daemon=True).start()
        
    def parse_intent(self, command: str) -> OSCommandIntent:
        system_prompt = f"""You are Jarvis, a Windows OS control assistant. 
You accept commands in English, Hindi, and Hinglish, but YOU MUST ALWAYS map the action to strict English JSON.

Available installed apps on this PC: {self.installed_apps[:2000]}... (truncated)

ALLOWED ACTIONS:
- LAUNCH_APP (target: name of the app or exe)
- OS_COMMAND (target: exact windows cmd command)
- FIND_FILE (target: name of the file)
- TERMINATE (target: "SAFE" - use this if the user says "stop jarvis" or "goodbye")
- CONVERSATION (target: your spoken response back to the user)
"""
        
        try:
            client = ollama.Client(timeout=60.0)
            response = client.chat(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": command}
                ],
                format=OSCommandIntent.model_json_schema(),
                options={"temperature": 0.0, "num_predict": 120}
            )
            data = json.loads(response['message']['content'])
            log_activity("LOCAL_ENGINE", f"Ollama parsed command '{command}' -> action={data.get('action')}, target={data.get('target')}")
            return OSCommandIntent(**data)
        except Exception as e:
            log_activity("LOCAL_ENGINE", f"Ollama offline/busy ({e}). Delegating to Cloud Brain.", level="WARNING")
            print(f"[Local Engine] Ollama offline or busy ({e}). Seamlessly falling back to Cloud Brain...")
            return OSCommandIntent(action="CONVERSATION", target="My local operating system control engine is currently offline. I can only answer cloud-based queries right now.")


