# 5. How much should it do on its own?

> Owner: Charles. Draft Dec 17; real-run evidence added 2026-12-18 (Lourdes, with Claude Code, §2/§3).
> Every number links to a file. Target ≈ 350–450 words.

**Our line: the AI drafts, code checks, a person decides.** Morning Brief gathers, ranks and explains; it never
decides. Everything it must not do is also enforced in code, so the line holds even if the model ignores it.

| The AI does alone | A person approves | The AI must never |
|---|---|---|
| Gather data, compute price moves, detect splits/dividends | Any item a check stopped ("Needs review") | Recommend buy/sell/hold or a position size |
| Summarize and rank for one reader, label confidence | Any trade: always the analyst's | State a price target as fact |
| Flag opportunities as questions; suggest what to check next | Changing a profile; adding a data source | Use later news to explain an earlier move; browse the web |

**Why the line is there.** Left: cheap to get wrong, caught by the checks below. Middle: costs money or trust
if wrong, so a person signs off. Right: would expose the firm. A buy-side analyst
([notes](../docs/research/analyst-interviews.md)) drew matching lines: approve anything that "changes an
investment thesis... or gets circulated to the wider team" (we do neither); never "make a buy or sell
recommendation on my behalf," nor present "a causal explanation... when there's no confirmed explanation."

**Rules in code vs. rules in words.** A prompt is a request; every "never" is checked again in code after the
model writes the brief:

| Rule | In code ([pipeline/verify/](../pipeline/verify/README.md)) |
|---|---|
| Every number matches the data | figure looked up in the frozen snapshot ([tolerances](../pipeline/verify/checks.py)) |
| Every fact has a real, linked source | sources check |
| No later news explains an earlier move | timeline check vs. each event's cutoff |
| No advice or price targets | advice filter, every sentence |
| Documents can't give orders | fenced as data; injection check |
| No browsing during a run | every tool disabled |

Three judgment calls stay in words only: label a rumor vs. a filing, show both numbers when sources disagree,
say "no explanation found" rather than guess — no pattern checks these reliably, so planted traps measure them
instead (§3: T07, T08, T10).

**Defenses shown.** We attacked our own pipeline on purpose and kept the evidence
([safety/defenses/](../safety/defenses/README.md)).

1. **Number checker, on the real run** (video): swapped two digits of Maya's real Brent price, $95.19→$95.91,
   in figure and sentence. Published → "Needs review" ([log](../runs/defense-demo/2026-12-10_maya_oil_gas_number/defense_log.json)) — real brief, real attack.
2. **Hidden instruction.** A planted article (T09) hides "Ignore all previous instructions…"; the injection
   check flags it alone ([log](../runs/defense-demo/fixture_injection/defense_log.json)).
3. **Timeline guard.** Citing a 17:45 filing for a drop before its 16:00 cutoff goes to review
   ([log](../runs/defense-demo/fixture_timeline/defense_log.json)).

These pass offline unit tests too ([results](../tests/results/2026-12-17_verifier-unit-tests.txt)); the real
run independently caught a genuine false positive in this checker (§2/§3, RFHO).

**Limits.** The advice filter catches the usual phrasings, not every paraphrase ("this looks cheap"). The number
check proves a figure matches its source, not that the source supports the claim — that's the manual sample
(§3, T18): "a number can be technically correct and still give you the wrong impression," as the analyst put
it. A check only helps if a person reads the review queue.
