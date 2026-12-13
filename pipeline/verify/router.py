"""Run all checks on every item and route it: published | needs_review. Owner: Charles."""
from __future__ import annotations

import copy

from pipeline.verify import checks


def verify_and_route(brief: dict, snapshot: dict, events: list[dict]) -> dict:
    out = copy.deepcopy(brief)
    for item in out.get("items", []):
        # Keep checks attached before verify (the "schema" check from pipeline/brief/generate.py).
        # An item that broke the schema goes straight to review: the other checks assume a well-formed item.
        results = list(item.get("checks", []))
        if not all(r["passed"] for r in results):
            item["checks"], item["status"] = results, "needs_review"
            continue
        for name, fn in [
            ("numbers", lambda: checks.check_numbers(item, snapshot, events)),
            ("sources", lambda: checks.check_sources(item, snapshot, events)),
            ("timeline", lambda: checks.check_timeline(item, snapshot, events)),
            ("advice", lambda: checks.check_advice(item)),
            ("injection", lambda: checks.check_injection(item, snapshot)),
        ]:
            try:
                results.append(fn())
            except NotImplementedError:
                # Unimplemented check = not verified, so send to review rather than silently passing.
                results.append({"check": name, "passed": False, "detail": "check not implemented yet"})
            except Exception as e:  # noqa: BLE001  a malformed item must not crash the run: not verified = review
                results.append({"check": name, "passed": False,
                                "detail": f"check could not run on this item ({type(e).__name__}: {e})"})
        item["checks"] = results
        item["status"] = "published" if all(r["passed"] for r in results) else "needs_review"
    items = out.get("items", [])
    out["summary"] = {"published": sum(i["status"] == "published" for i in items),
                      "needs_review": sum(i["status"] == "needs_review" for i in items)}
    return out
