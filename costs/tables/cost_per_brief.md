# Cost per brief

Source: `costs/logs/runs.jsonl` (27 real run(s)); prices `costs/pricing.yaml` (checked 2026-12-14).

| Backend | Model | Runs | List price per brief, mean (min–max) | Logged cost, mean | Logged as | Runs >5 % from list |
|---|---|---|---|---|---|---|
| claude_code | claude-opus-5-5 | 7 | $0.4886 ($0.2220–$0.8026) | $0.6668 | claude_code_list_price_estimate | 7 |
| claude_code | claude-opus-5-5 | 5 | $0.4863 ($0.2297–$0.8006) | $0.6570 | claude_code_list_price_estimate | 5 |
| openrouter | claude-haiku-5-5 | 5 | $0.0136 ($0.0107–$0.0179) | $0.0136 | openrouter_billed | 0 |
| openrouter | claude-opus-5-5 | 5 | $0.4114 ($0.2390–$0.6201) | $0.4114 | openrouter_billed | 0 |
| openrouter | claude-sonnet-5-5 | 5 | $0.2422 ($0.1282–$0.3577) | $0.2422 | openrouter_billed | 0 |

List price = the run's tokens × `pricing.yaml`. Assumption: cache writes are priced as 5m writes (the log doesn't record the duration). `claude_code_list_price_estimate` is Claude Code's own estimate on a subscription login, not a bill; `openrouter_billed` is what OpenRouter charged.
