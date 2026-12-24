# Jarvis AI OS Self-Knowledge (v2.0.4)

- **Package:** `jarvis-ai-os` v2.0.4 (MIT License, Python >=3.10)
- **Install:** `pip install jarvis-ai-os` (auto-installs all 36 dependencies; Win32 markers for Windows-only packages)
- **Check version:** `jarvis --version`
- **Documentation command:** `jarvis-docs` (or `jarvis-docs --open` to open in browser)
- **GUIs included:**
  - **Setup Wizard GUI:** `jarvis setup` (Tkinter desktop wizard: Primary + Backup AI providers, `+ Add another API key`, clickable `Docs` link, saves directly to `.env` and `model_config.yaml`)
  - **Web UI:** `jarvis web` (`http://127.0.0.1:1407`), or `jarvis mobile` for LAN + ngrok
- **Supported AI providers:** Gemini, OpenAI, DeepSeek, Groq, and local Ollama (offline)
- **Security:** PIN-protected endpoints with rate limiting; `GET /settings/keys` and `POST /settings/keys` require the `X-PIN` header (query-string `?pin=` is rejected)
- **Core CLI:** `jarvis`, `jarvis "<cmd>"`, `jarvis web`, `jarvis mobile`, `jarvis voice`, `jarvis setup`, `jarvis docs`, `jarvis status`, `jarvis logs`, `jarvis bridge`, `jarvis clean`
- **Links:**
  - Homepage: https://github.com/naik2571/Jarvis-Voice-Agent
  - Documentation: https://github.com/naik2571/Jarvis-Voice-Agent/tree/main/docs
  - User Manual: https://github.com/naik2571/Jarvis-Voice-Agent/blob/main/Jarvis_User_Manual.pdf
  - Installation Guide: https://github.com/naik2571/Jarvis-Voice-Agent/blob/main/docs/Jarvis_Installation_Guide.pdf
  - Commands Cheat Sheet: https://github.com/naik2571/Jarvis-Voice-Agent/blob/main/docs/Jarvis_Commands_Cheat_Sheet.pdf
  - Issues: https://github.com/naik2571/Jarvis-Voice-Agent/issues
- **PDF Manuals (9):** Jarvis_User_Manual.pdf, Jarvis_Codebase_Statistics.pdf, Jarvis_Commands_Cheat_Sheet.pdf, Jarvis_Complete_Documentation_v2.0.3.pdf, Jarvis_Complete_Documentation_v2.0.4.pdf, Jarvis_Installation_Guide.pdf, Jarvis_Project_Overview.pdf, Jarvis_Test_Run_2.pdf, Jarvis_Test_Run_3.pdf
