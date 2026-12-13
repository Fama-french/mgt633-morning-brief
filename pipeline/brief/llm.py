"""Call Claude and return (text, usage). Owner: Leo.

Backends:
  claude_code (default): `claude -p --output-format json` on your own Claude Code login. Verified against
      `claude --help` of Claude Code 2.1.341 (2026-12-10). See CLAUDE_CODE_FLAGS for what each flag does.
      Runs from an EMPTY temp directory so the repo's CLAUDE.md (instructions for developers) is not loaded.
  openrouter (decision D7): OpenRouter chat-completions API with OPENROUTER_API_KEY (Leo's key, shared privately).
      Used for clean token counts and the Opus / Sonnet / Haiku comparison. No tools are sent, so no browsing.
      Model names are mapped to OpenRouter slugs by openrouter_slug() (claude-opus-5-5 -> anthropic/claude-opus-5.5).

Known limit of the claude_code backend (measured 2026-12-10, say it in the cost section): Claude Code still adds
its own context that we cannot switch off on a subscription login: an Agent SDK preamble, an environment section
and the account email. That is ~1,000 input tokens per call on top of our prompt. Only `--bare` with an API key
removes it; the openrouter backend has none of it.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

CLAUDE_CODE_FLAGS = [
    "--tools", "",                       # no built-in tools at all: no web, no files, no shell
    "--strict-mcp-config",               # no MCP servers (we pass no --mcp-config), so no connector tools either
    "--safe-mode",                       # no CLAUDE.md, skills, plugins, hooks, custom agents
    "--setting-sources", "project",      # skip the user's ~/.claude settings (the empty temp dir has no project settings)
    "--disable-slash-commands",
    "--no-session-persistence",          # don't save product runs as Claude Code sessions
]


def call_claude(system_prompt: str, user_prompt: str, model: str, backend: str = "claude_code") -> tuple[str, dict]:
    if backend == "claude_code":
        return _call_claude_code(system_prompt, user_prompt, model)
    if backend == "openrouter":
        return _call_openrouter(system_prompt, user_prompt, model)
    raise ValueError(backend)


def find_claude_bin() -> str:
    """CLAUDE_BIN in .env wins; otherwise `claude` on PATH."""
    from pipeline import config

    if config.CLAUDE_BIN:
        if not Path(config.CLAUDE_BIN).exists():
            raise RuntimeError(f"CLAUDE_BIN in .env points to a file that does not exist: {config.CLAUDE_BIN}")
        return config.CLAUDE_BIN
    found = shutil.which("claude")
    if not found:
        raise RuntimeError("The `claude` command was not found. Install Claude Code and log in, or set CLAUDE_BIN "
                           "in .env to the full path of claude.exe (see pipeline/README.md).")
    return found


def _call_claude_code(system_prompt: str, user_prompt: str, model: str) -> tuple[str, dict]:
    t0 = time.time()
    # Two separate temp dirs: the model runs in an empty one; the system prompt file lives in the other.
    # The system prompt goes in a file, not an argument, so newlines and quotes survive on Windows.
    with tempfile.TemporaryDirectory() as empty_dir, tempfile.TemporaryDirectory() as prompt_dir:
        sys_file = Path(prompt_dir) / "system_prompt.md"
        sys_file.write_text(system_prompt, encoding="utf-8")
        cmd = [find_claude_bin(), "-p", "--output-format", "json", "--model", model,
               "--system-prompt-file", str(sys_file), *CLAUDE_CODE_FLAGS]
        # Without this, Claude Code also makes a small side call to Haiku (~1,200-2,800 tokens, measured 2026-12-10)
        # that would muddy the per-brief token counts.
        env = {**os.environ, "NO_COLOR": "1", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}
        proc = subprocess.run(cmd, input=user_prompt, capture_output=True, text=True,
                              encoding="utf-8", cwd=empty_dir, env=env, timeout=900)
    duration = round(time.time() - t0, 2)
    try:
        out = json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"claude CLI failed (exit {proc.returncode}): {(proc.stderr or proc.stdout)[:2000]}")
    if proc.returncode != 0 or out.get("is_error"):
        raise RuntimeError(f"claude CLI returned an error ({out.get('subtype')}, "
                           f"api_error_status={out.get('api_error_status')}): {str(out.get('result'))[:2000]}")

    usage = out.get("usage") or {}
    model_usage = out.get("modelUsage") or {}
    return out.get("result", ""), {
        "input_tokens": usage.get("input_tokens", 0),             # uncached input only
        "output_tokens": usage.get("output_tokens", 0),
        "cache_read_tokens": usage.get("cache_read_input_tokens", 0),
        "cache_write_tokens": usage.get("cache_creation_input_tokens", 0),
        "cost_usd": out.get("total_cost_usd"),                    # Claude Code's own list-price estimate
        "cost_source": "claude_code_list_price_estimate",          # not a bill: runs on a subscription login
        "finish_reason": out.get("stop_reason"),
        "duration_s": duration,
        "num_turns": out.get("num_turns"),
        # Per-model breakdown straight from Claude Code. It proves no other model was called behind the scenes.
        "model_usage": {m: {k: v for k, v in u.items()
                            if k in ("inputTokens", "outputTokens", "cacheReadInputTokens",
                                     "cacheCreationInputTokens", "costUSD")}
                        for m, u in model_usage.items()},
    }


OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
_RETRY_STATUS = {429, 500, 502, 503, 504}


def openrouter_slug(model: str) -> str:
    """claude-opus-5-5 -> anthropic/claude-opus-5.5 (OpenRouter writes the version with a dot; checked on
    openrouter.ai/api/v1/models on 2026-12-10). A full slug containing "/" is passed through unchanged."""
    from pipeline import config

    slug = model if "/" in model else config.OPENROUTER_MODEL_PREFIX + re.sub(r"-(\d+)-(\d+)$", r"-\1.\2", model)
    # ":online" variants (and the "web" plugin) give the model web search. The product never browses.
    if ":online" in slug:
        raise ValueError(f"{slug}: web-search model variants are not allowed (no browsing during a brief run)")
    return slug


def _call_openrouter(system_prompt: str, user_prompt: str, model: str) -> tuple[str, dict]:
    import requests
    from pipeline import config

    if not config.OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY missing in .env (ask Leo; never commit it)")
    slug = openrouter_slug(model)
    body = {"model": slug, "max_tokens": 16000,      # no "tools" and no "plugins": the model only sees our prompt
            "messages": [{"role": "system", "content": system_prompt},
                         {"role": "user", "content": user_prompt}]}
    t0 = time.time()
    for attempt in range(3):
        r = requests.post(OPENROUTER_URL, json=body, timeout=900,
                          headers={"Authorization": f"Bearer {config.OPENROUTER_API_KEY}",
                                   "X-Title": "MGT633 Morning Brief"})
        if r.status_code not in _RETRY_STATUS or attempt == 2:
            break
        time.sleep(5 * (attempt + 1))
    duration = round(time.time() - t0, 2)
    if r.status_code != 200:
        # The error body never contains the key; the request headers are not printed.
        raise RuntimeError(f"OpenRouter returned HTTP {r.status_code} for {slug}: {r.text[:1000]}")
    out = r.json()
    if out.get("error"):
        raise RuntimeError(f"OpenRouter error for {slug}: {str(out['error'])[:1000]}")

    choice = out["choices"][0]
    usage = out.get("usage") or {}
    details = usage.get("prompt_tokens_details") or {}
    cache_read = details.get("cached_tokens") or 0
    cache_write = details.get("cache_write_tokens") or 0
    return choice["message"].get("content") or "", {
        # Same meaning as the claude_code backend: input_tokens is the UNCACHED part only.
        "input_tokens": (usage.get("prompt_tokens") or 0) - cache_read - cache_write,
        "output_tokens": usage.get("completion_tokens", 0),
        "cache_read_tokens": cache_read,
        "cache_write_tokens": cache_write,
        "cost_usd": usage.get("cost"),            # what OpenRouter actually billed
        "cost_source": "openrouter_billed",
        "duration_s": duration,
        "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens", 0),
        "finish_reason": choice.get("finish_reason"),
        "model_slug": out.get("model", slug),
        "provider": out.get("provider"),          # which host served it (Anthropic, AWS, Google...)
        "generation_id": out.get("id"),           # look-up key on openrouter.ai/activity, to double-check the cost
    }
