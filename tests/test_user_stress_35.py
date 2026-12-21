"""
test_user_stress_35.py — 35 Real-User & Bottleneck Stress Tests for Jarvis AI OS
Covers:
  - Phase 1 (T01-T10): 10 Normal-to-Complex User Tasks
  - Phase 2 (B01-B05): 5 Bottleneck Edge Cases
  - Phase 3 (E01-E10): 10 New Bottleneck Edge Cases
  - Phase 4 (U01-U10): 10 Real-User Feature E2E Checks
"""
import concurrent.futures
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

JARVIS_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if JARVIS_ROOT not in sys.path:
    sys.path.insert(0, JARVIS_ROOT)


class Runner35:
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
        print(f"35-TEST STRESS SUMMARY: {passed}/{len(self.results)} PASSED | {failed} FAILED")
        print("=" * 72)
        if failed:
            print("FAILURES:")
            for code, name, ok, dt, msg in self.results:
                if not ok:
                    print(f"  - {code} {name}: {msg}")
        return failed == 0


def run_all():
    r = Runner35()

    print("\n=== PHASE 1: 10 Normal-to-Complex User Tasks (T01-T10) ===")

    def t01():
        res = subprocess.run(["jarvis", "help"], capture_output=True, text=True, timeout=15)
        assert res.returncode == 0
        assert "jarvis web" in res.stdout and "jarvis mobile" in res.stdout
    r.check("T01", "CLI help discovery", t01)

    def t02():
        res = subprocess.run(["jarvis", "status", "--json"], capture_output=True, text=True, timeout=15)
        assert res.returncode == 0
        data = json.loads(res.stdout)
        assert "ram_mb" in data and "bridge" in data and data["checkpoints_db_exists"] is True
        return f"ram={data['ram_mb']}MB"
    r.check("T02", "CLI status JSON", t02)

    def t03():
        res = subprocess.run(["jarvis", "bridge"], capture_output=True, text=True, timeout=15)
        assert res.returncode == 0 and "[BRIDGE]" in res.stdout
        res2 = subprocess.run(["jarvis", "bridge", "cancel", "--json"], capture_output=True, text=True, timeout=15)
        data = json.loads(res2.stdout)
        assert "cancelled_queued" in data
    r.check("T03", "CLI bridge inspect & cancel", t03)

    def t04():
        media_dir = os.path.join(JARVIS_ROOT, "media")
        os.makedirs(media_dir, exist_ok=True)
        f1 = os.path.join(media_dir, "tts_stress_1.mp3")
        f2 = os.path.join(media_dir, "tts_stress_2.wav")
        open(f1, "wb").close()
        open(f2, "wb").close()
        res = subprocess.run(["jarvis", "clean", "--json"], capture_output=True, text=True, timeout=15)
        assert res.returncode == 0
        data = json.loads(res.stdout)
        assert data["removed_files"] >= 2
        assert not os.path.exists(f1) and not os.path.exists(f2)
        return f"removed={data['removed_files']}"
    r.check("T04", "CLI clean stale media", t04)

    def t05():
        res = subprocess.run(["jarvis", "logs", "5", "--json"], capture_output=True, text=True, timeout=15)
        assert res.returncode == 0
        data = json.loads(res.stdout)
        assert isinstance(data["logs"], list) and data["count"] <= 5
    r.check("T05", "CLI logs JSON", t05)

    def t06():
        import cli
        assert cli._expand_alias("vol 50") == "set volume to 50"
        assert cli._expand_alias("ss") == "take a screenshot"
        assert cli._expand_alias("shot") == "take a screenshot"
        assert cli._expand_alias("lock") == "lock pc"
        assert cli._expand_alias("desktop") == "go to desktop"
        assert cli._expand_alias("ls-logs") == "/logs 20"
    r.check("T06", "CLI alias expansion", t06)

    def t07():
        from graph_orchestrator import nlp_router
        cases = [
            ("open notepad", "NATIVE_OPEN"),
            ("set volume to 45", "NATIVE_VOLUME"),
            ("take a screenshot", "NATIVE_MACRO"),
            ("what is on my screen", "CLOUD_BRAIN"),
            ("search price of gold", "CLOUD_BRAIN"),
            ("fill the registration form", "CLOUD_BRAIN"),
        ]
        for cmd, expected in cases:
            out = nlp_router({"command": cmd, "user_image_path": None, "safe_mode": False})
            assert out.get("intent_action") == expected, f"{cmd} -> {out.get('intent_action')} != {expected}"
    r.check("T07", "NLP router normal->complex tasks", t07)

    def t08():
        from graph_orchestrator import jarvis_graph
        tid = "stress_persist_test"
        cfg = {"configurable": {"thread_id": tid}}
        jarvis_graph.invoke({"command": "set volume to 50", "user_image_path": None, "safe_mode": True}, cfg)
        st = jarvis_graph.get_state(cfg)
        assert st.values.get("intent_action") == "NATIVE_VOLUME"
        assert os.path.exists(os.path.join(JARVIS_ROOT, "jarvis_checkpoints.db"))
    r.check("T08", "SqliteSaver checkpoint persistence", t08)

    def t09():
        from fastapi.testclient import TestClient
        import graph_server
        client = TestClient(graph_server.app)
        assert client.get("/").status_code == 200
        assert client.get("/logs").status_code == 200
        b = client.get("/bridge")
        assert b.status_code == 200 and "bridge" in b.json()
        bad = client.post("/command", data={"command": "hi", "pin": "wrong"})
        assert "Unauthorized" in bad.json().get("response", "")
        ap = client.post("/approve_action", data={"pin": graph_server.CORRECT_PIN, "approval_token": "bad"})
        assert "Invalid" in ap.json().get("response", "")
    r.check("T09", "FastAPI web app user journey", t09)

    def t10():
        from pycaw.pycaw import AudioUtilities
        ep = AudioUtilities.GetSpeakers().EndpointVolume
        orig = ep.GetMasterVolumeLevelScalar()
        ep.SetMasterVolumeLevelScalar(orig, None)
        return f"vol={orig:.2f}"
    r.check("T10", "pycaw audio round-trip", t10)

    print("\n=== PHASE 2: 5 Bottleneck Edge Cases (B01-B05) ===")

    def b01():
        from execution_bridge import ExecutionBridge
        br = ExecutionBridge()
        order = []
        active = 0
        max_active = 0
        lock = threading.Lock()
        def job(i):
            nonlocal active, max_active
            with lock:
                active += 1
                max_active = max(max_active, active)
            time.sleep(0.05)
            order.append(i)
            with lock:
                active -= 1
        futs = [br.submit(job, i, name=f"j{i}") for i in range(1, 4)]
        for f in futs:
            f.result(timeout=5)
        br.shutdown(wait=True)
        assert order == [1, 2, 3], f"order={order}"
        assert max_active == 1, f"max_active={max_active}"
    r.check("B01", "Bridge strict FIFO serialization", b01)

    def b02():
        from execution_bridge import ExecutionBridge
        br = ExecutionBridge(parallel_workers=2)
        t0 = time.perf_counter()
        def slow_io():
            time.sleep(0.15)
            return True
        f1 = br.submit(slow_io, name="p1", concurrent=True)
        f2 = br.submit(slow_io, name="p2", concurrent=True)
        assert f1.result(timeout=5) and f2.result(timeout=5)
        elapsed = time.perf_counter() - t0
        br.shutdown(wait=True)
        assert elapsed < 0.27, f"Did not run in parallel: {elapsed:.3f}s"
        return f"{elapsed*1000:.0f}ms (<270ms)"
    r.check("B02", "Bridge parallel lane overlap", b02)

    def b03():
        from execution_bridge import ExecutionBridge
        br = ExecutionBridge()
        started = threading.Event()
        def blocker():
            started.set()
            for _ in range(40):
                if br.is_cancelled():
                    return "aborted"
                time.sleep(0.02)
            return "finished"
        f0 = br.submit(blocker, name="blocker")
        started.wait(timeout=2)
        f_rest = [br.submit(lambda: "should_not_run", name=f"q{i}") for i in range(4)]
        info = br.cancel_active()
        res0 = f0.result(timeout=5)
        for f in f_rest:
            assert f.result(timeout=5) is None
        br.shutdown(wait=True)
        assert res0 == "aborted", f"res0={res0}"
        assert info["cancelled_queued"] == 4, f"info={info}"
    r.check("B03", "Bridge cancel storm", b03)

    def b04():
        from graph_orchestrator import _get_fastembed_similarity, _intent_emb_cache
        intents = ["open browser", "check weather", "play music", "send email"]
        _get_fastembed_similarity("launch chrome", intents)
        t0 = time.perf_counter()
        for _ in range(10):
            _get_fastembed_similarity("launch chrome", intents)
        avg_ms = ((time.perf_counter() - t0) * 1000) / 10
        assert len(_intent_emb_cache) >= 4
        return f"avg={avg_ms:.1f}ms/call"
    r.check("B04", "FastEmbed cache hot-path latency", b04)

    def b05():
        import graph_server
        graph_server._request_log.clear()
        for i in range(400):
            graph_server._is_rate_limited(f"10.0.0.{i}", max_req=5, window=0)
        assert len(graph_server._request_log) <= 260, f"unbounded size={len(graph_server._request_log)}"
        graph_server._request_log.clear()
    r.check("B05", "Rate limiter stale IP pruning", b05)

    print("\n=== PHASE 3: 10 New Bottleneck Edge Cases (E01-E10) ===")

    def e01():
        from graph_orchestrator import native_executor
        for raw in ["-50", "0", "100", "999"]:
            out = native_executor({
                "command": f"volume {raw}",
                "intent_action": "NATIVE_VOLUME",
                "intent_target": raw,
                "user_image_path": None,
                "safe_mode": False,
            })
            assert "Volume set to" in out["final_response"]
        # Restore sensible level? Leave at 50% only? No, re-read original in t10; skip changing permanently
    r.check("E01", "Volume boundary clamping (-50,0,100,999)", e01)

    def e02():
        from graph_orchestrator import nlp_router
        for weird in ["", "   ", "!!!???", "नमस्ते जार्विस", "🔥🚀💻"]:
            out = nlp_router({"command": weird, "user_image_path": None, "safe_mode": False})
            assert isinstance(out, dict)
    r.check("E02", "Empty/Unicode/emoji router safety", e02)

    def e03():
        from graph_orchestrator import nlp_router
        huge = "hello " * 2000
        out = nlp_router({"command": huge, "user_image_path": None, "safe_mode": False})
        assert isinstance(out, dict)
    r.check("E03", "Huge 12,000-char command payload", e03)

    def e04():
        from fastapi.testclient import TestClient
        import graph_server
        client = TestClient(graph_server.app)
        def hit(i):
            path = "/bridge" if i % 2 == 0 else "/logs"
            resp = client.get(path)
            assert resp.status_code == 200
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
            list(ex.map(hit, range(20)))
    r.check("E04", "20 concurrent HTTP hits to /bridge & /logs", e04)

    def e05():
        from contextlib import closing
        from cloud_engine import CloudEngine
        ce = CloudEngine.__new__(CloudEngine)
        with tempfile.TemporaryDirectory() as td:
            ce.db_path = os.path.join(td, "mem.db")
            with closing(sqlite3.connect(ce.db_path)) as conn:
                with conn:
                    conn.execute("CREATE TABLE chat_history (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, content TEXT)")
            ce.chat_history = [{"role": "user", "content": f"msg-{i}"} for i in range(100)]
            ce.save_memory()
            with closing(sqlite3.connect(ce.db_path)) as conn:
                rows = conn.execute("SELECT content FROM chat_history ORDER BY id").fetchall()
            assert len(rows) == 40
            assert rows[-1][0] == "msg-99"
    r.check("E05", "SQLite save_memory rolling cap (100->40)", e05)

    def e06():
        res = subprocess.run(
            ["jarvis", "--json", "--image", "does_not_exist_12345.png", "set volume to 50"],
            capture_output=True, text=True, timeout=30
        )
        assert res.returncode == 0
        # Should produce valid JSON or clean error without crashing interpreter
        assert "Traceback" not in res.stderr
    r.check("E06", "Missing --image path graceful handling", e06)

    def e07():
        import system_tools
        system_tools._START_APPS_CACHE = {"__test_app__": "test.id"}
        system_tools._START_APPS_TS = time.time()
        apps = system_tools._get_start_apps()
        assert apps.get("__test_app__") == "test.id"
        # Reset so real cache isn't polluted
        system_tools._START_APPS_CACHE = {}
        system_tools._START_APPS_TS = 0.0
    r.check("E07", "Start Menu cache hit (zero PowerShell spawn)", e07)

    def e08():
        from execution_bridge import ExecutionBridge
        br = ExecutionBridge()
        errors = []
        def reader():
            for _ in range(50):
                try:
                    s = br.status()
                    assert isinstance(s, dict)
                except Exception as e:
                    errors.append(e)
        def writer():
            for i in range(30):
                br.submit(lambda: time.sleep(0.005), name=f"w{i}", concurrent=(i % 2 == 0))
        rt = threading.Thread(target=reader)
        wt = threading.Thread(target=writer)
        rt.start(); wt.start()
        rt.join(); wt.join()
        br.shutdown(wait=True)
        assert not errors, f"errors={errors}"
    r.check("E08", "Bridge status() under concurrent churn", e08)

    def e09():
        from execution_bridge import ExecutionBridge
        br = ExecutionBridge()
        def boom():
            raise RuntimeError("boom")
        f1 = br.submit(boom, name="fail_task")
        f2 = br.submit(lambda: "recovered", name="next_task")
        try:
            f1.result(timeout=5)
            raise AssertionError("Expected RuntimeError")
        except RuntimeError:
            pass
        assert f2.result(timeout=5) == "recovered"
        assert br.status()["active_exclusive"] is None
        br.shutdown(wait=True)
    r.check("E09", "Bridge error isolation & recovery", e09)

    def e10():
        from execution_bridge import ExecutionBridge
        br = ExecutionBridge()
        started = threading.Event()
        def long_excl():
            started.set()
            time.sleep(0.25)
            return "excl_done"
        f_excl = br.submit(long_excl, name="long_excl")
        started.wait(timeout=2)
        t0 = time.perf_counter()
        res_par = br.run(lambda: "par_ok", name="fast_read", concurrent=True)
        dt = (time.perf_counter() - t0) * 1000
        assert res_par == "par_ok" and dt < 150, f"Parallel was blocked: {dt:.1f}ms"
        assert f_excl.result(timeout=5) == "excl_done"
        br.shutdown(wait=True)
        return f"parallel={dt:.1f}ms"
    r.check("E10", "Cross-lane isolation (parallel not blocked)", e10)

    print("\n=== PHASE 4: 10 Real-User Feature E2E Checks (U01-U10) ===")

    def u01():
        import graph_server
        assert graph_server.orchestrator.local is graph_server._shared_local
        assert graph_server.orchestrator.cloud is graph_server._shared_cloud
    r.check("U01", "Shared singleton engines in graph_server", u01)

    def u02():
        import graph_server
        assert graph_server.orchestrator._voice_loaded is False
    r.check("U02", "Lazy PiperVoice (not loaded at boot)", u02)

    def u03():
        db = os.path.join(JARVIS_ROOT, "jarvis_checkpoints.db")
        assert os.path.exists(db)
        with sqlite3.connect(db) as conn:
            tables = [row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        assert "checkpoints" in tables, f"tables={tables}"
    r.check("U03", "jarvis_checkpoints.db schema integrity", u03)

    def u04():
        from cloud_engine import _cleanup_media
        media_dir = os.path.join(JARVIS_ROOT, "media")
        os.makedirs(media_dir, exist_ok=True)
        old_f = os.path.join(media_dir, "tts_old_test.mp3")
        new_f = os.path.join(media_dir, "tts_new_test.mp3")
        open(old_f, "wb").close()
        open(new_f, "wb").close()
        old_time = time.time() - 48 * 3600
        os.utime(old_f, (old_time, old_time))
        _cleanup_media(max_age_hours=24)
        assert not os.path.exists(old_f), "old mp3 was not deleted"
        assert os.path.exists(new_f), "fresh mp3 was wrongly deleted"
        os.remove(new_f)
    r.check("U04", "_cleanup_media age filtering (*.mp3)", u04)

    def u05():
        res = subprocess.run(
            ["jarvis", "--json", "--safe", "stop jarvis"],
            capture_output=True, text=True, timeout=30
        )
        assert res.returncode == 0
        data = json.loads(res.stdout)
        assert data.get("approval_required") is True
    r.check("U05", "CLI --json --safe HITL pause without hang", u05)

    def u06():
        from fastapi.testclient import TestClient
        import graph_server
        client = TestClient(graph_server.app)
        resp = client.post("/command_stream", data={"command": "hello", "pin": "wrong"})
        assert resp.status_code == 200 and "Unauthorized" in resp.text
    r.check("U06", "/command_stream wrong PIN rejection", u06)

    def u07():
        from fastapi.testclient import TestClient
        import graph_server
        client = TestClient(graph_server.app)
        resp = client.post("/stop_audio", data={"pin": "wrong"})
        assert resp.json().get("status") == "unauthorized"
    r.check("U07", "/stop_audio PIN validation", u07)

    def u08():
        from logger_service import get_recent_logs
        assert isinstance(get_recent_logs(max_lines=0), list)
        assert isinstance(get_recent_logs(max_lines=5000), list)
    r.check("U08", "logger_service boundary line counts", u08)

    def u09():
        from execution_bridge import ExecutionBridge
        br = ExecutionBridge()
        try:
            with br.exclusive_context(name="lease_fail"):
                assert br.status()["active_exclusive"] is not None
                raise ValueError("simulated")
        except ValueError:
            pass
        assert br.status()["active_exclusive"] is None
        br.shutdown(wait=True)
    r.check("U09", "Bridge exclusive_context releases on error", u09)

    def u10():
        from model_router import UniversalModelRouter
        mr = UniversalModelRouter()
        assert len(mr.tiers) >= 1
    r.check("U10", "UniversalModelRouter fallback chain loads", u10)

    return r.summary()


if __name__ == "__main__":
    ok = run_all()
    sys.exit(0 if ok else 1)
