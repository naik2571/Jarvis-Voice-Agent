import sys
import os

# Prevent subprocess crash in --noconsole .exe
if sys.stdout is None:
    sys.stdout = open(os.devnull, 'w')
if sys.stderr is None:
    sys.stderr = open(os.devnull, 'w')
if sys.stdin is None:
    sys.stdin = open(os.devnull, 'r')

import os
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = "1"
os.system('chcp 65001 >nul') # Fix Windows terminal box characters for Hindi
import uvicorn
import socket
import threading
import time
import logging
from server import app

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
    
    try:
        load_dotenv()
        ngrok_token = os.getenv("NGROK_AUTH_TOKEN")
        ngrok_domain = os.getenv("NGROK_DOMAIN")
        
        if not ngrok_token or not ngrok_domain:
            print("\n[WARNING] Ngrok is not fully configured in your .env file!")
            print("Please add NGROK_AUTH_TOKEN and NGROK_DOMAIN to your .env file.")
            print("The local IP will still work, but you won't get a permanent URL.\n")
            return
            
        print("Initializing Secure HTTPS Tunnel (Ngrok)...")
        ngrok.set_auth_token(ngrok_token)
        
        # Start the tunnel with the static domain
        tunnel = ngrok.connect(8000, domain=ngrok_domain)
        
        print("\n==================================================")
        print("   SECURE HTTPS TUNNEL ESTABLISHED! (Mic Enabled) ")
        print("==================================================")
        print("To use the Microphone, open this link on your phone:")
        print(f"--->  {tunnel.public_url}  <---")
        print("==================================================\n")
    except Exception as e:
        print(f"Could not start Ngrok tunnel: {e}")

def thermal_power_failsafe():
    import psutil
    import time
    import os
    try:
        import wmi
    except ImportError:
        wmi = None
        
    while True:
        time.sleep(60)
        try:
            battery = psutil.sensors_battery()
            if battery and not battery.power_plugged and battery.percent < 15:
                print(f"\n[CRITICAL] Battery at {battery.percent}%. Hibernating to protect state.")
                os.system("shutdown /h")
                
            if wmi:
                w = wmi.WMI(namespace="root\\wmi")
                try:
                    temps = w.MSAcpi_ThermalZoneTemperature()
                    for t in temps:
                        celsius = (t.CurrentTemperature / 10.0) - 273.15
                        if celsius > 85.0:
                            print(f"\n[CRITICAL] CPU Temp at {celsius}C. Hibernating to protect hardware.")
                            os.system("shutdown /h")
                except:
                    pass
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

    prevent_sleep()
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
