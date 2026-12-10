"""Call Claude and return (text, usage). Owner: Leo.

Backends:
  claude_code (default): `claude -p --output-format json`, run from an EMPTY temp directory so the
      repo's CLAUDE.md (instructions for developers) is NOT loaded into the product prompt, and with
      web/file tools disabled so the model only sees the snapshot we pass in.
  openrouter (decision D7): OpenRouter chat-completions API with OPENROUTER_API_KEY (Leo's key, shared privately).
      Used for clean token counts and the Opus / Sonnet / Haiku comparison. No tools are sent, so no browsing.

STATUS: v0, untested. Verify the CLI flags with `claude --help` and the model slugs on openrouter.ai/models on first run.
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
    if backend == "openrouter":
        return _call_openrouter(system_prompt, user_prompt, model)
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


def _call_openrouter(system_prompt: str, user_prompt: str, model: str) -> tuple[str, dict]:
    import requests
    from pipeline import config

    if not config.OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY missing in .env (ask Leo; never commit it)")
    slug = model if "/" in model else config.OPENROUTER_MODEL_PREFIX + model   # e.g. anthropic/<model>; check the site
    t0 = time.time()
    r = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {config.OPENROUTER_API_KEY}"},
        json={"model": slug, "max_tokens": 16000, "usage": {"include": True},
              "messages": [{"role": "system", "content": system_prompt},
                           {"role": "user", "content": user_prompt}]},
        timeout=600,
    )
    r.raise_for_status()
    out = r.json()
    usage = out.get("usage", {}) or {}
    details = usage.get("prompt_tokens_details") or {}
    return out["choices"][0]["message"]["content"], {
        "input_tokens": usage.get("prompt_tokens", 0),
        "output_tokens": usage.get("completion_tokens", 0),
        "cache_read_tokens": details.get("cached_tokens", 0),
        "cache_write_tokens": 0,
        "cost_usd": usage.get("cost"),          # OpenRouter's billed cost, if returned
        "duration_s": round(time.time() - t0, 2),
    }
