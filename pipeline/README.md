# pipeline/ — the build

`python -m pipeline.run_morning --date 2026-12-10 --profile all`

| Module | Owner | Does | Contract |
|---|---|---|---|
| `fetch/` | Karl | Download from Alpha Vantage / EDGAR / FRED, cache, write snapshot + `sources.jsonl` | Contract 1 |
| `detect/` | Karl | Price-decline events, adjusted for splits & dividends, vs benchmark ETF | Contract 2 |
| `brief/` | Leo | Build per-reader context, call Claude, parse JSON brief | Contract 3 |
| `verify/` | Charles | Numbers / sources / timeline / advice / injection checks, route to published or needs_review | Contract 4 |
| `run_morning.py` | Leo | Orchestrates 1–6 and writes `runs/` + the run log | Contract 5 |
| `schemas.py` | Leo | Shared dataclasses for all contracts (change only via "Contract change" PR) | all |

Contracts: [docs/architecture.md](../docs/architecture.md).

## AI backends (`brief/llm.py`)

| Backend | How | Needs | Use for |
|---|---|---|---|
| `claude_code` (**default**) | Runs `claude -p --output-format json` as a subprocess with **web tools disabled**; reads token usage from the JSON | Claude Code installed + logged in with your Yale account | Everyone running the build; the demo |
| `openrouter` | OpenRouter chat-completions API (Leo's key, decision D7) | `OPENROUTER_API_KEY` in `.env`. Leo shares it privately, **never in the repo, chat screenshots or video** | Clean token counts for the cost section; Opus vs Sonnet vs Haiku comparison |

**If `claude --version` fails in your terminal** (e.g. you only use Claude Code inside VS Code), put the full path
of the binary in `.env` as `CLAUDE_BIN=...`. In VS Code it is under
`%USERPROFILE%\.vscode\extensions\anthropic.claude-code-<version>-win32-x64\resources\native-binary\claude.exe`.

How the `claude_code` backend locks the model down (flags checked against `claude --help`, Claude Code 2.1.341):
`--tools ""` (no tools at all), `--strict-mcp-config` (no MCP connectors), `--safe-mode` (no CLAUDE.md, skills,
plugins, hooks), `--setting-sources project` from an empty temp dir (no personal settings), `--no-session-persistence`,
and `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` (otherwise Claude Code makes an extra small Haiku call).

Note for the cost section: Claude Code adds its own context (an Agent SDK preamble, an environment section and the
account email; about 1,000 input tokens, measured 2026-12-10), so its token counts are higher than a bare API call.
`input_tokens` in the run log is the uncached part only: total input = `input_tokens + cache_read_tokens + cache_write_tokens`.
Report which backend each number comes from. Cost at scale uses Anthropic list prices
(`costs/pricing.yaml`). On 2026-12-10 OpenRouter's per-token prices for Opus/Sonnet/Haiku 5.5 matched those list
prices (openrouter.ai/api/v1/models); re-check before the final report and say which one you used.

## OpenRouter backend

```bash
python -m pipeline.run_morning --date 2026-12-10 --profile all --backend openrouter --model claude-sonnet-5-5
```

- Needs `OPENROUTER_API_KEY=` in your `.env` (exactly that name). Leo shares the key privately.
- `--model` takes the same names as Claude Code (`claude-opus-5-5`, `claude-sonnet-5-5`, `claude-haiku-5-5`). They map
  to OpenRouter slugs, which use a dot: `anthropic/claude-opus-5.5` (checked on openrouter.ai/api/v1/models, 2026-12-10).
  A full slug containing `/` is passed through as is. Web-search variants (`:online`) are refused.
- No tools or plugins are sent, so the model only sees our prompt and no Claude Code context is added. These are the
  clean token counts for the cost section. `cost_usd` is what OpenRouter billed (`cost_source: openrouter_billed`).
- Retries twice on 429/5xx, then fails with the HTTP status and OpenRouter's error message. The key is never printed.

## Checking the brief step (`brief/check.py`)

```bash
python -m pipeline.brief.check          # offline, no AI call: context filtering, injection escaping, JSON/schema routing
python -m pipeline.brief.check --live   # + one real call on the fixture (fictional tickers); output goes to a temp folder
python -m pipeline.brief.check --live --backend openrouter --model claude-haiku-5-5   # same, via OpenRouter
```

The fixture in `brief/fixtures/mini/` is hand-made (fictional companies, made-up numbers). It exists so the brief
step can be tested before the real snapshot lands. Never cite it in the report.

## Done when
- [ ] Runs offline on a snapshot for both profiles and writes `runs/<date>/<profile>/{brief,verified,run_log}.json`
- [ ] Every module has a small test or a `--check` mode
- [ ] A teammate who has never touched the code runs it from the root README alone
