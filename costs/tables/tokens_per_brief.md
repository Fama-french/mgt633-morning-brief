# Tokens per brief

Source: `costs/logs/runs.jsonl` (12 real run(s)); prices `costs/pricing.yaml` (checked 2026-12-14).

| Backend | Model | Prompt | Runs | Readers | Input tokens, mean (min–max) | Output tokens, mean (min–max) |
|---|---|---|---|---|---|---|
| claude_code | claude-opus-5-5 | v1 | 7 | daniel_cre_credit, maya_oil_gas | 60,335 (27,687–99,309) | 9,578 (4,499–15,627) |
| claude_code | claude-opus-5-5 | v2 | 5 | daniel_cre_credit, maya_oil_gas | 58,077 (27,800–99,418) | 10,074 (4,882–15,526) |

Input = uncached input + cache reads + cache writes (Contract 5).
