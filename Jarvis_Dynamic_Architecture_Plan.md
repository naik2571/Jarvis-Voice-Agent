# Jarvis AI OS Orchestrator: Dynamic Autonomous Architecture Plan

> **Architectural Mission:** Transform Jarvis from a semi-rule-based assistant into a **truly dynamic, self-adapting, autonomous AI operating system** that learns user attributes, navigates arbitrary interfaces visually, executes closed-loop actions, and dynamically synthesizes tools without hardcoded rules.

---

## 1. Executive Summary: The Dynamic Paradigm Shift

| Paradigm | Static / Rule-Based Model (Legacy) | Truly Dynamic Autonomous Model (Jarvis v2.5+) |
| :--- | :--- | :--- |
| **User Data & Inputs** | Hardcoded values or manual script edits | Self-discovering Vault stored in `.env`, interactive first-time GUI setup, smart field mapping |
| **UI Automation** | Blind coordinate clicks without feedback | Closed-loop OODA loop (Observe $\to$ Orient $\to$ Act $\to$ Verify visual changes) |
| **Tool Execution** | Hardcoded function arrays in Python files | Dynamic MCP & Plugin Discovery; auto-generates JSON schemas from code annotations |
| **Form Filling** | Requires exact field names | Zero-shot semantic grounding (maps `E-mail`, `Work Email`, `Login ID` to `USER_EMAIL`) |
| **Memory** | In-memory session history lost on reboot | 3-Tier Hierarchical Memory: Episodic (Session), Semantic (RAG Vector), Procedural (Macros) |
| **Failure Handling** | Throws error and aborts | Multi-tier fallback: Visual Click $\to$ Windows UIA DOM $\to$ Accessibility Tab Navigation |

---

## 2. Pillar 1: Dynamic Profile Vault & Smart Autofill

### 2.1 The Data Schema (`.env`)
The Dynamic Profile Vault isolates user credentials into persistent, environment-level variables:

```env
USER_FIRST_NAME="John"
USER_LAST_NAME="Doe"
USER_FULL_NAME="John Doe"
USER_EMAIL="john.doe@example.com"
USER_PHONE="+1 234 567 8900"
USER_COMPANY="Acme Global"
USER_ADDRESS="123 Tech Boulevard, Suite 400"
USER_USERNAME="jdoe"
```

### 2.2 First-Time Interactive Setup Flow
When the user asks Jarvis to fill a form (*"Fill out this registration for me"*) and no profile exists:
1. **Detection Gate:** `profile_vault.is_profile_configured()` detects missing variables.
2. **Modal GUI Spawns:** A centered, dark-themed Tkinter window appears on top of all windows (`-topmost, True`).
3. **Dual Name Support:** Features side-by-side **First Name** and **Last Name** inputs with auto-sync to **Full Name**.
4. **Atomic Save:** Updates `.env` while preserving secrets, API keys, and comments; syncs `os.environ` in-memory.
5. **Immediate Resumption:** The active agent loop reads the new credentials and completes the form without requiring a restart.

### 2.3 Semantic Mapping Rules
```
                                 ┌─────────────────────────────┐
                                 │   Incoming Form Field       │
                                 └──────────────┬──────────────┘
                                                │
                 ┌──────────────────────────────┼──────────────────────────────┐
                 ▼                              ▼                              ▼
      Single "Name" Field             Separated Name Fields           Contact / Business
      ───────────────────             ─────────────────────           ──────────────────
      • Full Name                     • First Name / Given Name       • E-mail / Work Email ➜ USER_EMAIL
      • Candidate Name                • Last Name / Surname           • Phone / Mobile      ➜ USER_PHONE
      • Your Name                     │                               • Company / Org       ➜ USER_COMPANY
      │                               ▼                               • Address / Location  ➜ USER_ADDRESS
      ▼                   [USER_FIRST_NAME, USER_LAST_NAME]           • Username / Handle   ➜ USER_USERNAME
      [USER_FULL_NAME]
```

* **Command Override Priority:** If the command explicitly contains values (*"Fill form with name Alice Smith and email alice@test.com"*), the explicit values **always override** the default profile.

---

## 3. Pillar 2: Closed-Loop Visual Perception (OODA Loop)

A truly dynamic agent never executes actions blindly. It operates on an iterative **Observe-Orient-Decide-Act-Verify** cycle:

```mermaid
sequenceDiagram
    participant Agent as Jarvis Brain (Gemini Vision)
    participant OS as OS / Windows Display
    participant Vision as Visual Diff Evaluator

    Agent->>OS: 1. OBSERVE: Capture High-Res Screenshot
    Agent->>Agent: 2. ORIENT: Locate form fields, check labels, determine format
    Agent->>Agent: 3. DECIDE: Generate fill plan (First Name, Last Name, Email, Submit)
    Agent->>OS: 4. ACT: Click (x, y) ➜ Clear text ➜ Paste value ➜ Press Tab
    Agent->>OS: 5. OBSERVE: Capture Post-Action Frame
    Agent->>Vision: 6. VERIFY: Did text appear? Are there red validation errors?
    alt Error Detected (e.g., Red Border / "Invalid Phone")
        Vision-->>Agent: Verification Failed: Format rejected
        Agent->>OS: SELF-CORRECT: Re-format input (add country code) & retry
    else Success
        Vision-->>Agent: Verification Passed: Field populated
        Agent->>OS: Click Submit Button
    end
```

---

## 4. Pillar 3: Dynamic MCP Tool & Skill Synthesis

### 4.1 Zero-Hardcoding Tool Registry
Rather than maintaining static lists of tools inside Python modules, Jarvis scans a dynamic `skills/` directory on boot and hot-reloads when changes occur:

```
jarvis/
├── skills/
│   ├── browser_navigation.py   # Custom Playwright / Chrome controls
│   ├── desktop_apps.py         # App launcher, window focus, process controls
│   ├── devops_terminal.py      # Git commands, terminal, server managers
│   └── document_rag.py         # PDF search, ChromaDB vector queries
```

### 4.2 Automatic Schema Reflection
Each skill exports standard Python functions with type annotations and docstrings. A reflection engine automatically transforms them into OpenAI/Gemini JSON schemas at startup:

```python
def focus_and_click(element_name: str, x: int, y: int, double_click: bool = False) -> str:
    """
    Clicks an on-screen element by coordinates or name.
    
    :param element_name: Human-readable label of the element
    :param x: Screen pixel X coordinate
    :param y: Screen pixel Y coordinate
    :param double_click: Whether to perform a double click
    """
    ...
```
*Jarvis automatically translates this into the schema JSON with zero manual configuration.*

---

## 5. Pillar 4: Hierarchical Three-Tier Memory

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ 1. EPISODIC MEMORY (Working Session RAM + SQLite Checkpointer)             │
│    • Tracks the current conversation trajectory and last 20 multimodal turns.│
│    • Stores pre- and post-action visual frames for diff verification.       │
├─────────────────────────────────────────────────────────────────────────────┤
│ 2. SEMANTIC MEMORY (Persistent ChromaDB Vector Store)                      │
│    • Stores long-term user facts, family names, work routines, preferences.  │
│    • Retrieved via similarity search when answering contextual questions.   │
├─────────────────────────────────────────────────────────────────────────────┤
│ 3. PROCEDURAL MEMORY (Learned Workflows & Natural Language Macros)          │
│    • Stores multi-step action sequences synthesized from user demonstrations.│
│    • E.g.: "Morning Routine" ➜ [Launch Chrome, Open Slack, Check Battery].   │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 6. Pillar 5: Multi-Tier Self-Healing & Fallback Matrix

When an automation action encounters a dynamic web app or unexpected UI state:

| Tier | Strategy | Implementation | When Used |
| :---: | :--- | :--- | :--- |
| **Tier 1** | **Visual Coordinate Targeting** | `pyautogui.moveTo(x, y)` + `click()` | Primary default for all visual controls |
| **Tier 2** | **Windows UIAutomation Tree** | `uiautomation.Control(Name=...)` | When coordinates shift due to scrolling or responsive layout |
| **Tier 3** | **Accessibility Keyboard Flow** | `Tab` / `Shift+Tab` + `Space` / `Enter` | When canvas elements or shadow DOM block mouse clicking |
| **Tier 4** | **Re-Orientation & Scroll** | `pyautogui.scroll(-300)` + re-capture | When target fields are below the fold |

---

## 7. Implementation Roadmap & Milestones

```
  [X] PHASE 1: Dynamic Profile Vault & First-Time GUI Modal
      ├── profile_vault.py implemented with First, Last, Full Name
      ├── Tkinter dark-theme modal with instant in-memory env reload
      └── Gemini prompt injection with command-override priority

  [ ] PHASE 2: Closed-Loop Perception & Verification
      ├── Pre/post screenshot diffing after form inputs
      ├── Visual validation detection (detect red error banners/borders)
      └── Automatic retry on empty or rejected inputs

  [ ] PHASE 3: Dynamic MCP Plugin Architecture
      ├── skills/ directory watcher with automatic hot-reloading
      └── Schema reflection engine (Python docstrings ➜ Gemini Tool Schemas)

  [ ] PHASE 4: Procedural Macro Learning
      ├── Natural language workflow recorder ("Remember this workflow as X")
      └── SQLite workflow execution engine
```

---

## 8. Master AI Implementation Prompt

*Copy and paste the prompt below into any AI coding assistant to implement or extend this architecture:*

```markdown
You are a Principal AI Systems Architect and Lead Python Engineer working on Jarvis, an autonomous AI operating system orchestrator built with FastAPI, LangGraph, Ollama, and Google Gemini.

I want you to implement the next evolution of the Jarvis Dynamic Architecture based on the following specifications:

### Objective
Upgrade Jarvis to be truly dynamic by implementing:
1. Closed-Loop Visual Form Autofill with Pre/Post Action Verification.
2. Dynamic Profile Vault integration supporting First Name, Last Name, Full Name, Email, Phone, Company, Address, and Username with .env persistence.
3. Multi-tier self-healing execution that falls back from visual coordinate clicking to Windows UIAutomation and keyboard accessibility navigation.

### Implementation Requirements

1. **In `profile_vault.py`:**
   - Maintain the dual-name schema (`USER_FIRST_NAME`, `USER_LAST_NAME`, `USER_FULL_NAME`, `USER_EMAIL`, `USER_PHONE`, `USER_COMPANY`, `USER_ADDRESS`, `USER_USERNAME`).
   - Implement smart derivation: automatically split `full_name` into `first_name` and `last_name` if only full name is given; automatically combine `first_name` and `last_name` into `full_name` if full name is missing.
   - Provide `get_user_profile()`, `is_profile_configured()`, and an interactive `-topmost` Tkinter setup dialog (`prompt_profile_gui()`) that updates `.env` without mangling existing comments or keys and updates `os.environ` live in memory.

2. **In `cloud_engine.py`:**
   - Inject the dynamic profile from `profile_vault.py` into Gemini's system prompt context.
   - Instruct Gemini on form field matching:
     * If a form has separate 'First Name' and 'Last Name' fields, populate them with `USER_FIRST_NAME` and `USER_LAST_NAME`.
     * If a form has a single 'Name' field, use `USER_FULL_NAME`.
     * If the user specifies explicit values in their prompt (e.g., 'fill form with name xyz and email abc@gmail.com'), ALWAYS prioritize the command's explicit values over the stored profile.
     * If the user asks to fill a form with their info but no profile is configured, invoke `setup_user_profile()` to pop up the setup dialog.
   - Upgrade `fill_form_fields` to implement closed-loop verification: after typing text into a field, verify that the text was accepted, and implement tab-key fallback if coordinate clicks fail.

3. **In `graph_orchestrator.py`:**
   - Ensure `nlp_router` routes form filling and profile management commands (`"fill"`, `"form"`, `"profile"`, `"textbox"`, `"input"`, `"first name"`, `"last name"`) to `CLOUD_BRAIN`.
   - Ensure `cloud_agent` activates screen capture (`needs_screen = True`) for visual form localization and de-conflicts web search so form commands do NOT trigger external DuckDuckGo searches.

4. **Verification & Quality Assurance:**
   - Verify that all modified files compile cleanly using `python -m py_compile`.
   - Ensure all automated unit and integration tests in `jarvis_test` pass with 100% success rate.
   - Provide a concise summary of changes and operational instructions.
```
