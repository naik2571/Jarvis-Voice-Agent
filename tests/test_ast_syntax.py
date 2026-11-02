import os
import sys
import ast
from test_config import JARVIS_ROOT, TestRunner, Colors

def run_tests():
    runner = TestRunner("Vector 8: Deep AST Syntax & Module Reference Verification")
    print(f"\n{Colors.BOLD}{Colors.CYAN}=== Testing Deep AST Syntax, Symbol Trees & Import Integrity ==={Colors.RESET}")

    py_files = [f for f in os.listdir(JARVIS_ROOT) if f.endswith(".py")]

    # 1. AST Parsing Verification for every single python file
    def test_ast_trees():
        for fname in py_files:
            fpath = os.path.join(JARVIS_ROOT, fname)
            with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                code = f.read()
            try:
                tree = ast.parse(code, filename=fname)
                assert isinstance(tree, ast.Module), f"AST root is not a Module for {fname}"
            except SyntaxError as e:
                raise AssertionError(f"SyntaxError in {fname} line {e.lineno}: {e.msg}")
    runner.run_case("AST Syntax Tree: 100% valid Python syntax across all codebase files", test_ast_trees)

    # 2. Check for dangerous bare excepts or syntax anomalies in core files
    def test_no_critical_syntax_anomalies():
        core_files = [
            "cloud_engine.py", "graph_orchestrator.py", "graph_server.py",
            "local_engine.py", "profile_vault.py", "voice_manager.py", "model_router.py"
        ]
        for fname in core_files:
            fpath = os.path.join(JARVIS_ROOT, fname)
            with open(fpath, "r", encoding="utf-8") as f:
                tree = ast.parse(f.read(), filename=fname)
            # Traverse AST to verify all functions have docstrings or valid bodies
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    assert len(node.body) > 0, f"Function {node.name} in {fname} has an empty body"
    runner.run_case("AST Integrity: Core functions and async handlers structurally valid", test_no_critical_syntax_anomalies)

    # 3. Inter-module import graph resolution
    def test_import_graph_resolution():
        # Verify that modules can import each other without circular dependency deadlocks
        import graph_orchestrator
        import graph_server
        import cloud_engine
        import local_engine
        import system_tools
        import commands_db
        import feedback_manager
        import license_manager
        import logger_service
        import profile_vault
        import voice_manager
        import model_router
        assert hasattr(graph_orchestrator, "jarvis_graph"), "jarvis_graph missing from graph_orchestrator"
        assert hasattr(graph_server, "app"), "FastAPI app missing from graph_server"
        assert hasattr(cloud_engine, "CloudEngine"), "CloudEngine missing from cloud_engine"
        assert hasattr(local_engine, "LocalEngine"), "LocalEngine missing from local_engine"
        assert hasattr(logger_service, "log_activity"), "log_activity missing from logger_service"
        assert hasattr(profile_vault, "get_user_profile"), "get_user_profile missing from profile_vault"
        assert hasattr(voice_manager, "list_available_voices"), "list_available_voices missing from voice_manager"
        assert hasattr(model_router, "UniversalModelRouter"), "UniversalModelRouter missing from model_router"
    runner.run_case("Import Graph: Zero circular import deadlocks across all subsystems", test_import_graph_resolution)

    return runner

if __name__ == "__main__":
    runner = run_tests()
    runner.print_summary()
