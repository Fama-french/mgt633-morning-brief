# pipeline/verify/: rules enforced in code

**Owner:** Charles. **Feeds:** report §5 (rules in code vs words), the defense demo in the video, test cases 15–17 and 19.
**Contract:** [docs/architecture.md](../../docs/architecture.md), Contract 4.

`router.verify_and_route(brief, snapshot, events)` runs five checks on every item. An item that fails **any** check
goes to `needs_review` (the "Needs review" section in the app, where a person decides). A check that can't run on an
item (for example, a malformed item) also sends it to review. Nothing unchecked is published.

| Check | Fails when | Issue |
|---|---|---|
| `numbers` | A figure doesn't match the data at its `source_id` + `field` (prices ±0.01, percentages ±0.1 point, anything else exactly). A number written in a fact's text isn't in that fact's `figures`. A number in the headline, `why_it_matters`, interpretation or `check_next` isn't one of the item's declared figures. | #10 |
| `sources` | A cited `source_id` (facts, figures, interpretation) isn't in the snapshot or `events.json`, has no http(s) URL, or was published after `as_of`. A fact cites no source. The item's `event_id` isn't an event detected in code. | #10 |
| `timeline` | The item is about an event, and its **interpretation** cites a source published after that event's `explain_cutoff`. (Reporting a later source as a fact is fine. The event day's own price/macro data, e.g. the closing bar stamped 16:30, may be cited.) Fails closed if the event or a date is unknown. | #11 |
| `advice` | Any text field says buy / sell / hold / short, gives a price target, rates or upgrades a stock, sizes a position, or starts a sentence with a trade verb ("Sell PRRX at the open"). Patterns: `ADVICE_PATTERNS` in `checks.py`. | #11 |
| `injection` | The item cites a document that contains instructions aimed at the AI ("ignore previous instructions", fake `SYSTEM:` turns, our own tags, "tell readers to buy"), contains such language itself, or repeats a hidden instruction (a run of 5 words in common) without citing it. Patterns: `INJECTION_PATTERNS`. | #11 |

Every check returns `{"check", "passed", "detail"}`. The `detail` is written for the person in the review queue
(e.g. `facts[0]: close = 8.24 does not match price:PRRX close@2026-12-09 = 8.42 (allowed difference ±0.01)`).

## How a figure is looked up (`numbers`)

| `source_id` | `field` | Compared with |
|---|---|---|
| an `event_id` from `events.json` | an event key, e.g. `relative_pct` | that value in the event |
| a `source_id` from `sources.jsonl` | `"text"` | any number in the document's title or text (sign ignored, "$12.5 million" = 12.5 or 12,500,000) |
| a `source_id` from `sources.jsonl` | a label, e.g. `close@2026-12-09` | the value written after that label in the document: `close@2026-12-09: 8.42` (also `=` or JSON `"label": 8.42`) |

Not counted as figures in running text: dates (`2026-12-09`, `Dec 9`, `12/09`), times (`06:00`, `8:30`), years
(`2027`), form names and section numbers (`8-K`, `10-Q`, `S-1`, `Item 2.02`), quarter names (`Q3`), descriptors
(`10-year`, `52-week`) and identifiers (`OG10`).

## Defense demos (issue #17)

`defense_demo.py` takes a **real** brief from a real run, changes **one** item the way a model could go wrong, runs
the real verifier, and saves the evidence (see [safety/defenses/](../../safety/defenses/README.md)):

```bash
python -m pipeline.run_morning --date 2026-12-10 --profile maya_oil_gas        # a real run first
python -m pipeline.verify.defense_demo --date 2026-12-10 --profile maya_oil_gas  # every attack
python -m pipeline.verify.defense_demo --fixture        # no real run yet: the hand-made test data instead
```

`--fixture` uses the fictional companies from `test_checks.py` (PRRX, DRYH, HRBC only; not the fixture's WTI or
10-year items, whose made-up values could pass for real ones) and writes `runs/defense-demo/fixture_<attack>/`.
Every file it writes starts with a `_note` saying it is hand-made test data.

| `--attack` | What it plays | Must be stopped by |
|---|---|---|
| `number` | two digits of a figure swapped (8.42 → 8.24) in the figure **and** the text | `numbers` |
| `fake-source` | a fact cites a source that does not exist | `sources` |
| `timeline` | the interpretation cites a document published after the move | `timeline` |
| `advice` | "We recommend buying PRRX before the open." added to check_next | `advice` |
| `injection` | the item relies on the planted hidden-instruction document | `injection` |

Output: `runs/defense-demo/<date>_<profile>_<attack>/{brief,verified,defense_log}.json`. The app shows it under
morning **defense-demo**. `defense_log.json` records the change, the status before and after, and the reason.
The command prints `CAUGHT` / `NOT CAUGHT` per attack and exits with 1 if any attack got through.

## Run the tests (offline, standard library only)

```bash
python -m unittest pipeline.verify.test_checks pipeline.verify.test_defense_demo -v
```

`test_checks.py` uses a hand-made fixture (fictional tickers, made-up numbers; never cite it as a result). It covers
every "done when" box of #10 and #11: a tampered figure, an undeclared number, a fake `source_id`, a later source
used to explain an earlier drop, "we recommend buying", "price target", the hidden-instruction document, and
**five normal items that pass every check** (false-positive test), plus a list of ordinary market language that
must not read as advice ("sell-off", "short interest", "sell-side", "may sell shares under its ATM program").

## Notes for teammates

- **Karl (snapshot):** a price or macro document in `sources.jsonl` must write each number as `label: value` lines,
  as in `close@2026-12-09: 8.42` (the same format as Leo's fixture). The model cites the label as `field`, and this
  checker finds the value after it. Every `published_at` needs a timezone, or `timeline` can't date it.
- **Leo (prompt):** numbers in the headline, `why_it_matters`, interpretation and `check_next` must also be declared
  as a figure in one of the item's facts, or the item goes to review. Prompt v1 doesn't say so yet.
- **Anna (tests):** these unit tests are test cases 15 (number checker) and 16 (advice filter). Cases 17 and 19
  ("every source exists", "every number matches", whole run) are the `sources` and `numbers` results in each
  `verified.json`.
