# Cost per brief

Source: `costs/logs/runs.jsonl` (12 real run(s)); prices `costs/pricing.yaml` (checked 2026-12-14).

| Backend | Model | Runs | List price per brief, mean (min–max) | Logged cost, mean | Logged as | Runs >5 % from list |
|---|---|---|---|---|---|---|
| claude_code | claude-opus-5-5 | 7 | $0.4886 ($0.2220–$0.8026) | $0.6668 | claude_code_list_price_estimate | 7 |
| claude_code | claude-opus-5-5 | 5 | $0.4863 ($0.2297–$0.8006) | $0.6570 | claude_code_list_price_estimate | 5 |

List price = the run's tokens × `pricing.yaml`. Assumption: cache writes are priced as 5m writes (the log doesn't record the duration). `claude_code_list_price_estimate` is Claude Code's own estimate on a subscription login, not a bill; `openrouter_billed` is what OpenRouter charged.
