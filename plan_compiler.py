"""
plan_compiler.py — TaskFlow-inspired Strict JSON Plan Compiler for Jarvis AI OS

Goals:
  - Protects against misheard / malvoiced STT commands before anything touches the OS.
  - Compiles simple and chained commands locally in <1 ms (0 API tokens).
  - Supports Damerau-Levenshtein fuzzy app matching (transpositions like 'opn notpad').
  - Forces mode='Staging' (ask first) on any SystemAdmin / destructive action.
  - Maps cleanly onto ExecutionBridge lanes ('Sequential' -> exclusive, 'Concurrent' -> parallel).
"""
from datetime import datetime, timezone
import re
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

ExecutionMode = Literal["Staging", "Autopilot"]
StepExecutionType = Literal["Sequential", "Concurrent"]
RiskTier = Literal["UserApp", "Browser", "SystemAdmin"]

_CHAIN_SPLIT_RE = re.compile(r"\s+(?:and then|then)\s+|\s*&&\s*|\s*;\s*", re.IGNORECASE)

_ADMIN_KEYWORDS = (
    "delete", "remove", "rm ", "format", "shutdown", "restart", "reboot",
    "hibernate", "uninstall", "kill ", "terminate", "reg ", "registry",
    "diskpart", "powershell", "cmd ", "terminal", "execute ", "run command",
    "edit file", "write file", "modify file", "create file", "patch ",
)

_BROWSER_KEYWORDS = ("youtube", "google", "gmail", "github", "browser", "search ", "http://", "https://", "website")
_NOISE_ONLY_RE = re.compile(r"^[\W_]+$")


class StepLifecycle(BaseModel):
    teardown: str = "kill_job_tree"
    max_ram_mb: int = Field(default=512, ge=64, le=8192)
    timeout_sec: int = Field(default=90, ge=5, le=600)
    warm_lease_sec: int = Field(default=0, ge=0, le=3600)


class TaskStep(BaseModel):
    step_id: str
    bridge: Literal["win32_app", "win32_ui", "shell_sandbox", "cloud_brain", "agy_coding", "native_audio", "native_macro"]
    target: str
    execution: StepExecutionType = "Sequential"
    risk_tier: RiskTier = "UserApp"
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    requires_confirmation: bool = False
    depends_on: list[str] = Field(default_factory=list)
    do: list[str] = Field(default_factory=list)
    dont: list[str] = Field(default_factory=list)
    lifecycle: StepLifecycle = Field(default_factory=StepLifecycle)

    @field_validator("target")
    @classmethod
    def target_not_empty(cls, v: str) -> str:
        s = (v or "").strip()
        if not s:
            raise ValueError("TaskStep.target cannot be empty")
        return s


class TaskPlan(BaseModel):
    plan_id: str
    task: str
    mode: ExecutionMode = "Staging"
    global_ram_floor_mb: int = Field(default=1024, ge=256, le=16384)
    max_concurrent_gui: int = Field(default=1, ge=1, le=2)
    max_concurrent_headless: int = Field(default=2, ge=1, le=4)
    steps: list[TaskStep] = Field(default_factory=list)
    rejected: bool = False
    rejection_reason: Optional[str] = None


def damerau_levenshtein(a: str, b: str) -> int:
    """Optimal String Alignment Damerau-Levenshtein distance (catches adjacent swaps)."""
    s1 = (a or "").lower()
    s2 = (b or "").lower()
    len1, len2 = len(s1), len(s2)
    if len1 == 0:
        return len2
    if len2 == 0:
        return len1
    if abs(len1 - len2) > max(len1, len2):
        return max(len1, len2)

    d = [[0] * (len2 + 1) for _ in range(len1 + 1)]
    for i in range(len1 + 1):
        d[i][0] = i
    for j in range(len2 + 1):
        d[0][j] = j

    for i in range(1, len1 + 1):
        for j in range(1, len2 + 1):
            cost = 0 if s1[i - 1] == s2[j - 1] else 1
            d[i][j] = min(
                d[i - 1][j] + 1,        # deletion
                d[i][j - 1] + 1,        # insertion
                d[i - 1][j - 1] + cost, # substitution
            )
            if i > 1 and j > 1 and s1[i - 1] == s2[j - 2] and s1[i - 2] == s2[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)  # transposition
    return d[len1][len2]


def fuzzy_match(query: str, candidates: list[str], min_similarity: float = 0.55) -> tuple[Optional[str], float]:
    """Return (best_match, similarity_0_to_1) using Damerau-Levenshtein."""
    q = (query or "").strip().lower()
    if not q or not candidates:
        return None, 0.0

    best_name: Optional[str] = None
    best_score = 0.0
    for cand in candidates:
        c = cand.lower()
        if c == q:
            return cand, 1.0
        # Substring bonus for short clean queries (e.g. "chrome" in "google chrome")
        if len(q) >= 3 and q in c:
            score = max(0.75, len(q) / len(c))
        else:
            dist = damerau_levenshtein(q, c)
            max_len = max(len(q), len(c))
            score = 1.0 - (dist / max_len) if max_len else 0.0
        if score > best_score:
            best_score = score
            best_name = cand

    if best_score >= min_similarity:
        return best_name, round(best_score, 3)
    return None, round(best_score, 3)


def _split_clauses(prompt: str) -> list[str]:
    parts = [p.strip() for p in _CHAIN_SPLIT_RE.split(prompt.strip()) if p.strip()]
    return parts[:12]  # Hard cap prevents runaway prompt chains


def _classify_risk(text: str) -> RiskTier:
    low = text.lower()
    if any(k in low for k in _ADMIN_KEYWORDS):
        return "SystemAdmin"
    if any(k in low for k in _BROWSER_KEYWORDS):
        return "Browser"
    return "UserApp"


def _is_malvoiced_noise(text: str) -> Optional[str]:
    s = (text or "").strip()
    if not s:
        return "Empty command."
    if _NOISE_ONLY_RE.match(s):
        return "Command contains only punctuation/symbols (likely STT noise)."
    if len(s) == 1 and s.isalpha():
        return "Single character command rejected (likely STT noise)."
    return None


def _compile_clause(step_id: str, clause: str, depends_on: list[str], known_apps: list[str]) -> TaskStep:
    low = clause.lower().strip()
    risk = _classify_risk(low)

    # 1. Volume control
    if "volume" in low:
        m = re.search(r"-?\d+", low)
        if m:
            vol = max(0, min(100, int(m.group())))
            return TaskStep(
                step_id=step_id,
                bridge="native_audio",
                target=f"volume:{vol}",
                execution="Sequential",
                risk_tier="UserApp",
                confidence=1.0,
                depends_on=depends_on,
                do=[f"Set system master volume to {vol}%"],
            )

    # 2. Coding offload -> Antigravity CLI
    if low.startswith(("/code ", "code:", "coding:", "agy:")) or any(
        k in low for k in ("write a python", "python script", "fix this bug", "refactor ", "unit test")
    ):
        return TaskStep(
            step_id=step_id,
            bridge="agy_coding",
            target=clause.strip(),
            execution="Sequential",
            risk_tier="SystemAdmin",
            confidence=0.95,
            requires_confirmation=True,
            depends_on=depends_on,
            do=["Delegate coding task to Antigravity CLI (0 API tokens)"],
            dont=["Do not run destructive commands without approval"],
        )

    # 3. Open / Launch app (handles typos like 'opn notpad', 'launc chorme')
    first_word = low.split(None, 1)[0] if low else ""
    open_dist = min(damerau_levenshtein(first_word, "open"), damerau_levenshtein(first_word, "launch"))
    if (first_word in ("open", "launch") or (len(first_word) >= 3 and open_dist <= 1)) and len(low.split()) >= 2:
        raw_app = low.split(None, 1)[1].strip()
        raw_app = re.sub(r"[^a-zA-Z0-9 ._-]", "", raw_app).strip()
        if raw_app:
            matched, score = fuzzy_match(raw_app, known_apps, min_similarity=0.55)
            target = matched if matched else raw_app
            needs_confirm = matched is None or score < 0.80
            return TaskStep(
                step_id=step_id,
                bridge="win32_app",
                target=target,
                execution="Sequential",
                risk_tier="Browser" if target.lower() in _BROWSER_KEYWORDS else "UserApp",
                confidence=score if matched else 0.35,
                requires_confirmation=needs_confirm,
                depends_on=depends_on,
                do=[f"Launch '{target}'"],
                dont=["Do not launch unverified executable if user cancels"],
            )

    # 4. Type / Click UI interaction
    if low.startswith(("type ", "write ", "enter ", "click ", "tap ", "press ")):
        return TaskStep(
            step_id=step_id,
            bridge="win32_ui",
            target=clause.strip(),
            execution="Sequential",
            risk_tier=risk,
            confidence=0.85,
            requires_confirmation=(risk == "SystemAdmin"),
            depends_on=depends_on,
            do=[f"UI action: {clause.strip()}"],
        )

    # 5. Screenshot / macro
    if any(k in low for k in ("screenshot", "snipping tool", "lock pc", "go to desktop")):
        return TaskStep(
            step_id=step_id,
            bridge="native_macro",
            target=clause.strip(),
            execution="Sequential",
            risk_tier="UserApp",
            confidence=0.95,
            depends_on=depends_on,
            do=[f"Execute macro: {clause.strip()}"],
        )

    # 6. Admin / shell command -> always requires Staging confirmation
    if risk == "SystemAdmin":
        return TaskStep(
            step_id=step_id,
            bridge="shell_sandbox",
            target=clause.strip(),
            execution="Sequential",
            risk_tier="SystemAdmin",
            confidence=0.75,
            requires_confirmation=True,
            depends_on=depends_on,
            do=[f"Request approval before running: {clause.strip()[:80]}"],
            dont=["Never auto-execute SystemAdmin steps"],
        )

    # 7. Default read-only / conversational query -> opt-in parallel cloud_brain
    return TaskStep(
        step_id=step_id,
        bridge="cloud_brain",
        target=clause.strip(),
        execution="Concurrent",
        risk_tier="Browser" if risk == "Browser" else "UserApp",
        confidence=0.9,
        depends_on=depends_on,
        do=[f"Answer via cloud router: {clause.strip()[:80]}"],
    )


def compile_plan(
    prompt: str,
    mode: ExecutionMode = "Staging",
    known_apps: Optional[list[str]] = None,
    global_ram_floor_mb: int = 1024,
) -> TaskPlan:
    """Compile a user/voice prompt into a validated, risk-checked TaskPlan JSON object."""
    plan_id = f"jp_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S_%f')[:-3]}"
    noise_err = _is_malvoiced_noise(prompt)
    if noise_err:
        return TaskPlan(
            plan_id=plan_id,
            task=(prompt or "").strip(),
            mode="Staging",
            global_ram_floor_mb=max(256, global_ram_floor_mb),
            steps=[],
            rejected=True,
            rejection_reason=noise_err,
        )

    # Hard cap prompt length to prevent runaway parsing on garbled transcripts
    clean_prompt = prompt.strip()[:4000]
    if known_apps is None:
        try:
            from commands_db import WEB_APPS, WIN_APPS
            known_apps = sorted(set(list(WEB_APPS.keys()) + list(WIN_APPS.keys())))
        except Exception:
            known_apps = []

    clauses = _split_clauses(clean_prompt)
    steps: list[TaskStep] = []
    for idx, clause in enumerate(clauses):
        step_id = f"step_{idx + 1:02d}"
        deps = [f"step_{idx:02d}"] if idx > 0 else []
        steps.append(_compile_clause(step_id, clause, deps, known_apps))

    # Enforce Staging mode whenever ANY step is SystemAdmin or low-confidence
    enforced_mode: ExecutionMode = mode
    if any(s.risk_tier == "SystemAdmin" or s.requires_confirmation for s in steps):
        enforced_mode = "Staging"

    return TaskPlan(
        plan_id=plan_id,
        task=clean_prompt,
        mode=enforced_mode,
        global_ram_floor_mb=max(256, global_ram_floor_mb),
        steps=steps,
    )
