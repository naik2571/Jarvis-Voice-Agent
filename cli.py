"""
cli.py — Unified Control Hub & Terminal Interface for Jarvis AI OS

Usage:
  jarvis                              Interactive REPL
  jarvis "open notepad"               Single command via ExecutionBridge
  jarvis --image shot.png "read this" Vision query from local image
  jarvis --json "volume 50"           Structured JSON output for scripting
  jarvis --stream "explain quantum"   Token-by-token streaming output
  jarvis --safe                       Block dangerous tools unconditionally
  jarvis --thread work                Named persistent SqliteSaver session
  jarvis web                          Start local FastAPI web app (127.0.0.1:1407)
  jarvis mobile                       Start full remote/mobile server (graph_main.py)
  jarvis voice [--once] [--speak] [--wake]  Start local PC mic (VAD + openwakeword)
  jarvis code "<prompt>"              Offload coding task to Antigravity CLI (agy.exe)
  jarvis plan "<prompt>"              Preview safe JSON TaskPlan without executing
  jarvis taskflow "<prompt>"          Opt-in: compile/run via TaskFlow daemon (port 7410)
  jarvis setup                        Launch setup_wizard.py
  jarvis status                       Show RAM, model config, DB, and bridge state
  jarvis logs [n]                     Show last n activity log entries
  jarvis bridge [cancel]              Inspect or cancel ExecutionBridge tasks
  jarvis clean                        Clean stale media/ temp files
"""
import argparse
import contextlib
import glob
import io
import json
import os
import subprocess
import sys
import time
from typing import Optional

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from execution_bridge import get_bridge

JARVIS_DIR = os.path.dirname(os.path.abspath(__file__))

# Load .env before importing heavy core modules
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(JARVIS_DIR, ".env"))
except ImportError:
    pass

# Short CLI aliases for speed
ALIASES = {
    "ss": "take a screenshot",
    "shot": "take a screenshot",
    "lock": "lock pc",
    "desktop": "go to desktop",
    "ls-logs": "/logs 20",
}


def _expand_alias(cmd: str) -> str:
    stripped = cmd.strip()
    low = stripped.lower()
    if low in ALIASES:
        return ALIASES[low]
    if low.startswith("vol "):
        num = stripped.split(None, 1)[1].strip()
        if num.isdigit():
            return f"set volume to {num}"
    return stripped


def _print_help():
    print(
        "\nJarvis CLI — Commands & Subcommands:\n"
        "  jarvis                         Interactive REPL\n"
        "  jarvis \"<cmd>\"                 Run a single command\n"
        "  jarvis web [--port 1407]       Start local FastAPI web app\n"
        "  jarvis mobile                  Start remote/mobile server (IP monitor + ngrok)\n"
        "  jarvis voice [--once] [--speak] [--wake]  PC mic VAD + openwakeword (15s window)\n"
        "  jarvis code \"<prompt>\"         Offload coding task to Antigravity CLI (0 API tokens)\n"
        "  jarvis plan \"<prompt>\"         Preview safe JSON TaskPlan (no execution)\n"
        "  jarvis taskflow \"<prompt>\"     Opt-in: TaskFlow daemon (status | abort | prompt)\n"
        "  jarvis setup                   Run setup wizard\n"
        "  jarvis docs [--open]           Print documentation & manual links (or open in browser)\n"
        "  jarvis --version               Show installed Jarvis AI OS version\n"
        "  jarvis status                  Show RAM, DB, provider, and bridge state\n"
        "  jarvis logs [n]                Show last n log lines (default 15)\n"
        "  jarvis bridge [cancel]         Show or cancel ExecutionBridge tasks\n"
        "  jarvis clean                   Remove stale files from media/\n"
        "\nFlags:\n"
        "  --image <path>   Attach an image file for vision queries\n"
        "  --json           Print structured JSON response\n"
        "  --stream         Stream graph output events live\n"
        "  --safe           Enable safe mode (blocks dangerous tools)\n"
        "  --thread <id>    Persistent SqliteSaver session ID (default: cli_default)\n"
        "  --concurrent     Run on opt-in parallel bridge lane (read-only tasks)\n"
        "\nREPL Shortcuts:\n"
        "  /help /status /bridge /logs [n] /safe on|off /clean /clear /quit\n"
        "  Aliases: vol <0-100>, ss, shot, lock, desktop, ls-logs\n"
    )


DOCS_URL = "https://github.com/naik2571/Jarvis-Voice-Agent#readme"
MANUAL_URLS = [
    ("User Manual", "https://github.com/naik2571/Jarvis-Voice-Agent/blob/main/Jarvis_User_Manual.pdf"),
    ("Installation Guide", "https://github.com/naik2571/Jarvis-Voice-Agent/blob/main/docs/Jarvis_Installation_Guide.pdf"),
    ("Commands Cheat Sheet", "https://github.com/naik2571/Jarvis-Voice-Agent/blob/main/docs/Jarvis_Commands_Cheat_Sheet.pdf"),
    ("Project Overview", "https://github.com/naik2571/Jarvis-Voice-Agent/blob/main/docs/Jarvis_Project_Overview.pdf"),
    ("Codebase Statistics", "https://github.com/naik2571/Jarvis-Voice-Agent/blob/main/docs/Jarvis_Codebase_Statistics.pdf"),
    ("Test Run 2 Report", "https://github.com/naik2571/Jarvis-Voice-Agent/blob/main/docs/Jarvis_Test_Run_2.pdf"),
    ("Test Run 3 Report", "https://github.com/naik2571/Jarvis-Voice-Agent/blob/main/docs/Jarvis_Test_Run_3.pdf"),
]


def docs():
    """Print Jarvis AI OS documentation and manual links (pass --open to launch in browser)."""
    import webbrowser
    print("\nJarvis AI OS — Documentation & Manuals:")
    print(f"  Docs Home:     {DOCS_URL}")
    print("  PyPI Page:     https://pypi.org/project/jarvis-ai-os/")
    for title, url in MANUAL_URLS:
        print(f"  {title:<22} {url}")
    print()
    if "--open" in sys.argv[1:]:
        webbrowser.open(DOCS_URL)


def _clean_media() -> int:
    media_dir = os.path.join(JARVIS_DIR, "media")
    if not os.path.isdir(media_dir):
        return 0
    removed = 0
    for pat in ("*.mp3", "*.wav", "*.png", "*.jpg", "*.jpeg"):
        for f in glob.glob(os.path.join(media_dir, pat)):
            try:
                os.remove(f)
                removed += 1
            except OSError:
                pass
    return removed


def _get_status(thread_id: str, safe_mode: bool, as_json: bool = False):
    ram_mb = None
    try:
        import psutil
        ram_mb = round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 2)
    except Exception:
        pass
    ckpt_path = os.path.join(JARVIS_DIR, "jarvis_checkpoints.db")
    mem_path = os.path.join(JARVIS_DIR, "memory.db")
    data = {
        "thread_id": thread_id,
        "safe_mode": safe_mode,
        "ram_mb": ram_mb,
        "primary_provider": os.environ.get("PRIMARY_PROVIDER", "auto (model_config.yaml)"),
        "ollama_model": os.environ.get("OLLAMA_MODEL", "llama3.2:1b"),
        "checkpoints_db_exists": os.path.exists(ckpt_path),
        "memory_db_exists": os.path.exists(mem_path),
        "bridge": get_bridge().status(),
    }
    if as_json:
        print(json.dumps(data, indent=2))
    else:
        print(
            f"[STATUS] thread={data['thread_id']} | safe_mode={data['safe_mode']} | "
            f"ram={data['ram_mb']} MB | provider={data['primary_provider']} | "
            f"ollama={data['ollama_model']} | checkpoints_db={data['checkpoints_db_exists']}"
        )


def _show_bridge(action: Optional[str] = None, as_json: bool = False):
    bridge = get_bridge()
    if action == "cancel":
        res = bridge.cancel_active()
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            print(f"[BRIDGE] Cancelled queued={res['cancelled_queued']}, signalled_active={res['signalled_active']}")
        return
    st = bridge.status()
    if as_json:
        print(json.dumps(st, indent=2))
    else:
        active = st["active_exclusive"]["name"] if st["active_exclusive"] else "idle"
        print(
            f"[BRIDGE] exclusive={active} | queued={len(st['queued_exclusive'])} | "
            f"parallel={len(st['active_parallel'])} | cancelled={st['cancelled']}"
        )


def _run_command(
    jarvis_graph,
    command: str,
    thread_id: str,
    safe_mode: bool,
    image_path: Optional[str] = None,
    as_json: bool = False,
    stream: bool = False,
    concurrent: bool = False,
):
    bridge = get_bridge()
    bridge.clear_cancel()
    config = {"configurable": {"thread_id": thread_id}}
    inputs = {
        "command": command,
        "user_image_path": os.path.abspath(image_path) if image_path else None,
        "safe_mode": safe_mode,
    }
    lane = "parallel" if concurrent else "exclusive"

    def _exec():
        t0 = time.perf_counter()
        response_text = ""
        if stream and not as_json:
            for event in jarvis_graph.stream(inputs, config, stream_mode="updates"):
                for node_name, payload in event.items():
                    if isinstance(payload, dict) and payload.get("final_response"):
                        chunk = payload["final_response"]
                        response_text += chunk
                        print(f"[{node_name}] {chunk}")
        else:
            result = jarvis_graph.invoke(inputs, config)
            response_text = (result or {}).get("final_response", "")

        state = jarvis_graph.get_state(config)
        next_nodes = list(state.next or [])
        paused_local = "requires_approval_node" in next_nodes
        paused_cloud = "cloud_requires_approval_node" in next_nodes
        approval_required = paused_local or paused_cloud

        if approval_required and not as_json:
            gate = "CLOUD" if paused_cloud else "LOCAL"
            action = state.values.get("intent_action") or "ACTION"
            # Always display the actual current command on CLOUD approvals (never a stale intent_target)
            target = (state.values.get("command") or "") if paused_cloud else (state.values.get("intent_target") or state.values.get("command") or "")
            print(f"\n[APPROVAL REQUIRED - {gate}]")
            print(f"  Action : {action}")
            if target:
                print(f"  Target : {target}")
            ans = input("  Approve? [y/N]: ").strip().lower()
            if ans in ("y", "yes"):
                update = (
                    {"cloud_requires_approval": False, "dangerous_approved": True}
                    if paused_cloud
                    else {"requires_approval": False, "dangerous_approved": True}
                )
                jarvis_graph.update_state(config, update)
                res2 = jarvis_graph.invoke(None, config)
                response_text = (res2 or {}).get("final_response", "")
                approval_required = False
            else:
                response_text = "Action cancelled."
                approval_required = False

        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
        return response_text, elapsed_ms, approval_required

    response_text, elapsed_ms, approval_required = bridge.run(
        _exec,
        name=f"cli:{command[:40]}",
        concurrent=concurrent,
    )

    if as_json:
        print(
            json.dumps(
                {
                    "command": command,
                    "response": response_text,
                    "elapsed_ms": elapsed_ms,
                    "thread_id": thread_id,
                    "lane": lane,
                    "safe_mode": safe_mode,
                    "approval_required": approval_required,
                },
                indent=2,
            )
        )
    else:
        if not stream and response_text:
            print(f"Jarvis: {response_text}")
        print(f"  ({elapsed_ms:.0f} ms | lane={lane})\n")
    return response_text


def _launch_web(port: int = 1407, host: str = "127.0.0.1"):
    print(f"Starting Jarvis local web app at http://{host}:{port} ...")
    import uvicorn
    from graph_server import app
    uvicorn.run(app, host=host, port=port)


def _launch_mobile():
    script = os.path.join(JARVIS_DIR, "graph_main.py")
    print("Starting Jarvis mobile/remote server (LAN + ngrok HTTPS tunnel)...")
    subprocess.run([sys.executable, script], cwd=JARVIS_DIR)


def _launch_setup():
    script = os.path.join(JARVIS_DIR, "setup_wizard.py")
    subprocess.run([sys.executable, script], cwd=JARVIS_DIR)


def main():
    # Normalize args: support subcommands OR direct command strings
    parser = argparse.ArgumentParser(prog="jarvis", description="Jarvis AI OS — Unified CLI")
    parser.add_argument("args", nargs="*", help="Subcommand (web|mobile|setup|status|logs|bridge|clean) or command text")
    parser.add_argument("--image", default=None, help="Attach a local image file for vision queries")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Output structured JSON")
    parser.add_argument("--stream", action="store_true", help="Stream output live")
    parser.add_argument("--safe", action="store_true", help="Enable safe mode (block dangerous tools)")
    parser.add_argument("--thread", default="cli_default", help="Persistent SqliteSaver thread ID")
    parser.add_argument("--version", action="version", version="jarvis-ai-os 2.0.4")
    parser.add_argument("--concurrent", action="store_true", help="Run on opt-in parallel bridge lane")
    parser.add_argument("--once", action="store_true", help="Capture a single utterance in 'jarvis voice'")
    parser.add_argument("--speak", action="store_true", help="Speak replies aloud in 'jarvis voice'")
    parser.add_argument("--wake", action="store_true", help="Require 'Hey Jarvis' wake word (openwakeword + 15s window)")
    parser.add_argument("--port", type=int, default=1407, help="Port for 'jarvis web'")
    parser.add_argument("--host", default="127.0.0.1", help="Host for 'jarvis web'")
    ns = parser.parse_args()

    # Fast-path lightweight subcommands (do NOT load LangGraph/LLM!)
    if ns.args:
        sub = ns.args[0].lower()
        rest = ns.args[1:]
        if sub in ("help", "/help"):
            _print_help()
            return
        if sub == "web":
            _launch_web(port=ns.port, host=ns.host)
            return
        if sub == "mobile":
            _launch_mobile()
            return
        if sub == "taskflow":
            from taskflow_bridge import abort_remote, compile_remote, execute_remote, get_status
            arg_str = " ".join(rest).strip()
            if not arg_str or arg_str.lower() == "status":
                print(json.dumps(get_status(), indent=2))
                return
            if arg_str.lower() == "abort":
                print(json.dumps(abort_remote(), indent=2))
                return
            mode = "Staging" if ns.safe else "Autopilot"
            compiled = compile_remote(arg_str, mode=mode)
            if compiled.get("error"):
                print(f"[TASKFLOW] {compiled['error']}")
                return
            print(json.dumps(compiled, indent=2))
            if ns.as_json:
                return
            ans = input("Execute this TaskFlow plan now? [y/N]: ").strip().lower()
            if ans in ("y", "yes"):
                print(json.dumps(execute_remote(compiled), indent=2))
            else:
                print("[TASKFLOW] Cancelled.")
            return
        if sub == "plan":
            from plan_compiler import compile_plan
            prompt = " ".join(rest).strip()
            mode = "Staging" if ns.safe else "Autopilot"
            plan = compile_plan(prompt, mode=mode)
            print(plan.model_dump_json(indent=2))
            return
        if sub == "code":
            import shutil
            agy_path = shutil.which("agy") or os.path.join(
                os.environ.get("LOCALAPPDATA", ""), "agy", "bin", "agy.exe"
            )
            prompt = " ".join(rest).strip()
            if not prompt:
                print("Usage: jarvis code \"<coding task>\"")
                return
            if not os.path.exists(agy_path):
                print("[ERROR] Antigravity CLI (agy.exe) not found.")
                return
            mode = "plan" if ns.safe else "accept-edits"
            print(f"[AGY] Delegating coding task (mode={mode}, 0 API tokens used)...")
            subprocess.run([agy_path, "-p", prompt, "--mode", mode], shell=False)
            return
        if sub == "voice":
            from voice_input import listen_loop
            listen_loop(once=ns.once, safe_mode=ns.safe, thread_id=ns.thread, speak=ns.speak, wake=ns.wake)
            return
        if sub == "setup":
            _launch_setup()
            return
        if sub == "status":
            _get_status(ns.thread, ns.safe, as_json=ns.as_json)
            return
        if sub == "bridge":
            _show_bridge(rest[0].lower() if rest else None, as_json=ns.as_json)
            return
        if sub == "clean":
            n = _clean_media()
            if ns.as_json:
                print(json.dumps({"removed_files": n}))
            else:
                print(f"[CLEAN] Removed {n} stale file(s) from media/.")
            return
        if sub == "logs":
            from logger_service import get_recent_logs
            count = int(rest[0]) if rest and rest[0].isdigit() else 15
            lines = get_recent_logs(max_lines=count)
            if ns.as_json:
                print(json.dumps({"count": len(lines), "logs": lines}, indent=2))
            else:
                for line in lines:
                    print(line)
            return

    # Load Jarvis LangGraph core only when executing AI/OS commands
    if not ns.as_json:
        print("Loading Jarvis core (CLI mode — no web server/TTS overhead)...")
    t0 = time.perf_counter()
    if ns.as_json:
        # Suppress module-import banners so stdout remains pure, parseable JSON
        with contextlib.redirect_stdout(io.StringIO()):
            from graph_orchestrator import jarvis_graph
            from logger_service import get_recent_logs
    else:
        from graph_orchestrator import jarvis_graph
        from logger_service import get_recent_logs
    if not ns.as_json:
        print(f"Ready in {time.perf_counter() - t0:.2f}s. Type /help for commands, /quit to exit.\n")

    # Single-shot command mode
    if ns.args:
        cmd = _expand_alias(" ".join(ns.args))
        _run_command(
            jarvis_graph,
            cmd,
            ns.thread,
            ns.safe,
            image_path=ns.image,
            as_json=ns.as_json,
            stream=ns.stream,
            concurrent=ns.concurrent,
        )
        return

    # Interactive REPL mode
    safe_mode = ns.safe
    thread_id = ns.thread
    while True:
        try:
            prompt_label = "jarvis [SAFE]> " if safe_mode else "jarvis> "
            raw_cmd = input(prompt_label).strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not raw_cmd:
            continue

        cmd = _expand_alias(raw_cmd)
        low = cmd.lower()

        if low in ("/quit", "/exit", "exit", "quit"):
            print("Goodbye!")
            break
        elif low.startswith("jarvis "):
            print(
                f"[TIP] You are already inside the jarvis> chat prompt.\n"
                f"      Type /quit first, then run '{cmd}' in your Windows Command Prompt.\n"
            )
            continue
        elif low == "/help":
            _print_help()
            continue
        elif low == "/clear":
            os.system("cls" if os.name == "nt" else "clear")
            continue
        elif low == "/status":
            _get_status(thread_id, safe_mode)
            continue
        elif low.startswith("/bridge"):
            parts = low.split()
            _show_bridge(parts[1] if len(parts) > 1 else None)
            continue
        elif low == "/clean":
            print(f"[CLEAN] Removed {_clean_media()} stale file(s) from media/.\n")
            continue
        elif low.startswith("/safe"):
            parts = low.split()
            if len(parts) >= 2 and parts[1] in ("on", "true", "1"):
                safe_mode = True
            elif len(parts) >= 2 and parts[1] in ("off", "false", "0"):
                safe_mode = False
            else:
                safe_mode = not safe_mode
            print(f"[SAFE MODE] {'ENABLED' if safe_mode else 'DISABLED'}\n")
            continue
        elif low.startswith("/logs"):
            parts = low.split()
            n = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 15
            for line in get_recent_logs(max_lines=n):
                print(" ", line)
            print()
            continue

        try:
            _run_command(
                jarvis_graph,
                cmd,
                thread_id,
                safe_mode,
                image_path=ns.image,
                as_json=ns.as_json,
                stream=ns.stream,
                concurrent=ns.concurrent,
            )
        except Exception as e:
            print(f"[ERROR] {e}\n")


if __name__ == "__main__":
    main()
