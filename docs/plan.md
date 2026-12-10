# Plan, owners and timeline

**Due Fri Dec 18, 11:59 pm ET. Internal target: submit by Fri 6 pm.**

## Workstreams and owners (proposal; swap freely, then update the GitHub assignees)

| Workstream | Owner | Folders | Report section(s) |
|---|---|---|---|
| Lead, AI brief generation, integration, submission | **Leo** | `pipeline/brief/`, `pipeline/run_morning.py`, `report/` assembly | 2. It works · 7. Limits & next steps · Who did what |
| Data: fetchers, snapshots, event detection, costs | **Carl** | `pipeline/fetch/`, `pipeline/detect/`, `data/`, `costs/` | 4. What it costs |
| Guardrails: verifier checks, defenses, autonomy | **Charles** | `pipeline/verify/`, `safety/` | 5. How much should it do on its own? |
| Testing: answer key, planted traps, test runner, before/after | **Anna** | `tests/`, `data/snapshots/*/planted/` (with Carl) | 3. Is it any good? |
| Product: reader research, profiles, app, market scan, video | **Lodes** | `profiles/`, `app/`, `docs/research/`, `video/` | 1. User & job · 6. Beyond the user |

Everyone: runs the build end to end on their own laptop and writes their own reflection (not in the repo).

## Timeline (milestones on GitHub)

| Milestone | Date | Must be true |
|---|---|---|
| **M1 Foundations** | Fri Dec 11 | Repo cloned + env working for all; sector/readers/mornings locked; snapshot #1 fetched and committed |
| **M2 Answer key frozen** | Sat Dec 12 | Planted traps in snapshot; answer key + ≥20 cases committed **before any test run**; prompt v1 + verifier v0 |
| **M3 End-to-end** | Sun Dec 13 | `run_morning` produces verified briefs for both readers; app shows them |
| **M4 Tested & measured** | Tue Dec 15 | Test runner results table; one change measured before/after; token costs + cost model; defense demo working |
| **M5 Report & video** | Thu Dec 17 | All report sections drafted with evidence; real-analyst feedback; video recorded; everyone ran the build |
| **M6 Submitted** | Fri Dec 18 | PDF report + video + zip (no keys) uploaded on Canvas |

## Critical path

`lock decisions (#1)` → `snapshot #1 (Carl)` → `answer key (Anna)` → `first end-to-end run (Leo)` →
`test runner results (Anna)` → `costs (Carl)` + `defense demo (Charles)` → `report + video (all)`.

Anything not on this path waits until it's done.

## Daily sync

10-minute check-in each evening (or async in the group chat): what I merged, what's next, what blocks me.
