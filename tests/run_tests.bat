@echo off
setlocal
cd /d "%~dp0"
echo ============================================================
echo   Jarvis Master Verification Suite - Running Tests...
echo ============================================================
python run_all_tests.py
if %ERRORLEVEL% EQU 0 (
    echo.
    echo [SUCCESS] All Jarvis verification tests passed!
) else (
    echo.
    echo [FAILURE] One or more verification tests failed. Inspect output above.
)
pause
