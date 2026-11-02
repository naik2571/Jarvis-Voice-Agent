import os
import shutil

core_files = [
    'main.py',
    'server.py',
    'cloud_engine.py',
    'orchestrator.py',
    'local_engine.py',
    'system_tools.py',
    'speech.py',
    'requirements.txt'
]

src_dir = r'C:\Users\nek\Downloads\jarvis'
dest_dir = r'C:\Users\nek\Downloads\ja'

for file in core_files:
    src_file = os.path.join(src_dir, file)
    dest_file = os.path.join(dest_dir, file)
    if os.path.exists(src_file):
        shutil.copy2(src_file, dest_file)
        
# Create main.pyw
if os.path.exists(os.path.join(src_dir, 'main.py')):
    shutil.copy2(os.path.join(src_dir, 'main.py'), os.path.join(dest_dir, 'main.pyw'))

# Create .env.example
env_example = '''# Jarvis Server Configuration

# 1. API Keys (Required)
GEMINI_API_KEY=your_google_gemini_api_key_here

# 2. Ngrok Settings (Required for Remote Access)
NGROK_AUTHTOKEN=your_ngrok_auth_token_here

# 3. Security (Optional but Recommended)
JARVIS_PIN=1234
'''
with open(os.path.join(dest_dir, '.env.example'), 'w') as f:
    f.write(env_example)
    
# Create setup.bat
setup_bat = '''@echo off
echo ===========================================
echo Jarvis Personal AI Server - Setup Wizard
echo ===========================================
echo.
echo 1. Checking Python installation...
python --version >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Python is not installed or not in your PATH. Please install Python 3.10+ and check "Add to PATH".
    pause
    exit /b
)
echo Python found!
echo.
echo 2. Installing requirements...
pip install -r requirements.txt
echo.
echo 3. Setting up environment file...
if not exist ".env" (
    copy .env.example .env
    echo [SUCCESS] Created .env file. Please edit .env and add your API keys!
) else (
    echo .env file already exists.
)
echo.
echo Setup Complete! 
echo Open .env to add your Gemini API Key and Ngrok Auth Token, then run start.bat!
pause
'''
with open(os.path.join(dest_dir, 'setup.bat'), 'w') as f:
    f.write(setup_bat)

# Create start.bat
start_bat = '''@echo off
echo ===========================================
echo Starting Jarvis AI Server...
echo ===========================================
echo.
echo Note: If you want Jarvis to run silently in the background, 
echo you can run 'main.pyw' or add a shortcut to your Startup folder.
echo.
python main.py
pause
'''
with open(os.path.join(dest_dir, 'start.bat'), 'w') as f:
    f.write(start_bat)

print(r"Release package built successfully in Downloads\Jarvis_v1.0!")
