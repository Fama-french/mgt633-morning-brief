# pipeline/ — the build

`python -m pipeline.run_morning --date 2026-12-10 --profile all`

| Module | Owner | Does | Contract |
|---|---|---|---|
| `fetch/` | Carl | Download from Alpha Vantage / EDGAR / FRED, cache, write snapshot + `sources.jsonl` | Contract 1 |
| `detect/` | Carl | Price-decline events, adjusted for splits & dividends, vs benchmark ETF | Contract 2 |
| `brief/` | Leo | Build per-reader context, call Claude, parse JSON brief | Contract 3 |
| `verify/` | Charles | Numbers / sources / timeline / advice / injection checks, route to published or needs_review | Contract 4 |
| `run_morning.py` | Leo | Orchestrates 1–6 and writes `runs/` + the run log | Contract 5 |
| `schemas.py` | Leo | Shared dataclasses for all contracts (change only via "Contract change" PR) | all |

Contracts: [docs/architecture.md](../docs/architecture.md).

## AI backends (`brief/llm.py`)

| Backend | How | Needs | Use for |
|---|---|---|---|
| `claude_code` (**default**) | Runs `claude -p --output-format json` as a subprocess with **web tools disabled**; reads token usage from the JSON | Claude Code installed + logged in with your Yale account | Everyone running the build; the demo |
| `api` (optional) | Anthropic Python SDK, `claude-opus-5-5` by default | `ANTHROPIC_API_KEY` in `.env` (own cost; set a spend limit) | Clean token counts for the cost section; model comparison |

Note for the cost section: Claude Code adds its own system prompt, so its token counts are higher than a
bare API call. Report which backend each number comes from.

## Done when
- [ ] Runs offline on a snapshot for both profiles and writes `runs/<date>/<profile>/{brief,verified,run_log}.json`
- [ ] Every module has a small test or a `--check` mode
- [ ] A teammate who has never touched the code runs it from the root README alone
