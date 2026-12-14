# Tokens per brief

Source: `costs/logs/runs.jsonl` (0 real run(s)); prices `costs/pricing.yaml` (checked 2026-12-14).

| Backend | Model | Prompt | Runs | Readers | Input tokens, mean (min–max) | Output tokens, mean (min–max) |
|---|---|---|---|---|---|---|
| – | – | – | 0 | – | PENDING | PENDING |

PENDING: no real run is logged yet. Needs `python -m pipeline.run_morning --date <day> --profile all` (#12), which appends to `costs/logs/runs.jsonl`.

Input = uncached input + cache reads + cache writes (Contract 5).

Log problems: runs.jsonl does not exist yet
