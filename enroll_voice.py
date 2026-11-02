import sounddevice as sd
import soundfile as sf
import time

print("--- FRIDAY BIOMETRIC ENROLLMENT ---")
print("This will record your unique vocal signature so FRIDAY only listens to you.")
print("When you press Enter, please speak clearly for 5 seconds.")
print("Read this sentence: 'My name is the creator, and I am the only one authorized to command this system.'")
input("Press Enter to start recording...")

sample_rate = 16000
duration = 5

print("\nRecording... SPEAK NOW!")
recording = sd.rec(int(duration * sample_rate), samplerate=sample_rate, channels=1, dtype='float32')
sd.wait()

sf.write("master_voice.wav", recording, sample_rate)
print("Recording complete! Saved as master_voice.wav.")
print("FRIDAY will now use this file to mathematically verify your voice.")
