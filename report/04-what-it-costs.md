# 4. What it costs

> Owner: Karl. Filled 2026-12-18 (Lourdes, with Claude Code) from the real snapshot runs (#28) and the baseline/
> after test evaluations (#14/#15), via `python -m costs.cost_model`. Every number below is read from
> `costs/tables/` (27 real logged runs, `costs/logs/runs.jsonl`); none is typed in by hand. Model comparison added
> Dec 18 (Leo, OpenRouter runs).

**Today.** An analyst spends 30-45 minutes each morning on the scan Morning Brief targets (confirmed by Leo,
2026-12-17), at a loaded $120/hour (D12): **$60-90/morning**, **$1,320-1,980/month** over 22 mornings, plus a
terminal seat of ~**$2,500/month**: **$3,820-4,480 per analyst per month** ([vs today](../costs/tables/vs_today.md)).
Morning Brief doesn't replace the terminal; it targets those minutes.

**One brief.** A brief costs **$0.47** on average with Claude Opus 5.5 (D8), over 17 real runs: **60,335**
input/**9,578** output tokens mean on v1, **58,077**/**10,074** on v2 ([tokens](../costs/tables/tokens_per_brief.md),
[cost per brief](../costs/tables/cost_per_brief.md)), at Anthropic's list rates ($4/$20 per million input/output,
[pricing.yaml](../costs/pricing.yaml)). Claude Code's own subscription estimate runs higher ($0.667 vs. $0.489
mean on v1) — it bills the login's own context overhead, not just our prompt. Each correct test answer costs
**$0.16** on both versions ([cost per correct answer](../costs/tables/cost_per_correct_answer.md)).

**Break-even.** A minute of analyst time is worth $2. The brief pays for its API cost if it saves just **0.23
minutes** (about 14 seconds) a morning; actual time saved isn't measured.

**At scale.** 100 briefs/month: **$46.52**; 10,000 (≈455 analysts): **$4,652.36**
([scale](../costs/tables/scale.md)), list prices.

**Model choice.** Same 22 cases, prompt v2, via OpenRouter: **Opus 60%** of scored cases at $0.41 a brief,
**Sonnet 40%** at $0.24, **Haiku 30%** at $0.014 ([model choice](../costs/tables/model_choice.md)). Haiku is 30× cheaper
but often hit the 16,000-token output cap; Opus stays the default (D8). The same Opus + v2 scored 75% via Claude
Code: one run per model is indicative only.

**Data.** Free for class use: Alpha Vantage's free tier, EDGAR, FRED. A firm running daily needs Alpha Vantage's
cheapest premium plan, $49.99/month ([data costs](../costs/tables/data_costs.md)).

**Launch bill.** Class launch, 44 briefs/month: **$20.47** in API, $0 data, $0 hosting (GitHub Pages, §2). A firm
at 10,000 briefs/month: **$4,652.36** in API plus $49.99 data, plus its own server, not priced
([launch bill](../costs/tables/launch_bill.md)).

**Honestly:** `claude_code_list_price_estimate` is Claude Code's own estimate from a subscription login, not an
itemized bill; the list-price re-pricing from raw tokens is the apples-to-apples figure used above. Both
exclude human review time for `needs_review` items.
