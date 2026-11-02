"""
logger_service.py — Jarvis Activity & Audit Logging System
Records all user commands, routing decisions, tool executions, security gates,
and system lifecycle events into a persistent rotating log file.
"""
import os
import sys
import time
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime

def _get_log_dir():
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    log_dir = os.path.join(base, "logs")
    os.makedirs(log_dir, exist_ok=True)
    return log_dir

LOG_FILE = os.path.join(_get_log_dir(), "jarvis_activity.log")

# Configure Dedicated Rotating Logger
_logger = logging.getLogger("JarvisActivity")
_logger.setLevel(logging.INFO)
_logger.propagate = False  # Don't duplicate to uvicorn/root logger

if not _logger.handlers:
    # 5 MB max per file, keep up to 3 archive files (.1, .2, .3)
    file_handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8"
    )
    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] [%(category)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    file_handler.setFormatter(formatter)
    _logger.addHandler(file_handler)

def log_activity(category: str, message: str, level: str = "INFO"):
    """Core function to record an activity entry in jarvis_activity.log."""
    lvl = getattr(logging, level.upper(), logging.INFO)
    extra = {"category": category.upper()}
    _logger.log(lvl, message, extra=extra)

def log_command(command: str, client_ip: str = "local", has_image: bool = False):
    """Log an incoming user command."""
    img_note = " [Image Attached]" if has_image else ""
    log_activity(
        "USER_COMMAND",
        f"IP: {client_ip} | Command: \"{command}\"{img_note}"
    )

def log_routing(command: str, action: str, target: str = None):
    """Log the routing decision made by nlp_router."""
    target_str = f" | Target: {target}" if target else ""
    log_activity(
        "ROUTING",
        f"Action: {action}{target_str} (from cmd: \"{command}\")"
    )

def log_tool_execution(tool_name: str, args: dict = None, success: bool = True, details: str = ""):
    """Log tool call execution and outcome."""
    status = "SUCCESS" if success else "FAILED"
    args_str = f" | Args: {args}" if args else ""
    details_str = f" | Details: {details}" if details else ""
    log_activity(
        "TOOL_EXEC",
        f"Tool: {tool_name} [{status}]{args_str}{details_str}"
    )

def log_security(event: str, details: str, blocked: bool = False):
    """Log security and HITL approval events."""
    level = "WARNING" if blocked else "INFO"
    tag = "SECURITY_BLOCKED" if blocked else "SECURITY_GATE"
    log_activity(
        tag,
        f"Event: {event} | Details: {details}",
        level=level
    )

def log_response(command: str, response: str, duration_ms: float = None):
    """Log final response delivered to the user."""
    perf_str = f" | Latency: {duration_ms:.1f}ms" if duration_ms is not None else ""
    # Truncate response in log if extraordinarily long to keep logs concise
    snippet = response[:300] + ("..." if len(response) > 300 else "")
    log_activity(
        "RESPONSE",
        f"Output: \"{snippet}\"{perf_str}"
    )

def get_recent_logs(max_lines: int = 50) -> list[str]:
    """Retrieve the most recent log entries for diagnostics."""
    if not os.path.exists(LOG_FILE):
        return []
    try:
        with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
            return [line.strip() for line in lines[-max_lines:]]
    except Exception as e:
        return [f"Error reading log file: {e}"]
