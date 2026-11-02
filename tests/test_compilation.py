import os
import sys
import py_compile
from test_config import JARVIS_ROOT, TestRunner, Colors

def run_tests():
    runner = TestRunner("Vector 1: Compilation & Environment Verification")
    print(f"\n{Colors.BOLD}{Colors.CYAN}=== Testing Compilation, Environment & Imports ==={Colors.RESET}")
    print(f"Target Jarvis Directory: {JARVIS_ROOT}")

    core_files = [
        "cloud_engine.py",
        "graph_orchestrator.py",
        "graph_server.py",
        "graph_main.py",
        "commands_db.py",
        "system_tools.py",
        "feedback_manager.py",
        "license_manager.py",
        "local_engine.py",
        "orchestrator.py",
        "logger_service.py",
        "profile_vault.py",
        "cloud_agent.py",
        "main.py",
        "setup_wizard.py",
        "speech.py",
        "voice_manager.py",
        "mcp_server.py",
        "model_router.py",
        "generate_statistics_pdf.py",
        "generate_jarvis_pdfs.py"
    ]

    for fname in core_files:
        fpath = os.path.join(JARVIS_ROOT, fname)
        def compile_file(p=fpath, name=fname):
            assert os.path.exists(p), f"File {name} does not exist at {p}"
            py_compile.compile(p, doraise=True)
        runner.run_case(f"Syntax & Compilation: {fname}", compile_file)

    # Test .env presence and critical variables
    def test_env():
        env_path = os.path.join(JARVIS_ROOT, ".env")
        assert os.path.exists(env_path), ".env file missing in Jarvis root"
        with open(env_path, "r", encoding="utf-8") as f:
            content = f.read()
        assert "GEMINI_API_KEY=" in content, "GEMINI_API_KEY missing from .env"
        assert "JARVIS_PIN=" in content, "JARVIS_PIN missing from .env"
        assert "HF_HUB_DISABLE_SYMLINKS_WARNING=1" in content, "HF_HUB_DISABLE_SYMLINKS_WARNING=1 missing from .env"
    runner.run_case(".env Configuration Keys", test_env)

    # Test model_config.yaml presence and valid YAML structure
    def test_model_config():
        cfg_path = os.path.join(JARVIS_ROOT, "model_config.yaml")
        assert os.path.exists(cfg_path), "model_config.yaml missing in Jarvis root"
        import yaml
        with open(cfg_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        assert isinstance(data, dict), "model_config.yaml is not a valid dict"
        assert "tiers" in data, "tiers block missing in model_config.yaml"
    runner.run_case("model_config.yaml Configuration Structure", test_model_config)

    # Test core package imports
    def test_dependencies():
        import fastapi
        import langgraph
        import pyautogui
        import pydantic
        import dotenv
        from importlib.metadata import version
        v_lg = version("langgraph")
        assert v_lg, "LangGraph package version not accessible"
        assert fastapi.__version__, "FastAPI version not accessible"
    runner.run_case("Critical Python Dependencies Available", test_dependencies)

    return runner

if __name__ == "__main__":
    runner = run_tests()
    runner.print_summary()
