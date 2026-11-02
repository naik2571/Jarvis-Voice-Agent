import sys
import os
from test_config import TestRunner, Colors

def run_tests():
    runner = TestRunner("Vector 2: NLP Router Routing Gate Unit Tests")
    print(f"\n{Colors.BOLD}{Colors.CYAN}=== Testing NLP Router & Fast-Path Intent Routing ==={Colors.RESET}")
    
    from graph_orchestrator import nlp_router

    # Helper function
    def assert_route(command: str, expected_action: str, image_path: str = None, desc: str = ""):
        state = {
            "command": command,
            "user_image_path": image_path,
            "safe_mode": False
        }
        res = nlp_router(state)
        action = res.get("intent_action")
        assert action == expected_action, (
            f"Routing mismatch for '{command}'. "
            f"Expected: {expected_action}, Got: {action} (Full result: {res})"
        )

    # 1. Native App Launches
    runner.run_case("Native App: 'open chrome'", lambda: assert_route("open chrome", "NATIVE_OPEN"))
    runner.run_case("Native App: 'open notepad'", lambda: assert_route("open notepad", "NATIVE_OPEN"))
    runner.run_case("Native Web App: 'open youtube'", lambda: assert_route("open youtube", "NATIVE_OPEN"))
    runner.run_case("Native Web App: 'open gmail'", lambda: assert_route("open gmail", "NATIVE_OPEN"))

    # 2. Volume & Audio Control
    runner.run_case("Native Volume: 'set volume to 50'", lambda: assert_route("set volume to 50", "NATIVE_VOLUME"))
    runner.run_case("Native Volume: 'volume 80'", lambda: assert_route("volume 80", "NATIVE_VOLUME"))

    # 3. Macro Shortcuts
    runner.run_case("Native Macro: 'take a screenshot'", lambda: assert_route("take a screenshot", "NATIVE_MACRO"))
    runner.run_case("Native Macro: 'screenshot'", lambda: assert_route("screenshot", "NATIVE_MACRO"))

    # 4. Terminate / Exit
    runner.run_case("Exit Command: 'stop jarvis'", lambda: assert_route("stop jarvis", "TERMINATE"))

    # 5. UI Interaction Routing (On-screen clicking, typing, selecting)
    runner.run_case("UI Interaction: 'choose this account'", lambda: assert_route("choose this account", "CLOUD_BRAIN"))
    runner.run_case("UI Interaction: 'click on my profile'", lambda: assert_route("click on my profile", "CLOUD_BRAIN"))
    runner.run_case("UI Interaction: 'select the first account'", lambda: assert_route("select the first account", "CLOUD_BRAIN"))
    runner.run_case("UI Interaction: 'type python in search'", lambda: assert_route("type python in search", "CLOUD_BRAIN"))
    runner.run_case("UI Interaction: 'tap login button'", lambda: assert_route("tap login button", "CLOUD_BRAIN"))
    runner.run_case("Native Macro: 'press enter'", lambda: assert_route("press enter", "NATIVE_MACRO"))
    runner.run_case("UI Interaction: 'press the submit button'", lambda: assert_route("press the submit button", "CLOUD_BRAIN"))
    runner.run_case("UI Interaction: 'click the gemini textbox'", lambda: assert_route("click the gemini textbox", "CLOUD_BRAIN"))
    runner.run_case("UI Interaction: 'fill the form with my email'", lambda: assert_route("fill the form with my email", "CLOUD_BRAIN"))
    runner.run_case("UI Interaction: 'type in the input field'", lambda: assert_route("type in the input field", "CLOUD_BRAIN"))
    runner.run_case("UI Interaction: 'fill form with first name and last name'", lambda: assert_route("fill form with first name and last name", "CLOUD_BRAIN"))
    runner.run_case("UI Interaction: 'setup profile'", lambda: assert_route("setup profile", "CLOUD_BRAIN"))
    runner.run_case("UI Interaction: 'update my profile'", lambda: assert_route("update my profile", "CLOUD_BRAIN"))

    # 6. Informational Web Search / Cloud Vision
    runner.run_case("Cloud Vision: 'what is on my screen'", lambda: assert_route("what is on my screen", "CLOUD_BRAIN"))
    runner.run_case("Web Search: 'search price of gold'", lambda: assert_route("search price of gold", "CLOUD_BRAIN"))
    runner.run_case("Image Input Routing", lambda: assert_route("describe this", "CLOUD_BRAIN", image_path="sample.png"))

    return runner

if __name__ == "__main__":
    runner = run_tests()
    runner.print_summary()
