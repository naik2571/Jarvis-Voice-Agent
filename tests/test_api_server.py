import sys
import os
from test_config import TestRunner, Colors

def run_tests():
    runner = TestRunner("Vector 6: Server API Security & Token Authentication")
    print(f"\n{Colors.BOLD}{Colors.CYAN}=== Testing FastAPI Server Endpoints & Token Security ==={Colors.RESET}")

    from fastapi.testclient import TestClient
    from graph_server import app, CORRECT_PIN, _is_rate_limited, _pending_approval

    client = TestClient(app)

    # 1. UI Root Endpoint
    def test_root_ui():
        res = client.get("/")
        assert res.status_code == 200, f"Expected 200, got {res.status_code}"
        assert "<title>Jarvis AI</title>" in res.text, "Web UI title missing from root response"
    runner.run_case("Web UI Root: GET / loads Jarvis interface", test_root_ui)

    # 2. PIN Authentication on /command
    def test_pin_auth():
        # Bad PIN
        res_bad = client.post("/command", data={"command": "open chrome", "pin": "99999999"})
        assert "Unauthorized" in res_bad.json().get("response", ""), "Bad PIN was not rejected"
        
        # Blank PIN
        res_blank = client.post("/command", data={"command": "open chrome", "pin": ""})
        assert "Unauthorized" in res_blank.json().get("response", ""), "Empty PIN was not rejected"
    runner.run_case("Authentication: /command rejects invalid or missing PIN", test_pin_auth)

    # 3. Stop Audio Endpoint
    def test_stop_audio():
        res_bad = client.post("/stop_audio", data={"pin": "wrong_pin"})
        assert res_bad.json().get("status") == "unauthorized", "Bad PIN allowed on /stop_audio"

        res_good = client.post("/stop_audio", data={"pin": CORRECT_PIN})
        assert res_good.json().get("status") == "stopped", "Valid PIN failed on /stop_audio"
    runner.run_case("Endpoint: /stop_audio validates PIN securely", test_stop_audio)

    # 4. HITL Approval Token Security (/approve_action)
    def test_approve_action_security():
        # Bad PIN
        res_bad_pin = client.post("/approve_action", data={"pin": "wrong_pin", "approval_token": "token123"})
        assert res_bad_pin.json().get("response") == "Unauthorized", "Unauthorized PIN passed /approve_action"

        # Valid PIN, but invalid/expired CSRF token
        res_bad_tok = client.post("/approve_action", data={"pin": CORRECT_PIN, "approval_token": "fake_token"})
        assert "Invalid or expired approval token" in res_bad_tok.json().get("response", ""), (
            "Invalid approval token was not rejected"
        )
    runner.run_case("CSRF Protection: /approve_action rejects missing/expired one-time tokens", test_approve_action_security)

    # 5. Rate Limiter Logic
    def test_rate_limiter():
        test_ip = "192.168.1.250"
        # Send max_req requests within 60s
        for _ in range(15):
            _is_rate_limited(test_ip, max_req=15, window=60)
        # 16th request must trigger rate limit
        assert _is_rate_limited(test_ip, max_req=15, window=60) is True, "Rate limiter failed to block exceeding IP"
    runner.run_case("DDoS Protection: Per-IP rate limiter enforces request thresholds", test_rate_limiter)

    # 6. Activity Log Endpoint
    def test_logs_endpoint():
        res = client.get("/logs?lines=10")
        assert res.status_code == 200, f"Expected 200, got {res.status_code}"
        data = res.json()
        assert data.get("status") == "ok", "Expected status ok"
        assert "logs" in data, "Missing logs array from /logs response"
    runner.run_case("Activity Logs: GET /logs returns structured activity log", test_logs_endpoint)

    return runner

if __name__ == "__main__":
    runner = run_tests()
    runner.print_summary()
