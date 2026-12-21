"""
test_stages_edge_cases.py — 30 Critical Bottleneck & Edge-Case Tests for Stages 1-4
Covers:
  - Stage 1 (P01-P08): plan_compiler, Damerau-Levenshtein, malvoiced STT, risk gating
  - Stage 2 (F01-F07): strict opt-in TaskFlow bridge, offline safety, data-link routing
  - Stage 3 (V01-V08): openwakeword wrapper, 15s CSM window, TTS echo gate, VAD edge cases
  - Stage 4 (J01-J07): Win32 Job Object kill-on-close, timeouts, AGY, Nemotron floor, Manager files
"""
import json
import os
import sqlite3
import subprocess
import sys
import time

import numpy as np

JARVIS_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if JARVIS_ROOT not in sys.path:
    sys.path.insert(0, JARVIS_ROOT)


class EdgeRunner:
    def __init__(self):
        self.results = []

    def check(self, code: str, name: str, fn):
        t0 = time.perf_counter()
        try:
            detail = fn()
            dt = (time.perf_counter() - t0) * 1000
            self.results.append((code, name, True, dt, detail or ""))
            print(f"  [PASS] {code} {name} ({dt:.1f}ms){f' — {detail}' if detail else ''}")
        except Exception as e:
            dt = (time.perf_counter() - t0) * 1000
            self.results.append((code, name, False, dt, f"{type(e).__name__}: {e}"))
            print(f"  [FAIL] {code} {name} ({dt:.1f}ms) — {type(e).__name__}: {e}")

    def summary(self):
        passed = sum(1 for r in self.results if r[2])
        failed = len(self.results) - passed
        print("\n" + "=" * 72)
        print(f"STAGES 1-4 EDGE SUITE: {passed}/{len(self.results)} PASSED | {failed} FAILED")
        print("=" * 72)
        return failed == 0


def run_all():
    r = EdgeRunner()

    print("\n=== STAGE 1: Plan Compiler & Fuzzy Matching Edge Cases (P01-P08) ===")
    from plan_compiler import compile_plan, damerau_levenshtein, fuzzy_match

    r.check("P01", "Damerau-Levenshtein transposition swaps", lambda: (
        (_ for _ in ()).throw(AssertionError("bad dist"))
        if not (damerau_levenshtein("notpad", "notepad") == 1 and damerau_levenshtein("chorme", "chrome") == 1)
        else None
    ))

    r.check("P02", "Empty & whitespace commands rejected safely", lambda: (
        (_ for _ in ()).throw(AssertionError("should reject"))
        if not (compile_plan("").rejected and compile_plan("   \t\n  ").rejected)
        else None
    ))

    r.check("P03", "Punctuation/noise STT gibberish rejected", lambda: (
        (_ for _ in ()).throw(AssertionError("should reject"))
        if not compile_plan("...!!!???---").rejected
        else None
    ))

    r.check("P04", "Single letter STT blip rejected", lambda: (
        (_ for _ in ()).throw(AssertionError("should reject"))
        if not compile_plan("x").rejected
        else None
    ))

    def p05():
        chain = " && ".join([f"open notepad" for _ in range(30)])
        p = compile_plan(chain)
        assert len(p.steps) == 12, f"Expected hard cap 12, got {len(p.steps)}"
    r.check("P05", "Runaway 30-clause chain hard-capped at 12", p05)

    def p06():
        p = compile_plan("delete system32 && format c:", mode="Autopilot")
        assert p.mode == "Staging"
        assert all(s.requires_confirmation and s.risk_tier == "SystemAdmin" for s in p.steps)
    r.check("P06", "Destructive chain forced to Staging mode", p06)

    def p07():
        huge = "open notepad " + ("blah " * 2000)
        p = compile_plan(huge)
        assert len(p.task) <= 4000
    r.check("P07", "Oversized 10,000-char prompt safely truncated", p07)

    def p08():
        m, s = fuzzy_match("xyzqwertz", ["notepad", "chrome", "calculator"], min_similarity=0.55)
        assert m is None and s < 0.55
        p = compile_plan("open xyzqwertz")
        assert p.steps[0].requires_confirmation is True
    r.check("P08", "Low-confidence app forces confirmation", p08)

    print("\n=== STAGE 2: Strict Opt-In TaskFlow Bridge Edge Cases (F01-F07) ===")
    import taskflow_bridge
    from graph_orchestrator import nlp_router

    def f01():
        normal_cmds = [
            "What are you doing?", "This is my day to day", "open chrome",
            "set volume to 30", "take a screenshot", "write a python script",
            "close spotify", "find my notes", "search gold price", "explain RAM",
        ]
        for c in normal_cmds:
            ok, _ = taskflow_bridge.is_explicit_taskflow_request(c)
            assert not ok, f"False positive: {c}"
            assert nlp_router({"command": c, "user_image_path": None, "safe_mode": False}).get("intent_action") != "TASKFLOW_EXEC"
    r.check("F01", "10 normal commands NEVER call TaskFlow", f01)

    def f02():
        for c, exp in [
            ("taskflow status", "status"),
            ("/taskflow abort", "abort"),
            ("taskflow: open calc", "open calc"),
            ("use taskflow to open paint", "open paint"),
        ]:
            ok, tgt = taskflow_bridge.is_explicit_taskflow_request(c)
            assert ok and tgt == exp, (c, ok, tgt)
    r.check("F02", "All explicit TaskFlow prefixes accepted", f02)

    def f03():
        old = os.environ.get("TASKFLOW_URL")
        os.environ["TASKFLOW_URL"] = "http://127.0.0.1:59999"  # closed port
        try:
            res = taskflow_bridge.get_status()
            assert res.get("offline") is True and "error" in res
        finally:
            if old is None:
                os.environ.pop("TASKFLOW_URL", None)
            else:
                os.environ["TASKFLOW_URL"] = old
    r.check("F03", "Offline TaskFlow daemon returns clean error", f03)

    def f04():
        res = subprocess.run(["jarvis", "plan", "opn notpad and then type hi"], capture_output=True, text=True, timeout=15)
        assert res.returncode == 0
        data = json.loads(res.stdout)
        assert len(data["steps"]) == 2 and data["steps"][0]["target"] == "notepad"
    r.check("F04", "CLI 'jarvis plan' outputs valid JSON plan", f04)

    def f05():
        p = compile_plan("open chrome and then search python news")
        assert p.steps[0].execution == "Sequential"
        assert p.steps[1].depends_on == ["step_01"]
    r.check("F05", "Multi-clause dependency data-link intact", f05)

    def f06():
        p = compile_plan("set volume to -999")
        assert p.steps[0].target == "volume:0"
        p2 = compile_plan("set volume to 500")
        assert p2.steps[0].target == "volume:100"
    r.check("F06", "Plan compiler clamps negative & >100 volume", f06)

    def f07():
        ok, tgt = taskflow_bridge.is_explicit_taskflow_request("taskflow")
        assert ok is True and tgt == ""
    r.check("F07", "Bare 'taskflow' maps safely to status", f07)

    print("\n=== STAGE 3: Voice, openwakeword & 15s Continuous Edge Cases (V01-V08) ===")
    from voice_input import ConversationStateMachine, EnergyVAD, OpenWakeWordDetector, pcm_float_to_wav_bytes, strip_wake_prefix, STOP_WORDS

    def v01():
        csm = ConversationStateMachine(followup_window_s=15.0, echo_tail_s=0.4)
        csm.wake(now=0.0)
        assert csm.is_awake(now=14.99) is True
        assert csm.is_awake(now=15.01) is False
    r.check("V01", "15.0s continuous window exact boundary", v01)

    def v02():
        csm = ConversationStateMachine(followup_window_s=15.0, echo_tail_s=0.4)
        csm.begin_speaking()
        assert csm.is_echo_muted(now=100.0) is True
        csm.end_speaking(now=100.0)
        assert csm.is_echo_muted(now=100.39) is True
        assert csm.is_echo_muted(now=100.41) is False
    r.check("V02", "TTS echo gate + 0.4s tail boundary", v02)

    def v03():
        csm = ConversationStateMachine(followup_window_s=15.0)
        csm.wake(now=10.0)
        csm.sleep()
        assert csm.is_awake(now=10.1) is False
    r.check("V03", "Stop word puts CSM back to standby immediately", v03)

    def v04():
        vad = EnergyVAD(base_threshold=0.02, silence_hangover_s=0.3, min_speech_s=0.15, max_utterance_s=1.0)
        out = None
        for _ in range(40):
            res = vad.process_frame(np.full(vad.frame_samples, 0.2, dtype=np.float32))
            if res is not None:
                out = res
                break
        assert out is not None, "max_utterance_s should force flush"
    r.check("V04", "VAD max_utterance_s prevents infinite buffer", v04)

    def v05():
        vad = EnergyVAD()
        assert vad.frame_rms(np.array([], dtype=np.float32)) == 0.0
        assert vad.calibrate([]) == vad.threshold
    r.check("V05", "VAD handles empty frames & empty calibration", v05)

    def v06():
        hot = np.array([5.0, -5.0, 2.0, -2.0], dtype=np.float32)
        wav = pcm_float_to_wav_bytes(hot, sample_rate=16000)
        assert wav[:4] == b"RIFF" and len(wav) > 44
    r.check("V06", "WAV encoder clips >1.0 amplitude safely", v06)

    def v07():
        assert strip_wake_prefix("HEY JARVIS, what time is it") == (True, "what time is it")
        assert strip_wake_prefix("okay jarvis open chrome") == (True, "open chrome")
        assert strip_wake_prefix("tell my friend jarvis said hi")[0] is False
    r.check("V07", "Wake-word prefix rejects mid-sentence mention", v07)

    def v08():
        import openwakeword
        assert openwakeword is not None
        assert "stop" in STOP_WORDS and "cancel" in STOP_WORDS
        # Confirm empty frame doesn't crash detector even if model isn't loaded
        det = OpenWakeWordDetector.__new__(OpenWakeWordDetector)
        det.available = False
        det._model = None
        assert det.detect(np.array([], dtype=np.float32)) is False
    r.check("V08", "openwakeword installed & safe on empty audio", v08)

    print("\n=== STAGE 4: Win32 Job Object, Routing & Hygiene (J01-J07) ===")
    from win32_job import Win32JobObject, run_in_job

    def j01():
        with Win32JobObject(max_ram_mb=256) as job:
            assert job.active is True
        assert job.active is False
    r.check("J01", "Win32JobObject create & clean close", j01)

    def j02():
        rc, out, err, timed_out = run_in_job([sys.executable, "-c", "print('job_ok')"], timeout_sec=10, max_ram_mb=256)
        assert rc == 0 and "job_ok" in out and not timed_out
    r.check("J02", "run_in_job executes child cleanly", j02)

    def j03():
        rc, out, err, timed_out = run_in_job([sys.executable, "-c", "import time; time.sleep(10)"], timeout_sec=1, max_ram_mb=256)
        assert timed_out is True and rc == -1
    r.check("J03", "run_in_job kills hung child on timeout", j03)

    def j04():
        out = nlp_router({"command": "write a python script to sort list", "user_image_path": None, "safe_mode": False})
        assert out.get("intent_action") == "AGY_CODING"
    r.check("J04", "AGY_CODING routes coding tasks off LLM APIs", j04)

    def j05():
        import inspect
        import model_router
        src = inspect.getsource(model_router.UniversalModelRouter.create_chat_completion)
        assert "nemotron" in src and "1024" in src
    r.check("J05", "NVIDIA Nemotron max_tokens floor (>=1024) present", j05)

    def j06():
        db = os.path.join(JARVIS_ROOT, "jarvis_checkpoints.db")
        with sqlite3.connect(db) as c:
            cnt = c.execute("SELECT COUNT(*) FROM checkpoints").fetchone()[0]
        assert cnt <= 200
    r.check("J06", "jarvis_checkpoints.db within 200-row retention", j06)

    def j07():
        assert os.path.exists(os.path.join(JARVIS_ROOT, "Jarvis_Manager.bat"))
        assert os.path.exists(os.path.join(JARVIS_ROOT, "Jarvis_Manager.ps1"))
        res = subprocess.run(["jarvis", "status", "--json"], capture_output=True, text=True, timeout=15)
        data = json.loads(res.stdout)
        assert data["ram_mb"] < 40, f"CLI fast-path bloated: {data['ram_mb']}MB"
        return f"cli_ram={data['ram_mb']}MB"
    r.check("J07", "Manager scripts exist & CLI fast-path <40MB", j07)

    return r.summary()


if __name__ == "__main__":
    ok = run_all()
    sys.exit(0 if ok else 1)
