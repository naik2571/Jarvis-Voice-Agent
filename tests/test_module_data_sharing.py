import os
import sys
import inspect
from test_config import TestRunner, Colors, JARVIS_ROOT

def run_tests():
    runner = TestRunner("Vector 9: Inter-Module Data Sharing & State Pipeline")
    print(f"\n{Colors.BOLD}{Colors.CYAN}=== Testing Inter-Module Data Flow, State Contracts & Pipeline Integration ==={Colors.RESET}")

    from graph_orchestrator import jarvis_graph, AgentState, cloud_agent, nlp_router, cloud_safety_check
    from cloud_engine import CloudEngine
    from local_engine import LocalEngine
    from logger_service import log_command, log_routing, log_response, get_recent_logs, LOG_FILE
    import graph_server

    # 1. State Contract: Parameters between cloud_agent and cloud_engine.process_multimodal
    def test_cloud_agent_to_engine_contract():
        engine = CloudEngine()
        sig = inspect.signature(engine.process_multimodal)
        expected_params = [
            "prompt", "use_search", "include_screen", "user_image",
            "stream", "safe_mode", "dangerous_approved"
        ]
        for p in expected_params:
            assert p in sig.parameters, (
                f"Contract mismatch: '{p}' missing from CloudEngine.process_multimodal signature"
            )
        # Check defaults
        assert sig.parameters["dangerous_approved"].default is False, "dangerous_approved default must be False"
        assert sig.parameters["safe_mode"].default is False, "safe_mode default must be False"
    runner.run_case("Contract: cloud_agent -> cloud_engine parameter compatibility", test_cloud_agent_to_engine_contract)

    # 2. State Contract: LangGraph AgentState dictionary completeness
    def test_agent_state_contract():
        expected_keys = {
            "command", "user_image_path", "safe_mode",
            "intent_action", "intent_target",
            "requires_approval", "is_dangerous",
            "cloud_requires_approval", "cloud_is_dangerous", "dangerous_approved",
            "final_response", "streamed_chunks"
        }
        actual_keys = set(AgentState.__annotations__.keys())
        missing = expected_keys - actual_keys
        assert not missing, f"Missing state keys in AgentState: {missing}"
    runner.run_case("Contract: AgentState TypedDict shares all required pipeline keys", test_agent_state_contract)

    # 3. Live State Pipeline Flow: Passing data through LangGraph Nodes
    def test_pipeline_data_flow():
        # Step A: nlp_router node receives state and produces shared intent
        input_state: AgentState = {
            "command": "open chrome",
            "user_image_path": None,
            "safe_mode": False
        }
        router_output = nlp_router(input_state)
        assert router_output.get("intent_action") == "NATIVE_OPEN", "Router failed to share intent_action"
        assert router_output.get("intent_target") == "chrome", "Router failed to share intent_target"

        # Step B: cloud_safety_check receives state and sets security flags
        safety_input = {
            "command": "search the price of bitcoin",
            "safe_mode": False
        }
        safety_output = cloud_safety_check(safety_input)
        assert "cloud_is_dangerous" in safety_output, "cloud_safety_check missing cloud_is_dangerous"
        assert "dangerous_approved" in safety_output, "cloud_safety_check missing dangerous_approved"
        assert safety_output["dangerous_approved"] is False, "Initial dangerous_approved must be False"
    runner.run_case("Data Flow: State dictionary mutation and propagation across nodes", test_pipeline_data_flow)

    # 4. Checkpoint State Sharing & Thread Persistence
    def test_checkpoint_state_sharing():
        test_thread = "test_data_share_thread_42"
        session_config = {"configurable": {"thread_id": test_thread}}

        # Update state directly via jarvis_graph
        jarvis_graph.update_state(
            session_config,
            {"command": "test shared state", "cloud_is_dangerous": True, "dangerous_approved": True}
        )

        # Retrieve state from checkpointer
        persisted_state = jarvis_graph.get_state(session_config)
        assert persisted_state.values.get("command") == "test shared state", "Failed to retrieve persisted command"
        assert persisted_state.values.get("dangerous_approved") is True, "Failed to retrieve persisted dangerous_approved"
        assert persisted_state.values.get("cloud_is_dangerous") is True, "Failed to retrieve persisted cloud_is_dangerous"
    runner.run_case("Checkpoint Memory: Multi-node state persistence and retrieval", test_checkpoint_state_sharing)

    # 5. Inter-Module Logging Data Sharing
    def test_logging_data_sharing():
        test_tag = f"test_tag_{int(os.getpid())}"
        log_command(f"command_{test_tag}", client_ip="192.168.1.99")
        log_routing(f"command_{test_tag}", "NATIVE_OPEN", "notepad")
        log_response(f"command_{test_tag}", f"response_{test_tag}")

        recent = get_recent_logs(max_lines=20)
        found_cmd = any(f"command_{test_tag}" in line for line in recent)
        found_resp = any(f"response_{test_tag}" in line for line in recent)
        assert found_cmd, f"Command log '{test_tag}' not retrieved from shared log file"
        assert found_resp, f"Response log '{test_tag}' not retrieved from shared log file"
    runner.run_case("Log Service: Shared activity log persistence across modules", test_logging_data_sharing)

    # 6. Shared Environment Variables Propagation
    def test_shared_environment_propagation():
        pin = os.environ.get("JARVIS_PIN")
        assert pin is not None and len(pin) > 0, "JARVIS_PIN not shared in os.environ"
        assert graph_server.CORRECT_PIN == pin, "graph_server.CORRECT_PIN does not match os.environ"
        assert os.environ.get("OLLAMA_KEEP_ALIVE") == "5m", "OLLAMA_KEEP_ALIVE not propagated as 5m"
    runner.run_case("Environment: .env variables correctly shared across runtime modules", test_shared_environment_propagation)

    # 7. Profile Vault Data Sharing with CloudEngine
    def test_profile_vault_data_sharing():
        from profile_vault import get_user_profile, load_env_dict
        profile = get_user_profile()
        assert isinstance(profile, dict), "get_user_profile did not return a dict"
        for key in ["first_name", "last_name", "full_name", "email", "phone", "company"]:
            assert key in profile, f"Missing key '{key}' in shared user profile"
        # Test injection contract: verify CloudEngine imports and uses profile_vault
        import cloud_engine
        assert hasattr(cloud_engine, "get_user_profile"), "cloud_engine missing get_user_profile import"
    runner.run_case("Profile Vault: Shared profile data injection contract with CloudEngine", test_profile_vault_data_sharing)

    # 8. Speech & Voice Manager Multilingual Data Sharing
    def test_voice_manager_data_sharing():
        from voice_manager import list_available_voices
        voices = list_available_voices()
        assert isinstance(voices, list), "list_available_voices did not return a list"
        import json
        lang_path = os.path.join(JARVIS_ROOT, "languages.json")
        assert os.path.exists(lang_path), "languages.json missing from Jarvis root"
        with open(lang_path, "r", encoding="utf-8") as f:
            lang_data = json.load(f)
        assert "Hindi" in lang_data, "Hindi configuration missing from languages.json"
        assert "Spanish" in lang_data, "Spanish configuration missing from languages.json"
    runner.run_case("Speech & Voice Manager: Multilingual voice catalog contract", test_voice_manager_data_sharing)

    # 9. Hardware Spec Detection & Dynamic Model Auto-Tiering
    def test_hardware_spec_auto_tiering():
        from setup_wizard import detect_system_specs
        # Live hardware detection
        live_specs = detect_system_specs()
        assert isinstance(live_specs, dict), "detect_system_specs did not return a dict"
        assert "ram_gb" in live_specs and live_specs["ram_gb"] > 0, "Invalid ram_gb in live specs"
        assert "cpu_cores" in live_specs and live_specs["cpu_cores"] >= 1, "Invalid cpu_cores in live specs"
        assert "recommended_model" in live_specs, "Missing recommended_model in live specs"
        assert live_specs["recommended_model"] in ["llama3.2:1b", "llama3.2:3b"], "Unexpected recommended_model"

        # High-spec tiering threshold test (>=16 GB RAM -> llama3.2:3b)
        high_specs = detect_system_specs(ram_override_gb=16.0)
        assert high_specs["recommended_model"] == "llama3.2:3b", "16GB RAM should select llama3.2:3b"
        assert "3b" in high_specs["recommended_model"]
        assert high_specs["tier"] == "High-Performance"

        ultra_high_specs = detect_system_specs(ram_override_gb=32.0)
        assert ultra_high_specs["recommended_model"] == "llama3.2:3b", "32GB RAM should select llama3.2:3b"

        # Standard / Budget tiering threshold test (<16 GB RAM -> llama3.2:1b)
        std_specs = detect_system_specs(ram_override_gb=8.0)
        assert std_specs["recommended_model"] == "llama3.2:1b", "8GB RAM should select llama3.2:1b"
        assert "1b" in std_specs["recommended_model"]
        assert "Standard" in std_specs["tier"]

        low_specs = detect_system_specs(ram_override_gb=4.0)
        assert low_specs["recommended_model"] == "llama3.2:1b", "4GB RAM should select llama3.2:1b"
    runner.run_case("Setup Wizard: Hardware Spec Detection & Dynamic Model Auto-Tiering", test_hardware_spec_auto_tiering)

    # 10. Local Engine Dynamic Model Selection via OLLAMA_MODEL
    def test_local_engine_dynamic_model():
        import local_engine
        orig_env = os.environ.get("OLLAMA_MODEL")

        try:
            # Case A: OLLAMA_MODEL set to llama3.2:3b
            os.environ["OLLAMA_MODEL"] = "llama3.2:3b"
            engine_3b = local_engine.LocalEngine()
            assert engine_3b.model_name == "llama3.2:3b", f"Expected llama3.2:3b, got {engine_3b.model_name}"

            # Case B: OLLAMA_MODEL cleared -> fallback to llama3.2:1b
            if "OLLAMA_MODEL" in os.environ:
                del os.environ["OLLAMA_MODEL"]
            engine_default = local_engine.LocalEngine()
            assert engine_default.model_name == "llama3.2:1b", f"Expected default llama3.2:1b, got {engine_default.model_name}"
        finally:
            if orig_env is not None:
                os.environ["OLLAMA_MODEL"] = orig_env
            elif "OLLAMA_MODEL" in os.environ:
                del os.environ["OLLAMA_MODEL"]
    runner.run_case("Local Engine: Dynamic Model Selection via OLLAMA_MODEL", test_local_engine_dynamic_model)

    # 11. Universal Model Router: Multi-Provider Configuration & Cascading Fallback
    def test_universal_model_router():
        import model_router
        from model_router import UniversalModelRouter, PROVIDER_CONFIGS

        assert "gemini" in PROVIDER_CONFIGS
        assert "openai" in PROVIDER_CONFIGS
        assert "deepseek" in PROVIDER_CONFIGS
        assert "groq" in PROVIDER_CONFIGS
        assert "ollama" in PROVIDER_CONFIGS

        router = UniversalModelRouter()
        assert len(router.tiers) >= 1, "UniversalModelRouter must configure at least 1 tier"
        primary_tier = router.tiers[0]
        assert primary_tier["tier_name"] == "Tier 1: Primary"
        assert primary_tier["provider"] in PROVIDER_CONFIGS

        # Test cascading fallback logic simulation
        call_order = []
        class DummyFailClient:
            def __init__(self, name, fail=True):
                self.name = name
                self.fail = fail
                self.chat = self
                self.completions = self
            def create(self, **kwargs):
                call_order.append(self.name)
                if self.fail:
                    raise Exception("429 Rate Limit Exceeded")
                class DummyResp:
                    class DummyChoice:
                        class DummyMsg:
                            content = f"Success from {self.name}"
                            tool_calls = None
                        message = DummyMsg()
                    choices = [DummyChoice()]
                return DummyResp()

        # Inject dummy clients: Tier 1 fails, Tier 2 succeeds
        router.tiers = [
            {"tier_name": "Tier 1: Primary", "provider": "gemini", "model": "gemini-2.5-flash", "base_url": "http://dummy", "api_key": "k1", "client": DummyFailClient("Tier1", fail=True)},
            {"tier_name": "Tier 2: Backup", "provider": "deepseek", "model": "deepseek-chat", "base_url": "http://dummy", "api_key": "k2", "client": DummyFailClient("Tier2", fail=False)},
        ]
        resp = router.create_chat_completion([{"role": "user", "content": "hello"}])
        assert "Tier 2" in getattr(resp, "_active_tier", "")
        assert resp.choices[0].message.content == "Success from Tier2"
        assert call_order == ["Tier1", "Tier2"], f"Expected cascading call order, got {call_order}"
    runner.run_case("Universal Model Router: Multi-Provider Configuration & Cascading Failover", test_universal_model_router)

    return runner

if __name__ == "__main__":
    runner = run_tests()
    runner.print_summary()
