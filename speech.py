import os
import sounddevice as sd
import numpy as np
import soundfile as sf
import io
import time
from google import genai
from google.genai import types

class SpeechModule:
    def __init__(self):
        print("Initializing Cloud Speech-to-Text Engine (0% CPU)...")
        self.sample_rate = 16000
        
        # We use Gemini's Multimodal Audio capabilities to transcribe!
        self.client = genai.Client()
        
        # Load Voice Biometrics Engine
        from voice_id import VoiceID
        self.voice_id = VoiceID()
        
        # Echo Cancellation Flag
        self.is_speaking = False

    def speak(self, text: str):
        print(f"FRIDAY: {text}")
        self.is_speaking = True
        try:
            import pyttsx3
            engine = pyttsx3.init()
            voices = engine.getProperty('voices')
            if len(voices) > 1:
                engine.setProperty('voice', voices[1].id)
            engine.setProperty('rate', 175)
            engine.say(text)
            engine.runAndWait()
        except Exception as e:
            print(f"TTS Error: {e}")
        finally:
            self.is_speaking = False

    def record_audio(self, duration=3):
        # Hardware-level synchronous recording (uses 0% CPU while blocking)
        recording = sd.rec(int(duration * self.sample_rate), samplerate=self.sample_rate, channels=1, dtype='float32')
        sd.wait()
        return np.squeeze(recording)

    def listen_continuously(self, wake_word="friday"):
        print(f"Listening for '{wake_word}' (Extreme CPU Saver Mode)...")
        
        while True:
            while self.is_speaking:
                time.sleep(0.5)
                
            audio = self.record_audio(duration=3)
            rms_volume = np.sqrt(np.mean(audio**2))
            
            meter_bars = int(rms_volume * 100)
            meter = "|" * min(meter_bars, 20)
            print(f"\r[Ambient Noise: {rms_volume:.3f} {meter:<20}]", end="", flush=True)
            
            # The user's room has a massive noise floor (up to 0.33)
            # We must set the threshold to 0.40 so it only triggers when they speak loudly
            if rms_volume < 0.40:
                continue
                
            print("\n[Voice Threshold Broken. Uploading to Cloud...]")
            text = self.transcribe(audio).lower()
            
            if wake_word.lower() in text:
                print(f"\n*** {wake_word.upper()} DETECTED! ***")
                self.speak("Yes?")
                
                while self.is_speaking:
                    time.sleep(0.1)
                
                print("Listening for command...")
                command_audio = self.record_audio(duration=5)
                
                if hasattr(self, "voice_id") and self.voice_id.enabled:
                    print("Verifying speaker biometrics...")
                    if not self.voice_id.verify_user(command_audio, self.sample_rate):
                        print("INTRUDER REJECTED.")
                        self.speak("Voice biometric mismatch. Intruder detected. Ignoring command.")
                        continue
                        
                command_text = self.transcribe(command_audio)
                print(f"User heard: {command_text}")
                return command_text

    def transcribe(self, audio_data):
        # Convert raw numpy audio array to WAV bytes instantly in memory
        wav_io = io.BytesIO()
        sf.write(wav_io, audio_data, self.sample_rate, format='WAV', subtype='PCM_16')
        wav_bytes = wav_io.getvalue()
        
        try:
            response = self.client.models.generate_content(
                model="gemini-flash-lite-latest",
                contents=[
                    types.Part.from_bytes(data=wav_bytes, mime_type="audio/wav"),
                    "Transcribe this audio exactly as spoken. Do not add any conversational text. Output only the transcript."
                ]
            )
            return response.text.strip()
        except Exception as e:
            print(f"Cloud Transcription Error: {e}")
            return ""
