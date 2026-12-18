# Model choice: pass rate vs cost (same snapshot)

Source: `costs/logs/runs.jsonl` (12 real run(s)); prices `costs/pricing.yaml` (checked 2026-12-14).

| Model | Real runs | List price per brief | Test run | PASS / (PASS + FAIL) | Pass rate | Cost per correct answer |
|---|---|---|---|---|---|---|
| claude-opus-5-5 | 12 | $0.4877 | [2026-12-18_1459_after.json](../../tests/results/2026-12-18_1459_after.json) | 15 / 20 | 75% | $0.1621 |
| claude-sonnet-5-5 | 0 | PENDING | PENDING | PENDING | PENDING | PENDING |
| claude-haiku-5-5 | 0 | PENDING | PENDING | PENDING | PENDING | PENDING |

PENDING until the same snapshot is run and scored on each model through the OpenRouter backend (`python -m tests.run_tests --label <model> --backend openrouter --model <model>`).

Pass rate = PASS / (PASS + FAIL), the latest test run that ran the pipeline on that model alone. Compare models only on runs with the same cases and prompt version (shown in each results file).
