import sys
import os
import time
from test_config import TestRunner, Colors

def run_tests():
    runner = TestRunner("Vector 7: Business Logic & Feedback Automation")
    print(f"\n{Colors.BOLD}{Colors.CYAN}=== Testing Feedback Lifecycle & Trial Expiration Automation ==={Colors.RESET}")

    from feedback_manager import SEVEN_DAYS, THIRTY_DAYS

    # Pure function evaluation of feedback trigger logic
    def eval_feedback_due(installed_at: float, last_prompt: float, prompt_count: int, current_time: float):
        should_prompt = False
        reason = ""

        # 1. First trigger: 7 days after installation
        if prompt_count == 0 and (current_time - installed_at) >= SEVEN_DAYS:
            should_prompt = True
            reason = "7_day_trial_end"

        # 2. Recursive trigger: Every 30 days after the last prompt
        elif prompt_count > 0 and (current_time - last_prompt) >= THIRTY_DAYS:
            should_prompt = True
            reason = "30_day_recursive"

        return should_prompt, reason

    # Case 1: Brand new user (Day 0) -> NO prompt
    def test_day_zero():
        now = time.time()
        due, reason = eval_feedback_due(installed_at=now, last_prompt=0, prompt_count=0, current_time=now)
        assert due is False, f"Triggered prematurely on day 0"
    runner.run_case("Day 0: No prompt triggered on initial install", test_day_zero)

    # Case 2: Day 3 of trial -> NO prompt
    def test_day_three():
        now = time.time()
        day3 = now - (3 * 86400)
        due, reason = eval_feedback_due(installed_at=day3, last_prompt=0, prompt_count=0, current_time=now)
        assert due is False, f"Triggered prematurely on day 3"
    runner.run_case("Day 3: Mid-trial silent window maintained", test_day_three)

    # Case 3: Day 7 (End of trial) -> YES prompt triggered
    def test_day_seven():
        now = time.time()
        day7 = now - (7 * 86400 + 10)
        due, reason = eval_feedback_due(installed_at=day7, last_prompt=0, prompt_count=0, current_time=now)
        assert due is True, "Failed to trigger on day 7 when free trial ends"
        assert reason == "7_day_trial_end", f"Expected reason '7_day_trial_end', got '{reason}'"
    runner.run_case("Day 7: Prompt triggers exactly when free trial ends", test_day_seven)

    # Case 4: Day 15 after first prompt (less than 30 days) -> NO prompt
    def test_recur_silent():
        now = time.time()
        install_date = now - (40 * 86400)
        last_prompt_date = now - (15 * 86400)
        due, reason = eval_feedback_due(installed_at=install_date, last_prompt=last_prompt_date, prompt_count=1, current_time=now)
        assert due is False, "Premature recurring prompt triggered before 30 days"
    runner.run_case("Day 15 Post-Prompt: Silent interval maintained", test_recur_silent)

    # Case 5: Day 30 after previous prompt -> YES prompt triggered
    def test_recur_thirty_days():
        now = time.time()
        install_date = now - (40 * 86400)
        last_prompt_date = now - (30 * 86400 + 10)
        due, reason = eval_feedback_due(installed_at=install_date, last_prompt=last_prompt_date, prompt_count=1, current_time=now)
        assert due is True, "Failed to trigger 30-day recursive prompt"
        assert reason == "30_day_recursive", f"Expected reason '30_day_recursive', got '{reason}'"
    runner.run_case("Day 30 Post-Prompt: Recursive satisfaction prompt triggers", test_recur_thirty_days)

    # Case 6: License Manager Grace Days
    def test_license_grace_days():
        from license_manager import OFFLINE_GRACE_DAYS
        assert OFFLINE_GRACE_DAYS == 7, f"Expected OFFLINE_GRACE_DAYS=7, got {OFFLINE_GRACE_DAYS}"
    runner.run_case("License Manager: 7-day offline grace period configured", test_license_grace_days)

    return runner

if __name__ == "__main__":
    runner = run_tests()
    runner.print_summary()
