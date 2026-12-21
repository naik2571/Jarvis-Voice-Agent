import sys
import os

# Prevent subprocess crash in --noconsole .exe
if sys.stdout is None:
    sys.stdout = open(os.devnull, 'w')
if sys.stderr is None:
    sys.stderr = open(os.devnull, 'w')
if sys.stdin is None:
    sys.stdin = open(os.devnull, 'r')

os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = "1"
os.system('chcp 65001 >nul') # Fix Windows terminal box characters for Hindi
import uvicorn
import socket
import threading
import time
import logging
from graph_server import app

# Set up logging to bypass Uvicorn's buffer
logger = logging.getLogger("JarvisMonitor")
logger.setLevel(logging.INFO)
ch = logging.StreamHandler()
ch.setFormatter(logging.Formatter('%(message)s'))
logger.addHandler(ch)

def get_local_ip():
    # First try the UDP routing method
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        pass
        
    # Fallback: scan all active adapters on the Windows machine
    try:
        hostname = socket.gethostname()
        _, _, ips = socket.gethostbyname_ex(hostname)
        for ip in ips:
            if not ip.startswith("127.") and not ip.startswith("169.254."):
                return ip
    except Exception:
        pass
        
    return "127.0.0.1"

def monitor_ip(initial_ip):
    while True:
        time.sleep(5) 
        current_ip = get_local_ip()
        
        # Don't trigger a warning if the Wi-Fi just briefly disconnected
        if current_ip == "127.0.0.1":
            continue
            
        if current_ip != initial_ip:
            # Play a system beep sound to physically alert the user
            print('\a', end='', flush=True) 
            
            logger.warning("\n==================================================")
            logger.warning(" [WARNING] Wi-Fi IP Address Changed!")
            logger.warning(f" [WARNING] Old URL: http://{initial_ip}:8000")
            logger.warning(f" [WARNING] New URL: http://{current_ip}:8000")
            logger.warning(" Please refresh your phone's browser to the New URL!")
            logger.warning("==================================================\n")
            
            initial_ip = current_ip

def start_ngrok_tunnel():
    from pyngrok import ngrok
    from dotenv import load_dotenv
    import os

    load_dotenv()
    ngrok_token = os.getenv("NGROK_AUTH_TOKEN")
    ngrok_domain = os.getenv("NGROK_DOMAIN")

    if not ngrok_token or not ngrok_domain:
        print("\n[WARNING] Ngrok is not fully configured in your .env file!")
        print("Please add NGROK_AUTH_TOKEN and NGROK_DOMAIN to your .env file.")
        print("The local IP will still work, but you won't get a permanent URL.\n")
        return

    ngrok.set_auth_token(ngrok_token)
    backoff = 5  # seconds

    while True:
        try:
            print("Initializing Secure HTTPS Tunnel (Ngrok)...")
            tunnel = ngrok.connect(8000, domain=ngrok_domain)
            backoff = 5  # reset on successful connect

            print("\n==================================================")
            print("   SECURE HTTPS TUNNEL ESTABLISHED! (Mic Enabled) ")
            print("==================================================")
            print("To use the Microphone, open this link on your phone:")
            print(f"--->  {tunnel.public_url}  <---")
            print("==================================================\n")

            # Block this thread until the underlying ngrok process exits
            ngrok.get_ngrok_process().proc.wait()
            print("[WARNING] Ngrok tunnel closed unexpectedly. Reconnecting...")
        except Exception as e:
            print(f"[WARNING] Ngrok error: {e}. Retrying in {backoff}s...")
            time.sleep(backoff)
            backoff = min(backoff * 2, 120)  # exponential backoff, max 2 min


def thermal_power_failsafe():
    import psutil
    import time
    import os
    import subprocess
    try:
        import wmi
    except ImportError:
        wmi = None
        
    wmi_client = None
    if wmi:
        try:
            wmi_client = wmi.WMI(namespace="root\\wmi")
        except Exception:
            wmi_client = None

    while True:
        time.sleep(60)
        try:
            battery = psutil.sensors_battery()
            if battery and not battery.power_plugged and battery.percent < 15:
                print(f"\n[CRITICAL] Battery at {battery.percent}%. Hibernating to protect state.")
                subprocess.run(["shutdown", "/h"], shell=False)  # NEW-01: no shell spawning
                
            if wmi_client is not None:
                try:
                    temps = wmi_client.MSAcpi_ThermalZoneTemperature()
                    for t in temps:
                        celsius = (t.CurrentTemperature / 10.0) - 273.15
                        if celsius > 85.0:
                            print(f"\n[CRITICAL] CPU Temp at {celsius}C. Hibernating to protect hardware.")
                            subprocess.run(["shutdown", "/h"], shell=False)  # NEW-01: no shell spawning
                except Exception:
                    # Re-create WMI client only if the COM connection drops
                    try:
                        wmi_client = wmi.WMI(namespace="root\\wmi")
                    except Exception:
                        wmi_client = None
        except Exception:
            pass

def prevent_sleep():
    try:
        import ctypes
        # ES_CONTINUOUS = 0x80000000, ES_SYSTEM_REQUIRED = 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
        print(" [SYSTEM] Deep Sleep Override Active. PC will stay awake.")
    except Exception as e:
        pass

if __name__ == "__main__":
    try:
        import setup_wizard
        setup_wizard.run_setup()
    except Exception as e:
        print("Setup wizard skipped:", e)

    # ── Subscription License Check (Gumroad / Lemon Squeezy) ──
    try:
        from dotenv import load_dotenv
        load_dotenv()
        license_key = os.getenv("JARVIS_LICENSE_KEY")
        provider = os.getenv("JARVIS_LICENSE_PROVIDER")
        if license_key:
            from license_manager import check_license
            is_valid, msg, prov = check_license(license_key, preferred_provider=provider)
            if not is_valid:
                print(f"\n[FATAL] SUBSCRIPTION INACTIVE: {msg}")
                try:
                    import tkinter as tk
                    from tkinter import messagebox
                    root = tk.Tk()
                    root.withdraw()
                    messagebox.showerror(
                        "Subscription Inactive",
                        f"Your Jarvis subscription could not be verified:\n\n{msg}\n\n"
                        "Please renew your subscription on Gumroad or Lemon Squeezy to continue using Jarvis."
                    )
                    root.destroy()
                except Exception:
                    pass
                sys.exit(1)
            else:
                print(f" [SYSTEM] Subscription active ({prov}): {msg}")
    except Exception as e:
        print(f"[SYSTEM] License check notice: {e}")

    prevent_sleep()

    # Note: Ollama auto-start is already triggered once by LocalEngine.__init__()
    # during graph_server -> graph_orchestrator import. No duplicate thread needed here.

    # ── Feedback & Review Check (7-Day Trial-End & 30-Day Recurring) ──
    try:
        from feedback_manager import check_and_prompt_feedback
        check_and_prompt_feedback()
    except Exception as e:
        print(f"[SYSTEM] Feedback tracker notice: {e}")

    # P3/PERF-NEW: Eager-load the FastEmbed NLP routing model at startup.
    # Without this, the very first user command freezes for 4-8 seconds while
    # the 130MB BAAI/bge-small-en-v1.5 model is downloaded and loaded into RAM.
    try:
        print("[SYSTEM] Pre-loading NLP routing model (first-time may download ~130MB)...")
        from graph_orchestrator import _get_fastembed_similarity
        _get_fastembed_similarity("warm up", ["test intent"])
        print("[SYSTEM] NLP model ready.")
    except Exception as e:
        print(f"[SYSTEM] FastEmbed pre-load skipped (will load on first request): {e}")

    local_ip = get_local_ip()
    
    print("==================================================")
    print("   JARVIS SMART REMOTE SERVER INITIALIZING...   ")
    print("==================================================")
    print("To control your PC from your phone (No Mic):")
    print("1. [Optional] If you are at home, you can use the Local Link.")
    print("2. Open your phone's web browser.")
    print(f"3. Navigate to: http://{local_ip}:8000")
    print("==================================================")
    
    # Start Ngrok Tunnel thread
    threading.Thread(target=start_ngrok_tunnel, daemon=True).start()
    
    # Start IP monitor thread
    monitor_thread = threading.Thread(target=monitor_ip, args=(local_ip,), daemon=True)
    monitor_thread.start()
    threading.Thread(target=thermal_power_failsafe, daemon=True).start()
    
    # Run the FastAPI server on all interfaces so the phone can connect
    uvicorn.run(app, host="0.0.0.0", port=8000)
