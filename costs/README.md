# costs/ — what it costs

**Owner:** Karl. **Feeds:** report §4 (10 pts).

## Rules
- **Token counts come from real runs** (`costs/logs/runs.jsonl`, written automatically by `run_morning`),
  counted from the text actually sent and received, never estimated.
- Prices live in [pricing.yaml](pricing.yaml). Cite the date they were checked.

## What the section must show
- [ ] Tokens in/out per brief (mean, min, max over real runs), per backend and model
- [ ] **Cost per use** (one brief) and **cost per correct answer** (total cost ÷ passed test cases)
- [ ] Cost at **100** and **10,000** briefs/month (e.g., 10,000 = ~450 analysts × 22 mornings)
- [ ] **vs today:** analyst minutes per morning scan × loaded hourly cost (cite source/assumption), and terminal costs
- [ ] **Model choice and why**: run the same snapshot on `claude-opus-5-5`, `claude-sonnet-5-5`, `claude-haiku-5-5`; compare pass rate vs cost
- [ ] Data costs: Alpha Vantage free vs premium tier, EDGAR free, FRED free
- [ ] Launch-plan monthly bill (hosting + API + data)

## Layout
```
pricing.yaml          per-model $/1M tokens
logs/runs.jsonl       one line per real run (Contract 5)
cost_model.py         reads logs + test results → tables for the report
tables/               generated tables (markdown/CSV) used in the report
```
