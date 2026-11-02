import os

jarvis_dir = r"c:\Users\nek\Downloads\jarvis"

# 1. Update .env
env_file = os.path.join(jarvis_dir, ".env")
with open(env_file, "r") as f:
    env_content = f.read()
if "OLLAMA_KEEP_ALIVE" not in env_content:
    with open(env_file, "a") as f:
        f.write("\nOLLAMA_KEEP_ALIVE=-1\n")

# 2. Update local_engine.py
local_engine_file = os.path.join(jarvis_dir, "local_engine.py")
with open(local_engine_file, "r") as f:
    local_content = f.read()

local_content = local_content.replace('self.model_name = "llama3.2"', 'self.model_name = "llama3.2:1b"')
local_content = local_content.replace('options={"temperature": 0.0}', 'options={"temperature": 0.0, "num_predict": 25}')

with open(local_engine_file, "w") as f:
    f.write(local_content)

# 3. Update graph_orchestrator.py
graph_file = os.path.join(jarvis_dir, "graph_orchestrator.py")
with open(graph_file, "r", encoding="utf-8") as f:
    graph_content = f.read()

# Add RetryPolicy to imports if not there
if "from langgraph.pregel import RetryPolicy" not in graph_content:
    graph_content = graph_content.replace(
        "from langgraph.graph import StateGraph, START, END\n",
        "from langgraph.graph import StateGraph, START, END\nfrom langgraph.pregel import RetryPolicy\n"
    )

# Replace the compilation part to add RetryPolicy to cloud_agent
if "workflow.add_node(\"cloud_agent\",                  cloud_agent)" in graph_content:
    graph_content = graph_content.replace(
        'workflow.add_node("cloud_agent",                  cloud_agent)',
        'workflow.add_node("cloud_agent",                  cloud_agent, retry=RetryPolicy(max_attempts=3, initial_interval=1))'
    )

# Inject FastEmbed logic into nlp_router
fastembed_logic = """
def _get_fastembed_similarity(cmd, intents):
    try:
        from fastembed import TextEmbedding
        import numpy as np
    except ImportError:
        return None, 0.0

    global _embedding_model
    if '_embedding_model' not in globals():
        global _embedding_model
        _embedding_model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
    
    # Simple embedding extraction
    cmd_emb = list(_embedding_model.embed([cmd]))[0]
    best_match = None
    best_score = -1
    
    for intent in intents:
        i_emb = list(_embedding_model.embed([intent]))[0]
        score = np.dot(cmd_emb, i_emb) / (np.linalg.norm(cmd_emb) * np.linalg.norm(i_emb))
        if score > best_score:
            best_score = score
            best_match = intent
            
    return best_match, best_score

def nlp_router(state: AgentState):
    cmd_lower = state["command"].lower().strip()
    
    if cmd_lower in EXIT_COMMANDS:
        return {"intent_action": "TERMINATE", "is_dangerous": True}
        
    # FASTEMBED TIER
    hardcoded_intents = ["turn up the volume", "mute the sound", "shut down", "open browser", "open terminal"]
    try:
        match, score = _get_fastembed_similarity(cmd_lower, hardcoded_intents)
        if score > 0.85:
            # We treat strong semantic matches as local/native triggers
            if "volume" in match or "mute" in match:
                return {"intent_action": "NATIVE_VOLUME", "intent_target": "50", "is_dangerous": False}
            elif "browser" in match:
                return {"intent_action": "NATIVE_OPEN", "intent_target": "chrome", "is_dangerous": False}
            elif "shut down" in match or "stop" in match:
                return {"intent_action": "TERMINATE", "is_dangerous": True}
        elif score > 0.0 and score < 0.70:
            return {"intent_action": "CLOUD_BRAIN", "is_dangerous": False}
    except Exception as e:
        print("FastEmbed Error:", e)
        pass # fallback to original logic
        
    # Fallback to original regex/difflib logic
    is_open_cmd = False
    app_name = ""
    if cmd_lower.startswith("open ") or cmd_lower.startswith("launch "):
        is_open_cmd = True
        app_name = cmd_lower.replace("open ", "").replace("launch ", "").strip()
        import re
        app_name = re.sub(r'[^a-zA-Z0-9 ]', '', app_name).strip()

    if is_open_cmd and app_name:
        import difflib
        all_apps = list(WEB_APPS.keys()) + list(WIN_APPS.keys()) + list(MACRO_CMDS.keys())
        matches = difflib.get_close_matches(app_name, all_apps, n=1, cutoff=0.55)
        if matches:
            app_name = matches[0]

        if ' in ' in app_name or ' with ' in app_name or '.' in app_name:
            is_open_cmd = False
        else:
            return {"intent_action": "NATIVE_OPEN", "intent_target": app_name, "is_dangerous": False}

    if "volume" in cmd_lower:
        import re
        match = re.search(r'\\d+', cmd_lower)
        if match:
            return {"intent_action": "NATIVE_VOLUME", "intent_target": match.group(), "is_dangerous": False}

    for key in MACRO_CMDS.keys():
        if key in cmd_lower:
            return {"intent_action": "NATIVE_MACRO", "intent_target": key, "is_dangerous": False}

    cloud_triggers = ["look", "screen", "see", "code", "search", "online", "who", "what",
                      "where", "when", "why", "how", "price", "tell me", "what is this", "image"]
    if state.get("user_image_path") and ("copy" in cmd_lower or "paste" in cmd_lower or "clipboard" in cmd_lower):
        return {"intent_action": "NATIVE_CLIPBOARD", "intent_target": cmd_lower, "is_dangerous": False}

    if state.get("user_image_path") or any(trigger in cmd_lower for trigger in cloud_triggers):
        return {"intent_action": "CLOUD_BRAIN", "is_dangerous": False}

    return {"intent_action": "LOCAL_NLP", "is_dangerous": False}

"""

# We replace the original nlp_router definition
parts = graph_content.split("def cloud_safety_check(state: AgentState):")
if len(parts) == 2:
    part0 = parts[0]
    # find where nlp_router starts
    start_idx = part0.find("def nlp_router(state: AgentState):")
    if start_idx != -1:
        new_part0 = part0[:start_idx] + fastembed_logic + "\n"
        graph_content = new_part0 + "def cloud_safety_check(state: AgentState):" + parts[1]

with open(graph_file, "w", encoding="utf-8") as f:
    f.write(graph_content)

print("Successfully patched Python files.")
