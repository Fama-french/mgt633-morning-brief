# Cost at scale

Default model claude-opus-5-5 (D8). Cost per brief = mean list price over its real runs: $0.4652. Source: `costs/logs/runs.jsonl` (27 real run(s)); prices `costs/pricing.yaml` (checked 2026-12-14).

| Briefs per month | API cost per month |
|---|---|
| 100 | $46.52 |
| 10,000 | $4,652.36 |

10,000 briefs/month ≈ 455 analysts × 22 mornings. List prices, no batch discount or extra caching.
