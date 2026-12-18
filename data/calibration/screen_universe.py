"""Screen candidate companies from SEC EDGAR (free; no Alpha Vantage requests). Owner: Karl.

    python -m data.calibration.screen_universe --pool maya          # SIC 1311, 1381, 1382, 1389
    python -m data.calibration.screen_universe --pool daniel        # SIC 6798 (REITs), 6021/6022 (banks)
    python -m data.calibration.screen_universe --texas-scan TICK1,TICK2   # count Texas/Houston mentions in latest 10-K

Output: data/calibration/results/screen_<pool>.csv, one row per US-listed company, with EDGAR source URLs.
Point in time: only filings with filing date <= 2026-12-09 are used.

What each column is (and is not):
  shares_outstanding  dei:EntityCommonStockSharesOutstanding from the latest 10-K/10-Q cover filed by the cutoff.
  public_float_usd    dei:EntityPublicFloat (10-K cover; measured at the end of the prior Q2). SUPPLEMENTARY ONLY:
                      public float is not market capitalization.
  market_cap_usd      shares_outstanding x Alpha Vantage close on the last trading day <= 2026-12-09, ONLY if that
                      price series is already cached (fetch_av.py). Blank otherwise: never estimated.
  hq_state            business-address state on EDGAR. Headquarters only; it is NOT evidence of Texas exposure.
  merger_flags        merger / tender / delisting forms filed 2026-06-01..2026-12-09 (DEFM14A, PREM14A, S-4, 425,
                      SC TO-T, SC 14D9, 8-K items 2.01 or 3.01). A flag means "read before choosing", not "exclude".
"""
from __future__ import annotations

import argparse
import csv
import json
import re

from data.calibration import common

CUTOFF = "2026-12-09"
FLAG_FROM = "2026-06-01"
POOLS = {"maya": [1311, 1381, 1382, 1389], "daniel": [6798, 6021, 6022]}
MERGER_FORMS = {"DEFM14A", "PREM14A", "S-4", "S-4/A", "425", "SC TO-T", "SC 14D9", "SC TO-T/A", "SC 14D9/A"}
EXCLUDE_EXCHANGES = {"", "OTC", None}


def listed_companies() -> dict[int, dict]:
    data = common.edgar_get("https://www.sec.gov/files/company_tickers_exchange.json")
    fields = data["fields"]
    out: dict[int, dict] = {}
    for row in data["data"]:
        r = dict(zip(fields, row))
        if r.get("exchange") in EXCLUDE_EXCHANGES:
            continue
        out.setdefault(int(r["cik"]), {"name": r["name"], "tickers": [], "exchange": r["exchange"]})["tickers"].append(r["ticker"])
    return out


def ciks_for_sic(sic: int, max_pages: int = 80) -> set[int]:
    """All CIKs EDGAR lists under an SIC code (HTML company browse, 100 per page)."""
    found: set[int] = set()
    for page in range(max_pages):
        url = (f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&SIC={sic}"
               f"&owner=include&count=100&start={page * 100}")
        html = common.edgar_get(url, as_text=True) or ""
        new = {int(c) for c in re.findall(r"CIK=(\d{10})", html)} - found
        if not new:
            break
        found |= new
    return found


def latest_fact(cik: int, concept: str, unit: str) -> dict | None:
    data = common.edgar_get(f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/dei/{concept}.json")
    if not data:
        return None
    # A cover-page date after its own filing date is a tagging error (seen: REPX 10-K/A tagged 2029-04-03).
    rows = [r for r in data.get("units", {}).get(unit, [])
            if r.get("filed", "9999") <= CUTOFF and r.get("end", "9999") <= r.get("filed", "")]
    if not rows:
        return None
    latest_filed = max(r["filed"] for r in rows)                  # most recent filing first,
    in_filing = [r for r in rows if r["filed"] == latest_filed]
    best_end = max(r["end"] for r in in_filing)                   # then its latest date
    same = [r for r in in_filing if r["end"] == best_end]
    # several rows for one period and filing = several share classes: sum them, and say so
    return {"value": sum(r["val"] for r in same), "end": best_end, "filed": latest_filed,
            "form": same[0].get("form"), "accn": same[0].get("accn"), "n_rows": len(same)}


def av_close_on_or_before(ticker: str, day: str) -> tuple[float | None, str | None]:
    p = common.av_cache_path("TIME_SERIES_DAILY", ticker)
    if not p.exists():
        return None, None
    ts = json.loads(p.read_text(encoding="utf-8"))["response"].get("Time Series (Daily)", {})
    dates = sorted(d for d in ts if d <= day)
    return (float(ts[dates[-1]]["4. close"]), dates[-1]) if dates else (None, None)


def screen(pool: str) -> None:
    listed = listed_companies()
    sic_ciks: dict[int, int] = {}
    for sic in POOLS[pool]:
        for c in ciks_for_sic(sic):
            sic_ciks.setdefault(c, sic)
    candidates = sorted(c for c in sic_ciks if c in listed)
    print(f"{pool}: {len(sic_ciks)} CIKs under SIC {POOLS[pool]}, {len(candidates)} currently exchange-listed")

    rows = []
    for i, cik in enumerate(candidates, 1):
        sub = common.edgar_get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json") or {}
        rec = sub.get("filings", {}).get("recent", {})
        forms, dates, items = rec.get("form", []), rec.get("filingDate", []), rec.get("items", [])
        flags = sorted({f for f, d in zip(forms, dates) if FLAG_FROM <= d <= CUTOFF and f in MERGER_FORMS} |
                       {f"8-K {it}" for f, d, its in zip(forms, dates, items or [""] * len(forms))
                        if f == "8-K" and FLAG_FROM <= d <= CUTOFF for it in str(its).split(",") if it in ("2.01", "3.01")})
        last_10k = next((d for f, d in zip(forms, dates) if f == "10-K" and d <= CUTOFF), "")
        last_10q = next((d for f, d in zip(forms, dates) if f == "10-Q" and d <= CUTOFF), "")
        so = latest_fact(cik, "EntityCommonStockSharesOutstanding", "shares")
        pf = latest_fact(cik, "EntityPublicFloat", "USD")
        ticker = listed[cik]["tickers"][0]
        close, close_date = av_close_on_or_before(ticker, CUTOFF)
        mcap = round(so["value"] * close) if (so and close) else ""
        rows.append({
            "ticker": ticker, "other_tickers": " ".join(listed[cik]["tickers"][1:]), "name": listed[cik]["name"],
            "exchange": listed[cik]["exchange"], "cik": cik, "sic": sub.get("sic", sic_ciks[cik]),
            "sic_description": sub.get("sicDescription", ""),
            "hq_state": sub.get("addresses", {}).get("business", {}).get("stateOrCountry", ""),
            "last_10k": last_10k, "last_10q": last_10q,
            "shares_outstanding": so["value"] if so else "", "shares_asof": so["end"] if so else "",
            "shares_form": f"{so['form']} filed {so['filed']}" if so else "", "share_classes_summed": so["n_rows"] if so else "",
            "public_float_usd": pf["value"] if pf else "", "public_float_asof": pf["end"] if pf else "",
            "close_usd": close or "", "close_date": close_date or "", "market_cap_usd": mcap,
            "in_300m_2b_band": ("yes" if 300e6 <= mcap <= 2e9 else "no") if mcap != "" else "unknown (no cached price)",
            "merger_flags": "; ".join(flags),
            "edgar_filings_url": f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik:010d}&type=10-K",
            "shares_source_url": f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/dei/EntityCommonStockSharesOutstanding.json",
        })
        if i % 25 == 0:
            print(f"  {i}/{len(candidates)}")
    rows.sort(key=lambda r: (r["public_float_usd"] == "", r["public_float_usd"] or 0))
    common.RESULTS.mkdir(parents=True, exist_ok=True)
    out = common.RESULTS / f"screen_{pool}.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["ticker"])
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out.relative_to(common.CALIBRATION.parent.parent)} ({len(rows)} rows)")


def texas_scan(tickers: list[str]) -> None:
    """Pointer for manual review: Texas/Houston mentions in each company's latest 10-K by the cutoff."""
    listed = listed_companies()
    by_ticker = {t: c for c, v in listed.items() for t in v["tickers"]}
    out = []
    for t in tickers:
        cik = by_ticker.get(t)
        if not cik:
            print(f"{t}: not found among listed companies")
            continue
        rec = (common.edgar_get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json") or {}).get("filings", {}).get("recent", {})
        idx = next((i for i, (f, d) in enumerate(zip(rec.get("form", []), rec.get("filingDate", [])))
                    if f == "10-K" and d <= CUTOFF), None)
        if idx is None:
            print(f"{t}: no 10-K filed by {CUTOFF}")
            continue
        acc = rec["accessionNumber"][idx].replace("-", "")
        url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{rec['primaryDocument'][idx]}"
        text = re.sub(r"<[^>]+>", " ", common.edgar_get(url, as_text=True) or "")
        row = {"ticker": t, "10k_filed": rec["filingDate"][idx], "url": url,
               "houston_mentions": len(re.findall(r"\bHouston\b", text)),
               "texas_mentions": len(re.findall(r"\bTexas\b", text))}
        out.append(row)
        print(row)
    common.RESULTS.mkdir(parents=True, exist_ok=True)
    (common.RESULTS / "texas_scan.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", choices=sorted(POOLS))
    ap.add_argument("--texas-scan", help="comma-separated tickers")
    a = ap.parse_args()
    if a.pool:
        screen(a.pool)
    if a.texas_scan:
        texas_scan([t.strip().upper() for t in a.texas_scan.split(",") if t.strip()])
