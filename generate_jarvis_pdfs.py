"""
generate_jarvis_pdfs.py — Generates updated, high-fidelity documentation PDFs
for Jarvis AI with the latest features:
1. Jarvis_Project_Overview.pdf
2. Jarvis_Installation_Guide.pdf
3. Jarvis_Commands_Cheat_Sheet.pdf
Outputs simultaneously to Desktop and Downloads/Jarvis_v1.0.
"""
import os
import sys
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfgen import canvas

# Target Directories
DESKTOP_DIR = r"C:\Users\nek\Desktop"
JARVIS_V1_DIR = r"C:\Users\nek\Downloads\Jarvis_v1.0"
os.makedirs(DESKTOP_DIR, exist_ok=True)
os.makedirs(JARVIS_V1_DIR, exist_ok=True)

# Custom Numbered Canvas for Footers
class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_footer(num_pages)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def draw_footer(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748B"))
        # Top line above footer
        self.setStrokeColor(colors.HexColor("#E2E8F0"))
        self.setLineWidth(0.5)
        self.line(36, 30, letter[0] - 36, 30)
        # Left and Right footer text
        self.drawString(36, 18, "Jarvis AI OS Orchestrator — Official Production Documentation")
        page_str = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(letter[0] - 36, 18, page_str)
        self.restoreState()


def get_styles():
    base = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        "DocTitle",
        parent=base["Title"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#0F172A"),
        alignment=0,
        spaceAfter=4
    )
    
    subtitle_style = ParagraphStyle(
        "DocSubtitle",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#64748B"),
        spaceAfter=12
    )

    h1_style = ParagraphStyle(
        "DocH1",
        parent=base["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#4338CA"),
        spaceBefore=10,
        spaceAfter=6,
        keepWithNext=True
    )

    h2_style = ParagraphStyle(
        "DocH2",
        parent=base["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#1E293B"),
        spaceBefore=8,
        spaceAfter=4,
        keepWithNext=True
    )

    body_style = ParagraphStyle(
        "DocBody",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#334155"),
        spaceAfter=5
    )

    callout_style = ParagraphStyle(
        "DocCallout",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#1E1B4B"),
    )

    table_cell = ParagraphStyle(
        "TableCell",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#1E293B")
    )

    table_header = ParagraphStyle(
        "TableHeader",
        parent=base["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
        textColor=colors.white
    )

    return {
        "title": title_style,
        "subtitle": subtitle_style,
        "h1": h1_style,
        "h2": h2_style,
        "body": body_style,
        "callout": callout_style,
        "cell": table_cell,
        "th": table_header
    }

def make_callout(text, styles, bg_hex="#EEF2FF", border_hex="#6366F1"):
    p = Paragraph(text, styles["callout"])
    t = Table([[p]], colWidths=[letter[0] - 72])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor(bg_hex)),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor(border_hex)),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
    ]))
    return t

# ---------------------------------------------------------------------------
# PDF 1: Jarvis_Project_Overview.pdf
# ---------------------------------------------------------------------------
def build_project_overview(target_path):
    doc = SimpleDocTemplate(
        target_path,
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=42
    )
    styles = get_styles()
    story = []

    # Header
    story.append(Paragraph("Jarvis AI — Project & System Architecture", styles["title"]))
    story.append(Paragraph("Hybrid Edge-Cloud Autonomous AI Operating System Orchestrator • Version 2.0 Production", styles["subtitle"]))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E2E8F0"), spaceAfter=8))

    # Executive Summary
    summary_text = (
        "<b>Jarvis</b> is an enterprise-grade AI operating system orchestrator that empowers Windows PCs with "
        "conversational agency, deterministic system control, vision-driven desktop automation, and encrypted mobile remote access. "
        "Built on a resilient hybrid edge-cloud architecture, Jarvis bridges sub-second local offline inference with multi-modal Gemini Cloud reasoning."
    )
    story.append(Paragraph(summary_text, styles["body"]))
    story.append(Spacer(1, 4))

    # Core Architecture Table
    story.append(Paragraph("Core Subsystem Architecture", styles["h1"]))
    arch_data = [
        [Paragraph("Subsystem", styles["th"]), Paragraph("Engine / Framework", styles["th"]), Paragraph("Capabilities & Design Highlights", styles["th"])],
        [
            Paragraph("<b>Inference Server</b>", styles["cell"]),
            Paragraph("FastAPI + Uvicorn (Async)", styles["cell"]),
            Paragraph("Asynchronous Server-Sent Events (SSE) streaming, constant-time PIN auth, CSRF approval tokens, and per-IP DDoS rate limiting.", styles["cell"])
        ],
        [
            Paragraph("<b>Orchestration Brain</b>", styles["cell"]),
            Paragraph("LangGraph StateGraph", styles["cell"]),
            Paragraph("Multi-node state machine with Sqlite/MemorySaver checkpointing, deterministic fast-path routing, and HITL approval nodes.", styles["cell"])
        ],
        [
            Paragraph("<b>Local Edge Engine</b>", styles["cell"]),
            Paragraph("Ollama (LLaMA 3.2 1B / 3B)", styles["cell"]),
            Paragraph("Hardware-adaptive offline intent extraction (<80ms). Auto-detects PC RAM/CPU/GPU to pull LLaMA 3.2 3B (>=16GB RAM) or 1B (<16GB RAM); auto-unloads model when idle.", styles["cell"])
        ],
        [
            Paragraph("<b>Universal Cloud Brain & Router</b>", styles["cell"]),
            Paragraph("Universal Model Router (Gemini / OpenAI / DeepSeek / Groq)", styles["cell"]),
            Paragraph("Universal multi-provider routing with 3-tier cascading fallback: Tier 1 Primary Cloud -> Tier 2 Secondary Cloud (DeepSeek/Groq) -> Tier 3 Local Hardware Circuit Breaker (Ollama).", styles["cell"])
        ],
        [
            Paragraph("<b>Dynamic Profile Vault</b>", styles["cell"]),
            Paragraph("Profile Vault + Tkinter Modal", styles["cell"]),
            Paragraph("Dual First/Last name schema, smart auto-derivation, safe non-destructive .env sync, and closed-loop visual form autofill.", styles["cell"])
        ],
        [
            Paragraph("<b>Security Gate</b>", styles["cell"]),
            Paragraph("SEC-GAP-FIX Guard", styles["cell"]),
            Paragraph("Tool-level execution interception defending against visual prompt injection; blocks unapproved terminal/file modifications.", styles["cell"])
        ],
        [
            Paragraph("<b>Multilingual Speech</b>", styles["cell"]),
            Paragraph("Piper Neural TTS + Edge TTS", styles["cell"]),
            Paragraph("Ultra-low-latency on-device voice generation across 13+ global languages with native accents and PyGame playback.", styles["cell"])
        ],
        [
            Paragraph("<b>Activity Logger</b>", styles["cell"]),
            Paragraph("Rotating Logger Service", styles["cell"]),
            Paragraph("Permanent audit trail (5 MB rotating file) recording commands, tools, approvals, and latency with live web browser viewer (/logs).", styles["cell"])
        ],
    ]
    t_arch = Table(arch_data, colWidths=[110, 140, 290])
    t_arch.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#312E81")),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 3.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor("#F8FAFC"), colors.white]),
    ]))
    story.append(t_arch)
    story.append(Spacer(1, 6))

    # Security & Vision Breakthroughs
    story.append(Paragraph("Production Innovations & Security Hardening", styles["h1"]))
    sec_box = (
        "<b>1. Vision-Driven Form Autofill & In-Page Grounding:</b> Jarvis visually identifies avatars, buttons, and form inputs. "
        "Differentiates between browser omnibox search (<code>Ctrl + L</code>) and in-page web inputs (<code>click_x, click_y</code>). "
        "Includes closed-loop verification and Tab-fallback self-healing.<br/>"
        "<b>2. Dynamic Profile Vault:</b> Securely stores First Name, Last Name, Full Name, Email, Phone, Company, and Address with automatic derivation and .env persistence.<br/>"
        "<b>3. Hardware-Adaptive System Scanner:</b> First-run wizard scans PC RAM and CPU cores with zero external dependencies. Dynamically deploys LLaMA 3.2 3B (>=16 GB RAM) or 1B (<16 GB RAM).<br/>"
        "<b>4. Prompt Injection Defense (SEC-GAP-FIX):</b> Scans user text in pre-flight AND enforces Python-level intercepts before any shell command runs. "
        "Even if a malicious image instructs Gemini to delete files, the security gate blocks it unless the user explicitly approves.<br/>"
        "<b>5. Commercial Lifecycle Management:</b> Features 7-day initial trial monitoring with automated review triggers and recursive 30-day satisfaction prompts."
    )
    story.append(make_callout(sec_box, styles))
    story.append(Spacer(1, 8))

    # Multilingual Matrix
    story.append(Paragraph("Dynamic Multilingual Voice Support (13+ Languages)", styles["h1"]))
    lang_data = [
        [Paragraph("Language", styles["th"]), Paragraph("Profile", styles["th"]), Paragraph("Language", styles["th"]), Paragraph("Profile", styles["th"])],
        [Paragraph("English (US/UK)", styles["cell"]), Paragraph("Ryan Neural / Bundled", styles["cell"]), Paragraph("Russian (Русский)", styles["cell"]), Paragraph("Dmitry Neural", styles["cell"])],
        [Paragraph("Hindi (हिंदी / Hinglish)", styles["cell"]), Paragraph("Madhur Neural", styles["cell"]), Paragraph("Japanese (日本語)", styles["cell"]), Paragraph("Nanami Neural", styles["cell"])],
        [Paragraph("Spanish (Español)", styles["cell"]), Paragraph("Alvaro Neural", styles["cell"]), Paragraph("Chinese (Mandarin)", styles["cell"]), Paragraph("Yunxi Neural", styles["cell"])],
        [Paragraph("French (Français)", styles["cell"]), Paragraph("Henri Neural", styles["cell"]), Paragraph("Italian (Italiano)", styles["cell"]), Paragraph("Isabella Neural", styles["cell"])],
        [Paragraph("German (Deutsch)", styles["cell"]), Paragraph("Killian Neural", styles["cell"]), Paragraph("Korean (한국어)", styles["cell"]), Paragraph("SunHi Neural", styles["cell"])],
    ]
    t_lang = Table(lang_data, colWidths=[130, 140, 130, 140])
    t_lang.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1E293B")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor("#F8FAFC"), colors.white]),
    ]))
    story.append(t_lang)
    story.append(Spacer(1, 8))

    # Gemini Cloud Economics & Cost Optimization
    story.append(Paragraph("Gemini Cloud Economics — Zero-Cost Free Tier vs. Enterprise Scaling", styles["h1"]))
    cloud_cost_box = (
        "<b>• 100% Free Tier ($0 / Zero Cost Operation):</b> Google AI Studio provides 15 Requests/Min (RPM) and 1,500 Requests/Day completely free with zero billing setup. "
        "Jarvis's hybrid edge architecture maximizes this free quota by routing OS shortcuts, app launches, and offline queries to local PC execution (Fast-Path & Ollama) with <b>0 cloud tokens consumed</b>. "
        "If you ever hit the 15 RPM limit, Jarvis automatically falls back to your local engine so workflows never stop.<br/>"
        "<b>• Optional Pay-As-You-Go Scaling (1,000+ RPM & Unlimited Daily):</b> Users requiring high-frequency visual form autofill or rapid multimodal research can enable "
        "Pay-as-you-go billing at <code>aistudio.google.com</code> -> <i>Settings</i> -> <i>Set up billing</i>. Because Jarvis utilizes ultra-efficient Gemini Flash models (~$0.075 to $0.15 per million tokens), "
        "typical personal daily use costs only pennies per month (approx. $0.10 to $0.50/month) while unlocking 1,000+ RPM."
    )
    story.append(make_callout(cloud_cost_box, styles, bg_hex="#F8FAFC", border_hex="#4338CA"))
    story.append(Spacer(1, 6))

    # Licensing & Compliance
    story.append(Paragraph("Commercial Subscription & Offline Reliability", styles["h1"]))
    story.append(Paragraph(
        "Jarvis integrates dual-store license validation supporting both <b>Lemon Squeezy</b> and <b>Gumroad</b>. "
        "A cryptographically hashed cache allows users an <b>offline grace period of 7 days</b> during internet outages or travel.",
        styles["body"]
    ))

    doc.build(story, canvasmaker=NumberedCanvas)


# ---------------------------------------------------------------------------
# PDF 2: Jarvis_Installation_Guide.pdf
# ---------------------------------------------------------------------------
def build_installation_guide(target_path):
    doc = SimpleDocTemplate(
        target_path,
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=42
    )
    styles = get_styles()
    story = []

    # Title
    story.append(Paragraph("Jarvis AI — Quick Installation & Deployment Guide", styles["title"]))
    story.append(Paragraph("End-to-End Setup in Under 5 Minutes • Windows 10 & 11", styles["subtitle"]))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E2E8F0"), spaceAfter=8))

    # Step 1
    story.append(Paragraph("Step 1 — Obtain Subscription License & Free API Keys", styles["h1"]))
    step1_box = (
        "<b>1. Subscription License Key:</b> Provided in your purchase email from Gumroad or Lemon Squeezy.<br/>"
        "<b>2. AI Cloud API Key (Your Choice):</b> Obtain a key from your preferred provider: Google Gemini (<code>aistudio.google.com</code>), OpenAI (<code>platform.openai.com</code>), DeepSeek (<code>platform.deepseek.com</code>), or Groq (<code>console.groq.com</code>). In Local-Only mode, no cloud API key is needed!<br/>"
        "<b>3. Free Ngrok Token (For Remote Mobile Access):</b> Visit <code>dashboard.ngrok.com</code>, register for free, and copy your Auth Token."
    )
    story.append(make_callout(step1_box, styles, bg_hex="#F0FDF4", border_hex="#22C55E"))
    story.append(Spacer(1, 6))

    # Gemini Tier Callout: Free Tier Optimization vs Optional Paid Scaling
    story.append(Paragraph("Gemini & Multi-Provider Quota Guide — Zero-Cost Free Tier vs. Paid Scaling", styles["h1"]))
    quota_box = (
        "<b>• 100% Free Tier ($0 / Zero Cost):</b> Google AI Studio includes 15 Requests/Min (RPM) and 1,500 Requests/Day completely free without adding a credit card. "
        "Jarvis is engineered to conserve your free quota by handling app launches, system macros, and offline questions locally on your PC via Ollama without consuming API tokens. "
        "If you ever hit the 15 RPM free ceiling, Jarvis's Universal Router automatically falls back to your Tier 2 cloud backup or local engine so you stay up and running without paying anything.<br/>"
        "<b>• Optional Pay-As-You-Go Upgrade (1,000+ RPM & Unlimited Daily):</b> If you want to eliminate daily limits and unlock 1,000+ RPM for heavy visual form autofill, "
        "you can upgrade anytime on Google AI Studio or connect ultra-low-cost providers like DeepSeek or Groq. "
        "Because Jarvis uses ultra-efficient Flash models (~$0.075 to $0.15 per million tokens), typical personal daily use costs only pennies per month (approx. $0.10 to $0.50/month)."
    )
    story.append(make_callout(quota_box, styles, bg_hex="#EEF2FF", border_hex="#6366F1"))
    story.append(Spacer(1, 6))

    # Step 2
    story.append(Paragraph("Step 2 — Environment Configuration (.env & model_config.yaml)", styles["h1"]))
    story.append(Paragraph("Configure your credentials in the <code>.env</code> file or let the Setup Wizard generate them:", styles["body"]))
    env_data = [
        [Paragraph("Variable Name", styles["th"]), Paragraph("Example Value", styles["th"]), Paragraph("Description", styles["th"])],
        [Paragraph("PRIMARY_PROVIDER", styles["cell"]), Paragraph("gemini / openai / deepseek", styles["cell"]), Paragraph("Tier 1 primary model provider.", styles["cell"])],
        [Paragraph("PRIMARY_MODEL", styles["cell"]), Paragraph("gemini-2.5-flash", styles["cell"]), Paragraph("Active primary model name.", styles["cell"])],
        [Paragraph("BACKUP_PROVIDER", styles["cell"]), Paragraph("deepseek / none", styles["cell"]), Paragraph("Tier 2 secondary cloud fallback.", styles["cell"])],
        [Paragraph("GEMINI_API_KEY", styles["cell"]), Paragraph("AIzaSyB...xyz123", styles["cell"]), Paragraph("Google Gemini multimodal reasoning key.", styles["cell"])],
        [Paragraph("NGROK_AUTH_TOKEN", styles["cell"]), Paragraph("3K0GEhiv...945PK", styles["cell"]), Paragraph("Secure tunnel token for smartphone access.", styles["cell"])],
        [Paragraph("JARVIS_PIN", styles["cell"]), Paragraph("257157", styles["cell"]), Paragraph("6-digit security PIN to unlock the web remote.", styles["cell"])],
        [Paragraph("USER_FIRST_NAME", styles["cell"]), Paragraph("John", styles["cell"]), Paragraph("User first name for split web form fields.", styles["cell"])],
        [Paragraph("USER_LAST_NAME", styles["cell"]), Paragraph("Doe", styles["cell"]), Paragraph("User last name for split web form fields.", styles["cell"])],
        [Paragraph("USER_EMAIL", styles["cell"]), Paragraph("john.doe@gmail.com", styles["cell"]), Paragraph("Default email address for form autofill.", styles["cell"])],
        [Paragraph("OLLAMA_MODEL", styles["cell"]), Paragraph("llama3.2:1b or 3b", styles["cell"]), Paragraph("Local model selected based on PC hardware scan.", styles["cell"])],
        [Paragraph("OLLAMA_KEEP_ALIVE", styles["cell"]), Paragraph("5m", styles["cell"]), Paragraph("Auto-unloads local model after 5m idle to free RAM.", styles["cell"])],
        [Paragraph("HF_HUB_DISABLE_SYMLINKS_WARNING", styles["cell"]), Paragraph("1", styles["cell"]), Paragraph("Suppresses Windows symlink warnings on boot.", styles["cell"])],
    ]
    t_env = Table(env_data, colWidths=[160, 140, 240])
    t_env.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#312E81")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('TOPPADDING', (0, 0), (-1, -1), 2.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor("#F8FAFC"), colors.white]),
    ]))
    story.append(t_env)
    story.append(Spacer(1, 6))

    # Step 3
    story.append(Paragraph("Step 3 — Run the Setup Wizard & Universal Model Selection", styles["h1"]))
    story.append(Paragraph(
        "Run <code>python setup_wizard.py</code> or say <i>'setup profile'</i>. The interactive wizard now features an interactive <b>Universal Model Selector</b> "
        "allowing you to pick your Primary Cloud Brain (Gemini, OpenAI, DeepSeek, Groq, or Local Ollama) and optional Tier 2 Fallback. "
        "It also scans your PC specifications (RAM, CPU cores, GPU) using zero-dependency Windows Kernel APIs. If your machine has <b>16 GB+ RAM</b>, it automatically pulls <b>LLaMA 3.2 3B (~2.0 GB)</b> "
        "for maximum local reasoning; on budget machines (<b>&lt;16 GB RAM</b>), it selects ultra-fast <b>LLaMA 3.2 1B (~730 MB)</b>. "
        "It then configures your API credentials, neural voice models (~15 MB), and Autofill Profile Vault.",
        styles["body"]
    ))
    story.append(Spacer(1, 4))

    # Step 4
    story.append(Paragraph("Step 4 — Automated Service Initialization", styles["h1"]))
    story.append(Paragraph(
        "Jarvis automatically manages local dependencies upon startup:<br/>"
        "• <b>Ollama Background Service:</b> Jarvis auto-detects and launches <code>ollama serve</code> in the background without manual terminal commands.<br/>"
        "• <b>FastEmbed Model Warm-Up:</b> Pre-loads sentence embeddings during startup so your very first command responds without delay.<br/>"
        "• <b>Piper Speech Engine:</b> Pre-caches audio models for instant voice synthesis.",
        styles["body"]
    ))
    story.append(Spacer(1, 6))

    # Step 5
    story.append(Paragraph("Step 5 — Connecting Your Mobile Phone", styles["h1"]))
    connect_box = (
        "<b>Local Network:</b> Open your mobile browser and navigate to: <code>http://&lt;PC_LOCAL_IP&gt;:8000</code><br/>"
        "<b>Worldwide Access:</b> Use the secure Ngrok HTTPS URL printed on the terminal (e.g. <code>https://amino-research.ngrok-free.dev</code>).<br/>"
        "<b>Login:</b> Enter your configured <b>JARVIS_PIN</b> to securely access the Smart Remote dashboard."
    )
    story.append(make_callout(connect_box, styles, bg_hex="#EFF6FF", border_hex="#3B82F6"))
    story.append(Spacer(1, 6))

    # Troubleshooting
    story.append(Paragraph("Diagnostic Monitoring & Health Checks", styles["h1"]))
    story.append(Paragraph(
        "• <b>Activity Audit Logs:</b> Inspect real-time execution logs anytime at <code>http://localhost:8000/logs</code> or in <code>logs/jarvis_activity.log</code>.<br/>"
        "• <b>Automated Test Suite:</b> Run <code>python run_all_tests.py</code> in <code>downloads/jarvis_test</code> to perform a complete 11-vector health audit (126+ tests covering compilation, AST trees, HITL, CSRF, Dynamic Profile Vault, closed-loop form autofill, and hardware auto-tiering).",
        styles["body"]
    ))

    doc.build(story, canvasmaker=NumberedCanvas)


# ---------------------------------------------------------------------------
# PDF 3: Jarvis_Commands_Cheat_Sheet.pdf
# ---------------------------------------------------------------------------
def build_commands_cheat_sheet(target_path):
    doc = SimpleDocTemplate(
        target_path,
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=42
    )
    styles = get_styles()
    story = []

    # Title
    story.append(Paragraph("Jarvis AI — Multilingual Voice & Automation Commands", styles["title"]))
    story.append(Paragraph("Complete Quick Reference Guide • Native English & Hindi / Hinglish Dual Support", styles["subtitle"]))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E2E8F0"), spaceAfter=6))

    # Table 1: Audio & System Control
    story.append(Paragraph("1. Audio & Master Volume Controls", styles["h1"]))
    audio_data = [
        [Paragraph("English Command", styles["th"]), Paragraph("Hindi / Hinglish Equivalent", styles["th"]), Paragraph("Exact Action Performed", styles["th"])],
        [Paragraph("<b>Set volume to 50</b>", styles["cell"]), Paragraph("Volume 50 percent kardo", styles["cell"]), Paragraph("Sets master Windows audio volume to 50%", styles["cell"])],
        [Paragraph("<b>Mute sound</b>", styles["cell"]), Paragraph("Awaaz band karo / Mute karo", styles["cell"]), Paragraph("Toggles system audio mute", styles["cell"])],
        [Paragraph("<b>Volume up / down</b>", styles["cell"]), Paragraph("Awaaz badha do / Kam karo", styles["cell"]), Paragraph("Increments / decrements volume by 10%", styles["cell"])],
        [Paragraph("<b>Stop talking</b>", styles["cell"]), Paragraph("Chup ho jao / Stop speaking", styles["cell"]), Paragraph("Instantly aborts audio playback mid-sentence", styles["cell"])],
    ]
    t_audio = Table(audio_data, colWidths=[160, 160, 220])
    t_audio.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#312E81")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor("#F8FAFC"), colors.white]),
    ]))
    story.append(t_audio)
    story.append(Spacer(1, 6))

    # Table 2: Application Navigation
    story.append(Paragraph("2. Native Application & File Navigation", styles["h1"]))
    app_data = [
        [Paragraph("Command Pattern", styles["th"]), Paragraph("Target Type", styles["th"]), Paragraph("Execution Path", styles["th"])],
        [Paragraph("<b>Open Chrome / Notepad</b>", styles["cell"]), Paragraph("Installed Desktop App", styles["cell"]), Paragraph("Deterministic fast-path launcher (&lt;1ms, no CMD flash)", styles["cell"])],
        [Paragraph("<b>Open YouTube / Gmail</b>", styles["cell"]), Paragraph("Web Application", styles["cell"]), Paragraph("Direct URL browser dispatch", styles["cell"])],
        [Paragraph("<b>Find the file invoice.pdf</b>", styles["cell"]), Paragraph("Filesystem Storage", styles["cell"]), Paragraph("Deep scans storage and highlights file in Windows Explorer", styles["cell"])],
        [Paragraph("<b>Stop Jarvis / Shutdown</b>", styles["cell"]), Paragraph("Server Process", styles["cell"]), Paragraph("Gracefully terminates server and background worker threads", styles["cell"])],
    ]
    t_app = Table(app_data, colWidths=[170, 140, 230])
    t_app.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1E293B")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor("#F8FAFC"), colors.white]),
    ]))
    story.append(t_app)
    story.append(Spacer(1, 6))

    # Table 3: Vision & Screen Automation
    story.append(Paragraph("3. Vision-Driven On-Screen UI Automation (Gemini Cloud Vision)", styles["h1"]))
    vision_data = [
        [Paragraph("Spoken Command", styles["th"]), Paragraph("Automation Mechanism", styles["th"]), Paragraph("Resulting Action", styles["th"])],
        [Paragraph("<b>What is on my screen?</b>", styles["cell"]), Paragraph("Desktop Screenshot + OCR", styles["cell"]), Paragraph("Reads open windows and describes UI state", styles["cell"])],
        [Paragraph("<b>Choose this account</b>", styles["cell"]), Paragraph("Visual Coordinate Targeting", styles["cell"]), Paragraph("Locates profile avatar and clicks exact screen coordinates", styles["cell"])],
        [Paragraph("<b>Click on my profile</b>", styles["cell"]), Paragraph("UI Element Clicker", styles["cell"]), Paragraph("Clicks active account icon or login button", styles["cell"])],
        [Paragraph("<b>Select the second user</b>", styles["cell"]), Paragraph("Spatial OCR Detection", styles["cell"]), Paragraph("Identifies user entry in list and triggers mouse click", styles["cell"])],
        [Paragraph("<b>Tap login button</b>", styles["cell"]), Paragraph("UI Automation Control", styles["cell"]), Paragraph("Submits authentication form", styles["cell"])],
    ]
    t_vis = Table(vision_data, colWidths=[170, 150, 220])
    t_vis.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#4338CA")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor("#F8FAFC"), colors.white]),
    ]))
    story.append(t_vis)
    story.append(Spacer(1, 6))

    # Table 4: Browser Typing & Web Search De-Confliction
    story.append(Paragraph("4. Typing into Search Bars vs. Live Web Research", styles["h1"]))
    type_data = [
        [Paragraph("Command Example", styles["th"]), Paragraph("Intent Type", styles["th"]), Paragraph("How Jarvis Handles It", styles["th"])],
        [Paragraph("<b>Type python in search</b>", styles["cell"]), Paragraph("On-Screen Typing", styles["cell"]), Paragraph("Presses Ctrl+L to focus omnibox, types 'python', presses Enter (NO DuckDuckGo)", styles["cell"])],
        [Paragraph("<b>Write hello in search bar</b>", styles["cell"]), Paragraph("Active Input Typing", styles["cell"]), Paragraph("Enters text into currently focused input box", styles["cell"])],
        [Paragraph("<b>Search price of bitcoin</b>", styles["cell"]), Paragraph("Live Research", styles["cell"]), Paragraph("Performs DuckDuckGo web search and synthesizes current market prices", styles["cell"])],
        [Paragraph("<b>What is today's weather?</b>", styles["cell"]), Paragraph("Live Information", styles["cell"]), Paragraph("Searches real-time meteorology data for user location", styles["cell"])],
    ]
    t_type = Table(type_data, colWidths=[170, 130, 240])
    t_type.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0F172A")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor("#F8FAFC"), colors.white]),
    ]))
    story.append(t_type)
    story.append(Spacer(1, 6))

    # Table 5: Dynamic Profile Vault & Visual Form Autofill
    story.append(Paragraph("5. Dynamic Profile Vault & Visual Form Autofill", styles["h1"]))
    profile_data = [
        [Paragraph("Spoken Command", styles["th"]), Paragraph("Target Action", styles["th"]), Paragraph("Execution & Self-Healing Path", styles["th"])],
        [Paragraph("<b>Fill the form with my info</b>", styles["cell"]), Paragraph("Visual Form Autofill", styles["cell"]), Paragraph("Detects First/Last Name, Email, Phone, Company and types with closed-loop verification", styles["cell"])],
        [Paragraph("<b>Fill form with name Alex and email a@b.com</b>", styles["cell"]), Paragraph("Explicit Parameter Override", styles["cell"]), Paragraph("Prioritizes spoken prompt parameters over stored profile vault defaults", styles["cell"])],
        [Paragraph("<b>Click the gemini textbox</b>", styles["cell"]), Paragraph("In-Page Coordinate Click", styles["cell"]), Paragraph("Locates web prompt/chat box via screen coordinates (NO Ctrl+L omnibox hijacking)", styles["cell"])],
        [Paragraph("<b>Fill first name and last name</b>", styles["cell"]), Paragraph("Split-Field Form Filling", styles["cell"]), Paragraph("Populates discrete First Name and Last Name inputs across web application forms", styles["cell"])],
        [Paragraph("<b>Setup profile / Update my profile</b>", styles["cell"]), Paragraph("Interactive Profile Vault", styles["cell"]), Paragraph("Launches topmost dark-mode configuration modal and synchronizes .env & runtime memory", styles["cell"])],
    ]
    t_prof = Table(profile_data, colWidths=[175, 135, 230])
    t_prof.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#0D9488")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor("#F8FAFC"), colors.white]),
    ]))
    story.append(t_prof)
    story.append(Spacer(1, 6))

    # Table 6: Hardware & System Macros
    story.append(Paragraph("6. Instant Hardware & System Keyboard Macros", styles["h1"]))
    macro_data = [
        [Paragraph("Spoken Macro", styles["th"]), Paragraph("Key Shortcut", styles["th"]), Paragraph("Purpose", styles["th"])],
        [Paragraph("<b>Take a screenshot / Screenshot</b>", styles["cell"]), Paragraph("Win + Shift + S", styles["cell"]), Paragraph("Opens Windows snipping tool", styles["cell"])],
        [Paragraph("<b>Lock computer</b>", styles["cell"]), Paragraph("Win + L", styles["cell"]), Paragraph("Instantly locks desktop workstation", styles["cell"])],
        [Paragraph("<b>Task Manager</b>", styles["cell"]), Paragraph("Ctrl + Shift + Esc", styles["cell"]), Paragraph("Inspects active Windows processes and performance", styles["cell"])],
        [Paragraph("<b>Show desktop</b>", styles["cell"]), Paragraph("Win + D", styles["cell"]), Paragraph("Minimizes all windows to reveal desktop", styles["cell"])],
        [Paragraph("<b>Copy / Paste clipboard</b>", styles["cell"]), Paragraph("Ctrl + C / Ctrl + V", styles["cell"]), Paragraph("Cross-device mobile-to-PC clipboard transfer", styles["cell"])],
    ]
    t_macro = Table(macro_data, colWidths=[190, 120, 230])
    t_macro.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#334155")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor("#F8FAFC"), colors.white]),
    ]))
    story.append(t_macro)

    doc.build(story, canvasmaker=NumberedCanvas)


def main():
    print("Generating updated Jarvis documentation PDFs...")

    # Build files for Desktop
    build_project_overview(os.path.join(DESKTOP_DIR, "Jarvis_Project_Overview.pdf"))
    print("  [SUCCESS] Created Desktop/Jarvis_Project_Overview.pdf")
    
    build_installation_guide(os.path.join(DESKTOP_DIR, "Jarvis_Installation_Guide.pdf"))
    print("  [SUCCESS] Created Desktop/Jarvis_Installation_Guide.pdf")

    build_commands_cheat_sheet(os.path.join(DESKTOP_DIR, "Jarvis_Commands_Cheat_Sheet.pdf"))
    print("  [SUCCESS] Created Desktop/Jarvis_Commands_Cheat_Sheet.pdf")

    # Build files for Downloads/Jarvis_v1.0
    build_project_overview(os.path.join(JARVIS_V1_DIR, "Jarvis_Project_Overview.pdf"))
    print("  [SUCCESS] Created Downloads/Jarvis_v1.0/Jarvis_Project_Overview.pdf")

    build_installation_guide(os.path.join(JARVIS_V1_DIR, "Jarvis_Installation_Guide.pdf"))
    print("  [SUCCESS] Created Downloads/Jarvis_v1.0/Jarvis_Installation_Guide.pdf")

    build_commands_cheat_sheet(os.path.join(JARVIS_V1_DIR, "Jarvis_Commands_Cheat_Sheet.pdf"))
    print("  [SUCCESS] Created Downloads/Jarvis_v1.0/Jarvis_Commands_Cheat_Sheet.pdf")

    print("\nAll 3 documentation PDFs updated successfully in both Desktop and Downloads/Jarvis_v1.0!")

if __name__ == "__main__":
    main()
