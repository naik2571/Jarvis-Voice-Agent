import os
import sys
import yaml
from test_config import JARVIS_ROOT, TestRunner, Colors

def run_tests():
    runner = TestRunner("Vector 12: Universal Model Router & Multi-Provider Architecture")
    print(f"\n{Colors.BOLD}{Colors.CYAN}=== Testing Universal Model Router, Fallback Chains & Multi-Provider Engine ==={Colors.RESET}")

    import model_router
    from model_router import UniversalModelRouter, PROVIDER_CONFIGS

    # 1. Provider Registry Completeness
    def test_provider_registry():
        expected_providers = ["gemini", "openai", "deepseek", "groq", "openrouter", "ollama"]
        for p in expected_providers:
            assert p in PROVIDER_CONFIGS, f"Provider {p} missing from PROVIDER_CONFIGS"
            cfg = PROVIDER_CONFIGS[p]
            assert "display_name" in cfg, f"Provider {p} missing display_name"
            assert "base_url" in cfg, f"Provider {p} missing base_url"
            assert "default_model" in cfg, f"Provider {p} missing default_model"
    runner.run_case("Provider Registry: All 6 core providers mapped with endpoints", test_provider_registry)

    # 2. Tier Builder Logic
    def test_tier_builder():
        router = UniversalModelRouter()
        tier = router._build_tier("Tier 1: Primary", "deepseek", "deepseek-coder")
        assert tier is not None
        assert tier["tier_name"] == "Tier 1: Primary"
        assert tier["provider"] == "deepseek"
        assert tier["model"] == "deepseek-coder"
        assert "api.deepseek.com" in tier["base_url"]
        assert "display_name" in tier
    runner.run_case("Tier Builder: Construct valid provider tier with custom model override", test_tier_builder)

    # 3. YAML Configuration Contract
    def test_yaml_config_contract():
        yaml_path = os.path.join(JARVIS_ROOT, "model_config.yaml")
        assert os.path.exists(yaml_path), "model_config.yaml does not exist in Jarvis root"
        with open(yaml_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        assert isinstance(data, dict), "model_config.yaml root is not a dict"
        assert "routing_strategy" in data, "Missing routing_strategy in model_config.yaml"
        assert "timeout" in data, "Missing timeout in model_config.yaml"
        assert "tiers" in data, "Missing tiers in model_config.yaml"
        assert "primary" in data["tiers"], "Missing primary tier in model_config.yaml"
        assert "local" in data["tiers"], "Missing local tier in model_config.yaml"
        assert "fallbacks" in data, "Missing fallbacks in model_config.yaml"
    runner.run_case("Configuration Contract: model_config.yaml schema and fallback chains", test_yaml_config_contract)

    # 4. Environment Variable Precedence
    def test_env_precedence():
        orig_p = os.environ.get("PRIMARY_PROVIDER")
        orig_m = os.environ.get("PRIMARY_MODEL")
        try:
            os.environ["PRIMARY_PROVIDER"] = "groq"
            os.environ["PRIMARY_MODEL"] = "llama-3.3-70b-versatile"
            router = UniversalModelRouter()
            primary = router.tiers[0]
            assert primary["provider"] == "groq", f"Expected groq, got {primary['provider']}"
            assert primary["model"] == "llama-3.3-70b-versatile", f"Expected llama-3.3-70b-versatile, got {primary['model']}"
        finally:
            if orig_p is not None:
                os.environ["PRIMARY_PROVIDER"] = orig_p
            elif "PRIMARY_PROVIDER" in os.environ:
                del os.environ["PRIMARY_PROVIDER"]
            if orig_m is not None:
                os.environ["PRIMARY_MODEL"] = orig_m
            elif "PRIMARY_MODEL" in os.environ:
                del os.environ["PRIMARY_MODEL"]
    runner.run_case("Configuration Precedence: Environment variables override YAML settings", test_env_precedence)

    # 5. Provider Auto-Detection when Unset
    def test_auto_detection():
        router = UniversalModelRouter()
        assert len(router.tiers) >= 1
        assert router.tiers[0]["provider"] in ["gemini", "openai", "deepseek", "groq", "ollama"]
    runner.run_case("Provider Auto-Detection: Graceful fallback when provider is unspecified", test_auto_detection)

    # 6. Custom OpenAI-Compatible Provider Support
    def test_custom_provider():
        router = UniversalModelRouter()
        custom_tier = router._build_tier("Tier 1: Custom", "vllm_local", "my-custom-model")
        assert custom_tier["provider"] == "vllm_local"
        assert custom_tier["model"] == "my-custom-model"
        assert "base_url" in custom_tier
    runner.run_case("Custom Provider: Support for arbitrary OpenAI-compatible endpoints", test_custom_provider)

    # Helper mock classes for testing failover simulation
    class MockCallClient:
        def __init__(self, name, fail_exc=None):
            self.name = name
            self.fail_exc = fail_exc
            self.chat = self
            self.completions = self
            self.received_kwargs = {}

        def create(self, **kwargs):
            self.received_kwargs = kwargs
            if self.fail_exc:
                raise self.fail_exc
            class DummyResponse:
                class DummyChoice:
                    class DummyMsg:
                        content = f"Response from {self.name}"
                        tool_calls = None
                    message = DummyMsg()
                choices = [DummyChoice()]
            return DummyResponse()

    # 7. Cascading Failover on HTTP 429 Rate Limit
    def test_cascading_failover_429():
        router = UniversalModelRouter()
        c1 = MockCallClient("Tier 1 Cloud", fail_exc=Exception("429 RateLimitError: quota exceeded"))
        c2 = MockCallClient("Tier 2 Backup Cloud", fail_exc=None)

        router.tiers = [
            {"tier_name": "Tier 1: Primary", "provider": "gemini", "model": "gemini-2.5-flash", "client": c1},
            {"tier_name": "Tier 2: Backup", "provider": "deepseek", "model": "deepseek-chat", "client": c2},
        ]
        resp = router.create_chat_completion([{"role": "user", "content": "hello"}])
        assert getattr(resp, "_active_tier") == "Tier 2: Backup"
        assert resp.choices[0].message.content == "Response from Tier 2 Backup Cloud"
    runner.run_case("Cascading Failover: Seamless switchover to Tier 2 on HTTP 429", test_cascading_failover_429)

    # 8. Cascading Failover on HTTP 500 / 503 Server Error
    def test_cascading_failover_500():
        router = UniversalModelRouter()
        c1 = MockCallClient("Tier 1 Cloud", fail_exc=Exception("503 Service Unavailable"))
        c2 = MockCallClient("Tier 2 Backup Cloud", fail_exc=None)

        router.tiers = [
            {"tier_name": "Tier 1: Primary", "provider": "gemini", "model": "gemini-2.5-flash", "client": c1},
            {"tier_name": "Tier 2: Backup", "provider": "openai", "model": "gpt-4o-mini", "client": c2},
        ]
        resp = router.create_chat_completion([{"role": "user", "content": "ping"}])
        assert getattr(resp, "_active_tier") == "Tier 2: Backup"
        assert resp.choices[0].message.content == "Response from Tier 2 Backup Cloud"
    runner.run_case("Cascading Failover: Seamless switchover to Tier 2 on HTTP 500/503", test_cascading_failover_500)

    # 9. Circuit Breaker Local Hardware Fallback (Ollama)
    def test_circuit_breaker_local():
        router = UniversalModelRouter()
        c1 = MockCallClient("Tier 1 Cloud", fail_exc=Exception("429 Rate Limit"))
        c2 = MockCallClient("Tier 2 Cloud", fail_exc=Exception("Connection Timeout"))
        c3 = MockCallClient("Tier 3 Local Ollama", fail_exc=None)

        router.tiers = [
            {"tier_name": "Tier 1: Primary", "provider": "gemini", "model": "gemini-2.5-flash", "client": c1},
            {"tier_name": "Tier 2: Backup", "provider": "deepseek", "model": "deepseek-chat", "client": c2},
            {"tier_name": "Tier 3: Local Hardware", "provider": "ollama", "model": "llama3.2:1b", "client": c3},
        ]
        resp = router.create_chat_completion([{"role": "user", "content": "offline task"}])
        assert getattr(resp, "_active_tier") == "Tier 3: Local Hardware"
        assert getattr(resp, "_active_provider") == "ollama"
        assert resp.choices[0].message.content == "Response from Tier 3 Local Ollama"
    runner.run_case("Circuit Breaker: 3-Tier fallback to Local Hardware Ollama on total cloud outage", test_circuit_breaker_local)

    # 10. All-Tier Exhaustion Safety Exception
    def test_exhaustion_safety():
        router = UniversalModelRouter()
        c1 = MockCallClient("Tier 1 Cloud", fail_exc=Exception("Fatal network error"))
        router.tiers = [
            {"tier_name": "Tier 1: Primary", "provider": "gemini", "model": "gemini-2.5-flash", "client": c1},
        ]
        threw = False
        try:
            router.create_chat_completion([{"role": "user", "content": "test"}])
        except Exception as e:
            threw = True
            assert "exhausted" in str(e).lower() or "failed" in str(e).lower()
        assert threw, "create_chat_completion should raise when all tiers fail"
    runner.run_case("Exhaustion Safety: Clean descriptive exception when all configured tiers fail", test_exhaustion_safety)

    # 11. Response Metadata Tagging
    def test_metadata_tagging():
        router = UniversalModelRouter()
        c = MockCallClient("SuccessClient", fail_exc=None)
        router.tiers = [
            {"tier_name": "Tier 1: Primary", "provider": "openai", "model": "gpt-4o-mini", "client": c},
        ]
        resp = router.create_chat_completion([{"role": "user", "content": "test"}])
        assert hasattr(resp, "_active_provider"), "Response missing _active_provider"
        assert hasattr(resp, "_active_model"), "Response missing _active_model"
        assert hasattr(resp, "_active_tier"), "Response missing _active_tier"
        assert resp._active_provider == "openai"
        assert resp._active_model == "gpt-4o-mini"
    runner.run_case("Response Metadata: ChatCompletion tagged with active provider, model and tier", test_metadata_tagging)

    # 12. Tool Calling and Choice Passthrough
    def test_tool_passthrough():
        router = UniversalModelRouter()
        c = MockCallClient("ToolClient", fail_exc=None)
        router.tiers = [
            {"tier_name": "Tier 1: Primary", "provider": "gemini", "model": "gemini-2.5-flash", "client": c},
        ]
        dummy_tools = [{"type": "function", "function": {"name": "test_func", "parameters": {}}}]
        router.create_chat_completion(
            messages=[{"role": "user", "content": "call tool"}],
            tools=dummy_tools,
            temperature=0.2
        )
        assert "tools" in c.received_kwargs, "tools not passed to client"
        assert c.received_kwargs["tools"] == dummy_tools
        assert c.received_kwargs["tool_choice"] == "auto"
        assert c.received_kwargs["temperature"] == 0.2
    runner.run_case("Tool Contracts: Transparent passthrough of tools, tool_choice and kwargs", test_tool_passthrough)

    # 13. Setup Wizard Provider Alignment Contract
    def test_setup_wizard_alignment():
        from setup_wizard import SetupWizard
        wizard = SetupWizard()
        try:
            assert hasattr(wizard, "MODEL_PROVIDERS"), "SetupWizard missing MODEL_PROVIDERS"
            assert hasattr(wizard, "BACKUP_PROVIDERS"), "SetupWizard missing BACKUP_PROVIDERS"
            for label, info in wizard.MODEL_PROVIDERS.items():
                p = info["provider"]
                assert p in PROVIDER_CONFIGS, f"SetupWizard provider {p} not recognized in router"
        finally:
            wizard.destroy()
    runner.run_case("Setup Wizard Contract: MODEL_PROVIDERS aligned with Universal Router registry", test_setup_wizard_alignment)

    # 14. CloudEngine Backward Compatibility Contract
    def test_cloud_engine_backward_compat():
        import cloud_engine
        engine = cloud_engine.CloudEngine()
        assert hasattr(engine, "router"), "CloudEngine missing router instance"
        assert hasattr(engine, "client"), "CloudEngine missing backward-compatible client attribute"
        assert hasattr(engine, "model_name"), "CloudEngine missing backward-compatible model_name"
        assert isinstance(engine.model_name, str)
    runner.run_case("CloudEngine Compatibility: Backward-compatible client and model_name attributes", test_cloud_engine_backward_compat)

    return runner

if __name__ == "__main__":
    runner = run_tests()
    runner.print_summary()
