# Cost at scale

Default model claude-opus-5-5 (D8). Cost per brief = mean list price over its real runs: PENDING. Source: `costs/logs/runs.jsonl` (0 real run(s)); prices `costs/pricing.yaml` (checked 2026-12-14).

| Briefs per month | API cost per month |
|---|---|
| 100 | PENDING |
| 10,000 | PENDING |

10,000 briefs/month ≈ 455 analysts × 22 mornings. List prices, no batch discount or extra caching.

PENDING: no real run is logged yet. Needs `python -m pipeline.run_morning --date <day> --profile all` (#12), which appends to `costs/logs/runs.jsonl`.
