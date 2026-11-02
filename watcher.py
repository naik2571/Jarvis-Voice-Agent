import psutil
import time
import threading

class SystemWatcher:
    def __init__(self, speech_module):
        self.speech = speech_module
        
        # Danger Thresholds
        self.cpu_threshold = 90.0
        self.memory_threshold = 85.0
        self.battery_threshold = 20.0
        
        self.watcher_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.watcher_thread.start()
        print("Proactive Watcher Module initialized in background.")
        
    def _monitor_loop(self):
        # Give the system 30 seconds to boot up before starting checks
        time.sleep(30)
        
        while True:
            # Check RAM
            mem = psutil.virtual_memory()
            if mem.percent > self.memory_threshold:
                self.speech.speak(f"Sir, your system memory is almost full at {int(mem.percent)} percent.")
                
            # Check Battery (Only applies to laptops)
            if hasattr(psutil, "sensors_battery"):
                battery = psutil.sensors_battery()
                if battery:
                    if battery.percent < self.battery_threshold and not battery.power_plugged:
                        self.speech.speak(f"Sir, your battery is critically low at {battery.percent} percent. Please plug into a power source.")
            
            # Wait 60 seconds before checking again
            time.sleep(60)
