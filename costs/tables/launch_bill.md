# Monthly bill for the launch plan

API = cost per brief (PENDING, claude-opus-5-5) × briefs. Source: `costs/logs/runs.jsonl` (0 real run(s)); prices `costs/pricing.yaml` (checked 2026-12-14).

| Plan | Briefs/month | API | Data | Hosting | Total |
|---|---|---|---|---|---|
| Class launch | 44 | PENDING | $0.00 (free tiers: Alpha Vantage, EDGAR, FRED) | $0.00 (Streamlit Community Cloud, free) | PENDING |
| Firm, 10,000 briefs/month | 10,000 | PENDING | $49.99 (Alpha Vantage cheapest premium plan; EDGAR, FRED free) | not priced (firm's own server, not priced) | PENDING |

Class launch: 2 readers (Maya, Daniel) x 22 mornings; hosting free on Streamlit Community Cloud (report/02, launch plan).

PENDING: no real run is logged yet. Needs `python -m pipeline.run_morning --date <day> --profile all` (#12), which appends to `costs/logs/runs.jsonl`.
