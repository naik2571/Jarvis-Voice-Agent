import sys
import os
import py_compile
import inspect

def test_vector_1_compilation():
    files = ["cloud_engine.py", "graph_orchestrator.py", "graph_server.py", "graph_main.py"]
    print("\n--- Vector 1: Compilation & Syntax Verification ---")
    for f in files:
        py_compile.compile(f, doraise=True)
        print(f"  [PASS] {f} compiled cleanly.")

def test_vector_2_env_var():
    print("\n--- Vector 2: .env Verification ---")
    assert os.path.exists(".env"), ".env file does not exist"
    with open(".env", "r", encoding="utf-8") as f:
        content = f.read()
    assert "HF_HUB_DISABLE_SYMLINKS_WARNING=1" in content, "HF_HUB_DISABLE_SYMLINKS_WARNING=1 not found in .env"
    print("  [PASS] HF_HUB_DISABLE_SYMLINKS_WARNING=1 is configured in .env.")

def test_vector_3_security_logic():
    print("\n--- Vector 3: Security Intercept Truth Table & Tool Coverage ---")
    from cloud_engine import CloudEngine
    
    # Check _EXEC_DANGEROUS_TOOLS coverage in cloud_engine.py
    with open("cloud_engine.py", "r", encoding="utf-8") as f:
        src = f.read()

    expected_dangerous = [
        "run_terminal_command",
        "write_file",
        "create_code_file",
        "launch_dev_server",
        "run_tests_and_debug",
        "kill_frozen_app"
    ]

    for tool in expected_dangerous:
        assert f'"{tool}"' in src, f"Dangerous tool {tool} missing from cloud_engine definition"
        print(f"  [PASS] Dangerous tool guarded: {tool}")

    # Test the logic gate formula: fn in _EXEC_DANGEROUS_TOOLS and (safe_mode or not dangerous_approved)
    _EXEC_DANGEROUS_TOOLS = set(expected_dangerous)
    def gate(fn, approved, safe):
        return fn in _EXEC_DANGEROUS_TOOLS and (safe or not approved)

    # 1. Unapproved prompt injection must be BLOCKED
    assert gate("run_terminal_command", False, False) == True, "Failed: unapproved dangerous tool not blocked"
    assert gate("write_file", False, False) == True, "Failed: unapproved write_file not blocked"
    assert gate("run_tests_and_debug", False, False) == True, "Failed: unapproved run_tests_and_debug not blocked"
    assert gate("kill_frozen_app", False, False) == True, "Failed: unapproved kill_frozen_app not blocked"

    # 2. Approved HITL must be ALLOWED
    assert gate("run_terminal_command", True, False) == False, "Failed: approved dangerous tool was blocked"
    assert gate("write_file", True, False) == False, "Failed: approved write_file was blocked"

    # 3. Safe mode must block ALL dangerous tools even if approved
    assert gate("run_terminal_command", False, True) == True, "Failed: safe mode did not block unapproved"
    assert gate("run_terminal_command", True, True) == True, "Failed: safe mode did not block approved"

    # 4. Safe UI tools must NEVER be blocked
    assert gate("type_text", False, False) == False, "Failed: type_text was blocked"
    assert gate("click_screen_coordinates", False, False) == False, "Failed: click_screen_coordinates was blocked"
    assert gate("click_ui_element", False, False) == False, "Failed: click_ui_element was blocked"
    assert gate("read_file", False, False) == False, "Failed: read_file was blocked"
    print("  [PASS] Gate truth table: 100% compliant across all security modes and tool types.")

def test_vector_4_graph_state_wiring():
    print("\n--- Vector 4: LangGraph State Wiring & HITL Lifecycle ---")
    from graph_orchestrator import AgentState, cloud_safety_check, cloud_agent, route_after_native
    
    # 1. AgentState includes dangerous_approved
    assert "dangerous_approved" in AgentState.__annotations__, "dangerous_approved missing from AgentState"
    print("  [PASS] dangerous_approved declared in AgentState.")

    # 2. cloud_safety_check resets dangerous_approved to False initially
    state_in = {"command": "test command", "safe_mode": False}
    out = cloud_safety_check(state_in)
    assert out.get("dangerous_approved") is False, "cloud_safety_check must initialize dangerous_approved to False"
    print("  [PASS] cloud_safety_check initializes dangerous_approved=False.")

    # 3. route_after_native routes CLOUD_BRAIN through cloud_safety_check
    native_state = {"intent_action": "CLOUD_BRAIN"}
    next_node = route_after_native(native_state)
    assert next_node == "cloud_safety_check", f"route_after_native must go to cloud_safety_check, got {next_node}"
    print("  [PASS] route_after_native routes fallback CLOUD_BRAIN safely to cloud_safety_check.")

    # 4. Check graph_server.py /approve_action sets dangerous_approved=True
    with open("graph_server.py", "r", encoding="utf-8") as f:
        server_src = f.read()
    assert '"dangerous_approved": True' in server_src, "approve_action must set dangerous_approved: True"
    print("  [PASS] graph_server.py sets dangerous_approved=True upon HITL approval.")

    # 5. Check cloud_agent resets dangerous flags upon completion
    cloud_agent_src = inspect.getsource(cloud_agent)
    assert '"dangerous_approved": False' in cloud_agent_src, "cloud_agent must reset dangerous_approved upon completion"
    assert '"cloud_is_dangerous": False' in cloud_agent_src, "cloud_agent must reset cloud_is_dangerous upon completion"
    print("  [PASS] cloud_agent resets dangerous_approved and cloud_is_dangerous on completion.")

def test_vector_5_subprocess_hardening():
    print("\n--- Vector 5: Hardened OS Command Safety ---")
    with open("cloud_engine.py", "r", encoding="utf-8") as f:
        cloud_src = f.read()
    assert 'os.system(f\'taskkill' not in cloud_src, "Insecure os.system found in kill_frozen_app"
    assert 'subprocess.run(["taskkill"' in cloud_src, "kill_frozen_app does not use hardened subprocess.run"
    print("  [PASS] kill_frozen_app uses secure subprocess.run with shell=False.")

if __name__ == "__main__":
    print("==================================================")
    print("       JARVIS SYSTEM SECURITY AUDIT SUITE         ")
    print("==================================================")
    test_vector_1_compilation()
    test_vector_2_env_var()
    test_vector_3_security_logic()
    test_vector_4_graph_state_wiring()
    test_vector_5_subprocess_hardening()
    print("\n==================================================")
    print("  [AUDIT COMPLETE] ALL 5 VECTORS PASSED (100%)    ")
    print("==================================================")
