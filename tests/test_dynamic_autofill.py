import os
import sys
from unittest.mock import MagicMock, patch
from test_config import TestRunner, Colors, JARVIS_ROOT

def run_tests():
    runner = TestRunner("Vector 11: Dynamic Form Autofill, Grounding & Self-Healing")
    print(f"\n{Colors.BOLD}{Colors.CYAN}=== Testing Dynamic Autofill, Coordinate Grounding & Self-Healing ==={Colors.RESET}")

    import cloud_engine
    from cloud_engine import execute_type_text, execute_fill_form_fields
    import profile_vault
    from profile_vault import resolve_autofill_parameters, is_profile_configured, get_user_profile

    # 1. In-Page Coordinate Focus vs Omnibox
    def test_in_page_coordinate_focus():
        with patch("pyautogui.moveTo") as mock_move, \
             patch("pyautogui.click") as mock_click, \
             patch("pyautogui.hotkey") as mock_hotkey, \
             patch("pyperclip.copy") as mock_copy, \
             patch("time.sleep"):
            
            res = execute_type_text({
                "text": "Hello In-Page",
                "click_x": 420,
                "click_y": 680,
                "clear_existing": False,
                "into_browser_search": False
            })
            
            mock_move.assert_called_with(420, 680, duration=0.2)
            mock_click.assert_called_with(420, 680)
            mock_copy.assert_called_with("Hello In-Page")
            # Verify Ctrl+L was NEVER called
            for call_args in mock_hotkey.call_args_list:
                args = call_args[0]
                assert not (args == ('ctrl', 'l') or args == ('ctrl', 'L')), "Ctrl+L was incorrectly fired for in-page coordinates"
            assert "at coordinates (420, 680)" in res
    runner.run_case("Coordinate Grounding: In-Page Textbox Click & Type (NO Ctrl+L)", test_in_page_coordinate_focus)

    # 2. Browser Address Bar Omnibox Typing
    def test_browser_omnibox_typing():
        with patch("pyautogui.hotkey") as mock_hotkey, \
             patch("pyautogui.moveTo") as mock_move, \
             patch("pyperclip.copy") as mock_copy, \
             patch("time.sleep"):
            
            res = execute_type_text({
                "text": "https://example.com",
                "into_browser_search": True
            })
            
            # Assert Ctrl+L was fired
            hotkey_calls = [c[0] for c in mock_hotkey.call_args_list]
            assert ('ctrl', 'l') in hotkey_calls, "Ctrl+L was not fired for into_browser_search"
            mock_move.assert_not_called()
            assert "into browser URL bar" in res
    runner.run_case("Omnibox Navigation: Browser URL Focus via Ctrl+L", test_browser_omnibox_typing)

    # 3. Existing Text Clear Before Typing
    def test_clear_existing_input():
        with patch("pyautogui.hotkey") as mock_hotkey, \
             patch("pyautogui.press") as mock_press, \
             patch("pyperclip.copy"), \
             patch("time.sleep"):
            
            execute_type_text({
                "text": "New Clean Text",
                "clear_existing": True
            })
            
            hotkey_calls = [c[0] for c in mock_hotkey.call_args_list]
            press_calls = [c[0] for c in mock_press.call_args_list]
            assert ('ctrl', 'a') in hotkey_calls, "Ctrl+A not called for clear_existing"
            assert ('backspace',) in press_calls, "Backspace not called for clear_existing"
    runner.run_case("Input Sanitization: Pre-Typing Select All & Clear", test_clear_existing_input)

    # 4. Closed-Loop Verification: Immediate Match
    def test_closed_loop_verification_success():
        with patch("pyautogui.moveTo"), \
             patch("pyautogui.click") as mock_click, \
             patch("pyautogui.hotkey") as mock_hotkey, \
             patch("pyautogui.press") as mock_press, \
             patch("pyperclip.copy"), \
             patch("pyperclip.paste", return_value="VerifiedText"), \
             patch("time.sleep"):
            
            res = execute_fill_form_fields({
                "fields": [
                    {"x": 150, "y": 300, "text": "VerifiedText", "clear_existing": True}
                ],
                "verify_inputs": True
            })
            
            mock_click.assert_called_with(150, 300)
            hotkey_calls = [c[0] for c in mock_hotkey.call_args_list]
            assert ('ctrl', 'c') in hotkey_calls, "Clipboard copy not invoked for closed-loop verification"
            assert "1 form fields (1 verified)" in res
    runner.run_case("Closed-Loop Verification: Instant Readback Confirmation", test_closed_loop_verification_success)

    # 5. Multi-Tier Self-Healing: Tab Navigation Fallback on Verification Failure
    def test_self_healing_tab_fallback():
        with patch("pyautogui.moveTo"), \
             patch("pyautogui.click"), \
             patch("pyautogui.hotkey"), \
             patch("pyautogui.press") as mock_press, \
             patch("pyperclip.copy"), \
             patch("pyperclip.paste", side_effect=["MismatchValue", "ExpectedValue"]), \
             patch("time.sleep"):
            
            res = execute_fill_form_fields({
                "fields": [
                    {"x": 200, "y": 400, "text": "ExpectedValue", "clear_existing": True}
                ],
                "verify_inputs": True
            })
            
            press_calls = [c[0] for c in mock_press.call_args_list]
            assert ('tab',) in press_calls, "Tab key self-healing fallback was NOT triggered on verification mismatch"
            assert "1 form fields (1 verified)" in res
    runner.run_case("Self-Healing Fallback: Tab Navigation Recovery on Mismatch", test_self_healing_tab_fallback)

    # 6. Form Submission: Submit Coordinates Dispatch
    def test_submit_button_dispatch():
        with patch("pyautogui.moveTo") as mock_move, \
             patch("pyautogui.click") as mock_click, \
             patch("pyautogui.hotkey"), \
             patch("pyautogui.press"), \
             patch("pyperclip.copy"), \
             patch("pyperclip.paste", return_value="val"), \
             patch("time.sleep"):
            
            res = execute_fill_form_fields({
                "fields": [{"x": 100, "y": 100, "text": "val"}],
                "submit_x": 550,
                "submit_y": 800,
                "verify_inputs": False
            })
            
            mock_move.assert_called_with(550, 800, duration=0.2)
            mock_click.assert_called_with(550, 800)
            assert "clicked submit button at (550, 800)" in res
    runner.run_case("Form Dispatch: Mouse Submit Coordinate Click", test_submit_button_dispatch)

    # 7. Form Submission: Enter Key Trigger
    def test_press_enter_submission():
        with patch("pyautogui.moveTo"), \
             patch("pyautogui.click"), \
             patch("pyautogui.hotkey"), \
             patch("pyautogui.press") as mock_press, \
             patch("pyperclip.copy"), \
             patch("time.sleep"):
            
            res = execute_fill_form_fields({
                "fields": [{"x": 100, "y": 100, "text": "val"}],
                "press_enter_at_end": True,
                "verify_inputs": False
            })
            
            press_calls = [c[0] for c in mock_press.call_args_list]
            assert ('enter',) in press_calls, "Enter key was not pressed to submit"
            assert "pressed Enter to submit" in res
    runner.run_case("Form Dispatch: Keyboard Enter Submission", test_press_enter_submission)

    # 8. Dynamic Explicit Parameter Override
    def test_explicit_parameter_override():
        base = {
            "first_name": "VaultFirst",
            "last_name": "VaultLast",
            "full_name": "VaultFirst VaultLast",
            "email": "vault@example.com",
            "phone": "1112223333",
            "company": "VaultCorp"
        }
        cmd = "fill form with name Bruce Wayne and email bruce@wayneenterprises.com and phone 9998887777"
        resolved = resolve_autofill_parameters(cmd, base)
        
        assert resolved["first_name"] == "Bruce", f"Expected 'Bruce', got '{resolved['first_name']}'"
        assert resolved["last_name"] == "Wayne", f"Expected 'Wayne', got '{resolved['last_name']}'"
        assert resolved["full_name"] == "Bruce Wayne", f"Expected 'Bruce Wayne', got '{resolved['full_name']}'"
        assert resolved["email"] == "bruce@wayneenterprises.com", f"Expected 'bruce@wayneenterprises.com', got '{resolved['email']}'"
        assert resolved["phone"] == "9998887777", f"Expected '9998887777', got '{resolved['phone']}'"
        assert resolved["company"] == "VaultCorp", "Unspecified company should remain as vault default"
    runner.run_case("Dynamic Parameter Override: Prompt Arguments Precedence", test_explicit_parameter_override)

    # 9. Discrete First Name and Last Name Extraction
    def test_split_name_extraction():
        base = {"first_name": "", "last_name": "", "full_name": "", "email": ""}
        cmd = "fill form with first name Diana and last name Prince"
        resolved = resolve_autofill_parameters(cmd, base)
        
        assert resolved["first_name"] == "Diana", f"Expected 'Diana', got '{resolved['first_name']}'"
        assert resolved["last_name"] == "Prince", f"Expected 'Prince', got '{resolved['last_name']}'"
        assert resolved["full_name"] == "Diana Prince", f"Expected 'Diana Prince', got '{resolved['full_name']}'"
    runner.run_case("Dynamic Schema Mapping: Explicit First & Last Name Fields", test_split_name_extraction)

    # 10. Multi-Field Batch Processing
    def test_multi_field_batch_processing():
        fields = [
            {"x": 100, "y": 100, "text": "John"},
            {"x": 100, "y": 150, "text": "Doe"},
            {"x": 100, "y": 200, "text": "john@doe.com"},
            {"x": 100, "y": 250, "text": "Acme Inc"}
        ]
        with patch("pyautogui.moveTo"), \
             patch("pyautogui.click") as mock_click, \
             patch("pyautogui.hotkey"), \
             patch("pyautogui.press"), \
             patch("pyperclip.copy") as mock_copy, \
             patch("pyperclip.paste", return_value="matched"), \
             patch("time.sleep"):
            
            res = execute_fill_form_fields({"fields": fields, "verify_inputs": False})
            assert mock_click.call_count >= 4, f"Expected at least 4 clicks for 4 fields, got {mock_click.call_count}"
            assert mock_copy.call_count >= 4, f"Expected at least 4 copies for 4 fields, got {mock_copy.call_count}"
            assert "4 form fields (4 verified)" in res
    runner.run_case("Batch Processing: Multi-Field Sequential Form Filling", test_multi_field_batch_processing)

    return runner

if __name__ == "__main__":
    runner = run_tests()
    runner.print_summary()
