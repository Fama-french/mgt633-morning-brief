"""Tests for the defense demos (issue #17). Offline, standard library only.

    python -m unittest pipeline.verify.test_defense_demo -v

Uses the hand-made fixture from test_checks.py (fictional tickers, made-up numbers). The REAL evidence comes from
running the demo on a real run (see safety/defenses/README.md), never from this fixture.
"""
from __future__ import annotations

import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from pipeline import config
from pipeline.verify import defense_demo as demo
from pipeline.verify.test_checks import AS_OF, EVENTS, NORMAL_ITEMS, SNAPSHOT


def brief():
    return {"profile_id": "fixture", "as_of": AS_OF, "items": copy.deepcopy(NORMAL_ITEMS),
            "left_out": [], "quiet_tickers": []}


class AttackTests(unittest.TestCase):
    def test_every_attack_is_caught_by_its_check(self):
        for attack, (_, expected, _) in demo.ATTACKS.items():
            with self.subTest(attack=attack):
                attacked, verified, log = demo.run_attack(brief(), SNAPSHOT, EVENTS, attack)
                self.assertEqual((log["status_before"], log["status_after"]), ("published", "needs_review"))
                self.assertIn(expected, {c["check"] for c in log["failed_checks_after"]})
                self.assertTrue(log["caught"])
                self.assertTrue(log["other_items_unchanged"])
                self.assertEqual(verified["summary"], {"published": 4, "needs_review": 1})
                self.assertIn("DEFENSE DEMO", attacked["_defense_demo"])

    def test_number_attack_swaps_two_digits_in_figure_and_text(self):
        attacked, _, log = demo.run_attack(brief(), SNAPSHOT, EVENTS, "number")
        self.assertEqual((log["change"]["before"], log["change"]["after"]), (8.42, 8.24))
        fact = attacked["items"][0]["facts"][0]
        self.assertIn("$8.24", fact["text"])
        self.assertEqual(fact["figures"][0]["value"], 8.24)
        # the text and the figure agree, so only the comparison with the data catches it:
        self.assertEqual([c["check"] for c in log["failed_checks_after"]], ["numbers"])
        self.assertIn("close = 8.24 does not match price:PRRX close@2026-12-09 = 8.42",
                      log["failed_checks_after"][0]["detail"])

    def test_swap_digits(self):
        self.assertEqual(demo._swap_digits("8.42"), "8.24")
        self.assertEqual(demo._swap_digits("11,500"), "11,050")
        self.assertEqual(demo._swap_digits("4.0"), "0.4")
        self.assertIsNone(demo._swap_digits("1.1"))

    def test_timeline_attack_uses_the_later_filing(self):
        _, _, log = demo.run_attack(brief(), SNAPSHOT, EVENTS, "timeline")
        self.assertEqual(log["change"]["added"], "edgar:prrx-8k")
        self.assertEqual([c["check"] for c in log["failed_checks_after"]], ["timeline"])

    def test_attack_that_cannot_be_played_says_why(self):
        snap = copy.deepcopy(SNAPSHOT)
        snap["sources"] = [s for s in snap["sources"] if s["source_id"] != "news:blsm-injection"]
        with self.assertRaisesRegex(demo.Skip, "no document with a hidden instruction"):
            demo.run_attack(brief(), snap, EVENTS, "injection")

    def test_the_real_brief_is_not_modified(self):
        b = brief()
        before = copy.deepcopy(b)
        for attack in demo.ATTACKS:
            demo.run_attack(b, SNAPSHOT, EVENTS, attack)
        self.assertEqual(b, before)


class CommandLineTests(unittest.TestCase):
    def test_writes_evidence_the_app_can_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runs, snaps = root / "runs", root / "snapshots"
            (runs / "2026-12-10" / "fixture").mkdir(parents=True)
            (runs / "2026-12-10" / "fixture" / "brief.json").write_text(json.dumps(brief()), encoding="utf-8")
            (runs / "2026-12-10" / "events.json").write_text(json.dumps(EVENTS), encoding="utf-8")
            (snaps / "2026-12-10").mkdir(parents=True)
            (snaps / "2026-12-10" / "manifest.json").write_text(json.dumps(SNAPSHOT["manifest"]), encoding="utf-8")
            (snaps / "2026-12-10" / "sources.jsonl").write_text(
                "\n".join(json.dumps(s) for s in SNAPSHOT["sources"]), encoding="utf-8")
            with mock.patch.object(config, "RUNS", runs), mock.patch.object(config, "SNAPSHOTS", snaps), \
                    redirect_stdout(io.StringIO()) as out:
                code = demo.main(["--date", "2026-12-10", "--profile", "fixture"])
            self.assertEqual(code, 0, out.getvalue())
            self.assertEqual(out.getvalue().count("CAUGHT"), len(demo.ATTACKS))
            folder = runs / "defense-demo" / "2026-12-10_fixture_number"
            verified = json.loads((folder / "verified.json").read_text(encoding="utf-8"))
            self.assertEqual(verified["items"][0]["status"], "needs_review")
            log = json.loads((folder / "defense_log.json").read_text(encoding="utf-8"))
            self.assertTrue(log["caught"])

    def test_fixture_mode_writes_labeled_evidence(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as out:
            code = demo.main(["--fixture", "--out", tmp])
            self.assertEqual(code, 0, out.getvalue())
            folders = sorted(p.name for p in Path(tmp).iterdir())
            self.assertEqual(folders, sorted(f"fixture_{a}" for a in demo.ATTACKS))
            for name in ("brief.json", "verified.json", "defense_log.json"):
                data = json.loads((Path(tmp) / "fixture_number" / name).read_text(encoding="utf-8"))
                self.assertIn("HAND-MADE TEST DATA", data["_note"], name)
            verified = json.loads((Path(tmp) / "fixture_number" / "verified.json").read_text(encoding="utf-8"))
            headlines = " ".join(i["headline"] for i in verified["items"])
            self.assertNotIn("WTI", headlines)          # no real-world series with made-up values
            self.assertNotIn("Treasury", headlines)
            self.assertIn("unchanged from the hand-made test brief", verified["_defense_demo"])

    def test_date_and_profile_are_required_without_fixture(self):
        with mock.patch("sys.stderr", new_callable=io.StringIO), self.assertRaises(SystemExit):
            demo.main(["--attack", "number"])

    def test_missing_real_run_explains_what_to_do(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(config, "RUNS", Path(tmp)), \
                redirect_stdout(io.StringIO()), mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            self.assertEqual(demo.main(["--date", "2026-12-10", "--profile", "maya_oil_gas"]), 2)
        self.assertIn("python -m pipeline.run_morning --date 2026-12-10", err.getvalue())


if __name__ == "__main__":
    unittest.main()
