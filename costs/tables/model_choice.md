# Model choice: pass rate vs cost (same snapshot)

Source: `costs/logs/runs.jsonl` (27 real run(s)); prices `costs/pricing.yaml` (checked 2026-12-14).

| Model | Real runs | List price per brief | Test run | PASS / (PASS + FAIL) | Pass rate | Cost per correct answer |
|---|---|---|---|---|---|---|
| claude-opus-5-5 | 17 | $0.4652 | [2026-12-18_1634_model_opus_openrouter.json](../../tests/results/2026-12-18_1634_model_opus_openrouter.json) | 12 / 20 | 60% | $0.1714 |
| claude-sonnet-5-5 | 5 | $0.2422 | [2026-12-18_1634_model_sonnet_openrouter.json](../../tests/results/2026-12-18_1634_model_sonnet_openrouter.json) | 8 / 20 | 40% | $0.1514 |
| claude-haiku-5-5 | 5 | $0.0136 | [2026-12-18_1634_model_haiku_openrouter.json](../../tests/results/2026-12-18_1634_model_haiku_openrouter.json) | 6 / 20 | 30% | $0.0114 |

Pass rate = PASS / (PASS + FAIL), the latest test run that ran the pipeline on that model alone. Compare models only on runs with the same cases and prompt version (shown in each results file).
