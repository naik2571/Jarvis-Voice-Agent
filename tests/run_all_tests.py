import os
import sys
import time

# Ensure current test folder is in sys.path
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

from test_config import Colors, JARVIS_ROOT

import test_compilation
import test_nlp_router
import test_cloud_agent
import test_tool_schemas
import test_security_hitl
import test_api_server
import test_business_logic
import test_ast_syntax
import test_module_data_sharing
import test_profile_vault
import test_dynamic_autofill
import test_model_router

def run_suite():
    start_total = time.time()
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'='*68}")
    print(f"      JARVIS MASTER VERIFICATION & TEST AUTOMATION SUITE      ")
    print(f"{'='*68}{Colors.RESET}")
    print(f"Target Jarvis Codebase: {Colors.YELLOW}{JARVIS_ROOT}{Colors.RESET}")
    print(f"Test Suite Location:    {Colors.YELLOW}{CURRENT_DIR}{Colors.RESET}\n")

    suites = [
        ("Vector 1: Compilation & Environment", test_compilation.run_tests),
        ("Vector 2: NLP Router Routing Gates", test_nlp_router.run_tests),
        ("Vector 3: Cloud Agent & Search De-Confliction", test_cloud_agent.run_tests),
        ("Vector 4: Tool Schemas & Execution Logic", test_tool_schemas.run_tests),
        ("Vector 5: Security Gate & HITL Lifecycle", test_security_hitl.run_tests),
        ("Vector 6: FastAPI Server & Token Auth", test_api_server.run_tests),
        ("Vector 7: Business Logic & Feedback Automation", test_business_logic.run_tests),
        ("Vector 8: Deep AST Syntax & Import Graphs", test_ast_syntax.run_tests),
        ("Vector 9: Inter-Module Data Sharing & Pipeline", test_module_data_sharing.run_tests),
        ("Vector 10: Dynamic Profile Vault & Autofill", test_profile_vault.run_tests),
        ("Vector 11: Dynamic Autofill & Self-Healing", test_dynamic_autofill.run_tests),
        ("Vector 12: Universal Model Router & Multi-Provider", test_model_router.run_tests),
    ]

    suite_results = []
    total_tests = 0
    total_passed = 0
    total_failed = 0

    for name, run_fn in suites:
        try:
            runner = run_fn()
            t_total = len(runner.results)
            t_passed = sum(1 for r in runner.results if r.passed)
            t_failed = t_total - t_passed
            total_tests += t_total
            total_passed += t_passed
            total_failed += t_failed
            suite_results.append({
                "name": name,
                "total": t_total,
                "passed": t_passed,
                "failed": t_failed,
                "status": "PASS" if t_failed == 0 else "FAIL"
            })
        except Exception as e:
            suite_results.append({
                "name": name,
                "total": 0,
                "passed": 0,
                "failed": 1,
                "status": f"ERROR ({type(e).__name__})"
            })
            total_failed += 1

    elapsed = time.time() - start_total

    # Master Table Report
    print(f"\n\n{Colors.BOLD}{Colors.CYAN}{'='*68}")
    print(f"                 MASTER VERIFICATION REPORT                   ")
    print(f"{'='*68}{Colors.RESET}")
    print(f"{'Vector Name':<45} | {'Tests':<6} | {'Status':<6}")
    print(f"{'-'*45}-+-{'-'*6}-+-{'-'*6}")

    for r in suite_results:
        color = Colors.GREEN if r["status"] == "PASS" else Colors.RED
        status_str = f"{color}{r['status']:<6}{Colors.RESET}"
        print(f"{r['name']:<45} | {r['passed']}/{r['total']:<4} | {status_str}")

    print(f"{'-'*68}")
    overall_color = Colors.GREEN if total_failed == 0 else Colors.RED
    overall_status = "100% ALL TESTS PASSED" if total_failed == 0 else "SOME TESTS FAILED"

    print(f"Total Tests Run: {total_tests} | Passed: {Colors.GREEN}{total_passed}{Colors.RESET} | Failed: {Colors.RED if total_failed else Colors.GREEN}{total_failed}{Colors.RESET}")
    print(f"Elapsed Time:    {elapsed:.2f} seconds")
    print(f"Overall Result:  {overall_color}{Colors.BOLD}{overall_status}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.CYAN}{'='*68}{Colors.RESET}\n")

    return total_failed == 0

if __name__ == "__main__":
    success = run_suite()
    sys.exit(0 if success else 1)
