"""
feedback_manager.py — Jarvis Customer Feedback & Review Prompt System
Triggers:
1. Exactly after 7 days (when the initial trial / first week of usage ends).
2. Recursively every 30 days thereafter to check satisfaction.
Runs asynchronously in a background thread so server boot is never delayed.
"""
import os
import sys
import time
import json
import threading

def _exe_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

META_FILE = os.path.join(_exe_dir(), ".user_meta.json")
FEEDBACK_LOG = os.path.join(_exe_dir(), "user_feedback.json")

SEVEN_DAYS = 7 * 86400
THIRTY_DAYS = 30 * 86400


def _load_meta() -> dict:
    if os.path.exists(META_FILE):
        try:
            with open(META_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    # Initialize fresh metadata
    now = time.time()
    meta = {
        "installed_at": now,
        "first_run": now,
        "last_feedback_prompt": 0,
        "prompt_count": 0,
        "feedback_given": False
    }
    _save_meta(meta)
    return meta


def _save_meta(meta: dict):
    try:
        with open(META_FILE, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)
    except Exception:
        pass


def check_and_prompt_feedback():
    """
    Checks if 7 days or recurring 30 days have passed.
    Launches modern feedback popup in a background thread if due.
    """
    meta = _load_meta()
    now = time.time()
    installed_at = meta.get("installed_at", now)
    last_prompt = meta.get("last_feedback_prompt", 0)
    prompt_count = meta.get("prompt_count", 0)

    should_prompt = False
    reason = ""

    # 1. First trigger: 7 days after installation
    if prompt_count == 0 and (now - installed_at) >= SEVEN_DAYS:
        should_prompt = True
        reason = "7_day_trial_end"

    # 2. Recursive trigger: Every 30 days after the last prompt
    elif prompt_count > 0 and (now - last_prompt) >= THIRTY_DAYS:
        should_prompt = True
        reason = "30_day_recursive"

    if should_prompt:
        # Delay 8 seconds after boot so UI/server initializes first
        def delayed_show():
            time.sleep(8)
            _show_feedback_ui(meta, reason)

        threading.Thread(target=delayed_show, daemon=True).start()


def _show_feedback_ui(meta: dict, reason: str):
    try:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.title("Jarvis AI — How are we doing?")
        root.geometry("480x420")
        root.resizable(False, False)
        root.configure(bg="#0f0f13")
        root.eval("tk::PlaceWindow . center")

        # Bring to front
        root.attributes("-topmost", True)
        root.after_idle(root.attributes, "-topmost", False)

        FONT = "Segoe UI"
        BG = "#0f0f13"
        BG2 = "#1a1a22"
        BG3 = "#242430"
        ACCENT = "#a8c7fa"
        TEXT = "#e8eaed"
        SUBTEXT = "#9aa0a6"

        header_title = "Enjoying Jarvis AI?" if reason == "7_day_trial_end" else "Monthly Jarvis Check-in"
        sub_title = "Your first week is complete! We'd love your thoughts to keep making Jarvis better." if reason == "7_day_trial_end" else "Help us build the future of desktop AI. What can we improve?"

        tk.Label(root, text="⚡  JARVIS AI FEEDBACK", font=(FONT, 11, "bold"), fg=ACCENT, bg=BG).pack(pady=(16, 2))
        tk.Label(root, text=header_title, font=(FONT, 15, "bold"), fg=TEXT, bg=BG).pack()
        tk.Label(root, text=sub_title, font=(FONT, 9), fg=SUBTEXT, bg=BG, wraplength=420).pack(pady=(4, 14))

        # Rating Frame (1 to 5 Stars)
        rate_frame = tk.Frame(root, bg=BG)
        rate_frame.pack(pady=4)
        tk.Label(rate_frame, text="Your Rating:", font=(FONT, 10, "bold"), fg=TEXT, bg=BG).pack(side="left", padx=8)

        rating_var = tk.IntVar(value=5)
        for i, emoji in [(1, "★ 1"), (2, "★ 2"), (3, "★ 3"), (4, "★ 4"), (5, "★ 5 (Loved it!)")]:
            rb = tk.Radiobutton(rate_frame, text=emoji, value=i, variable=rating_var,
                                font=(FONT, 9), fg=TEXT, bg=BG, selectcolor=BG2,
                                activebackground=BG, activeforeground=ACCENT, cursor="hand2")
            rb.pack(side="left", padx=4)

        # Comment Box
        tk.Label(root, text="What features or improvements would you like next?", font=(FONT, 9, "bold"), fg=TEXT, bg=BG).pack(pady=(12, 4), anchor="w", padx=30)
        txt_comment = tk.Text(root, height=5, width=48, font=(FONT, 10), bg=BG3, fg=TEXT, insertbackground=ACCENT, relief="flat")
        txt_comment.pack(padx=30, fill="x")

        # Email for response (optional)
        email_frame = tk.Frame(root, bg=BG)
        email_frame.pack(fill="x", padx=30, pady=(10, 14))
        tk.Label(email_frame, text="Your Email (Optional):", font=(FONT, 9), fg=SUBTEXT, bg=BG).pack(side="left")
        entry_email = tk.Entry(email_frame, font=(FONT, 9), bg=BG3, fg=TEXT, insertbackground=ACCENT, relief="flat", width=26)
        entry_email.pack(side="right")

        def submit():
            rating = rating_var.get()
            comment = txt_comment.get("1.0", "end").strip()
            email = entry_email.get().strip()

            feedback_entry = {
                "timestamp": time.time(),
                "date": time.strftime("%Y-%m-%d %H:%M:%S"),
                "reason": reason,
                "rating": rating,
                "comment": comment,
                "email": email
            }

            # Save locally
            try:
                submissions = []
                if os.path.exists(FEEDBACK_LOG):
                    with open(FEEDBACK_LOG, "r", encoding="utf-8") as f:
                        submissions = json.load(f)
                submissions.append(feedback_entry)
                with open(FEEDBACK_LOG, "w", encoding="utf-8") as f:
                    json.dump(submissions, f, indent=2)
            except Exception:
                pass

            # Update meta
            meta["last_feedback_prompt"] = time.time()
            meta["prompt_count"] = meta.get("prompt_count", 0) + 1
            meta["feedback_given"] = True
            _save_meta(meta)

            messagebox.showinfo("Thank you!", "Thank you for your feedback! It helps us make Jarvis even smarter.")
            root.destroy()

        def remind_later():
            # Remind in 2 days
            meta["last_feedback_prompt"] = time.time() - (THIRTY_DAYS - (2 * 86400))
            _save_meta(meta)
            root.destroy()

        btn_frame = tk.Frame(root, bg=BG)
        btn_frame.pack(fill="x", padx=30, pady=8)

        tk.Button(btn_frame, text="Submit Feedback", font=(FONT, 10, "bold"), bg=ACCENT, fg=BG,
                  relief="flat", cursor="hand2", padx=16, pady=5, command=submit).pack(side="right", padx=(6, 0))

        tk.Button(btn_frame, text="Remind Me Later", font=(FONT, 9), bg=BG3, fg=SUBTEXT,
                  relief="flat", cursor="hand2", padx=10, pady=5, command=remind_later).pack(side="right")

        root.mainloop()
    except Exception as e:
        print(f"[FEEDBACK] UI Error: {e}")


if __name__ == "__main__":
    # Test runner: simulate trigger
    print("Testing feedback prompt UI...")
    test_meta = {"installed_at": time.time() - SEVEN_DAYS, "prompt_count": 0}
    _show_feedback_ui(test_meta, "7_day_trial_end")
