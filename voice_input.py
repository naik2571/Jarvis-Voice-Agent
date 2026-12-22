"""
voice_input.py — Opt-in Local PC Wake Word (openwakeword), VAD, 15s Continuous Chat & STT

Zero idle overhead: only imported when the user runs `jarvis voice`.
Features:
  - Dedicated low-CPU wake word ('Hey Jarvis') via openwakeword (Option B)
  - 15-second continuous follow-up conversation window after each Jarvis reply
  - TTS Echo Gate: pauses mic/VAD during speak() + 0.4s tail buffer
  - Instant stop words ('stop', 'cancel', 'never mind') -> bridge.cancel_active()
  - Adaptive RMS/energy VAD (pure numpy — works out of the box with sounddevice)
  - Pluggable STT backends: faster-whisper (local offline) or Gemini audio fallback
  - Safe fallback to transcript-prefix wake check if openwakeword model isn't available
"""
from collections import deque
import io
import os
import time
import wave
from typing import Optional

import numpy as np

STOP_WORDS = {"stop", "cancel", "never mind", "nevermind", "jarvis stop", "be quiet"}
WAKE_PHRASES = ("hey jarvis", "hi jarvis", "ok jarvis", "okay jarvis", "jarvis")


class ConversationStateMachine:
    """Tracks wake-word standby, 15s continuous follow-up window, and TTS echo gate."""

    def __init__(self, followup_window_s: float = 15.0, echo_tail_s: float = 0.4):
        self.followup_window_s = float(followup_window_s)
        self.echo_tail_s = float(echo_tail_s)
        self._active_until: float = 0.0
        self._muted_until: float = 0.0
        self._speaking: bool = False

    def wake(self, now: Optional[float] = None) -> None:
        t = time.monotonic() if now is None else now
        self._active_until = t + self.followup_window_s

    def extend_after_reply(self, now: Optional[float] = None) -> None:
        """Reset the 15s follow-up window right after Jarvis finishes replying."""
        self.wake(now=now)

    def sleep(self) -> None:
        self._active_until = 0.0

    def is_awake(self, now: Optional[float] = None) -> bool:
        t = time.monotonic() if now is None else now
        return t < self._active_until

    def begin_speaking(self) -> None:
        self._speaking = True

    def end_speaking(self, now: Optional[float] = None) -> None:
        t = time.monotonic() if now is None else now
        self._speaking = False
        self._muted_until = t + self.echo_tail_s

    def is_echo_muted(self, now: Optional[float] = None) -> bool:
        if self._speaking:
            return True
        t = time.monotonic() if now is None else now
        return t < self._muted_until


def strip_wake_prefix(text: str) -> tuple[bool, str]:
    """Fallback transcript-based wake check if openwakeword isn't active."""
    s = (text or "").strip()
    low = s.lower()
    for p in WAKE_PHRASES:
        if low == p:
            return True, ""
        if low.startswith(p + " ") or low.startswith(p + ","):
            return True, s[len(p):].lstrip(" ,:.-").strip()
    return False, s


class OpenWakeWordDetector:
    """Thin wrapper around openwakeword for ultra-low-CPU 'Hey Jarvis' detection."""

    def __init__(self, threshold: float = 0.5):
        self.threshold = threshold
        self.available = False
        self._model = None
        try:
            from openwakeword.model import Model
            try:
                self._model = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")
            except Exception:
                self._model = Model(inference_framework="onnx")
            self.available = True
        except Exception as e:
            print(f"[VOICE] openwakeword unavailable ({e}); using transcript wake-word fallback.")

    def detect(self, frame_float32: np.ndarray) -> bool:
        if not self.available or self._model is None or frame_float32.size == 0:
            return False
        int16 = (np.clip(frame_float32, -1.0, 1.0) * 32767.0).astype(np.int16)
        preds = self._model.predict(int16)
        if not isinstance(preds, dict):
            return False
        for name, score in preds.items():
            if "jarvis" in name.lower() and float(score) >= self.threshold:
                self.reset()
                return True
        return False

    def reset(self) -> None:
        if self._model is not None and hasattr(self._model, "reset"):
            try:
                self._model.reset()
            except Exception:
                pass


class EnergyVAD:
    """Frame-based adaptive energy Voice Activity Detector with silence hangover."""

    def __init__(
        self,
        sample_rate: int = 16000,
        frame_ms: int = 30,
        base_threshold: float = 0.015,
        silence_hangover_s: float = 2.0,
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


_WHISPER_MODEL = None

def _get_whisper_model():
    global _WHISPER_MODEL
    if _WHISPER_MODEL is None:
        from faster_whisper import WhisperModel
        model_size = os.getenv("JARVIS_WHISPER_MODEL", "base")
        print(f"[VOICE] Loading Whisper '{model_size}' model once (cached in RAM)...")
        _WHISPER_MODEL = WhisperModel(model_size, device="cpu", compute_type="int8")
    return _WHISPER_MODEL


def transcribe_audio(audio: np.ndarray, sample_rate: int = 16000, backend: Optional[str] = None) -> str:
    chosen = backend or _detect_stt_backend()
    if chosen == "faster-whisper":
        model = _get_whisper_model()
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
    wake: bool = False,
    followup_window_s: float = 15.0,
):
    """Capture mic audio, optionally gate with openwakeword + 15s continuous window + echo gate."""
    import sounddevice as sd
    from execution_bridge import get_bridge
    from graph_orchestrator import jarvis_graph, local_engine, cloud_engine
    from cli import _run_command, _expand_alias

    tts_orch = None
    if speak:
        os.environ["JARVIS_VOICE_MODE"] = "1"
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

    # Pre-warm Whisper into RAM at startup (sits at 0% CPU until wake word triggers)
    if backend == "faster-whisper":
        _get_whisper_model()

    vad = EnergyVAD()
    csm = ConversationStateMachine(followup_window_s=followup_window_s, echo_tail_s=0.4)
    oww = OpenWakeWordDetector() if wake else None
    bridge = get_bridge()

    if not wake:
        csm.wake()  # Always-listening mode when --wake is off

    # Auto-record full voice session activity when launched
    def _vlog(category: str, message: str, level: str = "INFO"):
        try:
            from logger_service import log_activity
            log_activity(category, message, level=level)
        except Exception:
            pass

    _vlog(
        "VOICE_SESSION",
        f"STARTED | STT={backend} | wake={wake} | speak={speak} | followup={followup_window_s:.0f}s | silence_hangover=2.0s",
    )

    print(
        f"[VOICE] STT={backend} | wake={'openwakeword' if (oww and oww.available) else ('transcript' if wake else 'off')} "
        f"| followup={followup_window_s:.0f}s | speak={speak} | Ctrl+C to stop."
    )

    if calibrate_s > 0:
        print(f"[VOICE] Calibrating room noise floor ({calibrate_s:.1f}s)...")
        n_samples = int(vad.sample_rate * calibrate_s)
        noise = sd.rec(n_samples, samplerate=vad.sample_rate, channels=1, dtype="float32")
        sd.wait()
        mono = np.squeeze(noise)
        frames = [mono[i : i + vad.frame_samples] for i in range(0, len(mono) - vad.frame_samples + 1, vad.frame_samples)]
        thresh = vad.calibrate(frames)
        print(f"[VOICE] Ready (VAD threshold={thresh:.4f})." + (" Say 'Hey Jarvis'..." if wake else " Speak now..."))

    with sd.InputStream(samplerate=vad.sample_rate, channels=1, dtype="float32", blocksize=vad.frame_samples) as stream:
        while True:
            try:
                block, _ = stream.read(vad.frame_samples)
                frame = np.squeeze(block)

                # TTS Echo Gate: ignore speaker output + 0.4s tail
                if csm.is_echo_muted():
                    vad.reset()
                    continue

                # Standby wake-word gate when --wake is enabled and 15s window expired
                if wake and oww and oww.available and not csm.is_awake():
                    if oww.detect(frame):
                        csm.wake()
                        vad.reset()
                        print(f"[VOICE] Wake word detected! Listening ({followup_window_s:.0f}s window)...")
                        _vlog("VOICE_WAKE", f"Wake word detected (followup={followup_window_s:.0f}s)")
                    continue

                utterance = vad.process_frame(frame)
                if utterance is None:
                    continue

                print("[VOICE] Speech detected — transcribing...")
                t0 = time.perf_counter()
                text = transcribe_audio(utterance, sample_rate=vad.sample_rate, backend=backend)
                dt = (time.perf_counter() - t0) * 1000
                if not text:
                    continue

                # Transcript fallback if openwakeword unavailable
                if wake and (not oww or not oww.available) and not csm.is_awake():
                    matched, rest = strip_wake_prefix(text)
                    if not matched:
                        continue
                    csm.wake()
                    text = rest
                    if not text:
                        print(f"[VOICE] Listening ({followup_window_s:.0f}s window)...")
                        continue

                print(f"[VOICE] Heard ({dt:.0f}ms): {text}")
                _vlog("VOICE_HEARD", f"({dt:.0f}ms) \"{text}\"")
                low = text.lower().strip(" .!?")
                if low in STOP_WORDS:
                    bridge.cancel_active()
                    csm.sleep()
                    print("[VOICE] Cancelled active task and returned to standby.")
                    _vlog("VOICE_STOP", f"Stop word \"{low}\" — cancelled active task and returned to standby")
                    continue

                cmd = _expand_alias(text)
                t_cmd = time.perf_counter()
                reply = _run_command(jarvis_graph, cmd, thread_id=thread_id, safe_mode=safe_mode)
                dt_cmd = (time.perf_counter() - t_cmd) * 1000
                reply_snippet = (reply or "")[:400].replace("\n", " ")
                _vlog("VOICE_REPLY", f"({dt_cmd:.0f}ms) Cmd: \"{cmd}\" -> Reply: \"{reply_snippet}\"")

                if tts_orch and reply:
                    csm.begin_speaking()
                    try:
                        tts_orch.speak(reply)
                        _vlog("VOICE_TTS", f"Finished speaking ({len(reply)} chars)")
                    except Exception as e:
                        _vlog("VOICE_TTS", f"Error: {e}", level="ERROR")
                    finally:
                        csm.end_speaking()

                if wake:
                    csm.extend_after_reply()
                else:
                    csm.wake()

                if once:
                    return
            except KeyboardInterrupt:
                print("\n[VOICE] Stopped.")
                _vlog("VOICE_SESSION", "STOPPED (KeyboardInterrupt)")
                return
