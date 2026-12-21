"""
model_router.py — Universal API Architecture & Cascading Fallback Router for Jarvis AI OS
Enables provider-agnostic model routing across Google Gemini, OpenAI, DeepSeek, Groq,
OpenRouter/Claude, and Local Ollama with automatic rate-limit (429) & error failover.
"""

import os
from typing import List, Dict, Any, Optional
from openai import OpenAI
from logger_service import log_activity

# Default endpoint configurations for supported providers
PROVIDER_CONFIGS = {
    "gemini": {
        "display_name": "Google Gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "default_model": "gemini-flash-latest",
        "env_key": "GEMINI_API_KEY",
    },
    "openai": {
        "display_name": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
        "env_key": "OPENAI_API_KEY",
    },
    "deepseek": {
        "display_name": "DeepSeek",
        "base_url": "https://api.deepseek.com",
        "default_model": "deepseek-chat",
        "env_key": "DEEPSEEK_API_KEY",
    },
    "groq": {
        "display_name": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "default_model": "llama-3.3-70b-versatile",
        "env_key": "GROQ_API_KEY",
    },
    "openrouter": {
        "display_name": "OpenRouter / Claude",
        "base_url": "https://openrouter.ai/api/v1",
        "default_model": "anthropic/claude-3.5-sonnet",
        "env_key": "OPENROUTER_API_KEY",
    },
    "ollama": {
        "display_name": "Local Ollama",
        "base_url": "http://localhost:11434/v1",
        "default_model": "llama3.2:1b",
        "env_key": None,
    },
}

class UniversalModelRouter:
    """
    Centralized model router implementing cascading multi-tier failover.
    Tier 1: Primary Model (User's preferred choice: Gemini, OpenAI, DeepSeek, etc.)
    Tier 2: Backup Cloud Model (Optional secondary provider on 429/500/timeout)
    Tier 3: Local Hardware Circuit Breaker (Ollama on PC if cloud is down or offline)
    """

    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path or os.path.join(os.path.dirname(__file__), "model_config.yaml")
        self.tiers = []
        self._clients = {}
        self.reload_configuration()

    def reload_configuration(self):
        """Loads or reloads tier definitions from .env and model_config.yaml."""
        # Ensure latest .env values are in memory
        try:
            from dotenv import load_dotenv
            env_file = os.path.join(os.path.dirname(__file__), ".env")
            if os.path.exists(env_file):
                load_dotenv(dotenv_path=env_file, override=False)
        except Exception:
            pass

        self.tiers = []
        yaml_config = self._load_yaml_config()

        # ── 1. TIER 1: PRIMARY MODEL ──────────────────────────────────────────
        primary_provider = os.environ.get("PRIMARY_PROVIDER")
        primary_model = os.environ.get("PRIMARY_MODEL")

        if not primary_provider and yaml_config:
            primary_provider = yaml_config.get("tiers", {}).get("primary", {}).get("provider")
            primary_model = yaml_config.get("tiers", {}).get("primary", {}).get("model")

        # Auto-detect default if unset: prefer Gemini if GEMINI_API_KEY exists, else OpenAI, etc.
        if not primary_provider:
            if os.environ.get("GEMINI_API_KEY"):
                primary_provider = "gemini"
            elif os.environ.get("OPENAI_API_KEY"):
                primary_provider = "openai"
            elif os.environ.get("DEEPSEEK_API_KEY"):
                primary_provider = "deepseek"
            else:
                primary_provider = "gemini"

        primary_tier = self._build_tier("Tier 1: Primary", primary_provider, primary_model)
        if primary_tier:
            self.tiers.append(primary_tier)

        # ── 2. TIER 2: SECONDARY CLOUD BACKUP ─────────────────────────────────
        backup_provider = os.environ.get("BACKUP_PROVIDER")
        backup_model = os.environ.get("BACKUP_MODEL")

        if not backup_provider and yaml_config:
            backup_provider = yaml_config.get("tiers", {}).get("backup", {}).get("provider")
            backup_model = yaml_config.get("tiers", {}).get("backup", {}).get("model")

        if backup_provider and backup_provider != "none" and backup_provider != primary_provider:
            backup_tier = self._build_tier("Tier 2: Backup", backup_provider, backup_model)
            if backup_tier:
                self.tiers.append(backup_tier)

        # ── 2b. OPTIONAL SECONDARY CLOUD BACKUP (e.g. OpenRouter) ────────────
        backup2_provider = os.environ.get("BACKUP2_PROVIDER")
        backup2_model = os.environ.get("BACKUP2_MODEL")

        if not backup2_provider and yaml_config:
            backup2_provider = yaml_config.get("tiers", {}).get("backup2", {}).get("provider")
            backup2_model = yaml_config.get("tiers", {}).get("backup2", {}).get("model")

        # Auto-enable OpenRouter as secondary backup if key is present and not already used
        if not backup2_provider and os.environ.get("OPENROUTER_API_KEY"):
            if "openrouter" not in (primary_provider, backup_provider):
                backup2_provider = "openrouter"

        if (
            backup2_provider
            and backup2_provider != "none"
            and backup2_provider not in (primary_provider, backup_provider)
        ):
            backup2_tier = self._build_tier("Tier 3: Secondary Backup", backup2_provider, backup2_model)
            if backup2_tier:
                self.tiers.append(backup2_tier)

        # ── 3. LOCAL CIRCUIT BREAKER (OLLAMA) ─────────────────────────────────
        # Always available as offline safety net unless primary is already ollama
        if primary_provider != "ollama":
            ollama_base = os.environ.get("OLLAMA_API_BASE", "http://localhost:11434")
            ollama_model = os.environ.get("OLLAMA_MODEL", "llama3.2:1b")
            base_v1 = f"{ollama_base.rstrip('/')}/v1"
            self.tiers.append({
                "tier_name": f"Tier {len(self.tiers) + 1}: Local Hardware",
                "provider": "ollama",
                "display_name": "Local Ollama",
                "model": ollama_model,
                "base_url": base_v1,
                "api_key": "ollama",
            })

    def _load_yaml_config(self) -> Dict[str, Any]:
        """Safely loads model_config.yaml if present."""
        if os.path.exists(self.config_path):
            try:
                import yaml
                with open(self.config_path, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f)
                    if isinstance(data, dict):
                        return data
            except Exception as e:
                log_activity("MODEL_ROUTER", f"Could not parse model_config.yaml: {e}", level="WARNING")
        return {}

    def _build_tier(self, tier_label: str, provider: str, model_override: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Constructs a validated tier definition."""
        if not provider:
            return None
        p_key = provider.lower().strip()
        cfg = PROVIDER_CONFIGS.get(p_key)
        if not cfg:
            # Generic OpenAI-compatible custom provider support
            return {
                "tier_name": tier_label,
                "provider": p_key,
                "display_name": provider.capitalize(),
                "model": model_override or "default",
                "base_url": os.environ.get(f"{p_key.upper()}_BASE_URL", "https://api.openai.com/v1"),
                "api_key": os.environ.get(f"{p_key.upper()}_API_KEY", "dummy"),
            }

        # Resolve API Key
        api_key = "dummy"
        if cfg["env_key"]:
            api_key = os.environ.get(cfg["env_key"], "")

        # Allow Ollama custom base URL from env
        base_url = cfg["base_url"]
        if p_key == "ollama" and os.environ.get("OLLAMA_API_BASE"):
            base_url = f"{os.environ.get('OLLAMA_API_BASE').rstrip('/')}/v1"

        # Resolve Model Name
        chosen_model = model_override or cfg["default_model"]
        if p_key == "ollama" and os.environ.get("OLLAMA_MODEL"):
            chosen_model = os.environ.get("OLLAMA_MODEL")

        return {
            "tier_name": tier_label,
            "provider": p_key,
            "display_name": cfg["display_name"],
            "model": chosen_model,
            "base_url": base_url,
            "api_key": api_key or "dummy",
        }

    def get_client_for_tier(self, tier: Dict[str, Any]) -> Any:
        """Retrieves or creates a cached OpenAI client for a given tier."""
        if "client" in tier and tier["client"] is not None:
            return tier["client"]
        cache_key = f"{tier['base_url']}::{tier['api_key']}"
        if cache_key not in self._clients:
            self._clients[cache_key] = OpenAI(
                api_key=tier["api_key"] or "dummy",
                base_url=tier["base_url"],
                timeout=35.0
            )
        return self._clients[cache_key]

    def get_primary_client(self) -> OpenAI:
        """Returns the active client for Tier 1."""
        if self.tiers:
            return self.get_client_for_tier(self.tiers[0])
        # Fallback to default Gemini
        return OpenAI(
            api_key=os.environ.get("GEMINI_API_KEY", ""),
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/"
        )

    def get_primary_model(self) -> str:
        """Returns the active model name for Tier 1."""
        if self.tiers:
            return self.tiers[0]["model"]
        return os.environ.get("PRIMARY_MODEL", "gemini-flash-latest")

    def create_chat_completion(self, messages: List[Dict[str, Any]], tools: Optional[List[Dict[str, Any]]] = None, **kwargs) -> Any:
        """
        Executes chat completion with automatic 3-tier cascading failover.
        Attempts Tier 1 -> fails over to Tier 2 on 429/500/timeout -> fails over to Tier 3 Local.
        """
        last_error = None

        for idx, tier in enumerate(self.tiers):
            tier_name = tier.get("tier_name", f"Tier {idx+1}")
            provider = tier.get("provider", "unknown")
            model = tier.get("model", "default")
            display = tier.get("display_name", provider.capitalize())

            try:
                client = self.get_client_for_tier(tier)

                call_kwargs = dict(kwargs)
                call_kwargs["model"] = model

                # Graceful adaptation for local hardware circuit breaker (Ollama):
                if provider == "ollama":
                    sanitized_messages = []
                    for m in messages:
                        c = m.get("content")
                        if isinstance(c, list):
                            text_parts = [part["text"] for part in c if isinstance(part, dict) and part.get("type") == "text"]
                            sanitized_messages.append({**m, "content": " ".join(text_parts) if text_parts else ""})
                        else:
                            sanitized_messages.append(m)
                    call_kwargs["messages"] = sanitized_messages
                    # Omit complex cloud tool schemas when falling back to small local models
                    call_kwargs.pop("tools", None)
                    call_kwargs.pop("tool_choice", None)
                else:
                    call_kwargs["messages"] = messages
                    if tools:
                        call_kwargs["tools"] = tools
                        if "tool_choice" not in call_kwargs:
                            call_kwargs["tool_choice"] = "auto"
                    # Reasoning models (e.g. NVIDIA Nemotron) need higher max_tokens so thinking doesn't starve visible output
                    if provider == "nvidia" and "nemotron" in model.lower():
                        call_kwargs["max_tokens"] = max(int(call_kwargs.get("max_tokens") or 1024), 1024)

                # Log dispatch
                if idx > 0:
                    log_activity("MODEL_ROUTER", f"Cascading failover activated: routing request to {tier_name} ({display} - {model})")

                response = client.chat.completions.create(**call_kwargs)

                # Attach routing metadata to response object
                setattr(response, "_active_provider", provider)
                setattr(response, "_active_model", model)
                setattr(response, "_active_tier", tier_name)

                return response

            except Exception as e:
                err_str = str(e)
                last_error = e
                log_activity(
                    "MODEL_ROUTER",
                    f"{tier_name} ({display}/{model}) failed: {err_str[:120]}. Attempting next fallback tier...",
                    level="WARNING"
                )
                # Continue loop to next tier in sequence
                continue

        # If all tiers failed, raise the last exception
        if last_error:
            raise RuntimeError(f"All configured model tiers exhausted and failed. Last error: {last_error}") from last_error
        raise RuntimeError("No model tiers configured in UniversalModelRouter.")

    def get_status(self) -> Dict[str, Any]:
        """Returns diagnostic status of all configured model tiers."""
        return {
            "tier_count": len(self.tiers),
            "tiers": [
                {
                    "tier": t["tier_name"],
                    "provider": t["provider"],
                    "display": t["display_name"],
                    "model": t["model"],
                    "has_key": bool(t["api_key"] and t["api_key"] != "dummy") or t["provider"] == "ollama"
                }
                for t in self.tiers
            ]
        }
