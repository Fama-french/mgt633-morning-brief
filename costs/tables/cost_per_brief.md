# Cost per brief

Source: `costs/logs/runs.jsonl` (0 real run(s)); prices `costs/pricing.yaml` (checked 2026-12-14).

| Backend | Model | Runs | List price per brief, mean (min–max) | Logged cost, mean | Logged as | Runs >5 % from list |
|---|---|---|---|---|---|---|
| – | – | 0 | PENDING | PENDING | – | – |

PENDING: no real run is logged yet. Needs `python -m pipeline.run_morning --date <day> --profile all` (#12), which appends to `costs/logs/runs.jsonl`.

List price = the run's tokens × `pricing.yaml`. Assumption: cache writes are priced as 5m writes (the log doesn't record the duration). `claude_code_list_price_estimate` is Claude Code's own estimate on a subscription login, not a bill; `openrouter_billed` is what OpenRouter charged.
