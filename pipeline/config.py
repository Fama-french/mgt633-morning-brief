"""Paths and settings. Secrets come only from .env (never hard-code them)."""
from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # python-dotenv not installed yet
    pass

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOTS = ROOT / "data" / "snapshots"
PROFILES = ROOT / "profiles"
RUNS = ROOT / "runs"
COST_LOGS = ROOT / "costs" / "logs"
PROMPTS = ROOT / "pipeline" / "brief" / "prompts"

ALPHA_VANTAGE_API_KEY = os.getenv("ALPHA_VANTAGE_API_KEY", "")
FRED_API_KEY = os.getenv("FRED_API_KEY", "")
EDGAR_USER_AGENT = os.getenv("EDGAR_USER_AGENT", "")      # "Name contact@example.com", required by SEC

DEFAULT_BACKEND = os.getenv("BRIEF_BACKEND", "claude_code")  # claude_code | openrouter
CLAUDE_BIN = os.getenv("CLAUDE_BIN", "")                     # optional full path to claude(.exe) if not on PATH
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL_PREFIX = os.getenv("OPENROUTER_MODEL_PREFIX", "anthropic/")
DEFAULT_MODEL = os.getenv("BRIEF_MODEL", "claude-opus-5-5")
PROMPT_VERSION = os.getenv("BRIEF_PROMPT_VERSION", "v1")
