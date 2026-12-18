# 4. What it costs

> Owner: Karl. Filled 2026-12-18 (Lourdes, with Claude Code) from the real snapshot runs (#28) and the baseline/
> after test evaluations (#14/#15), via `python -m costs.cost_model`. Every number below is read from
> `costs/tables/` (12 real logged runs total, `costs/logs/runs.jsonl`); none is typed in by hand. One item (model
> choice) stays PENDING — see the note at the end.

**Today.** An analyst spends 45 minutes each morning on the scan Morning Brief replaces, at a loaded cost of
$120 an hour (team decision D12). That is **$90 a morning** and **$1,980 a month** over 22 mornings, on top of a
terminal seat of about **$2,500 a month**: **$4,480 per analyst per month**
([vs today](../costs/tables/vs_today.md)). The analyst's manual workflow actually takes **30 to 45 minutes** a
morning (confirmed by Leo, 2026-12-17); at 30 minutes, labor is **$1,320 a month** and the total **$3,820**.
Morning Brief does not replace the terminal; it targets those minutes.

**One brief.** A brief costs **$0.49** on average with Claude Opus 5.5 (D8), over 12 real runs (7 on v1, 5 on v2):
**60,335** input / **9,578** output tokens mean on v1; **58,077** / **10,074** on v2
([tokens](../costs/tables/tokens_per_brief.md), [cost per brief](../costs/tables/cost_per_brief.md)). Priced at
Anthropic's list rates read 2026-12-14: $4/$20 per million input/output tokens
([pricing.yaml](../costs/pricing.yaml)). Claude Code's own subscription estimate runs higher than list price
($0.667 vs. $0.489 mean on v1) — it bills the login's own context overhead, not just our prompt. Each correct
test answer costs **$0.16** on both versions ([cost per correct answer](../costs/tables/cost_per_correct_answer.md)).

**Break-even.** A minute of analyst time is worth $2. The brief pays for its API cost if it saves just **0.24
minutes** (about 15 seconds) a morning — a very low bar. We haven't measured the actual time saved directly; the
closest evidence is the interviewed analyst's own 30-45 minute estimate (`docs/research/analyst-interviews.md`,
#19), against which even a partial saving clears break-even easily.

**At scale.** 100 briefs/month: **$48.77**; 10,000 (≈455 analysts): **$4,876.61**
([scale](../costs/tables/scale.md)), list prices, no batch discount.

**Model choice.** Sonnet 5.5 costs half of Opus per token ($2/$10 per million), Haiku 1/40th ($0.10/$0.50). We
couldn't measure their pass rates on this snapshot — that needs the OpenRouter backend and Leo's private key
(D7), not available here, and we weren't authorized to buy a new one
([model choice](../costs/tables/model_choice.md) — **PENDING**). **Leo:** `python -m tests.run_tests --label
sonnet --backend openrouter --model claude-sonnet-5-5` (and haiku), then re-run `python -m costs.cost_model`.

**Data.** Free for class use: Alpha Vantage's free tier, EDGAR, FRED. A firm running daily needs Alpha Vantage's
cheapest premium plan, $49.99/month ([data costs](../costs/tables/data_costs.md)).

**Launch bill.** Class launch, 44 briefs/month: **$21.46** in API, $0 data, $0 hosting (not deployed, §2). A firm
at 10,000 briefs/month: **$4,876.61** in API plus $49.99 data, plus its own server, not priced
([launch bill](../costs/tables/launch_bill.md)).

**Honestly:** `claude_code_list_price_estimate` is Claude Code's own estimate from a subscription login, not an
itemized bill — we have no invoice to check it against. The list-price re-pricing from raw tokens is the
apples-to-apples figure used above; the logged estimate appears only as a cross-check in `cost_per_brief.md`.
Both exclude human review time for `needs_review` items, which §5 and the launch plan still need to price in.
