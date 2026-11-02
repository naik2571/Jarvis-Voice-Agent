import os
import subprocess
import json
from pydantic import BaseModel
from google import genai
from google.genai import types

class ActionIntent(BaseModel):
    action: str
    target: str
    danger_level: str

class CloudAgent:
    def __init__(self):
        self.api_key = os.environ.get("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY environment variable is not set! Run: setx GEMINI_API_KEY 'your_key'")
            
        self.client = genai.Client()
        
        self.base_prompt = """You are FRIDAY, an elite, cloud-connected AI operating system.
Your job is to read the User Command and output a JSON object mapping it to an action.

Allowed Actions:
1. OS_COMMAND: Run a Windows terminal command (e.g., 'start chrome', 'mkdir test').
2. PYTHON_SCRIPT: Write autonomous Python code to solve complex tasks.
3. REMEMBER: Save a fact about the user.
4. CLICK_UI: Click a visual element by its semantic name (e.g., 'Target: File Explorer').
5. CONVERSATION: Speak back to the user naturally. You MUST put your exact spoken response in the "target" field.

Danger Levels:
- SAFE: Harmless commands (opening apps, checking time, conversation).
- WARN: Modifying files, settings, closing apps, or running scripts.
- BLOCKED: Deleting system files or dangerous commands.
"""
        self.memory_file = os.path.join(os.path.expanduser("~"), "friday_memory.json")
        if not os.path.exists(self.memory_file):
            with open(self.memory_file, "w") as f:
                json.dump([], f)

    def parse_intent(self, command: str, memory_context: str = "") -> ActionIntent:
        import datetime
        current_time = datetime.datetime.now().strftime('%Y-%m-%d %I:%M %p')
        
        prompt = f"Current Time: {current_time}\n"
        if memory_context:
            prompt += f"Memory: {memory_context}\n"
        prompt += f"User Command: {command}"
        
        print("Uploading command to Gemini Cloud...")
        try:
            response = self.client.models.generate_content(
                model="gemini-flash-lite-latest",
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=self.base_prompt,
                    response_mime_type="application/json",
                    response_schema=ActionIntent,
                    temperature=0.0
                )
            )
            data = json.loads(response.text)
            return ActionIntent(**data)
        except Exception as e:
            print(f"\n[CLOUD ERROR]: {e}")
            return ActionIntent(
                action="CONVERSATION", 
                target="I am sorry sir, but the Google Cloud servers are currently experiencing high traffic. Please try again in a moment.", 
                danger_level="SAFE"
            )

    def summarize(self, text: str) -> str:
        prompt = f"Summarize this terminal output into a single, natural, spoken sentence for a voice AI: {text}"
        try:
            response = self.client.models.generate_content(
                model="gemini-flash-lite-latest",
                contents=prompt
            )
            return response.text
        except Exception as e:
            print(f"\n[CLOUD SUMMARIZE ERROR]: {e}")
            return "The action was completed, but I cannot summarize the output due to server traffic."

    def execute(self, intent: ActionIntent) -> str:
        if intent.danger_level == "BLOCKED":
            return "SECURITY BLOCK: The cloud requested an illegal operation."
            
        if intent.action == "CONVERSATION":
            return intent.target
            
        elif intent.action == "OS_COMMAND":
            try:
                result = subprocess.run(intent.target, shell=True, capture_output=True, text=True, timeout=10)
                return result.stdout if result.returncode == 0 else result.stderr
            except Exception as e:
                return str(e)
                
        elif intent.action == "PYTHON_SCRIPT":
            code_lower = intent.target.lower()
            dangerous_modules = ["import os", "import subprocess", "import shutil", "import sys"]
            if any(mod in code_lower for mod in dangerous_modules):
                return "SECURITY BLOCK: Cloud Python scripts cannot import OS modules."
            if "open(" in code_lower and ("'w'" in code_lower or '"w"' in code_lower):
                return "SECURITY BLOCK: Autonomous Python scripts are forbidden from overwriting files."
                
            script_path = "temp_friday_script.py"
            with open(script_path, 'w') as f:
                f.write(intent.target)
            try:
                result = subprocess.run(f"python {script_path}", shell=True, capture_output=True, text=True, timeout=15)
                return result.stdout
            except Exception as e:
                return str(e)
                
        elif intent.action == "REMEMBER":
            with open(self.memory_file, "r") as f:
                mem = json.load(f)
            mem.append(intent.target)
            with open(self.memory_file, "w") as f:
                json.dump(mem, f)
            return "I will remember that."
            
        elif intent.action == "CLICK_UI":
            import uiautomation as auto
            element = auto.Control(Name=intent.target)
            if element.Exists(3, 1):
                element.Click()
                return f"Successfully clicked {intent.target}."
            return f"Failed to find {intent.target} on your screen."
            
        return "Action completed."
