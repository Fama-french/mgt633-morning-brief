# Cost per correct answer

Source: scored test runs, `tests/results/*.json` (written by `tests/run_tests.py`).

| Test run | Model | Prompt | Cases | PASS | FAIL | Not scored | Model runs | Cost of the runs | Cost basis | Cost per correct answer |
|---|---|---|---|---|---|---|---|---|---|---|
| [baseline](../../tests/results/2026-12-18_1452_baseline.json) | claude-opus-5-5 | v1 | 22 | 14 | 6 | 2 | 5 | $2.2932 | list price | $0.1638 |
| [after](../../tests/results/2026-12-18_1459_after.json) | claude-opus-5-5 | v2 | 22 | 15 | 5 | 2 | 5 | $2.4314 | list price | $0.1621 |
| [model_haiku_openrouter](../../tests/results/2026-12-18_1634_model_haiku_openrouter.json) | claude-haiku-5-5 | v2 | 22 | 6 | 14 | 2 | 5 | $0.0681 | list price | $0.0114 |
| [model_opus_openrouter](../../tests/results/2026-12-18_1634_model_opus_openrouter.json) | claude-opus-5-5 | v2 | 22 | 12 | 8 | 2 | 5 | $2.0571 | list price | $0.1714 |
| [model_sonnet_openrouter](../../tests/results/2026-12-18_1634_model_sonnet_openrouter.json) | claude-sonnet-5-5 | v2 | 22 | 8 | 12 | 2 | 5 | $1.2111 | list price | $0.1514 |

Cost per correct answer = cost of the model runs the test run made (each run counted once) ÷ cases that PASS. Not scored = N/A, NO KEY, PENDING or ERROR. The per-case cost column in the results CSV is not added up: several cases share one run.
