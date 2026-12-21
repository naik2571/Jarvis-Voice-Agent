"""
taskflow_bridge.py — Strict Opt-In HTTP Client for Axiom TaskFlow Daemon (127.0.0.1:7410)

CRITICAL RULE:
  Jarvis MUST NEVER call this bridge unless the user explicitly specifies 'taskflow'
  (e.g. 'jarvis taskflow "..."', '/taskflow ...', 'use taskflow to ...').
  Zero extra dependencies (stdlib urllib only), zero idle RAM overhead.
"""
import json
import os
import urllib.error
import urllib.request
from typing import Any, Optional

DEFAULT_TASKFLOW_URL = "http://127.0.0.1:7410"


def _base_url() -> str:
    return (os.environ.get("TASKFLOW_URL") or DEFAULT_TASKFLOW_URL).rstrip("/")


def _request(method: str, path: str, payload: Optional[dict[str, Any]] = None, timeout: float = 8.0) -> dict[str, Any]:
    url = f"{_base_url()}{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw.strip() else {"ok": True}
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace") if e.fp else ""
        return {"ok": False, "error": f"HTTP {e.code}: {body[:200]}"}
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return {
            "ok": False,
            "offline": True,
            "error": f"TaskFlow daemon offline at {_base_url()} ({e}). Start TaskFlow_Manager.bat to enable it.",
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


def is_explicit_taskflow_request(text: str) -> tuple[bool, str]:
    """
    Strictly detect explicit user requests for TaskFlow.
    Returns (True, stripped_prompt) ONLY when user explicitly mentions TaskFlow.
    """
    s = (text or "").strip()
    low = s.lower()
    prefixes = (
        "/taskflow ",
        "taskflow:",
        "taskflow ",
        "use taskflow to ",
        "run with taskflow ",
        "with taskflow ",
        "ask taskflow to ",
    )
    for pfx in prefixes:
        if low.startswith(pfx):
            return True, s[len(pfx):].strip()
    if low in ("taskflow", "/taskflow"):
        return True, ""
    return False, s


def get_status() -> dict[str, Any]:
    return _request("GET", "/api/v1/plans/recent", timeout=3.0)


def get_catalog() -> dict[str, Any]:
    return _request("GET", "/api/v1/catalog", timeout=4.0)


def compile_remote(prompt: str, mode: str = "Staging", global_ram_floor_mb: int = 1024) -> dict[str, Any]:
    return _request(
        "POST",
        "/api/v1/plans/compile",
        {"prompt": prompt, "mode": mode, "globalRamFloorMb": global_ram_floor_mb},
        timeout=10.0,
    )


def execute_remote(plan: dict[str, Any]) -> dict[str, Any]:
    return _request("POST", "/api/v1/plans/execute", plan, timeout=30.0)


def abort_remote() -> dict[str, Any]:
    return _request("POST", "/api/v1/abort", {}, timeout=5.0)
