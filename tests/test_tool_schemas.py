import sys
import os
import inspect
from test_config import TestRunner, Colors

def run_tests():
    runner = TestRunner("Vector 4: Cloud Engine Tool Schemas & Execution Logic")
    print(f"\n{Colors.BOLD}{Colors.CYAN}=== Testing Tool Schemas & Execution Handlers ==={Colors.RESET}")

    from cloud_engine import CloudEngine

    # Inspect source code of process_multimodal in cloud_engine.py
    engine = CloudEngine()
    source = inspect.getsource(engine.process_multimodal)

    # 1. Schema check: click_screen_coordinates
    def test_click_coords_schema():
        assert '"name": "click_screen_coordinates"' in source, "click_screen_coordinates missing from tool schema"
        assert '"x": {"type": "integer"' in source, "Parameter 'x' integer missing from click_screen_coordinates"
        assert '"y": {"type": "integer"' in source, "Parameter 'y' integer missing from click_screen_coordinates"
        assert '"required": ["x", "y"]' in source, "'x' and 'y' must be required parameters"
    runner.run_case("Tool Schema: click_screen_coordinates(x, y)", test_click_coords_schema)

    # 2. Execution block: click_screen_coordinates
    def test_click_coords_execution():
        assert 'elif function_name == "click_screen_coordinates":' in source, "Execution block for click_screen_coordinates missing"
        assert 'pyautogui.moveTo(x, y' in source, "pyautogui.moveTo(x, y...) missing from click_screen_coordinates execution"
        assert 'pyautogui.click(' in source, "pyautogui.click(...) missing from click_screen_coordinates execution"
    runner.run_case("Execution Block: click_screen_coordinates (moveTo + click)", test_click_coords_execution)

    # 3. Schema check: type_text
    def test_type_text_schema():
        assert '"name": "type_text"' in source, "type_text missing from tool schema"
        assert '"text": {"type": "string"' in source, "Parameter 'text' string missing from type_text"
        assert '"into_browser_search": {"type": "boolean"' in source, "Parameter 'into_browser_search' missing from type_text"
        assert '"press_enter": {"type": "boolean"' in source, "Parameter 'press_enter' missing from type_text"
    runner.run_case("Tool Schema: type_text (into_browser_search + press_enter)", test_type_text_schema)

    # 4. Execution block: type_text
    def test_type_text_execution():
        assert 'elif function_name == "type_text":' in source, "Execution block for type_text missing"
        assert "into_browser_search" in source, "into_browser_search logic missing from type_text execution"
        assert "pyautogui.hotkey('ctrl', 'l')" in source or 'pyautogui.hotkey("ctrl", "l")' in source, (
            "Ctrl+L omnibox focus missing from type_text execution"
        )
        assert "pyautogui.press('enter')" in source or 'pyautogui.press("enter")' in source, (
            "Enter press logic missing from type_text execution"
        )
    runner.run_case("Execution Block: type_text (Ctrl+L + typewrite + Enter)", test_type_text_execution)

    # 5. Coordinate typing and in-page textbox clicking
    def test_type_coords():
        assert '"click_x": {"type": "integer"' in source, "click_x parameter missing from type_text"
        assert '"click_y": {"type": "integer"' in source, "click_y parameter missing from type_text"
        assert '"clear_existing": {"type": "boolean"' in source, "clear_existing parameter missing from type_text"
        assert "click_x is not None and click_y is not None" in source, "Coordinate clicking missing from type_text execution"
    runner.run_case("Tool Logic: type_text In-Page Textbox Coordinates & Clear", test_type_coords)

    # 6. Form Filling Tool Schema & Execution (Closed-Loop Verification & Tab Fallback)
    def test_fill_form_tool():
        assert '"name": "fill_form_fields"' in source, "fill_form_fields missing from tool schema"
        assert 'elif function_name == "fill_form_fields":' in source, "fill_form_fields execution missing"
        assert "pyautogui.click(fx, fy)" in source or "pyautogui.click(int(submit_x)" in source, "pyautogui click missing in form filling"
        assert "verify_inputs" in source, "verify_inputs closed-loop parameter missing"
        assert "pyautogui.press('tab')" in source or 'pyautogui.press("tab")' in source, "Tab fallback self-healing missing from fill_form_fields"
    runner.run_case("Tool Schema & Execution: fill_form_fields (Closed-Loop Verification)", test_fill_form_tool)

    # 7. Interactive Profile Vault Setup Tool
    def test_setup_profile_tool():
        assert '"name": "setup_user_profile"' in source, "setup_user_profile missing from tool schema"
        assert 'elif function_name == "setup_user_profile":' in source, "setup_user_profile execution missing"
        assert "prompt_profile_gui" in source, "prompt_profile_gui invocation missing from setup_user_profile"
    runner.run_case("Tool Schema & Execution: setup_user_profile (Dynamic Profile Vault)", test_setup_profile_tool)

    # 8. System prompt instructions for vision coordinate detection
    def test_system_prompt_vision():
        assert "click_screen_coordinates" in source, "System prompt does not instruct Gemini on click_screen_coordinates"
        assert "Primary Display Resolution:" in source, "Screen resolution not provided in prompt context"
    runner.run_case("System Prompt: Vision Coordinate Guidance & Display Resolution", test_system_prompt_vision)

    # 9. Verification of other key tool schemas
    def test_other_schemas():
        assert '"name": "click_ui_element"' in source, "click_ui_element missing"
        assert '"name": "run_terminal_command"' in source, "run_terminal_command missing"
        assert '"name": "write_file"' in source, "write_file missing"
        assert '"name": "launch_dev_server"' in source, "launch_dev_server missing"
        assert '"name": "run_tests_and_debug"' in source, "run_tests_and_debug missing"
        assert '"name": "kill_frozen_app"' in source, "kill_frozen_app missing"
    runner.run_case("Key Tool Schemas Presence (Terminal, Files, UI, Dev Server, Process Kill)", test_other_schemas)

    return runner

if __name__ == "__main__":
    runner = run_tests()
    runner.print_summary()
