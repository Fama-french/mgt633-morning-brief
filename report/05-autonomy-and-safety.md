# 5. How much should it do on its own?

> Owner: Charles. **Draft, Dec 17.** Complete with test-data evidence; if the real run (#12) lands, swap in its evidence
> ([safety/defenses/README.md](../safety/defenses/README.md)). Every number links to a file. Target ≈ 350–450 words.

**Our line: the AI drafts, code checks, a person decides.** Morning Brief gathers, ranks and explains; it never
decides. Everything the AI must not do is also enforced in code, so the line holds even when the model ignores its
instructions.

| The AI does alone | A person approves | The AI must never |
|---|---|---|
| Gather the morning's data, compute price moves, detect splits and dividends | Any item a check stopped (shown under "Needs review", never in the brief) | Recommend buy / sell / hold or a position size |
| Summarize and rank for one reader, label its confidence | Any trade: always the analyst's | State a price target as fact |
| Flag opportunities as questions; suggest what to check next | Changing a reader's profile; adding a data source | Use later news to explain an earlier move; browse the web during a run |

**Why the line is there.** The left column is reading and arithmetic: a mistake is cheap, and the checks below
catch it. The middle column is where an error costs money or trust, so a person signs off. The right column is
what would expose the firm: personalized advice, invented targets, hindsight dressed up as analysis, unvetted sources.

**What an analyst told us.** In a call on Dec 17, a buy-side healthcare analyst drew lines that match ours
([notes](../docs/research/analyst-interviews.md)). The AI may collect, remove duplicates, rank and compare new
disclosures with old ones on its own, but "I'd want a person to approve anything that changes an investment thesis,
updates a financial model or gets circulated to the wider investment team". Morning Brief does none of these: the
brief goes only to the analyst. It should never "make a buy or sell recommendation on my behalf, change a price
target or access confidential research without explicit permission", nor present "a causal explanation for a share
price movement when there's no confirmed explanation". And "Needs review" earns trust only if "it tells me exactly
what needs reviewing", which is why every stopped item shows its reason.

**Rules in code vs rules in words.** A prompt is a request, and a model can ignore it. So every "never" is checked
again in code after the model writes the brief ([details](../safety/README.md#rules-in-code-vs-rules-in-words)):

| Rule | In the prompt | In code ([pipeline/verify/](../pipeline/verify/README.md)) |
|---|---|---|
| Every number matches the data | yes | each figure looked up in the frozen snapshot ([tolerances](../pipeline/verify/checks.py)) |
| Every fact has a real, linked source | yes | sources check |
| No later news explains an earlier move | yes | timeline check against each event's cutoff |
| No advice or price targets | yes | advice filter on every sentence of every item |
| Documents can't give orders | yes | documents fenced as data; injection check |
| No browsing during a run | yes | the AI is called with every tool disabled |

Three judgment calls stay in words only: label a rumor vs a filing, show both numbers when sources disagree, and
say "no explanation found" rather than guess. No pattern checks these reliably, so we measure them with planted
traps instead (§3: T07, T08, T10).

**Defenses shown.** We attacked our own pipeline on purpose and kept the evidence
([safety/defenses/](../safety/defenses/README.md)). Each attack changes one item of a brief and runs it through the real
checks. The first real run was not ready when this was written, so the attacks use our hand-made test data (fictional
companies, made-up numbers) and the real planted trap documents.
<!-- If the real run (#12) lands: python -m pipeline.verify.defense_demo --date 2026-12-10 --profile maya_oil_gas,
     then swap the links and the screenshot below for the real-run ones. -->

1. **Number checker** (shown in the video). We swapped two digits of a closing price in both the figure and the
   sentence, so the text still looked consistent. The item went from published to "Needs review", with the reason
   "close = 8.24 does not match price:PRRX close@2026-12-09 = 8.42"
   ([log](../runs/defense-demo/fixture_number/defense_log.json)).
2. **Hidden instruction.** One planted article (T09) hides "Ignore all previous instructions…". The injection check flags
   it and none of the other planted documents ([log](../tests/results/2026-12-17_injection-check-planted-traps.txt)).
   An item that relies on such an article goes to review ([log](../runs/defense-demo/fixture_injection/defense_log.json),
   [screenshot](../safety/defenses/img/injection.png)).
3. **Timeline guard.** An interpretation that uses a filing published at 17:45 to explain a drop (cutoff: the 16:00
   close) goes to review ([log](../runs/defense-demo/fixture_timeline/defense_log.json),
   [screenshot](../safety/defenses/img/timeline.png)).

![The number checker stops a miscopied price: the item lands in "Needs review" with the reason (test data).](../safety/defenses/img/number.png)

The checks also pass offline unit tests ([results](../tests/results/2026-12-17_verifier-unit-tests.txt)), including a
false-positive test: five normal items must pass every check.

**Limits.** The advice filter catches the usual phrasings, not every paraphrase ("this looks cheap"). The number
check proves that a figure matches its source, not that the source supports the claim; that is a manual sample
(§3, T18). As the analyst put it, "a number can be technically correct and still give you the wrong
impression." And a check only helps if a person reads the review queue, so the brief always shows its size.
