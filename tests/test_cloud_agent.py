import sys
import os
from test_config import TestRunner, Colors

def run_tests():
    runner = TestRunner("Vector 3: Cloud Agent Logic & Search De-Confliction")
    print(f"\n{Colors.BOLD}{Colors.CYAN}=== Testing Cloud Agent Screen Triggers & Web Search De-Confliction ==={Colors.RESET}")

    # Replicate the exact logic from cloud_agent in graph_orchestrator.py
    def eval_cloud_agent_flags(cmd: str, img_present: bool = False):
        cmd_lower = cmd.lower().strip()
        
        is_typing_action = (
            any(cmd_lower.startswith(prefix) for prefix in ["type", "write", "enter", "input", "paste", "fill"])
            or "in search" in cmd_lower
            or "into search" in cmd_lower
            or "fill" in cmd_lower
        )

        search_triggers = [
            "price", "rank", "news", "weather", "search", "find", "top",
            "look up", "online", "today", "current"
        ]
        use_search = (not is_typing_action) and any(trigger in cmd_lower for trigger in search_triggers)

        screen_triggers = [
            "screen", "look", "see", "what is on", "what's on", "show me",
            "read this", "analyse", "analyze", "image", "photo", "webcam",
            "my desktop", "current window", "what does this",
            "choose", "select", "click", "type", "tap", "profile", "account",
            "button", "login", "fill", "enter", "form", "textbox", "input", "field",
            "prompt", "chatbox", "gemini", "box"
        ]
        needs_screen = bool(img_present) or any(t in cmd_lower for t in screen_triggers)

        return needs_screen, use_search

    # Test screen_triggers (Vision Activation)
    def assert_screen(cmd: str, expected: bool, img: bool = False):
        needs_screen, _ = eval_cloud_agent_flags(cmd, img)
        assert needs_screen == expected, f"Cmd '{cmd}': expected needs_screen={expected}, got {needs_screen}"

    runner.run_case("Screen Trigger: 'choose this account'", lambda: assert_screen("choose this account", True))
    runner.run_case("Screen Trigger: 'click on my profile'", lambda: assert_screen("click on my profile", True))
    runner.run_case("Screen Trigger: 'select the second option'", lambda: assert_screen("select the second option", True))
    runner.run_case("Screen Trigger: 'type query in search'", lambda: assert_screen("type query in search", True))
    runner.run_case("Screen Trigger: 'click the gemini textbox'", lambda: assert_screen("click the gemini textbox", True))
    runner.run_case("Screen Trigger: 'fill the registration form'", lambda: assert_screen("fill the registration form", True))
    runner.run_case("Screen Trigger: 'what is on my screen'", lambda: assert_screen("what is on my screen", True))
    runner.run_case("Screen Trigger: 'look at this window'", lambda: assert_screen("look at this window", True))
    runner.run_case("Screen Trigger: User Image Attached", lambda: assert_screen("describe this", True, img=True))
    runner.run_case("No Screen: Pure conversational text", lambda: assert_screen("hello how are you today", False, img=False))

    # Test use_search de-confliction (Typing vs Informational search)
    def assert_search(cmd: str, expected: bool):
        _, use_search = eval_cloud_agent_flags(cmd)
        assert use_search == expected, f"Cmd '{cmd}': expected use_search={expected}, got {use_search}"

    runner.run_case("De-conflict: 'type python in search' (NO web search)", lambda: assert_search("type python in search", False))
    runner.run_case("De-conflict: 'write hello in search bar' (NO web search)", lambda: assert_search("write hello in search bar", False))
    runner.run_case("De-conflict: 'enter query into search' (NO web search)", lambda: assert_search("enter query into search", False))
    runner.run_case("De-conflict: 'input text in search' (NO web search)", lambda: assert_search("input text in search", False))
    runner.run_case("De-conflict: 'fill search form with query' (NO web search)", lambda: assert_search("fill search form with query", False))
    runner.run_case("Live Search: 'search the price of bitcoin' (Web search YES)", lambda: assert_search("search the price of bitcoin", True))
    runner.run_case("Live Search: 'what is today's weather' (Web search YES)", lambda: assert_search("what is today's weather", True))
    runner.run_case("Live Search: 'find top news today' (Web search YES)", lambda: assert_search("find top news today", True))

    return runner

if __name__ == "__main__":
    runner = run_tests()
    runner.print_summary()
