import os
import sys
import time
import inspect

# Locate Jarvis root directory reliably
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
# Check parallel folder ../jarvis or explicit path
CANDIDATE_PATHS = [
    os.path.abspath(os.path.join(CURRENT_DIR, "..", "jarvis")),
    r"C:\Users\nek\Downloads\jarvis",
    os.path.abspath(os.path.join(CURRENT_DIR, "jarvis")),
]

JARVIS_ROOT = None
for p in CANDIDATE_PATHS:
    if os.path.exists(p) and os.path.exists(os.path.join(p, "graph_orchestrator.py")):
        JARVIS_ROOT = p
        break

if not JARVIS_ROOT:
    raise RuntimeError(f"Could not locate Jarvis codebase directory in candidates: {CANDIDATE_PATHS}")

# Ensure Jarvis is at the top of sys.path
if JARVIS_ROOT not in sys.path:
    sys.path.insert(0, JARVIS_ROOT)

# ANSI terminal colors with Windows support
class Colors:
    GREEN = "\033[92m"
    RED = "\033[91m"
    YELLOW = "\033[93m"
    CYAN = "\033[96m"
    BOLD = "\033[1m"
    RESET = "\033[0m"

# Enable Windows virtual terminal processing for ANSI colors if available
try:
    import ctypes
    kernel32 = ctypes.windll.kernel32
    kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
except Exception:
    pass

class TestResult:
    def __init__(self, name: str, passed: bool, message: str = "", duration: float = 0.0):
        self.name = name
        self.passed = passed
        self.message = message
        self.duration = duration

class TestRunner:
    def __init__(self, suite_name: str):
        self.suite_name = suite_name
        self.results: list[TestResult] = []

    def run_case(self, name: str, test_fn, *args, **kwargs):
        start = time.time()
        try:
            test_fn(*args, **kwargs)
            duration = time.time() - start
            res = TestResult(name, True, "OK", duration)
            print(f"  {Colors.GREEN}[PASS]{Colors.RESET} {name} ({duration*1000:.1f}ms)")
            self.results.append(res)
            return True
        except AssertionError as e:
            duration = time.time() - start
            msg = str(e) or "Assertion failed"
            res = TestResult(name, False, msg, duration)
            print(f"  {Colors.RED}[FAIL]{Colors.RESET} {name}: {msg}")
            self.results.append(res)
            return False
        except Exception as e:
            duration = time.time() - start
            import traceback
            tb = traceback.format_exc().strip().split("\n")[-1]
            res = TestResult(name, False, f"{type(e).__name__}: {tb}", duration)
            print(f"  {Colors.RED}[ERROR]{Colors.RESET} {name}: {e}")
            self.results.append(res)
            return False

    def print_summary(self):
        total = len(self.results)
        passed = sum(1 for r in self.results if r.passed)
        failed = total - passed
        print(f"\n{Colors.BOLD}--- {self.suite_name} Summary ---{Colors.RESET}")
        print(f"Total: {total} | Passed: {Colors.GREEN}{passed}{Colors.RESET} | Failed: {Colors.RED if failed else Colors.GREEN}{failed}{Colors.RESET}")
        return failed == 0
