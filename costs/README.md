# costs/ — what it costs

**Owner:** Karl. **Feeds:** report §4 (10 pts). **Issue:** #16.

## Rules
- **Token counts come from real runs** (`costs/logs/runs.jsonl`, written automatically by `run_morning`),
  counted from the text actually sent and received, never estimated.
- Prices live in [pricing.yaml](pricing.yaml), each with its source page and the date it was read (`checked_on`).
  Re-check before the final report.
- A number with no data behind it is printed as **PENDING**, with the run that would fill it. It is never guessed.

## How to run
```bash
python -m costs.cost_model            # reads logs + test results, (re)writes costs/tables/
python -m costs.cost_model --check    # prints the tables, writes nothing
python -m unittest costs.test_cost_model -v   # offline tests (made-up logs in temp folders)
```
Re-run `python -m costs.cost_model` after every real run or scored test run, and commit `costs/tables/`
with the run outputs.

How each number is made:
- **Tokens per brief**: input = uncached input + cache reads + cache writes (Contract 5); output as logged.
  Mean (min–max) per backend, model and prompt version.
- **Cost per brief**: each run's tokens × `pricing.yaml`, so both backends compare like for like. Cache writes are
  priced as 5-minute writes (`default_cache_write_ttl`) because the log doesn't record the duration; a run with
  `cache_ttl: "1h"` is priced at the 1-hour rate. Haiku 5.5 runs whose prompt is over 100,000 tokens use its
  long-prompt prices. The cost each run logged (`cost_usd`, with `cost_source`) is shown next to it, and runs more
  than 5 % apart are counted.
- **Cost per correct answer**: cost of the model runs a scored test run made ÷ cases that PASS, read from
  `tests/results/*.json` (written by `tests/run_tests.py`). The JSON lists each model run once; the per-case cost
  column in the CSV is **not** summed, because several cases share one run. Runs are re-priced at list price when
  their `run_log.json` files are saved next to the results; otherwise the logged cost is used and labelled.
  Pass rate = PASS / (PASS + FAIL), as in the runner.
- **100 / 10,000 briefs a month**: cost per brief (default model, D8) × volume. List prices, no batch discount.
- **vs today**: D12 (signed): 45 min × $120/h × 22 mornings + terminal seat. Break-even = cost per brief ÷ $2 a minute.
- **Model choice**: per model, cost per brief from the run logs, and the pass rate of the latest results file that
  ran the pipeline on that model alone (re-scores of saved runs and mixed-model files are skipped). The model is
  read from the runs themselves (OpenRouter slugs like `anthropic/claude-sonnet-5.5` are normalized).
- **Launch bill**: class plan (44 briefs/month, free data and hosting) and a firm at 10,000 briefs/month
  (API + cheapest Alpha Vantage premium plan; hosting not priced).

## What the section must show (status 2026-12-17)
- [ ] Tokens in/out per brief (mean, min, max over real runs), per backend and model — **code done, waiting for real runs (#12)**
- [ ] **Cost per use** (one brief) and **cost per correct answer** (total cost ÷ passed test cases) — **code done, waiting for runs and scored tests (#14 runner is merged; needs its baseline run)**
- [ ] Cost at **100** and **10,000** briefs/month — **code done, waiting for real runs**
- [x] **vs today:** D12 — $90 of analyst time a morning, $1,980 + $2,500 terminal = $4,480 per analyst a month (`tables/vs_today.md`)
- [ ] **Model choice and why**: same snapshot on `claude-opus-5-5`, `claude-sonnet-5-5`, `claude-haiku-5-5` via OpenRouter; pass rate vs cost — **code done, waiting for the three runs and their scores**
- [x] Data costs: Alpha Vantage free vs premium tier, EDGAR free, FRED free (`tables/data_costs.md`)
- [ ] Launch-plan monthly bill (hosting + API + data) — **data and hosting filled; API part waiting for real runs**

## Layout
```
pricing.yaml          $/1M tokens per model (with source + date), data plans, D12, volumes
logs/runs.jsonl       one line per real run (Contract 5), appended by run_morning
cost_model.py         reads logs + pricing + tests/results → tables/
test_cost_model.py    offline tests
tables/               generated: *.md for the report, summary.json with every number
```
