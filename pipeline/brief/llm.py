"""Call Claude and return (text, usage). Owner: Leo.

Backends:
  claude_code (default): `claude -p --output-format json`, run from an EMPTY temp directory so the
      repo's CLAUDE.md (instructions for developers) is NOT loaded into the product prompt, and with
      web/file tools disabled so the model only sees the snapshot we pass in.
  api (optional): Anthropic Python SDK with ANTHROPIC_API_KEY. TODO: implement with the /claude-api skill
      (structured output via output_config.format; model claude-opus-5-5).

STATUS: v0, untested. Verify the CLI flags with `claude --help` on first run.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
import time

DISALLOWED_TOOLS = ["WebSearch", "WebFetch", "Bash", "Read", "Write", "Edit", "Glob", "Grep"]


def call_claude(system_prompt: str, user_prompt: str, model: str, backend: str = "claude_code") -> tuple[str, dict]:
    if backend == "claude_code":
        return _call_claude_code(system_prompt, user_prompt, model)
    if backend == "api":
        raise NotImplementedError("TODO (Leo): API backend with the Anthropic SDK")
    raise ValueError(backend)


def _call_claude_code(system_prompt: str, user_prompt: str, model: str) -> tuple[str, dict]:
    cmd = [
        "claude", "-p",
        "--output-format", "json",
        "--model", model,
        "--system-prompt", system_prompt,
        "--max-turns", "1",
        "--disallowedTools", *DISALLOWED_TOOLS,
    ]
    t0 = time.time()
    with tempfile.TemporaryDirectory() as empty_dir:
        proc = subprocess.run(cmd, input=user_prompt, capture_output=True, text=True,
                              encoding="utf-8", cwd=empty_dir, timeout=600)
    if proc.returncode != 0:
        raise RuntimeError(f"claude CLI failed: {proc.stderr[:2000]}")
    out = json.loads(proc.stdout)
    usage = out.get("usage", {}) or {}
    return out.get("result", ""), {
        "input_tokens": usage.get("input_tokens", 0),
        "output_tokens": usage.get("output_tokens", 0),
        "cache_read_tokens": usage.get("cache_read_input_tokens", 0),
        "cache_write_tokens": usage.get("cache_creation_input_tokens", 0),
        "cost_usd": out.get("total_cost_usd"),
        "duration_s": round(time.time() - t0, 2),
    }
