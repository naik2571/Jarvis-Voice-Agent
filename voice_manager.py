import customtkinter as ctk
import os
import threading
import time

# Set UI Theme based on OS Default
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

class VoiceDownloaderApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        self.title("Jarvis - Voice & Language Manager")
        self.geometry("500x380")
        self.resizable(False, False)
        
        # Header
        self.header_label = ctk.CTkLabel(self, text="Offline Voice Packs", font=ctk.CTkFont(size=24, weight="bold"))
        self.header_label.pack(pady=(20, 5))
        
        self.sub_label = ctk.CTkLabel(self, text="Select a high-quality neural voice pack to download to your PC.", text_color="gray")
        self.sub_label.pack(pady=(0, 20))
        
        # Voices List
        self.voices = [
            {"name": "English (US) - Female", "size": "21 MB", "id": "en_us_female"},
            {"name": "English (UK) - Male", "size": "23 MB", "id": "en_uk_male"},
            {"name": "Spanish (ES) - Female", "size": "19 MB", "id": "es_es_female"},
            {"name": "Japanese (JP) - Female", "size": "24 MB", "id": "ja_jp_female"}
        ]
        
        self.selected_voice = ctk.StringVar(value="en_us_female")
        
        # Create Radio Buttons for each voice
        self.radio_frame = ctk.CTkFrame(self)
        self.radio_frame.pack(pady=10, padx=40, fill="both", expand=True)
        
        for voice in self.voices:
            rb = ctk.CTkRadioButton(
                self.radio_frame, 
                text=f"{voice['name']}  ({voice['size']})", 
                variable=self.selected_voice, 
                value=voice['id']
            )
            rb.pack(pady=12, padx=20, anchor="w")
            
        # Progress Bar (Hidden by default)
        self.progress = ctk.CTkProgressBar(self, mode="determinate")
        self.progress.pack(pady=(15, 5), padx=40, fill="x")
        self.progress.set(0)
        self.progress_label = ctk.CTkLabel(self, text="", text_color="gray", font=ctk.CTkFont(size=11))
        self.progress_label.pack(pady=0)
        
        # Download Button
        self.download_btn = ctk.CTkButton(self, text="Download & Apply Voice", command=self.start_download)
        self.download_btn.pack(pady=(10, 20))
        
    def start_download(self):
        # Disable button to prevent double-clicking
        self.download_btn.configure(state="disabled")
        vid = self.selected_voice.get()
        vname = next(v["name"] for v in self.voices if v["id"] == vid)
        
        # Start download in a background thread so UI doesn't freeze!
        threading.Thread(target=self._mock_download_process, args=(vname, vid)).start()
        
    def _mock_download_process(self, vname, vid):
        self.progress_label.configure(text=f"Connecting to server...")
        time.sleep(1)
        
        # Simulate a real download
        for i in range(1, 101):
            time.sleep(0.04) # Simulate network speed
            self.progress.set(i / 100)
            self.progress_label.configure(text=f"Downloading {vname}... {i}%")
            
        self.progress_label.configure(text=f"Extracting neural network weights...")
        time.sleep(1.5)
        
        # Save preference to a mock config
        with open("voice_config.txt", "w") as f:
            f.write(vid)
            
        self.progress_label.configure(text=f"Success! {vname} is now your default voice.", text_color="green")
        self.download_btn.configure(text="Installed", state="disabled", fg_color="green")

def list_available_voices():
    """Returns the list of available neural voice packages."""
    return [
        {"name": "English (US) - Female", "size": "21 MB", "id": "en_us_female"},
        {"name": "English (UK) - Male", "size": "23 MB", "id": "en_uk_male"},
        {"name": "Spanish (ES) - Female", "size": "19 MB", "id": "es_es_female"},
        {"name": "Japanese (JP) - Female", "size": "24 MB", "id": "ja_jp_female"}
    ]

if __name__ == "__main__":
    app = VoiceDownloaderApp()
    app.mainloop()

