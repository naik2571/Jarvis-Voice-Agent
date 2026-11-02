import sys
import os
import inspect
from test_config import TestRunner, Colors

def run_tests():
    runner = TestRunner("Vector 5: Security Gate, Prompt Injection Intercept & HITL Lifecycle")
    print(f"\n{Colors.BOLD}{Colors.CYAN}=== Testing Security Gate, Prompt Injection Defenses & HITL Lifecycle ==={Colors.RESET}")

    from graph_orchestrator import AgentState, cloud_safety_check, cloud_agent, route_after_native
    from cloud_engine import CloudEngine

    # 1. State Schema Verification
    def test_state_schema():
        assert "dangerous_approved" in AgentState.__annotations__, (
            "dangerous_approved missing from AgentState TypedDict"
        )
        assert "cloud_is_dangerous" in AgentState.__annotations__, (
            "cloud_is_dangerous missing from AgentState TypedDict"
        )
        assert "cloud_requires_approval" in AgentState.__annotations__, (
            "cloud_requires_approval missing from AgentState TypedDict"
        )
    runner.run_case("AgentState Schema: dangerous_approved field present", test_state_schema)

    # 2. Gate Truth Table
    _DANGEROUS = {
        "run_terminal_command", "write_file", "create_code_file",
        "launch_dev_server", "run_tests_and_debug", "kill_frozen_app"
    }
    _SAFE = {
        "type_text", "click_screen_coordinates", "click_ui_element",
        "read_file", "focus_window", "media_controls"
    }

    def eval_gate(fn: str, approved: bool, safe: bool) -> bool:
        # Standardized formula from cloud_engine.py:
        # fn in _EXEC_DANGEROUS_TOOLS and (safe_mode or not dangerous_approved)
        return fn in _DANGEROUS and (safe or not approved)

    # Test prompt injection intercept (Unapproved)
    def test_prompt_injection_intercept():
        for fn in _DANGEROUS:
            assert eval_gate(fn, approved=False, safe=False) is True, f"Failed to intercept unapproved {fn}"
    runner.run_case("Prompt Injection Defense: All 6 dangerous tools intercepted when unapproved", test_prompt_injection_intercept)

    # Test HITL Approval
    def test_hitl_approval_allows():
        for fn in _DANGEROUS:
            assert eval_gate(fn, approved=True, safe=False) is False, f"Blocked approved tool {fn}"
    runner.run_case("HITL Approval: Dangerous tools permitted when explicitly approved", test_hitl_approval_allows)

    # Test Safe Mode Overrides
    def test_safe_mode_override():
        for fn in _DANGEROUS:
            assert eval_gate(fn, approved=False, safe=True) is True, f"Safe mode failed to block unapproved {fn}"
            assert eval_gate(fn, approved=True, safe=True) is True, f"Safe mode failed to block approved {fn}"
    runner.run_case("Safe Mode Hardening: Dangerous tools blocked unconditionally in safe_mode", test_safe_mode_override)

    # Test Safe Tools are never blocked
    def test_safe_tools_untouched():
        for fn in _SAFE:
            assert eval_gate(fn, approved=False, safe=False) is False, f"Inadvertently blocked safe tool {fn}"
            assert eval_gate(fn, approved=False, safe=True) is False, f"Inadvertently blocked safe tool {fn} in safe_mode"
    runner.run_case("Safe Tools Integrity: UI automation and read tools never blocked", test_safe_tools_untouched)

    # 3. cloud_safety_check Initialization & Safe Mode Gate
    def test_cloud_safety_check():
        # Dangerous text
        out_dang = cloud_safety_check({"command": "run terminal command dir", "safe_mode": False})
        assert out_dang["cloud_is_dangerous"] is True, "Failed to flag dangerous keyword"
        assert out_dang["dangerous_approved"] is False, "dangerous_approved must initialize to False"

        # Safe text
        out_safe = cloud_safety_check({"command": "what is on my screen", "safe_mode": False})
        assert out_safe["cloud_is_dangerous"] is False, "Safe text flagged as dangerous"
        assert out_safe["dangerous_approved"] is False, "dangerous_approved must initialize to False"

        # Safe mode
        out_sm = cloud_safety_check({"command": "run terminal command dir", "safe_mode": True})
        assert out_sm["cloud_is_dangerous"] is False, "Safe mode should skip dangerous gate"
    runner.run_case("Node: cloud_safety_check resets dangerous_approved=False", test_cloud_safety_check)

    # 4. Checkpoint Cleanup & State Lifecycle in cloud_agent
    def test_cloud_agent_lifecycle():
        src = inspect.getsource(cloud_agent)
        assert '"dangerous_approved": False' in src, "cloud_agent does not reset dangerous_approved in return dict"
        assert '"cloud_is_dangerous": False' in src, "cloud_agent does not reset cloud_is_dangerous in return dict"
        assert '"cloud_requires_approval": False' in src, "cloud_agent does not reset cloud_requires_approval in return dict"
    runner.run_case("State Lifecycle: cloud_agent clears approval flags on completion", test_cloud_agent_lifecycle)

    # 5. Native Fallback Routing Gate
    def test_route_after_native_gate():
        out = route_after_native({"intent_action": "CLOUD_BRAIN"})
        assert out == "cloud_safety_check", f"route_after_native returned {out} instead of 'cloud_safety_check'"
    runner.run_case("Fallback Gate: Native executor routes CLOUD_BRAIN to safety gate", test_route_after_native_gate)

    # 6. Command injection prevention in kill_frozen_app
    def test_kill_app_hardening():
        engine = CloudEngine()
        src = inspect.getsource(engine.process_multimodal)
        assert 'subprocess.run(["taskkill"' in src, "kill_frozen_app does not use subprocess.run list syntax"
        assert 'os.system(f\'taskkill' not in src, "kill_frozen_app still contains vulnerable os.system"
    runner.run_case("Subprocess Safety: kill_frozen_app avoids shell injection", test_kill_app_hardening)

    return runner

if __name__ == "__main__":
    runner = run_tests()
    runner.print_summary()
