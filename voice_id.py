import os
import soundfile as sf
import numpy as np

class VoiceID:
    def __init__(self):
        self.enabled = False
        self.master_voice_file = "master_voice.wav"
        
        try:
            # speechbrain is a deep learning voice verification model
            from speechbrain.inference.speaker import SpeakerRecognition
            print("Loading Voice Biometrics model...")
            self.recognizer = SpeakerRecognition.from_hparams(
                source="speechbrain/spkrec-ecapa-voxcelex", 
                savedir="tmp_voice_model"
            )
            self.enabled = True
            print("Biometric Voice ID Enabled.")
        except ImportError:
            print("Notice: Biometric Voice ID disabled (speechbrain not installed).")
        
    def verify_user(self, audio_data, sample_rate):
        if not self.enabled:
            return True # Pass all if deep learning isn't installed
            
        if not os.path.exists(self.master_voice_file):
            print("No master voice found. Skipping verification.")
            return True
            
        # Temporarily save incoming mic audio to compare it
        temp_file = "temp_incoming.wav"
        sf.write(temp_file, audio_data, sample_rate)
        
        # Neural Network evaluates if the two voices belong to the same person
        score, prediction = self.recognizer.verify_files(self.master_voice_file, temp_file)
        
        os.remove(temp_file)
        
        # prediction is a tensor boolean [True] or [False]
        return prediction.item()
