# Model choice: pass rate vs cost (same snapshot)

Source: `costs/logs/runs.jsonl` (0 real run(s)); prices `costs/pricing.yaml` (checked 2026-12-14).

| Model | Real runs | List price per brief | Test cases passed | Pass rate | Cost per correct answer |
|---|---|---|---|---|---|
| claude-opus-5-5 | 0 | PENDING | PENDING | PENDING | PENDING |
| claude-sonnet-5-5 | 0 | PENDING | PENDING | PENDING | PENDING |
| claude-haiku-5-5 | 0 | PENDING | PENDING | PENDING | PENDING |

PENDING until the same snapshot is run and scored on each model through the OpenRouter backend (`--backend openrouter --model <model>`), with the model recorded in the test results CSV.
