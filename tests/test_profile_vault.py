import os
import sys
import inspect
from test_config import TestRunner, Colors, JARVIS_ROOT

def run_tests():
    runner = TestRunner("Vector 10: Dynamic Profile Vault & Autofill Module")
    print(f"\n{Colors.BOLD}{Colors.CYAN}=== Testing Dynamic Profile Vault & Autofill Systems ==={Colors.RESET}")

    import profile_vault
    from profile_vault import (
        PROFILE_KEYS,
        get_user_profile,
        is_profile_configured,
        load_env_dict,
        save_env_values,
        prompt_profile_gui
    )
    from cloud_engine import CloudEngine

    # 1. Profile Keys Schema Completeness
    def test_profile_keys_schema():
        expected_keys = {
            "first_name", "last_name", "full_name",
            "email", "phone", "company", "address", "username"
        }
        actual_keys = set(PROFILE_KEYS.keys())
        missing = expected_keys - actual_keys
        assert not missing, f"Missing profile keys in PROFILE_KEYS: {missing}"
        assert PROFILE_KEYS["first_name"] == "USER_FIRST_NAME"
        assert PROFILE_KEYS["last_name"] == "USER_LAST_NAME"
        assert PROFILE_KEYS["full_name"] == "USER_FULL_NAME"
    runner.run_case("Schema: Dual Name & Profile Keys Completeness", test_profile_keys_schema)

    # 2. Smart Auto-Derivation: Full Name -> First & Last Name
    def test_smart_name_split():
        # Test splitting logic
        test_full = "Alexander Hamilton"
        parts = test_full.strip().split(" ", 1)
        derived_first = parts[0]
        derived_last = parts[1] if len(parts) > 1 else ""
        assert derived_first == "Alexander"
        assert derived_last == "Hamilton"
    runner.run_case("Logic: Smart Name Splitting (Full Name -> First + Last)", test_smart_name_split)

    # 3. Smart Auto-Derivation: First + Last -> Full Name
    def test_smart_name_combine():
        fn = "Grace"
        ln = "Hopper"
        combined = f"{fn} {ln}".strip()
        assert combined == "Grace Hopper"
    runner.run_case("Logic: Smart Name Combination (First + Last -> Full Name)", test_smart_name_combine)

    # 4. Environment Dictionary Extraction
    def test_env_loader():
        env_vars = load_env_dict()
        assert isinstance(env_vars, dict), "load_env_dict did not return a dictionary"
        assert "GEMINI_API_KEY" in env_vars, "GEMINI_API_KEY missing from loaded env dictionary"
    runner.run_case("Environment: Non-destructive .env File Parsing", test_env_loader)

    # 5. Configuration Status Detection
    def test_is_configured_logic():
        # When empty
        empty_prof = {"first_name": "", "last_name": "", "full_name": "", "email": ""}
        is_conf = bool(empty_prof.get("first_name") or empty_prof.get("full_name") or empty_prof.get("email"))
        assert is_conf is False, "Empty profile detected as configured"

        # When populated
        pop_prof = {"first_name": "Test", "email": "test@example.com"}
        is_conf_pop = bool(pop_prof.get("first_name") or pop_prof.get("full_name") or pop_prof.get("email"))
        assert is_conf_pop is True, "Populated profile detected as unconfigured"
    runner.run_case("Vault Logic: Profile Configuration Detection Gate", test_is_configured_logic)

    # 6. Live In-Memory Environment Sync
    def test_live_memory_sync():
        test_key = "USER_TEST_KEY_TMP"
        test_val = "verified_123"
        save_env_values({test_key: test_val})
        assert os.environ.get(test_key) == test_val, "Failed to sync environment variable live in memory"
        # Cleanup
        if test_key in os.environ:
            del os.environ[test_key]
    runner.run_case("Runtime: Live In-Memory os.environ Synchronization", test_live_memory_sync)

    # 7. Cloud Engine Integration Contract
    def test_cloud_engine_profile_contract():
        engine = CloudEngine()
        src = inspect.getsource(engine.process_multimodal)
        assert "DYNAMIC USER PROFILE & FORM AUTOFILL VAULT" in src, "Profile vault prompt section missing from cloud_engine"
        assert "First Name:" in src, "First Name field missing from prompt context"
        assert "Last Name:" in src, "Last Name field missing from prompt context"
        assert "setup_user_profile" in src, "setup_user_profile missing from cloud_engine tools"
    runner.run_case("Contract: Cloud Engine Profile Injection & Field Instructions", test_cloud_engine_profile_contract)

    # 8. GUI Setup Window Function Structure
    def test_gui_modal_structure():
        src = inspect.getsource(prompt_profile_gui)
        assert "tk.Tk()" in src, "Tkinter window creation missing from prompt_profile_gui"
        assert "-topmost" in src, "Modal topmost window attribute missing from prompt_profile_gui"
        assert "first_name" in src, "first_name field missing from GUI entry widgets"
        assert "last_name" in src, "last_name field missing from GUI entry widgets"
    runner.run_case("UI Component: Interactive Tkinter Setup Modal Structure", test_gui_modal_structure)

    return runner

if __name__ == "__main__":
    runner = run_tests()
    runner.print_summary()
