"""
voice_input.py — Opt-in Local PC Voice Activity Detection (VAD) & Speech-to-Text

Zero idle overhead: only imported when the user runs `jarvis voice`.
Features:
  - Adaptive RMS/energy VAD (pure numpy — works out of the box with sounddevice)
  - Optional webrtcvad support if installed
  - Pluggable STT backends:
      1. faster-whisper (local offline, if installed)
      2. Gemini multimodal audio transcription (if GEMINI_API_KEY + google-genai available)
  - Feeds transcribed commands straight into Jarvis ExecutionBridge (Exclusive FIFO lane)
"""
from collections import deque
import io
import os
import time
import wave
from typing import Optional

import numpy as np


class EnergyVAD:
    """Frame-based adaptive energy Voice Activity Detector with silence hangover."""

    def __init__(
        self,
        sample_rate: int = 16000,
        frame_ms: int = 30,
        base_threshold: float = 0.015,
        silence_hangover_s: float = 0.9,
        min_speech_s: float = 0.3,
        max_utterance_s: float = 12.0,
        pre_roll_frames: int = 8,
    ):
        self.sample_rate = sample_rate
        self.frame_ms = frame_ms
        self.frame_samples = int(sample_rate * frame_ms / 1000)
        self.threshold = base_threshold
        self.silence_frames_limit = max(1, int(silence_hangover_s * 1000 / frame_ms))
        self.min_speech_frames = max(1, int(min_speech_s * 1000 / frame_ms))
        self.max_frames = max(1, int(max_utterance_s * 1000 / frame_ms))
        self._pre_roll: deque[np.ndarray] = deque(maxlen=pre_roll_frames)
        self._speech_frames: list[np.ndarray] = []
        self._in_speech = False
        self._silence_count = 0
        self._voiced_count = 0

    @staticmethod
    def frame_rms(frame: np.ndarray) -> float:
        if frame.size == 0:
            return 0.0
        f = frame.astype(np.float32)
        return float(np.sqrt(np.mean(f * f)))

    def calibrate(self, noise_frames: list[np.ndarray], multiplier: float = 2.5, floor: float = 0.012) -> float:
        """Set threshold above measured room noise floor."""
        if not noise_frames:
            return self.threshold
        rms_vals = [self.frame_rms(f) for f in noise_frames]
        ambient = float(np.percentile(rms_vals, 85))
        self.threshold = max(floor, ambient * multiplier)
        return self.threshold

    def reset(self) -> None:
        self._pre_roll.clear()
        self._speech_frames.clear()
        self._in_speech = False
        self._silence_count = 0
        self._voiced_count = 0

    def process_frame(self, frame: np.ndarray) -> Optional[np.ndarray]:
        """
        Feed one audio frame (float32, mono, range [-1, 1]).
        Returns a complete utterance array when speech ends, else None.
        """
        energy = self.frame_rms(frame)
        is_voiced = energy >= self.threshold

        if not self._in_speech:
            self._pre_roll.append(frame.copy())
            if is_voiced:
                self._in_speech = True
                self._silence_count = 0
                self._voiced_count = 1
                self._speech_frames = list(self._pre_roll)
                self._pre_roll.clear()
            return None

        self._speech_frames.append(frame.copy())
        if is_voiced:
            self._silence_count = 0
            self._voiced_count += 1
        else:
            self._silence_count += 1

        if self._silence_count >= self.silence_frames_limit or len(self._speech_frames) >= self.max_frames:
            voiced = self._voiced_count
            audio = np.concatenate(self._speech_frames) if self._speech_frames else np.array([], dtype=np.float32)
            self.reset()
            if voiced >= self.min_speech_frames and audio.size > 0:
                return audio
        return None


def pcm_float_to_wav_bytes(audio: np.ndarray, sample_rate: int = 16000) -> bytes:
    """Convert mono float32 audio [-1, 1] into 16-bit PCM WAV bytes in memory."""
    clipped = np.clip(audio, -1.0, 1.0)
    int16 = (clipped * 32767.0).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(int16.tobytes())
    return buf.getvalue()


def _detect_stt_backend() -> str:
    try:
        import faster_whisper  # noqa: F401
        return "faster-whisper"
    except ImportError:
        pass
    if os.getenv("GEMINI_API_KEY"):
        try:
            from google import genai  # noqa: F401
            return "gemini"
        except ImportError:
            pass
    return "none"


def transcribe_audio(audio: np.ndarray, sample_rate: int = 16000, backend: Optional[str] = None) -> str:
    """Transcribe a mono float32 utterance using faster-whisper or Gemini."""
    chosen = backend or _detect_stt_backend()
    if chosen == "faster-whisper":
        from faster_whisper import WhisperModel
        model_size = os.getenv("JARVIS_WHISPER_MODEL", "base")
        model = WhisperModel(model_size, device="cpu", compute_type="int8")
        segments, _ = model.transcribe(audio.astype(np.float32), beam_size=1)
        return " ".join(s.text.strip() for s in segments).strip()

    if chosen == "gemini":
        from google import genai
        from google.genai import types
        wav_bytes = pcm_float_to_wav_bytes(audio, sample_rate=sample_rate)
        client = genai.Client()
        resp = client.models.generate_content(
            model=os.getenv("JARVIS_STT_MODEL", "gemini-flash-lite-latest"),
            contents=[
                types.Part.from_bytes(data=wav_bytes, mime_type="audio/wav"),
                "Transcribe this speech exactly as spoken. Output only the transcript text.",
            ],
        )
        return (resp.text or "").strip()

    raise RuntimeError(
        "No STT backend available. Install 'faster-whisper' for offline STT "
        "or install 'google-genai' with GEMINI_API_KEY set."
    )


def listen_loop(
    once: bool = False,
    safe_mode: bool = False,
    thread_id: str = "voice_default",
    calibrate_s: float = 0.8,
    speak: bool = False,
):
    """Capture mic audio via sounddevice, run EnergyVAD, transcribe, and execute through ExecutionBridge."""
    import sounddevice as sd
    from graph_orchestrator import jarvis_graph, local_engine, cloud_engine
    from cli import _run_command, _expand_alias

    tts_orch = None
    if speak:
        from orchestrator import HybridOrchestrator
        tts_orch = HybridOrchestrator(local_engine=local_engine, cloud_engine=cloud_engine, lazy_voice=True)
        tts_orch.play_on_laptop = True

    backend = _detect_stt_backend()
    if backend == "none":
        print(
            "[VOICE] No STT backend installed.\n"
            "  Offline option : pip install faster-whisper\n"
            "  Cloud option   : pip install google-genai (with GEMINI_API_KEY in .env)"
        )
        return

    vad = EnergyVAD()
    print(f"[VOICE] STT backend: {backend} | sample_rate={vad.sample_rate}Hz | Ctrl+C to stop.")

    if calibrate_s > 0:
        print(f"[VOICE] Calibrating room noise floor ({calibrate_s:.1f}s)...")
        n_samples = int(vad.sample_rate * calibrate_s)
        noise = sd.rec(n_samples, samplerate=vad.sample_rate, channels=1, dtype="float32")
        sd.wait()
        mono = np.squeeze(noise)
        frames = [mono[i : i + vad.frame_samples] for i in range(0, len(mono) - vad.frame_samples + 1, vad.frame_samples)]
        thresh = vad.calibrate(frames)
        print(f"[VOICE] Ready (VAD threshold={thresh:.4f}). Speak now...")

    with sd.InputStream(samplerate=vad.sample_rate, channels=1, dtype="float32", blocksize=vad.frame_samples) as stream:
        while True:
            try:
                block, _ = stream.read(vad.frame_samples)
                utterance = vad.process_frame(np.squeeze(block))
                if utterance is None:
                    continue
                print("[VOICE] Speech detected — transcribing...")
                t0 = time.perf_counter()
                text = transcribe_audio(utterance, sample_rate=vad.sample_rate, backend=backend)
                dt = (time.perf_counter() - t0) * 1000
                if not text:
                    continue
                print(f"[VOICE] Heard ({dt:.0f}ms): {text}")
                cmd = _expand_alias(text)
                reply = _run_command(jarvis_graph, cmd, thread_id=thread_id, safe_mode=safe_mode)
                if tts_orch and reply:
                    tts_orch.speak(reply)
                if once:
                    return
            except KeyboardInterrupt:
                print("\n[VOICE] Stopped.")
                return
