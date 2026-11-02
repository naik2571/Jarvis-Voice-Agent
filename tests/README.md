# Jarvis Automated Test & Verification Suite

Comprehensive test automation framework designed to audit, test, and verify the **Jarvis AI OS Orchestrator** backend (`C:\Users\nek\Downloads\jarvis`).

---

## 🚀 Quick Start

### Option 1: Run Full Test Suite (Recommended)
From PowerShell or Command Prompt:
```cmd
cd C:\Users\nek\Downloads\jarvis_test
python run_all_tests.py
```
Or simply double-click:
```cmd
run_tests.bat
```

### Option 2: Run Individual Test Vectors
You can execute any individual test file independently:
```cmd
python test_compilation.py       # Vector 1: Syntax & Environment
python test_nlp_router.py        # Vector 2: Fast-path & Intent Routing
python test_cloud_agent.py       # Vector 3: Vision Triggers & Search De-Confliction
python test_tool_schemas.py      # Vector 4: Gemini Tool Schemas & Execution
python test_security_hitl.py     # Vector 5: Security Gate & HITL Approvals
python test_api_server.py        # Vector 6: FastAPI Security & CSRF Token Auth
python test_business_logic.py    # Vector 7: 7-Day Trial & 30-Day Feedback Automation
```

---

## 📋 Test Vector Overview

| Vector | Script | Description |
| :--- | :--- | :--- |
| **Vector 1** | `test_compilation.py` | Compiles all core `.py` files with `py_compile`, verifies `.env` keys, and checks package dependencies (`FastAPI`, `LangGraph`, `PyAutoGUI`, `Dotenv`). |
| **Vector 2** | `test_nlp_router.py` | Asserts deterministic fast-path routing (`open chrome` ➡️ `NATIVE_OPEN`, `set volume to 50` ➡️ `NATIVE_VOLUME`, `screenshot` ➡️ `NATIVE_MACRO`, UI interaction keywords ➡️ `CLOUD_BRAIN`). |
| **Vector 3** | `test_cloud_agent.py` | Verifies visual trigger activation (`needs_screen = True` for choosing, clicking, typing) and web search de-confliction (`type [query] in search` does NOT trigger DuckDuckGo). |
| **Vector 4** | `test_tool_schemas.py` | Validates `click_screen_coordinates(x, y)` and `type_text(into_browser_search, press_enter)` schemas, PyAutoGUI execution, and system prompt resolution context. |
| **Vector 5** | `test_security_hitl.py` | Tests prompt injection protection (`SEC-GAP-FIX`), the `_EXEC_DANGEROUS_TOOLS` truth table, `safe_mode` hardening, and LangGraph HITL approval token lifecycle (`dangerous_approved`). |
| **Vector 6** | `test_api_server.py` | Uses `TestClient` to verify the web UI root, constant-time PIN authorization on `/command` and `/stop_audio`, CSRF approval tokens on `/approve_action`, and DDoS rate limiting. |
| **Vector 7** | `test_business_logic.py` | Validates customer satisfaction prompt triggers: silent trial (Days 0–6), prompt triggered on Day 7 (trial end), silent window (Days 8–29), and 30-day recursive prompts. |
| **Vector 8** | `test_ast_syntax.py` | Deep Abstract Syntax Tree (AST) tree parsing across 100% of files, non-empty function body integrity, and inter-subsystem circular import deadlock tests. |
| **Vector 9** | `test_module_data_sharing.py` | Inter-module data flow, TypedDict state contracts, checkpointer thread persistence, shared activity logging, environment synchronization, hardware spec auto-tiering, and OLLAMA_MODEL propagation. |
| **Vector 10** | `test_profile_vault.py` | Dynamic Profile Vault schema, split-name smart auto-derivation, non-destructive `.env` updater, configuration gate, and Tkinter setup modal structure. |
| **Vector 11** | `test_dynamic_autofill.py` | Closed-loop form autofill, in-page coordinate grounding vs omnibox, self-healing Tab-navigation fallback, explicit prompt argument override, and batch processing. |

---

## 🛠 Adding New Tests in the Future

All test scripts import `TestRunner` and `Colors` from `test_config.py`:
```python
from test_config import TestRunner

def run_tests():
    runner = TestRunner("My New Feature Suite")
    
    def test_my_feature():
        assert 1 + 1 == 2, "Math error"
    runner.run_case("Check Feature X", test_my_feature)
    
    return runner

if __name__ == "__main__":
    runner = run_tests()
    runner.print_summary()
```
Then register the new test function inside `run_all_tests.py` under the `suites` list.
