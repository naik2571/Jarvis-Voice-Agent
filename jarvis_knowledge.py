"""
jarvis_knowledge.py — Auto-updating grounded self-knowledge for Jarvis AI OS.

Reads live metadata from pyproject.toml, README.md, and docs/ (if present)
so `jarvis_knowledge.md` stays in sync automatically after releases/changes.
Only injected into the LLM prompt when the user asks about Jarvis itself.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Optional

JARVIS_DIR = Path(__file__).resolve().parent
KNOWLEDGE_PATH = JARVIS_DIR / "jarvis_knowledge.md"

_SELF_TRIGGERS = (
    "setup guide",
    "how to download",
    "how can people download",
    "how do i install",
    "how to install",
    "install jarvis",
    "download jarvis",
    "jarvis pip",
    "pypi",
    "your commands",
    "your docs",
    "your documentation",
    "user manual",
    "about yourself",
    "explain yourself",
    "what can you do",
    "do you have a gui",
    "jarvis gui",
    "setup wizard",
    "jarvis-docs",
    "your version",
    "what version are you",
)


def is_about_jarvis(prompt: str) -> bool:
    """Returns True if the user prompt is asking about Jarvis itself."""
    if not prompt:
        return False
    low = prompt.lower()
    if any(tok in low for tok in _SELF_TRIGGERS):
        return True
    if "jarvis" in low and any(w in low for w in ("setup", "install", "download", "doc", "manual", "gui", "command", "version", "guide")):
        return True
    return False


def _read_version_and_urls() -> tuple[str, dict[str, str]]:
    version = "2.0.4"
    urls: dict[str, str] = {}
    pyproject = JARVIS_DIR / "pyproject.toml"
    if not pyproject.is_file():
        return version, urls
    text = pyproject.read_text(encoding="utf-8", errors="replace")
    m = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if m:
        version = m.group(1)
    in_urls = False
    for line in text.splitlines():
        s = line.strip()
        if s == "[project.urls]":
            in_urls = True
            continue
        if in_urls and s.startswith("["):
            break
        if in_urls and "=" in s:
            k, v = s.split("=", 1)
            urls[k.strip().strip('"')] = v.strip().strip('"')
    return version, urls


def build_knowledge_markdown(write_file: bool = True) -> str:
    """Builds a compact, up-to-date self-knowledge summary for Jarvis."""
    version, urls = _read_version_and_urls()
    docs_dir = JARVIS_DIR / "docs"
    pdfs = sorted(p.name for p in docs_dir.glob("*.pdf")) if docs_dir.is_dir() else []
    if (JARVIS_DIR / "Jarvis_User_Manual.pdf").is_file():
        pdfs.insert(0, "Jarvis_User_Manual.pdf")

    lines = [
        f"# Jarvis AI OS Self-Knowledge (v{version})",
        "",
        f"- **Package:** `jarvis-ai-os` v{version} (MIT License, Python >=3.10)",
        "- **Install:** `pip install jarvis-ai-os` (auto-installs all 36 dependencies; Win32 markers for Windows-only packages)",
        "- **Check version:** `jarvis --version`",
        "- **Documentation command:** `jarvis-docs` (or `jarvis-docs --open` to open in browser)",
        "- **GUIs included:**",
        "  - **Setup Wizard GUI:** `jarvis setup` (Tkinter desktop wizard: Primary + Backup AI providers, `+ Add another API key`, clickable `Docs` link, saves directly to `.env` and `model_config.yaml`)",
        "  - **Web UI:** `jarvis web` (`http://127.0.0.1:1407`), or `jarvis mobile` for LAN + ngrok",
        "- **Supported AI providers:** Gemini, OpenAI, DeepSeek, Groq, and local Ollama (offline)",
        "- **Security:** PIN-protected endpoints with rate limiting; `GET /settings/keys` and `POST /settings/keys` require the `X-PIN` header (query-string `?pin=` is rejected)",
        "- **Core CLI:** `jarvis`, `jarvis \"<cmd>\"`, `jarvis web`, `jarvis mobile`, `jarvis voice`, `jarvis setup`, `jarvis docs`, `jarvis status`, `jarvis logs`, `jarvis bridge`, `jarvis clean`",
    ]
    if urls:
        lines.append("- **Links:**")
        for k, v in urls.items():
            lines.append(f"  - {k}: {v}")
    if pdfs:
        lines.append(f"- **PDF Manuals ({len(pdfs)}):** " + ", ".join(pdfs))

    content = "\n".join(lines).strip() + "\n"
    if write_file:
        try:
            KNOWLEDGE_PATH.write_text(content, encoding="utf-8")
        except OSError:
            pass
    return content


def get_self_knowledge_context(prompt: str, force_refresh: bool = False) -> Optional[str]:
    """Returns a grounded LLM instruction block if prompt asks about Jarvis, else None."""
    if not is_about_jarvis(prompt):
        return None
    if force_refresh or not KNOWLEDGE_PATH.is_file():
        kb = build_knowledge_markdown(write_file=True)
    else:
        kb = KNOWLEDGE_PATH.read_text(encoding="utf-8", errors="replace").strip()
    return (
        "\n\n[VERIFIED JARVIS FACTS — Use these to answer accurately. "
        "Phrase your answer naturally and vary your wording each time; "
        "keep it concise for voice or clear steps for setup questions.]\n"
        f"{kb}\n"
    )
