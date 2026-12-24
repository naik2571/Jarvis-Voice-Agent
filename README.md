# Jarvis AI OS (`jarvis-ai-os`)

**Jarvis AI OS** is a unified CLI, FastAPI web interface, voice agent, and two-lane execution bridge powered by multi-tier cloud/local AI routing (Gemini, OpenAI, DeepSeek, Groq, and local Ollama).

## Installation (Required)

> **Important:** Install Jarvis AI OS via **PyPI (`pip`)** to run it. Do **not** clone or run directly from GitHub — this repository hosts documentation, PDF manuals, and release tags.

```powershell
pip install jarvis-ai-os
```

## Quick Start

```powershell
jarvis --help
```

On first launch (when `.env` is missing), the **Jarvis Setup Wizard** opens automatically:
1. Choose your **Primary AI Provider** and optional **Tier 2 Cloud Fallback** (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `DEEPSEEK_API_KEY`, `GROQ_API_KEY`, or Local Ollama only).
2. Use **`+ Add another API key`** to add any extra custom environment keys directly to `.env`.
3. Click **Install & Configure** to save `.env` and `model_config.yaml`.

## Documentation & Manuals

- [User Manual (PDF)](https://github.com/naik2571/Jarvis-Voice-Agent/blob/main/Jarvis_User_Manual.pdf)
- [Installation Guide (PDF)](https://github.com/naik2571/Jarvis-Voice-Agent/blob/main/docs/Jarvis_Installation_Guide.pdf)
- [Commands Cheat Sheet (PDF)](https://github.com/naik2571/Jarvis-Voice-Agent/blob/main/docs/Jarvis_Commands_Cheat_Sheet.pdf)
- [Project Overview (PDF)](https://github.com/naik2571/Jarvis-Voice-Agent/blob/main/docs/Jarvis_Project_Overview.pdf)
- [Codebase Statistics (PDF)](https://github.com/naik2571/Jarvis-Voice-Agent/blob/main/docs/Jarvis_Codebase_Statistics.pdf)
- [Test Run 2 Report (PDF)](https://github.com/naik2571/Jarvis-Voice-Agent/blob/main/docs/Jarvis_Test_Run_2.pdf)
- [Test Run 3 Report (PDF)](https://github.com/naik2571/Jarvis-Voice-Agent/blob/main/docs/Jarvis_Test_Run_3.pdf)

## Links

- **GitHub Repository:** https://github.com/naik2571/Jarvis-Voice-Agent
- **Issues & Feedback:** https://github.com/naik2571/Jarvis-Voice-Agent/issues
- **PyPI Package:** https://pypi.org/project/jarvis-ai-os/
