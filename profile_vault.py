"""
profile_vault.py — Dynamic User Profile & Form Autofill Vault for Jarvis AI.
Manages user profile parameters (First Name, Last Name, Full Name, Email, Phone,
Company, Address, Username), persists them into the .env file, and pops up an
interactive configuration GUI when details are needed for the first time.
"""

import os
import re

ENV_PATH = os.path.join(os.path.dirname(__file__), ".env")

PROFILE_KEYS = {
    "first_name": "USER_FIRST_NAME",
    "last_name": "USER_LAST_NAME",
    "full_name": "USER_FULL_NAME",
    "email": "USER_EMAIL",
    "phone": "USER_PHONE",
    "company": "USER_COMPANY",
    "address": "USER_ADDRESS",
    "username": "USER_USERNAME"
}


def load_env_dict():
    """Reads the current .env file into a dictionary preserving raw lines."""
    env_vars = {}
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    env_vars[key.strip()] = val.strip().strip('"').strip("'")
    return env_vars


def save_env_values(new_vars: dict):
    """
    Updates or appends keys in .env without overwriting other variables.
    Also updates os.environ live so changes take effect immediately in-memory.
    """
    existing_lines = []
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, "r", encoding="utf-8") as f:
            existing_lines = f.readlines()

    keys_to_update = set(new_vars.keys())
    updated_lines = []

    for line in existing_lines:
        trimmed = line.strip()
        if trimmed and not trimmed.startswith("#") and "=" in trimmed:
            k = trimmed.split("=", 1)[0].strip()
            if k in keys_to_update:
                val = new_vars[k]
                updated_lines.append(f'{k}="{val}"\n' if " " in str(val) else f"{k}={val}\n")
                keys_to_update.remove(k)
                continue
        updated_lines.append(line)

    # Append any brand-new keys
    for k in keys_to_update:
        val = new_vars[k]
        val_str = f'"{val}"' if " " in str(val) else str(val)
        updated_lines.append(f"{k}={val_str}\n")

    with open(ENV_PATH, "w", encoding="utf-8") as f:
        f.writelines(updated_lines)

    # Live in-memory sync
    for k, v in new_vars.items():
        os.environ[k] = str(v)


def get_user_profile():
    """Returns the current profile dictionary with smart auto-derivation."""
    env_dict = load_env_dict()
    profile = {}
    for friendly_name, env_key in PROFILE_KEYS.items():
        val = os.environ.get(env_key) or env_dict.get(env_key, "")
        profile[friendly_name] = val

    # Smart auto-derivation:
    # 1. If full_name exists but first/last are missing, split automatically
    if profile.get("full_name") and not profile.get("first_name"):
        parts = profile["full_name"].strip().split(" ", 1)
        profile["first_name"] = parts[0]
        if len(parts) > 1 and not profile.get("last_name"):
            profile["last_name"] = parts[1]

    # 2. If first_name exists but full_name is missing, combine automatically
    if profile.get("first_name") and not profile.get("full_name"):
        profile["full_name"] = f"{profile.get('first_name', '')} {profile.get('last_name', '')}".strip()

    # Backwards compatibility alias:
    profile["name"] = profile.get("full_name") or profile.get("first_name") or ""
    return profile


def is_profile_configured():
    """Checks whether the minimum essential profile (Name or Email) is configured."""
    prof = get_user_profile()
    return bool(prof.get("first_name") or prof.get("full_name") or prof.get("email"))


def resolve_autofill_parameters(prompt: str, base_profile: dict = None) -> dict:
    """
    Dynamically extracts explicit field values from user's spoken/typed command
    (e.g., 'fill form with name Jane Doe and email jane@example.com'),
    prioritizing prompt arguments over stored profile defaults.
    """
    if base_profile is None:
        base_profile = get_user_profile()

    resolved = dict(base_profile)

    # 1. Extract email
    email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', prompt)
    if email_match:
        resolved["email"] = email_match.group(0)

    # 2. Extract phone
    phone_match = re.search(r'(?:phone|mobile|tel|contact)\s*(?:is|=|:|\s+)\s*([\+0-9\s\-]{7,16})', prompt, re.IGNORECASE)
    if phone_match:
        resolved["phone"] = phone_match.group(1).strip()

    # 3. Extract explicit first/last or full name
    fn_match = re.search(r'(?:first\s*name)\s*(?:is|=|:|\s+)\s*([A-Za-z]+)', prompt, re.IGNORECASE)
    if fn_match:
        resolved["first_name"] = fn_match.group(1).strip()

    ln_match = re.search(r'(?:last\s*name)\s*(?:is|=|:|\s+)\s*([A-Za-z]+)', prompt, re.IGNORECASE)
    if ln_match:
        resolved["last_name"] = ln_match.group(1).strip()

    name_match = re.search(r'(?:name)\s*(?:is|=|:|\s+)\s*([A-Za-z\s]+?)(?=\s+(?:and|with|email|phone|company|address)|$)', prompt, re.IGNORECASE)
    if name_match and not (fn_match or ln_match):
        raw_name = name_match.group(1).strip()
        if raw_name:
            resolved["full_name"] = raw_name
            parts = raw_name.split(" ", 1)
            resolved["first_name"] = parts[0]
            resolved["last_name"] = parts[1] if len(parts) > 1 else ""

    # 4. Extract company
    comp_match = re.search(r'(?:company|org|organization)\s*(?:is|=|:|\s+)\s*([A-Za-z0-9\s]+?)(?=\s+(?:and|with|email|phone)|$)', prompt, re.IGNORECASE)
    if comp_match:
        resolved["company"] = comp_match.group(1).strip()

    # Auto-derive consistency
    if resolved.get("first_name") and resolved.get("last_name") and not resolved.get("full_name"):
        resolved["full_name"] = f"{resolved['first_name']} {resolved['last_name']}".strip()
    elif resolved.get("full_name") and not resolved.get("first_name"):
        parts = resolved["full_name"].split(" ", 1)
        resolved["first_name"] = parts[0]
        if len(parts) > 1:
            resolved["last_name"] = parts[1]

    resolved["name"] = resolved.get("full_name") or resolved.get("first_name") or ""
    return resolved


def prompt_profile_gui(parent_title="Jarvis Profile & Autofill Setup"):
    """
    Spawns an interactive, modern Tkinter modal dialog asking the user
    for their profile details. Persists to .env upon clicking Save.
    """
    try:
        import tkinter as tk
        from tkinter import ttk, messagebox
    except ImportError:
        print("[VAULT] Tkinter not available for profile prompt.")
        return get_user_profile()

    current_prof = get_user_profile()
    result = {}

    root = tk.Tk()
    root.title(parent_title)
    root.geometry("480x580")
    root.resizable(False, False)
    root.attributes("-topmost", True)

    # Theme Colors
    bg_color = "#0F172A"       # Dark Slate Navy
    card_bg = "#1E293B"        # Card Background
    text_color = "#F8FAFC"     # Primary Text
    accent_color = "#38BDF8"   # Bright Blue Accent
    input_bg = "#0F172A"
    btn_save_bg = "#0284C7"
    btn_cancel_bg = "#475569"

    root.configure(bg=bg_color)

    # Header
    header_frame = tk.Frame(root, bg=bg_color)
    header_frame.pack(fill="x", padx=24, pady=(18, 8))

    title_lbl = tk.Label(
        header_frame,
        text="Jarvis Autofill Profile Setup",
        font=("Helvetica", 15, "bold"),
        fg=text_color,
        bg=bg_color
    )
    title_lbl.pack(anchor="w")

    subtitle_lbl = tk.Label(
        header_frame,
        text="Stored securely in .env for dynamic web form and login filling.",
        font=("Helvetica", 8),
        fg="#94A3B8",
        bg=bg_color
    )
    subtitle_lbl.pack(anchor="w", pady=(2, 0))

    # Form Container
    form_frame = tk.Frame(root, bg=card_bg, padx=18, pady=12)
    form_frame.pack(fill="both", expand=True, padx=20, pady=8)

    entries = {}

    # Top Row: First Name & Last Name side by side
    name_row = tk.Frame(form_frame, bg=card_bg)
    name_row.pack(fill="x", pady=3)

    # First Name
    fn_col = tk.Frame(name_row, bg=card_bg)
    fn_col.pack(side="left", fill="x", expand=True, padx=(0, 6))
    tk.Label(fn_col, text="First Name", font=("Helvetica", 8, "bold"), fg="#CBD5E1", bg=card_bg, anchor="w").pack(fill="x")
    fn_entry = tk.Entry(fn_col, font=("Helvetica", 9), bg=input_bg, fg=text_color, insertbackground=accent_color,
                        relief="flat", highlightthickness=1, highlightcolor=accent_color, highlightbackground="#334155")
    fn_entry.insert(0, current_prof.get("first_name", ""))
    fn_entry.pack(fill="x", ipady=3, pady=(2, 0))
    entries["first_name"] = fn_entry

    # Last Name
    ln_col = tk.Frame(name_row, bg=card_bg)
    ln_col.pack(side="right", fill="x", expand=True, padx=(6, 0))
    tk.Label(ln_col, text="Last Name", font=("Helvetica", 8, "bold"), fg="#CBD5E1", bg=card_bg, anchor="w").pack(fill="x")
    ln_entry = tk.Entry(ln_col, font=("Helvetica", 9), bg=input_bg, fg=text_color, insertbackground=accent_color,
                        relief="flat", highlightthickness=1, highlightcolor=accent_color, highlightbackground="#334155")
    ln_entry.insert(0, current_prof.get("last_name", ""))
    ln_entry.pack(fill="x", ipady=3, pady=(2, 0))
    entries["last_name"] = ln_entry

    # Full Name Row
    fn_row = tk.Frame(form_frame, bg=card_bg)
    fn_row.pack(fill="x", pady=3)
    tk.Label(fn_row, text="Full Name (for single-name form fields)", font=("Helvetica", 8, "bold"), fg="#CBD5E1", bg=card_bg, anchor="w").pack(fill="x")
    full_entry = tk.Entry(fn_row, font=("Helvetica", 9), bg=input_bg, fg=text_color, insertbackground=accent_color,
                          relief="flat", highlightthickness=1, highlightcolor=accent_color, highlightbackground="#334155")
    full_entry.insert(0, current_prof.get("full_name", ""))
    full_entry.pack(fill="x", ipady=3, pady=(2, 0))
    entries["full_name"] = full_entry

    # Auto-sync full name if empty when typing first/last
    def auto_sync_full_name(*args):
        if not full_entry.get().strip():
            fn = fn_entry.get().strip()
            ln = ln_entry.get().strip()
            if fn or ln:
                full_entry.delete(0, tk.END)
                full_entry.insert(0, f"{fn} {ln}".strip())

    # Remaining Fields
    other_fields = [
        ("Email Address", "email", current_prof.get("email", "")),
        ("Phone Number", "phone", current_prof.get("phone", "")),
        ("Company / School", "company", current_prof.get("company", "")),
        ("Address / City", "address", current_prof.get("address", "")),
        ("Preferred Username", "username", current_prof.get("username", "")),
    ]

    for label_text, key_name, default_val in other_fields:
        row_frame = tk.Frame(form_frame, bg=card_bg)
        row_frame.pack(fill="x", pady=3)

        lbl = tk.Label(row_frame, text=label_text, font=("Helvetica", 8, "bold"), fg="#CBD5E1", bg=card_bg, anchor="w")
        lbl.pack(fill="x")

        entry = tk.Entry(
            row_frame,
            font=("Helvetica", 9),
            bg=input_bg,
            fg=text_color,
            insertbackground=accent_color,
            relief="flat",
            highlightthickness=1,
            highlightcolor=accent_color,
            highlightbackground="#334155"
        )
        entry.insert(0, default_val)
        entry.pack(fill="x", ipady=3, pady=(2, 0))
        entries[key_name] = entry

    # Button Bar
    def on_save():
        new_env_map = {}
        # Ensure full_name is populated if user only provided first and last
        fn_val = entries["first_name"].get().strip()
        ln_val = entries["last_name"].get().strip()
        full_val = entries["full_name"].get().strip()
        if not full_val and (fn_val or ln_val):
            full_val = f"{fn_val} {ln_val}".strip()
            entries["full_name"].delete(0, tk.END)
            entries["full_name"].insert(0, full_val)

        for k_name, entry_widget in entries.items():
            val = entry_widget.get().strip()
            result[k_name] = val
            env_key = PROFILE_KEYS[k_name]
            new_env_map[env_key] = val

        save_env_values(new_env_map)
        messagebox.showinfo("Profile Saved", "Your profile details have been saved into .env successfully!", parent=root)
        root.destroy()

    def on_cancel():
        root.destroy()

    btn_frame = tk.Frame(root, bg=bg_color)
    btn_frame.pack(fill="x", padx=24, pady=(6, 16))

    save_btn = tk.Button(
        btn_frame,
        text="Save Profile to .env",
        font=("Helvetica", 10, "bold"),
        bg=btn_save_bg,
        fg="white",
        activebackground="#0369A1",
        activeforeground="white",
        relief="flat",
        cursor="hand2",
        command=on_save
    )
    save_btn.pack(side="right", ipady=5, ipadx=14)

    cancel_btn = tk.Button(
        btn_frame,
        text="Skip / Close",
        font=("Helvetica", 9),
        bg=btn_cancel_bg,
        fg="white",
        activebackground="#334155",
        activeforeground="white",
        relief="flat",
        cursor="hand2",
        command=on_cancel
    )
    cancel_btn.pack(side="right", padx=(0, 10), ipady=5, ipadx=10)

    # Focus first entry
    fn_entry.focus_set()

    root.mainloop()
    return result if result else get_user_profile()


if __name__ == "__main__":
    print("Testing Profile Vault...")
    p = get_user_profile()
    print("Current Profile in .env:", p)
    print("Is Configured:", is_profile_configured())
