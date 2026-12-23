"""
setup_wizard.py — Jarvis AI First-Run Setup Wizard
Runs automatically on first launch (when .env is missing).
Uses only tkinter (stdlib) — no extra pip packages required.
"""
import tkinter as tk
from tkinter import messagebox, ttk
import os
import sys
import subprocess
import threading
import urllib.request
import shutil
import time
import ctypes

# ─────────────────────────────────────────────────────────────────────────────
# Hardware Spec Detection (Zero External Dependencies)
# ─────────────────────────────────────────────────────────────────────────────
class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]

def detect_system_specs(ram_override_gb: float = None) -> dict:
    """
    Scans system hardware specs (RAM, CPU cores, GPU) using standard library only.
    Dynamically recommends either llama3.2:3b (>=16 GB RAM) or llama3.2:1b (<16 GB RAM).
    """
    specs = {
        "ram_gb": 8.0,
        "cpu_cores": os.cpu_count() or 4,
        "gpu_name": "Standard / Integrated",
        "recommended_model": "llama3.2:1b",
        "model_size_str": "~730 MB",
        "tier": "Standard / Ultra-Fast"
    }

    if ram_override_gb is not None:
        specs["ram_gb"] = float(ram_override_gb)
    else:
        try:
            if sys.platform == "win32":
                stat = _MEMORYSTATUSEX()
                stat.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
                if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                    specs["ram_gb"] = round(stat.ullTotalPhys / (1024 ** 3), 1)
        except Exception:
            pass

    # Zero-dependency GPU check via Windows PowerShell CIM
    if sys.platform == "win32":
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name"],
                capture_output=True, text=True, timeout=3,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
            if proc.returncode == 0 and proc.stdout.strip():
                gpus = [g.strip() for g in proc.stdout.strip().splitlines() if g.strip()]
                if gpus:
                    specs["gpu_name"] = ", ".join(gpus)
        except Exception:
            pass

    # Hardware-adaptive tiering threshold: >= 15.5 GB RAM gets llama3.2:3b, else llama3.2:1b
    if specs["ram_gb"] >= 15.5:
        specs["recommended_model"] = "llama3.2:3b"
        specs["model_size_str"] = "~2.0 GB"
        specs["tier"] = "High-Performance"
    else:
        specs["recommended_model"] = "llama3.2:1b"
        specs["model_size_str"] = "~730 MB"
        specs["tier"] = "Standard / Ultra-Fast"

    return specs

# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────
def _exe_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

def _env_path():
    return os.path.join(_exe_dir(), ".env")

# ─────────────────────────────────────────────────────────────────────────────
# Entry point called by graph_main.py
# ─────────────────────────────────────────────────────────────────────────────
def run_setup():
    if os.path.exists(_env_path()):
        return  # Already configured — skip wizard entirely

    app = SetupWizard()
    app.mainloop()

# ─────────────────────────────────────────────────────────────────────────────
# Colour palette
# ─────────────────────────────────────────────────────────────────────────────
BG       = "#0f0f13"
BG2      = "#1a1a22"
BG3      = "#242430"
ACCENT   = "#a8c7fa"
ACCENT2  = "#7cacf8"
GREEN    = "#6fcb8f"
RED      = "#f28b82"
YELLOW   = "#fdd663"
TEXT     = "#e8eaed"
SUBTEXT  = "#9aa0a6"
FONT     = "Segoe UI"

# ─────────────────────────────────────────────────────────────────────────────
# Main wizard window
# ─────────────────────────────────────────────────────────────────────────────
class SetupWizard(tk.Tk):
    MODEL_PROVIDERS = {
        "Google Gemini (gemini-flash-latest)": {
            "provider": "gemini",
            "model": "gemini-flash-latest",
            "env_key": "GEMINI_API_KEY",
            "key_label": "Gemini API Key",
            "hint": "aistudio.google.com → Get API key",
            "requires_key": True,
        },
        "OpenAI (gpt-4o-mini)": {
            "provider": "openai",
            "model": "gpt-4o-mini",
            "env_key": "OPENAI_API_KEY",
            "key_label": "OpenAI API Key",
            "hint": "platform.openai.com → API keys",
            "requires_key": True,
        },
        "DeepSeek (deepseek-chat)": {
            "provider": "deepseek",
            "model": "deepseek-chat",
            "env_key": "DEEPSEEK_API_KEY",
            "key_label": "DeepSeek API Key",
            "hint": "platform.deepseek.com → API keys",
            "requires_key": True,
        },
        "Groq (llama-3.3-70b-versatile)": {
            "provider": "groq",
            "model": "llama-3.3-70b-versatile",
            "env_key": "GROQ_API_KEY",
            "key_label": "Groq API Key",
            "hint": "console.groq.com → API keys",
            "requires_key": True,
        },
        "Local Ollama Only (No Cloud Key)": {
            "provider": "ollama",
            "model": "llama3.2:1b",
            "env_key": None,
            "key_label": "Cloud API Key (Optional)",
            "hint": "Local mode — cloud key optional",
            "requires_key": False,
        },
    }

    BACKUP_PROVIDERS = {
        "None (Direct to Local Ollama)": {
            "provider": None,
            "model": None,
            "env_key": None,
            "key_label": "Backup API Key (N/A)",
            "hint": "No backup cloud key needed",
        },
        "DeepSeek (deepseek-chat)": {
            "provider": "deepseek",
            "model": "deepseek-chat",
            "env_key": "DEEPSEEK_API_KEY",
            "key_label": "DeepSeek Backup Key",
            "hint": "platform.deepseek.com → API keys",
        },
        "Google Gemini (gemini-flash-latest)": {
            "provider": "gemini",
            "model": "gemini-flash-latest",
            "env_key": "GEMINI_API_KEY",
            "key_label": "Gemini Backup Key",
            "hint": "aistudio.google.com → Get API key",
        },
        "OpenAI (gpt-4o-mini)": {
            "provider": "openai",
            "model": "gpt-4o-mini",
            "env_key": "OPENAI_API_KEY",
            "key_label": "OpenAI Backup Key",
            "hint": "platform.openai.com → API keys",
        },
        "Groq (llama-3.3-70b-versatile)": {
            "provider": "groq",
            "model": "llama-3.3-70b-versatile",
            "env_key": "GROQ_API_KEY",
            "key_label": "Groq Backup Key",
            "hint": "console.groq.com → API keys",
        },
    }

    def __init__(self):
        super().__init__()
        self.title("Jarvis AI — First-Time Setup")
        self.geometry("640x780")
        self.resizable(False, False)
        self.configure(bg=BG)
        self.eval("tk::PlaceWindow . center")
        try:
            self.iconbitmap(os.path.join(_exe_dir(), "icon.ico"))
        except Exception:
            pass

        self.phase = 0          # current wizard phase (0–4)
        self.api_vars = {}      # StringVars for the key form
        self.install_log = []   # lines for the log box
        self.specs = detect_system_specs()  # Hardware scan for dynamic model tiering
        self.model_settings = {} # User selected model tiers and API keys

        self._build_header()
        self._build_progress_dots()
        self._body_frame = tk.Frame(self, bg=BG)
        self._body_frame.pack(fill="both", expand=True, padx=30, pady=10)
        self._build_footer()

        self._show_phase_0()

    # ──────────────────────────────────────────────────────── Header ──────────
    def _build_header(self):
        hdr = tk.Frame(self, bg=BG2, height=70)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(hdr, text="⚡  JARVIS AI", font=(FONT, 18, "bold"),
                 fg=ACCENT, bg=BG2).pack(side="left", padx=24)
        self._phase_label = tk.Label(hdr, text="Welcome",
                                     font=(FONT, 11), fg=SUBTEXT, bg=BG2)
        self._phase_label.pack(side="right", padx=(6, 24))
        docs_btn = tk.Label(hdr, text="Docs ↗", font=(FONT, 10, "underline"),
                            fg=ACCENT, bg=BG2, cursor="hand2")
        docs_btn.pack(side="right", padx=12)
        docs_btn.bind(
            "<Button-1>",
            lambda _e: __import__("webbrowser").open(
                "https://github.com/naik2571/Jarvis-Voice-Agent#readme"
            ),
        )

    def _build_progress_dots(self):
        dot_frame = tk.Frame(self, bg=BG, pady=8)
        dot_frame.pack(fill="x", padx=30)
        labels = ["Welcome", "API Keys", "Ollama + AI", "Browser + NLP", "Verify"]
        self._dots = []
        for i, lbl in enumerate(labels):
            col = tk.Frame(dot_frame, bg=BG)
            col.pack(side="left", expand=True)
            dot = tk.Canvas(col, width=14, height=14, bg=BG, highlightthickness=0)
            dot.pack()
            dot.create_oval(1, 1, 13, 13, fill=BG3, outline=BG3, tags="dot")
            tk.Label(col, text=lbl, font=(FONT, 8), fg=SUBTEXT, bg=BG).pack()
            self._dots.append(dot)

    def _update_dots(self):
        for i, dot in enumerate(self._dots):
            if i < self.phase:
                fill = GREEN
            elif i == self.phase:
                fill = ACCENT
            else:
                fill = BG3
            dot.itemconfig("dot", fill=fill, outline=fill)

    def _build_footer(self):
        self._footer = tk.Frame(self, bg=BG2, height=60)
        self._footer.pack(fill="x", side="bottom")
        self._footer.pack_propagate(False)
        self._btn_next = tk.Button(
            self._footer, text="Continue →", font=(FONT, 11, "bold"),
            bg=ACCENT, fg=BG, activebackground=ACCENT2, relief="flat",
            cursor="hand2", padx=20, pady=6, command=self._next
        )
        self._btn_next.pack(side="right", padx=20, pady=10)
        self._btn_back = tk.Button(
            self._footer, text="← Back", font=(FONT, 10),
            bg=BG3, fg=TEXT, relief="flat", cursor="hand2",
            padx=15, pady=6, command=self._back
        )
        self._btn_back.pack(side="right", padx=4, pady=10)

    def _clear_body(self):
        for w in self._body_frame.winfo_children():
            w.destroy()

    def _next(self):
        if self.phase == 0:
            self.phase = 1; self._show_phase_1()
        elif self.phase == 1:
            self._validate_keys_and_advance()
        elif self.phase == 2:
            pass  # disabled during install
        elif self.phase == 3:
            pass  # disabled during install
        elif self.phase == 4:
            self._finish()

    def _back(self):
        if self.phase == 1:
            self.phase = 0; self._show_phase_0()
        elif self.phase == 4:
            self.phase = 1; self._show_phase_1()

    # ─────────────────────────────────────────── Phase 0 — Welcome ───────────
    def _show_phase_0(self):
        self._clear_body()
        self._update_dots()
        self._phase_label.config(text="Step 1 of 5 — Welcome")
        self._btn_back.config(state="disabled")
        self._btn_next.config(state="normal", text="Start Setup →")

        tk.Label(self._body_frame,
                 text="Welcome to Jarvis AI Setup",
                 font=(FONT, 17, "bold"), fg=TEXT, bg=BG).pack(pady=(10, 4))
        tk.Label(self._body_frame,
                 text="This wizard will configure your PC and download required components.",
                 font=(FONT, 10), fg=SUBTEXT, bg=BG, wraplength=560).pack(pady=(0, 20))

        # Hardware Spec Card
        spec_card = tk.Frame(self._body_frame, bg=BG3, padx=14, pady=8)
        spec_card.pack(fill="x", pady=(0, 10))
        gpu_short = self.specs.get('gpu_name', 'Standard')[:40]
        if len(self.specs.get('gpu_name', '')) > 40:
            gpu_short += "..."
        tk.Label(spec_card, text=f"💻  System Detected: {self.specs['ram_gb']} GB RAM  •  {self.specs['cpu_cores']} CPU Cores  •  GPU: {gpu_short}",
                 font=(FONT, 9, "bold"), fg=ACCENT, bg=BG3, anchor="w").pack(fill="x")
        tk.Label(spec_card, text=f"🎯  Auto-Tuned AI Brain: {self.specs['recommended_model']} ({self.specs['tier']})",
                 font=(FONT, 8), fg=TEXT, bg=BG3, anchor="w").pack(fill="x")

        # Size table
        table_bg = BG2
        tbl = tk.Frame(self._body_frame, bg=table_bg, padx=20, pady=12)
        tbl.pack(fill="x", pady=4)

        headers = ["Component", "Download", "Disk Space", "Notes"]
        widths   = [22, 12, 12, 20]
        model_name = self.specs["recommended_model"]
        model_size = self.specs["model_size_str"]
        model_note = f"Brain ({self.specs['tier']})"
        total_dl = "~2.5 GB" if "3b" in model_name else "~1.25 GB"
        total_disk = "~3.2 GB" if "3b" in model_name else "~1.9 GB"
        rows = [
            ("Jarvis app bundle",    "0 MB",       "~400 MB",     "Already in this .exe"),
            ("Ollama runtime",       "~85 MB",     "~200 MB",     "Local AI engine"),
            (f"{model_name} model",  model_size,   model_size,    model_note),
            ("Playwright Chromium",  "~280 MB",    "~420 MB",     "Web browsing tool"),
            ("FastEmbed NLP model",  "~130 MB",    "~130 MB",     "Voice routing"),
            ("Ngrok tunnel binary",  "~20 MB",     "~25 MB",      "Remote access"),
        ]
        totals = ("TOTAL", total_dl, total_disk, "One-time only")

        for ci, (h, w) in enumerate(zip(headers, widths)):
            tk.Label(tbl, text=h, font=(FONT, 9, "bold"), fg=ACCENT, bg=table_bg,
                     width=w, anchor="w").grid(row=0, column=ci, padx=4, pady=2)

        for ri, row in enumerate(rows, start=1):
            for ci, (cell, w) in enumerate(zip(row, widths)):
                tk.Label(tbl, text=cell, font=(FONT, 9), fg=TEXT, bg=table_bg,
                         width=w, anchor="w").grid(row=ri, column=ci, padx=4, pady=1)

        sep = tk.Frame(tbl, bg=BG3, height=1)
        sep.grid(row=len(rows)+1, column=0, columnspan=4, sticky="ew", pady=4)
        for ci, (cell, w) in enumerate(zip(totals, widths)):
            clr = YELLOW if ci > 0 else TEXT
            tk.Label(tbl, text=cell, font=(FONT, 9, "bold"), fg=clr, bg=table_bg,
                     width=w, anchor="w").grid(row=len(rows)+2, column=ci, padx=4)

        tk.Label(self._body_frame,
                 text="⚠  You can choose Gemini, OpenAI, DeepSeek, Groq, or Local Ollama, plus Ngrok.",
                 font=(FONT, 9, "italic"), fg=YELLOW, bg=BG, wraplength=560).pack(pady=(14, 0))
        tk.Label(self._body_frame,
                 text="Get keys:  aistudio.google.com  •  platform.openai.com  •  platform.deepseek.com  •  ngrok.com",
                 font=(FONT, 8), fg=SUBTEXT, bg=BG).pack(pady=2)

    # ─────────────────────────────────────────── Phase 1 — API Keys ──────────
    def _show_phase_1(self):
        self._clear_body()
        self._update_dots()
        self._phase_label.config(text="Step 2 of 5 — API Keys & Model")
        self._btn_back.config(state="normal")
        self._btn_next.config(state="normal", text="Install & Configure →")

        tk.Label(self._body_frame, text="Your API & AI Model Settings",
                 font=(FONT, 15, "bold"), fg=TEXT, bg=BG).pack(pady=(6, 2))
        tk.Label(self._body_frame,
                 text="These credentials are saved locally in .env and model_config.yaml.",
                 font=(FONT, 9), fg=SUBTEXT, bg=BG, wraplength=560).pack(pady=(0, 10))

        # Provider configurations for model selection
        self.MODEL_PROVIDERS = {
            "Google Gemini (gemini-flash-latest)": {
                "provider": "gemini",
                "model": "gemini-flash-latest",
                "env_key": "GEMINI_API_KEY",
                "key_label": "Gemini API Key",
                "hint": "aistudio.google.com → Get API key",
                "requires_key": True,
            },
            "OpenAI (gpt-4o-mini)": {
                "provider": "openai",
                "model": "gpt-4o-mini",
                "env_key": "OPENAI_API_KEY",
                "key_label": "OpenAI API Key",
                "hint": "platform.openai.com → API keys",
                "requires_key": True,
            },
            "DeepSeek (deepseek-chat)": {
                "provider": "deepseek",
                "model": "deepseek-chat",
                "env_key": "DEEPSEEK_API_KEY",
                "key_label": "DeepSeek API Key",
                "hint": "platform.deepseek.com → API keys",
                "requires_key": True,
            },
            "Groq (llama-3.3-70b-versatile)": {
                "provider": "groq",
                "model": "llama-3.3-70b-versatile",
                "env_key": "GROQ_API_KEY",
                "key_label": "Groq API Key",
                "hint": "console.groq.com → API keys",
                "requires_key": True,
            },
            "Local Ollama Only (No Cloud Key)": {
                "provider": "ollama",
                "model": "llama3.2:1b",
                "env_key": None,
                "key_label": "Cloud API Key (Optional)",
                "hint": "Local mode — cloud key optional",
                "requires_key": False,
            },
        }

        self.BACKUP_PROVIDERS = {
            "None (Direct to Local Ollama)": {
                "provider": None,
                "model": None,
                "env_key": None,
                "key_label": "Backup API Key (N/A)",
                "hint": "No backup cloud key needed",
            },
            "DeepSeek (deepseek-chat)": {
                "provider": "deepseek",
                "model": "deepseek-chat",
                "env_key": "DEEPSEEK_API_KEY",
                "key_label": "DeepSeek Backup Key",
                "hint": "platform.deepseek.com → API keys",
            },
            "Google Gemini (gemini-flash-latest)": {
                "provider": "gemini",
                "model": "gemini-flash-latest",
                "env_key": "GEMINI_API_KEY",
                "key_label": "Gemini Backup Key",
                "hint": "aistudio.google.com → Get API key",
            },
            "OpenAI (gpt-4o-mini)": {
                "provider": "openai",
                "model": "gpt-4o-mini",
                "env_key": "OPENAI_API_KEY",
                "key_label": "OpenAI Backup Key",
                "hint": "platform.openai.com → API keys",
            },
            "Groq (llama-3.3-70b-versatile)": {
                "provider": "groq",
                "model": "llama-3.3-70b-versatile",
                "env_key": "GROQ_API_KEY",
                "key_label": "Groq Backup Key",
                "hint": "console.groq.com → API keys",
            },
        }

        self.api_vars = {}

        # 1. License key row
        lic_var = tk.StringVar()
        self.api_vars["JARVIS_LICENSE_KEY"] = lic_var
        lic_row = tk.Frame(self._body_frame, bg=BG)
        lic_row.pack(fill="x", pady=3)
        tk.Label(lic_row, text="Subscription License Key", font=(FONT, 10, "bold"), fg=TEXT, bg=BG,
                 width=26, anchor="w").pack(side="left")
        lic_entry = tk.Entry(lic_row, textvariable=lic_var, font=(FONT, 10),
                             bg=BG3, fg=TEXT, insertbackground=ACCENT,
                             relief="flat", width=32)
        lic_entry.pack(side="left", ipady=3, padx=(0, 6))
        tk.Label(lic_row, text="Gumroad or Lemon Squeezy key", font=(FONT, 8), fg=SUBTEXT, bg=BG).pack(side="left")

        # 2. Primary AI Provider Dropdown
        self._primary_var = tk.StringVar(value="Google Gemini (gemini-flash-latest)")
        p_row = tk.Frame(self._body_frame, bg=BG)
        p_row.pack(fill="x", pady=3)
        tk.Label(p_row, text="Primary AI Brain", font=(FONT, 10, "bold"), fg=TEXT, bg=BG,
                 width=26, anchor="w").pack(side="left")
        p_menu = ttk.Combobox(p_row, textvariable=self._primary_var,
                              values=list(self.MODEL_PROVIDERS.keys()),
                              state="readonly", width=30, font=(FONT, 10))
        p_menu.pack(side="left", ipady=3, padx=(0, 6))
        tk.Label(p_row, text="Tier 1 Primary AI Provider", font=(FONT, 8), fg=SUBTEXT, bg=BG).pack(side="left")

        # 3. Primary API Key Row
        self.primary_key_var = tk.StringVar()
        self.api_vars["PRIMARY_KEY"] = self.primary_key_var
        self.api_vars["GEMINI_API_KEY"] = self.primary_key_var
        pk_row = tk.Frame(self._body_frame, bg=BG)
        pk_row.pack(fill="x", pady=3)
        self._pk_label = tk.Label(pk_row, text="Gemini API Key", font=(FONT, 10, "bold"), fg=TEXT, bg=BG,
                                  width=26, anchor="w")
        self._pk_label.pack(side="left")
        self._pk_entry = tk.Entry(pk_row, textvariable=self.primary_key_var, font=(FONT, 10),
                                  bg=BG3, fg=TEXT, insertbackground=ACCENT,
                                  relief="flat", width=32)
        self._pk_entry.pack(side="left", ipady=3, padx=(0, 6))
        self._pk_hint = tk.Label(pk_row, text="aistudio.google.com → Get API key", font=(FONT, 8), fg=SUBTEXT, bg=BG)
        self._pk_hint.pack(side="left")

        # 4. Tier 2 Secondary Cloud Fallback Dropdown
        self._backup_var = tk.StringVar(value="None (Direct to Local Ollama)")
        b_row = tk.Frame(self._body_frame, bg=BG)
        b_row.pack(fill="x", pady=3)
        tk.Label(b_row, text="Tier 2 Cloud Fallback", font=(FONT, 10, "bold"), fg=TEXT, bg=BG,
                 width=26, anchor="w").pack(side="left")
        b_menu = ttk.Combobox(b_row, textvariable=self._backup_var,
                              values=list(self.BACKUP_PROVIDERS.keys()),
                              state="readonly", width=30, font=(FONT, 10))
        b_menu.pack(side="left", ipady=3, padx=(0, 6))
        tk.Label(b_row, text="Optional backup on 429/error", font=(FONT, 8), fg=SUBTEXT, bg=BG).pack(side="left")

        # 5. Backup API Key Row (Optional)
        self.backup_key_var = tk.StringVar()
        self.api_vars["BACKUP_KEY"] = self.backup_key_var
        bk_row = tk.Frame(self._body_frame, bg=BG)
        bk_row.pack(fill="x", pady=3)
        self._bk_label = tk.Label(bk_row, text="Backup API Key (Optional)", font=(FONT, 10, "bold"), fg=SUBTEXT, bg=BG,
                                  width=26, anchor="w")
        self._bk_label.pack(side="left")
        self._bk_entry = tk.Entry(bk_row, textvariable=self.backup_key_var, font=(FONT, 10),
                                  bg=BG3, fg=TEXT, insertbackground=ACCENT,
                                  relief="flat", width=32, state="disabled")
        self._bk_entry.pack(side="left", ipady=3, padx=(0, 6))
        self._bk_hint = tk.Label(bk_row, text="Direct fallback to Local Ollama", font=(FONT, 8), fg=SUBTEXT, bg=BG)
        self._bk_hint.pack(side="left")

        def _on_primary_change(event=None):
            sel = self._primary_var.get()
            info = self.MODEL_PROVIDERS.get(sel, {})
            self._pk_label.config(text=info.get("key_label", "Primary API Key"))
            self._pk_hint.config(text=info.get("hint", ""))
            if not info.get("requires_key", True):
                self._pk_entry.config(state="disabled")
            else:
                self._pk_entry.config(state="normal")
        p_menu.bind("<<ComboboxSelected>>", _on_primary_change)

        def _on_backup_change(event=None):
            sel = self._backup_var.get()
            info = self.BACKUP_PROVIDERS.get(sel, {})
            if info.get("provider") is None:
                self._bk_label.config(text="Backup API Key (Optional)", fg=SUBTEXT)
                self._bk_hint.config(text="Direct fallback to Local Ollama")
                self._bk_entry.config(state="disabled")
            else:
                self._bk_label.config(text=info.get("key_label", "Backup API Key"), fg=TEXT)
                self._bk_hint.config(text=info.get("hint", ""))
                self._bk_entry.config(state="normal")
        b_menu.bind("<<ComboboxSelected>>", _on_backup_change)

        # 6. Ngrok Auth Token & Static Domain & PIN
        other_fields = [
            ("NGROK_AUTH_TOKEN", "Ngrok Auth Token",         "ngrok.com → Your Authtoken",            False),
            ("NGROK_DOMAIN",     "Ngrok Static Domain",      "ngrok.com → Domains (e.g. xyz.ngrok-free.app)", False),
            ("JARVIS_PIN",       "Security PIN (4 digits)",  "You choose — e.g. 1234",                True),
        ]
        for key, label, hint, is_pin in other_fields:
            var = tk.StringVar()
            self.api_vars[key] = var
            row = tk.Frame(self._body_frame, bg=BG)
            row.pack(fill="x", pady=3)
            tk.Label(row, text=label, font=(FONT, 10, "bold"), fg=TEXT, bg=BG,
                     width=26, anchor="w").pack(side="left")
            show_char = "•" if is_pin else ""
            entry = tk.Entry(row, textvariable=var, font=(FONT, 10),
                             bg=BG3, fg=TEXT, insertbackground=ACCENT,
                             relief="flat", show=show_char, width=32)
            entry.pack(side="left", ipady=3, padx=(0, 6))
            tk.Label(row, text=hint, font=(FONT, 8), fg=SUBTEXT, bg=BG).pack(side="left")

        # 7. Dynamic Extra API Keys ("+ Add another API key")
        self.extra_api_rows = []
        extra_header = tk.Frame(self._body_frame, bg=BG)
        extra_header.pack(fill="x", pady=(8, 2))
        tk.Label(extra_header, text="Extra / Custom API Keys", font=(FONT, 9, "bold"),
                 fg=SUBTEXT, bg=BG).pack(side="left")

        extra_container = tk.Frame(self._body_frame, bg=BG)
        extra_container.pack(fill="x")

        def _add_extra_api_row():
            name_var = tk.StringVar()
            val_var = tk.StringVar()
            erow = tk.Frame(extra_container, bg=BG)
            erow.pack(fill="x", pady=2)
            name_entry = tk.Entry(erow, textvariable=name_var, font=(FONT, 9),
                                  bg=BG3, fg=TEXT, insertbackground=ACCENT,
                                  relief="flat", width=22)
            name_entry.pack(side="left", ipady=3, padx=(0, 6))
            name_entry.insert(0, "CUSTOM_API_KEY")
            val_entry = tk.Entry(erow, textvariable=val_var, font=(FONT, 9),
                                 bg=BG3, fg=TEXT, insertbackground=ACCENT,
                                 relief="flat", width=30)
            val_entry.pack(side="left", ipady=3, padx=(0, 6))
            entry_tuple = (name_var, val_var, erow)
            self.extra_api_rows.append(entry_tuple)

            def _remove():
                erow.destroy()
                if entry_tuple in self.extra_api_rows:
                    self.extra_api_rows.remove(entry_tuple)

            tk.Button(erow, text="✕", font=(FONT, 9), fg=RED, bg=BG2,
                      relief="flat", cursor="hand2", padx=6,
                      command=_remove).pack(side="left")

        tk.Button(extra_header, text="+ Add another API key", font=(FONT, 9, "bold"),
                  fg=ACCENT, bg=BG2, activeforeground=TEXT, activebackground=BG3,
                  relief="flat", cursor="hand2", padx=8, pady=2,
                  command=_add_extra_api_row).pack(side="right")

        # Language Picker (Global Top 10 Fallback)
        self.SUPPORTED_LANGUAGES = {
            "English Only": None,
            "Hindi":   {"code": "HI", "edge": "hi-IN-MadhurNeural",   "piper": "hi/hi_IN/cmu_arctic/medium/hi_IN-cmu_arctic-medium"},
            "Russian": {"code": "RU", "edge": "ru-RU-DmitryNeural",   "piper": "ru/ru_RU/dmitri/medium/ru_RU-dmitri-medium"},
            "German":  {"code": "DE", "edge": "de-DE-KillianNeural",  "piper": "de/de_DE/thorsten/medium/de_DE-thorsten-medium"},
            "Spanish": {"code": "ES", "edge": "es-ES-AlvaroNeural",   "piper": "es/es_ES/sharvard/medium/es_ES-sharvard-medium"},
            "French":  {"code": "FR", "edge": "fr-FR-HenriNeural",    "piper": "fr/fr_FR/siwis/medium/fr_FR-siwis-medium"},
            "Japanese":{"code": "JA", "edge": "ja-JP-KeitaNeural",    "piper": "ja/ja_JP/upaya/medium/ja_JP-upaya-medium"},
            "Chinese": {"code": "ZH", "edge": "zh-CN-YunxiNeural",    "piper": "zh/zh_CN/huayan/medium/zh_CN-huayan-medium"},
            "Turkish": {"code": "TR", "edge": "tr-TR-AhmetNeural",    "piper": "tr/tr_TR/dfki/medium/tr_TR-dfki-medium"},
            "Arabic":  {"code": "AR", "edge": "ar-SA-HamedNeural",    "piper": "ar/ar_JO/kareem/medium/ar_JO-kareem-medium"},
            "Portuguese":{"code":"PT", "edge": "pt-BR-AntonioNeural", "piper": "pt/pt_BR/faber/medium/pt_BR-faber-medium"},
            "Korean":  {"code": "KO", "edge": "ko-KR-InJoonNeural",   "piper": "ko/ko_KR/kss/medium/ko_KR-kss-medium"},
            "Italian": {"code": "IT", "edge": "it-IT-DiegoNeural",    "piper": "it/it_IT/riccardo/medium/it_IT-riccardo-medium"}
        }
        
        # ── CLOUD MANIFEST ARCHITECTURE ──
        # Attempt to dynamically fetch updated languages from GitHub.
        # If offline or repo doesn't exist yet, seamlessly use the fallback list above.
        try:
            import urllib.request, json
            req = urllib.request.Request(
                "https://raw.githubusercontent.com/naik2571/Jarvis/main/languages.json", 
                headers={'User-Agent': 'Mozilla/5.0'}
            )
            with urllib.request.urlopen(req, timeout=3.0) as response:
                cloud_langs = json.loads(response.read().decode())
                if cloud_langs and isinstance(cloud_langs, dict):
                    self.SUPPORTED_LANGUAGES = cloud_langs
                    print("✅ Successfully loaded dynamic languages from GitHub Manifest.")
        except Exception as e:
            print(f"⚙ Note: Using offline language dictionary (Cloud manifest not reached: {e})")
        
        self._lang_var = tk.StringVar(value="English Only")
        lang_row = tk.Frame(self._body_frame, bg=BG)
        lang_row.pack(fill="x", pady=3)
        tk.Label(lang_row, text="Native Language (Optional)", font=(FONT, 10, "bold"), fg=TEXT, bg=BG,
                 width=26, anchor="w").pack(side="left")
        lang_menu = ttk.Combobox(lang_row, textvariable=self._lang_var, 
                                 values=list(self.SUPPORTED_LANGUAGES.keys()), 
                                 state="readonly", width=30, font=(FONT, 10))
        lang_menu.pack(side="left", ipady=3, padx=(0, 6))

        # Startup Checkbox
        self._autostart_var = tk.BooleanVar(value=True)
        cb_row = tk.Frame(self._body_frame, bg=BG)
        cb_row.pack(fill="x", pady=(10, 4))
        cb = tk.Checkbutton(cb_row, text=" Run Jarvis automatically when Windows starts", 
                            variable=self._autostart_var, font=(FONT, 10), 
                            fg=ACCENT, bg=BG, selectcolor=BG2, activebackground=BG, 
                            activeforeground=ACCENT, cursor="hand2")
        cb.pack(side="left", padx=10)

    def _validate_keys_and_advance(self):
        license_key = self.api_vars["JARVIS_LICENSE_KEY"].get().strip()
        token  = self.api_vars["NGROK_AUTH_TOKEN"].get().strip()
        domain = self.api_vars["NGROK_DOMAIN"].get().strip()
        pin    = self.api_vars["JARVIS_PIN"].get().strip()
        lang   = self._lang_var.get()

        selected_primary_name = self._primary_var.get()
        primary_info = self.MODEL_PROVIDERS.get(selected_primary_name, self.MODEL_PROVIDERS["Google Gemini (gemini-flash-latest)"])
        primary_key = self.primary_key_var.get().strip()

        selected_backup_name = self._backup_var.get()
        backup_info = self.BACKUP_PROVIDERS.get(selected_backup_name, self.BACKUP_PROVIDERS["None (Direct to Local Ollama)"])
        backup_key = self.backup_key_var.get().strip()

        if not license_key:
            messagebox.showerror("Missing", "Subscription License Key is required."); return
        if primary_info.get("requires_key", True) and not primary_key:
            messagebox.showerror("Missing", f"{primary_info['key_label']} is required for {selected_primary_name}."); return
        if not token:
            messagebox.showerror("Missing", "Ngrok Auth Token is required."); return
        if not pin or not pin.isdigit() or len(pin) < 4:
            messagebox.showerror("Invalid PIN", "PIN must be at least 4 digits."); return

        # Validate license key against both Gumroad and Lemon Squeezy
        from license_manager import check_license
        is_valid, msg, provider = check_license(license_key)
        if not is_valid:
            messagebox.showerror(
                "Subscription Verification Failed",
                f"Could not verify your subscription:\n\n{msg}\n\n"
                "Please verify your license key from Gumroad or Lemon Squeezy."
            )
            return

        self.model_settings = {
            "primary_provider": primary_info["provider"],
            "primary_model": primary_info["model"],
            "primary_key": primary_key,
            "primary_env_key": primary_info.get("env_key"),
            "backup_provider": backup_info.get("provider"),
            "backup_model": backup_info.get("model"),
            "backup_key": backup_key,
            "backup_env_key": backup_info.get("env_key"),
        }

        # Keep GEMINI_API_KEY populated for backward compatibility with tests/legacy modules
        gemini_val = ""
        if primary_info.get("env_key") == "GEMINI_API_KEY":
            gemini_val = primary_key
        elif backup_info.get("env_key") == "GEMINI_API_KEY":
            gemini_val = backup_key
        self.api_vars["GEMINI_API_KEY"] = tk.StringVar(value=gemini_val)

        self.phase = 2
        self._show_phase_2(license_key, provider, gemini_val, token, domain, pin, lang)

    # ─────────────────────────────────────── Phase 2 — Ollama + Model ────────
    def _show_phase_2(self, license_key, provider, gemini, token, domain, pin, lang):
        self._clear_body()
        self._update_dots()
        self._phase_label.config(text="Step 3 of 5 — Ollama + AI Model")
        self._btn_back.config(state="disabled")
        self._btn_next.config(state="disabled", text="Installing...")

        tk.Label(self._body_frame, text="Installing Ollama & AI Brain",
                 font=(FONT, 15, "bold"), fg=TEXT, bg=BG).pack(pady=(10, 4))

        self._log_text = tk.Text(self._body_frame, height=14, font=("Consolas", 9),
                                  bg=BG2, fg=GREEN, insertbackground=GREEN,
                                  relief="flat", state="disabled", wrap="word")
        self._log_text.pack(fill="both", expand=True, pady=8)

        self._prog_var = tk.DoubleVar(value=0)
        self._prog_bar = ttk.Progressbar(self._body_frame, variable=self._prog_var,
                                          maximum=100, length=560)
        self._prog_bar.pack(fill="x", pady=4)
        self._prog_label = tk.Label(self._body_frame, text="Starting...",
                                     font=(FONT, 9), fg=SUBTEXT, bg=BG)
        self._prog_label.pack()

        # Run in background thread so UI stays responsive
        t = threading.Thread(target=self._install_ollama_thread,
                             args=(license_key, provider, gemini, token, domain, pin, lang), daemon=True)
        t.start()

    def _log(self, msg, colour=GREEN):
        def _do():
            self._log_text.config(state="normal")
            self._log_text.insert("end", msg + "\n")
            self._log_text.see("end")
            self._log_text.config(state="disabled")
        self.after(0, _do)

    def _set_prog(self, pct, label=""):
        def _do():
            self._prog_var.set(pct)
            if label:
                self._prog_label.config(text=label)
        self.after(0, _do)

    def _install_ollama_thread(self, license_key, provider, gemini, token, domain, pin, lang):
        try:
            # ── Check if Ollama already installed ──────────────────────────
            self._log("🔍  Checking for Ollama...")
            self._set_prog(5, "Checking Ollama...")
            ollama_ok = shutil.which("ollama") is not None

            if ollama_ok:
                self._log("✅  Ollama is already installed.")
                self._set_prog(30, "Ollama already present")
            else:
                self._log("⬇   Downloading Ollama installer (~85 MB)...")
                self._set_prog(10, "Downloading Ollama (~85 MB)...")
                installer_path = os.path.join(os.environ.get("TEMP", "C:\\Temp"), "OllamaSetup.exe")
                urllib.request.urlretrieve(
                    "https://ollama.com/download/OllamaSetup.exe",
                    installer_path,
                    reporthook=self._make_dl_hook(10, 28, "Downloading Ollama")
                )
                self._log("📦  Running Ollama installer (silent)...")
                self._set_prog(28, "Installing Ollama...")
                subprocess.run([installer_path, "/S"], check=True)
                self._log("✅  Ollama installed successfully.")
                self._set_prog(30, "Ollama installed")

            # ── Dynamic Model Selection & Pull ─────────────────────────────
            specs = getattr(self, "specs", {})
            model_to_pull = specs.get("recommended_model", "llama3.2:1b")
            model_size_str = specs.get("model_size_str", "~730 MB")
            ram_gb = specs.get("ram_gb", 8.0)
            cpu_cores = specs.get("cpu_cores", 4)
            tier = specs.get("tier", "Standard")

            self._log(f"💻  System hardware detected: {ram_gb} GB RAM | {cpu_cores} CPU cores")
            self._log(f"🎯  Auto-selected: {model_to_pull} ({tier}) for optimal local reasoning.")
            self._log(f"⬇   Pulling {model_to_pull} model ({model_size_str}). This takes a few minutes...")
            self._set_prog(32, f"Pulling {model_to_pull} ({model_size_str}) — please wait...")

            proc = subprocess.Popen(
                ["ollama", "pull", model_to_pull],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, creationflags=subprocess.CREATE_NO_WINDOW
            )
            for line in proc.stdout:
                line = line.strip()
                if line:
                    self._log(f"   {line}")
                    # Parse ollama's progress output (e.g. "pulling ... 45%")
                    if "%" in line:
                        try:
                            pct_str = [p for p in line.split() if "%" in p][0].replace("%","")
                            model_pct = float(pct_str)
                            overall = 32 + (model_pct / 100) * 48   # maps to 32–80%
                            self._set_prog(overall, f"Downloading model: {int(model_pct)}%")
                        except Exception:
                            pass
            proc.wait()

            if proc.returncode == 0:
                self._log(f"✅  {model_to_pull} model ready.")
                self._set_prog(80, "AI model ready ✓")
            else:
                self._log(f"⚠   {model_to_pull} pull may have had issues. Will retry on first launch.", YELLOW)
                self._set_prog(80, "Model pull done (check log)")

            # ── Advance to Phase 3 ─────────────────────────────────────────
            self.after(800, lambda: self._advance_to_phase3(license_key, provider, gemini, token, domain, pin, lang))

        except Exception as e:
            self._log(f"❌  Error: {e}", RED)
            self.after(0, lambda: messagebox.showerror("Install Error",
                f"Ollama installation failed:\n{e}\n\nPlease install Ollama manually from ollama.com and re-run setup."))

    def _make_dl_hook(self, start_pct, end_pct, label):
        def hook(block, block_size, total_size):
            if total_size > 0:
                done = block * block_size
                frac = min(done / total_size, 1.0)
                pct  = start_pct + frac * (end_pct - start_pct)
                mb_done = done / 1_000_000
                mb_total = total_size / 1_000_000
                self._set_prog(pct, f"{label}: {mb_done:.0f} / {mb_total:.0f} MB")
        return hook

    # ─────────────────────────────────── Phase 3 — Playwright + FastEmbed ────
    def _advance_to_phase3(self, license_key, provider, gemini, token, domain, pin, lang):
        self._clear_body()
        self.phase = 3
        self._update_dots()
        self._phase_label.config(text="Step 4 of 5 — Browser + NLP Model")
        self._btn_back.config(state="disabled")
        self._btn_next.config(state="disabled", text="Installing...")

        tk.Label(self._body_frame, text="Installing Browser & NLP Model",
                 font=(FONT, 15, "bold"), fg=TEXT, bg=BG).pack(pady=(10, 4))

        self._log_text = tk.Text(self._body_frame, height=14, font=("Consolas", 9),
                                  bg=BG2, fg=GREEN, insertbackground=GREEN,
                                  relief="flat", state="disabled", wrap="word")
        self._log_text.pack(fill="both", expand=True, pady=8)

        self._prog_var = tk.DoubleVar(value=0)
        self._prog_bar = ttk.Progressbar(self._body_frame, variable=self._prog_var,
                                          maximum=100, length=560)
        self._prog_bar.pack(fill="x", pady=4)
        self._prog_label = tk.Label(self._body_frame, text="Starting...",
                                     font=(FONT, 9), fg=SUBTEXT, bg=BG)
        self._prog_label.pack()

        t = threading.Thread(target=self._install_browser_thread,
                             args=(license_key, provider, gemini, token, domain, pin, lang), daemon=True)
        t.start()

    def _install_browser_thread(self, license_key, provider, gemini, token, domain, pin, lang):
        try:
            # ── Playwright Chromium ────────────────────────────────────────
            self._log("⬇   Installing Playwright Chromium (~280 MB)...")
            self._set_prog(5, "Installing Playwright Chromium (~280 MB)...")
            proc = subprocess.Popen(
                [sys.executable, "-m", "playwright", "install", "chromium"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, creationflags=subprocess.CREATE_NO_WINDOW
            )
            for line in proc.stdout:
                line = line.strip()
                if line:
                    self._log(f"   {line}")
            proc.wait()

            if proc.returncode == 0:
                self._log("✅  Playwright Chromium installed.")
                self._set_prog(50, "Chromium ready ✓")
            else:
                self._log("⚠   Playwright had issues — web browsing may be limited.", YELLOW)
                self._set_prog(50, "Chromium (partial)")

            # ── FastEmbed NLP model ────────────────────────────────────────
            self._log("⬇   Downloading FastEmbed NLP model (~130 MB)...")
            self._set_prog(55, "Downloading FastEmbed model (~130 MB)...")
            try:
                from fastembed import TextEmbedding
                _m = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
                list(_m.embed(["warm up"]))   # forces full download
                del _m
                self._log("✅  FastEmbed NLP model ready.")
                self._set_prog(90, "NLP model ready ✓")
            except Exception as e:
                self._log(f"⚠   FastEmbed download issue: {e} — will retry on first command.", YELLOW)
                self._set_prog(90, "FastEmbed (will retry on launch)")

            # ── Download Piper TTS Language Pack ───────────────────────────
            if lang and lang != "English Only":
                self._log(f"⬇   Downloading {lang} Offline Voice Pack (~15 MB)...")
                self._set_prog(92, f"Downloading {lang} Voice Pack...")
                lang_data = self.SUPPORTED_LANGUAGES[lang]
                base_url = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
                onnx_url = base_url + lang_data["piper"] + ".onnx"
                json_url = base_url + lang_data["piper"] + ".onnx.json"
                
                voice_dir = os.path.join(_exe_dir(), "piper_voices")
                os.makedirs(voice_dir, exist_ok=True)
                
                try:
                    urllib.request.urlretrieve(onnx_url, os.path.join(voice_dir, f"{lang_data['code']}.onnx"))
                    urllib.request.urlretrieve(json_url, os.path.join(voice_dir, f"{lang_data['code']}.onnx.json"))
                    self._log(f"✅  {lang} Offline Voice ready.")
                except Exception as e:
                    self._log(f"⚠   Voice pack download failed: {e}", YELLOW)

            # ── Write .env and model_config.yaml ───────────────────────────
            self._log("💾  Saving your configuration...")
            self._set_prog(95, "Saving .env & model_config.yaml...")
            model_to_save = getattr(self, "specs", {}).get("recommended_model", "llama3.2:1b")
            env_content = f"JARVIS_LICENSE_KEY={license_key}\n"
            env_content += f"JARVIS_LICENSE_PROVIDER={provider}\n"
            env_content += f"GEMINI_API_KEY={gemini}\n"

            p_prov = self.model_settings.get("primary_provider", "gemini")
            p_mod  = self.model_settings.get("primary_model", "gemini-flash-latest")
            p_key  = self.model_settings.get("primary_key", "")
            p_env  = self.model_settings.get("primary_env_key")

            b_prov = self.model_settings.get("backup_provider")
            b_mod  = self.model_settings.get("backup_model")
            b_key  = self.model_settings.get("backup_key", "")
            b_env  = self.model_settings.get("backup_env_key")

            env_content += f"PRIMARY_PROVIDER={p_prov}\n"
            env_content += f"PRIMARY_MODEL={p_mod}\n"
            if p_env and p_env != "GEMINI_API_KEY":
                env_content += f"{p_env}={p_key}\n"

            if b_prov:
                env_content += f"BACKUP_PROVIDER={b_prov}\n"
                if b_mod:
                    env_content += f"BACKUP_MODEL={b_mod}\n"
                if b_env and b_env != "GEMINI_API_KEY":
                    env_content += f"{b_env}={b_key}\n"

            env_content += f"NGROK_AUTH_TOKEN={token}\n"
            if domain:
                env_content += f"NGROK_DOMAIN={domain}\n"
            env_content += f"JARVIS_PIN={pin}\n"
            env_content += f"OLLAMA_MODEL={model_to_save}\n"
            env_content += "HF_HUB_DISABLE_SYMLINKS_WARNING=1\n"
            
            if lang and lang != "English Only":
                lang_data = self.SUPPORTED_LANGUAGES[lang]
                env_content += f"JARVIS_LANG_NAME={lang}\n"
                env_content += f"JARVIS_LANG_CODE={lang_data['code']}\n"
                env_content += f"JARVIS_VOICE_ONLINE={lang_data['edge']}\n"

            for name_var, val_var, _ in getattr(self, "extra_api_rows", []):
                k = name_var.get().strip().upper().replace(" ", "_")
                v = val_var.get().strip()
                if k and v:
                    env_content += f"{k}={v}\n"

            with open(_env_path(), "w", encoding="utf-8") as f:
                f.write(env_content)
            self._log("✅  Configuration saved to .env")

            # ── Write model_config.yaml ────────────────────────────────────
            try:
                yaml_path = os.path.join(_exe_dir(), "model_config.yaml")
                fallback_list = ["jarvis-backup", "jarvis-local"] if b_prov else ["jarvis-local"]
                backup_block = f"""  backup:
    provider: {b_prov or "none"}
    model: {b_mod or "none"}
""" if b_prov else ""
                yaml_text = f"""# ==============================================================================
# JARVIS AI OS — UNIVERSAL MODEL ROUTER CONFIGURATION (model_config.yaml)
# Based on Universal API Architecture & Fallback Blueprint
# ==============================================================================

routing_strategy: latency_and_fallback
timeout: 30
num_retries: 2

tiers:
  primary:
    provider: {p_prov}
    model: {p_mod}
    rpm_threshold: 15

{backup_block}  local:
    provider: ollama
    model: {model_to_save}
    api_base: http://localhost:11434/v1

fallbacks:
  jarvis-primary: {fallback_list}
"""
                with open(yaml_path, "w", encoding="utf-8") as yf:
                    yf.write(yaml_text)
                self._log("✅  Configuration saved to model_config.yaml")
            except Exception as e:
                self._log(f"⚠   model_config.yaml save note: {e}", YELLOW)

            # ── Windows Startup Shortcut ───────────────────────────────────
            if getattr(self, "_autostart_var", None) and self._autostart_var.get():
                try:
                    self._log("⚙   Configuring Windows Auto-Start...")
                    exe_path = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(sys.argv[0])
                    work_dir = _exe_dir()
                    ps_script = f"""
                    $WshShell = New-Object -comObject WScript.Shell
                    $Shortcut = $WshShell.CreateShortcut("$env:APPDATA\\Microsoft\\Windows\\Start Menu\\Programs\\Startup\\Jarvis.lnk")
                    $Shortcut.TargetPath = "{exe_path}"
                    $Shortcut.WorkingDirectory = "{work_dir}"
                    $Shortcut.Description = "Jarvis AI Server"
                    $Shortcut.Save()
                    """
                    subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], 
                                   creationflags=subprocess.CREATE_NO_WINDOW)
                    self._log("✅  Added Jarvis to Windows Startup.")
                except Exception as e:
                    self._log(f"⚠   Failed to add to Startup: {e}", YELLOW)

            self._set_prog(100, "Setup complete!")

            self.after(800, lambda: self._advance_to_phase4())

        except Exception as e:
            self._log(f"❌  Error: {e}", RED)
            self.after(0, lambda: messagebox.showerror("Error", str(e)))

    # ─────────────────────────────────────────── Phase 4 — Verify ────────────
    def _advance_to_phase4(self):
        self._clear_body()
        self.phase = 4
        self._update_dots()
        self._phase_label.config(text="Step 5 of 5 — Ready to Launch")
        self._btn_back.config(state="disabled")
        self._btn_next.config(state="normal", text="🚀  Launch Jarvis")

        tk.Label(self._body_frame, text="✅  Setup Complete!",
                 font=(FONT, 20, "bold"), fg=GREEN, bg=BG).pack(pady=(30, 10))
        tk.Label(self._body_frame,
                 text="Jarvis AI is configured and ready. Click Launch to start the server.",
                 font=(FONT, 11), fg=SUBTEXT, bg=BG, wraplength=500).pack(pady=(0, 30))

        model_name = getattr(self, "specs", {}).get("recommended_model", "llama3.2:1b")
        p_name = self._primary_var.get() if hasattr(self, "_primary_var") else "Google Gemini"
        b_name = self._backup_var.get() if hasattr(self, "_backup_var") else "None"
        summary = [
            ("Local Engine",    f"Ollama + {model_name}",         "✅"),
            ("Primary Brain",   p_name,                          "✅"),
            ("Cloud Fallback",  b_name,                          "✅"),
            ("Remote Access",   "Ngrok tunnel configured",       "✅"),
            ("Web Browsing",    "Playwright Chromium",           "✅"),
            ("NLP Routing",     "FastEmbed bge-small-en-v1.5",   "✅"),
            ("Security PIN",    "Configured",                    "✅"),
        ]
        tbl = tk.Frame(self._body_frame, bg=BG2, padx=20, pady=14)
        tbl.pack(fill="x")
        for i, (comp, detail, status) in enumerate(summary):
            tk.Label(tbl, text=status, font=(FONT, 12), fg=GREEN, bg=BG2,
                     width=4).grid(row=i, column=0, padx=4, pady=3, sticky="w")
            tk.Label(tbl, text=comp, font=(FONT, 10, "bold"), fg=TEXT, bg=BG2,
                     width=18, anchor="w").grid(row=i, column=1, padx=4, pady=3, sticky="w")
            tk.Label(tbl, text=detail, font=(FONT, 9), fg=SUBTEXT, bg=BG2,
                     anchor="w").grid(row=i, column=2, padx=4, pady=3, sticky="w")

        tk.Label(self._body_frame,
                 text="Open your phone's browser → scan the QR or enter the Ngrok URL shown in the console.",
                 font=(FONT, 9, "italic"), fg=SUBTEXT, bg=BG, wraplength=500).pack(pady=(20, 0))

    def _finish(self):
        self.destroy()


if __name__ == "__main__":
    run_setup()
