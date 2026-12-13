"""SEC EDGAR fetcher (Issue #3). Owner: Karl.

No key, but SEC requires a User-Agent with contact details: EDGAR_USER_AGENT in .env (never in code).
At most 5 requests/second (SEC's fair-access limit is 10). Every response is cached (pipeline.fetch.cache).

What it provides:
  * ticker -> CIK (www.sec.gov/files/company_tickers_exchange.json), including suffixed tickers (e.g. "TXCP-PB")
  * recent filings per company (data.sec.gov/submissions/CIK##########.json), filtered by form and time, with the
    exact acceptance time in US/Eastern WITH its timezone. Verified 2026-12-12: the submissions field
    `acceptanceDateTime` is true UTC. The filing index page shows the same instant in Eastern time
    (e.g. 2026-11-23T11:45:42Z = "Accepted 2026-11-23 06:45:42"; 2026-10-27T20:21:24Z = 16:21:24 EDT).
  * the documents of a filing (its -index.htm table), e.g. press-release exhibits EX-99.x, and raw document text.
Note: the submissions file's "recent" block holds the latest ~1,000 filings or at least one year, which is enough for
"recent filings". Older filings are in the extra files the response lists under filings.files (not fetched here).

    python -m pipeline.fetch.edgar --tickers HPK,IVT --since 2026-11-01 --until 2026-12-10T06:00:00-05:00 [--exhibits]
"""
from __future__ import annotations

import argparse
import html as html_lib
import re
from datetime import datetime, timezone

from pipeline.fetch import cache

TICKERS_URL = "https://www.sec.gov/files/company_tickers_exchange.json"
DEFAULT_FORMS = ("8-K", "8-K/A", "10-Q", "10-Q/A", "10-K", "10-K/A")


def company_tickers() -> list[dict]:
    data = cache.edgar_get(TICKERS_URL)
    return [dict(zip(data["fields"], row)) for row in data["data"]]


def ticker_to_cik(ticker: str) -> dict | None:
    """{"cik", "name", "ticker", "exchange"} for a ticker. Tries the exact ticker, then '.'->'-', then the base
    before '-' or '.' (share classes / preferreds). Returns None if unknown."""
    rows = company_tickers()
    by_ticker = {r["ticker"].upper(): r for r in rows}
    t = ticker.upper()
    for cand in (t, t.replace(".", "-"), re.split(r"[-.]", t)[0]):
        if cand in by_ticker:
            r = by_ticker[cand]
            return {"cik": int(r["cik"]), "name": r["name"], "ticker": r["ticker"], "exchange": r["exchange"]}
    return None


def submissions(cik: int) -> dict | None:
    return cache.edgar_get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")


def accepted_at_et(acceptance: str | None) -> str:
    """'2026-11-23T11:45:42.000Z' (UTC) -> '2026-11-23T06:45:42-05:00' (US/Eastern, with offset).
    Accepts any fractional seconds or an explicit offset; a stamp without a zone is read as UTC (SEC's convention).
    Returns '' when the stamp is missing or unparseable, so callers can exclude the filing."""
    if not acceptance:
        return ""
    try:
        dt = datetime.fromisoformat(str(acceptance).strip().replace("Z", "+00:00"))
    except ValueError:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(cache.ET).replace(microsecond=0).isoformat()


def _filing_url(cik: int, accession: str, doc: str) -> str:
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{doc}"


def recent_filings(ticker: str, *, forms: tuple[str, ...] = DEFAULT_FORMS, since: str | None = None,
                   until: str | None = None) -> list[dict]:
    """Filings of the given forms, newest first. `since` = earliest filing date (YYYY-MM-DD); `until` = latest
    acceptance time (ISO with offset, e.g. the snapshot's as_of). Filtering on the exact acceptance time (not the
    filing date) keeps a filing accepted after 06:00 ET out of that morning's snapshot."""
    info = ticker_to_cik(ticker)
    if info is None:
        raise LookupError(f"{ticker}: not in SEC company_tickers_exchange.json")
    rec = (submissions(info["cik"]) or {}).get("filings", {}).get("recent", {})
    until_dt = datetime.fromisoformat(until) if until else None
    if until_dt is not None and until_dt.tzinfo is None:
        raise ValueError("until must include a timezone offset, e.g. 2026-12-10T06:00:00-05:00")
    out = []
    n = len(rec.get("form", []))
    for i in range(n):
        form = rec["form"][i]
        if form not in forms or (since and rec["filingDate"][i] < since):
            continue
        acc_et = accepted_at_et(rec.get("acceptanceDateTime", [""] * n)[i])
        # Time discipline: with a cutoff, a filing whose acceptance time is unknown is excluded, not guessed.
        if until_dt is not None and (not acc_et or datetime.fromisoformat(acc_et) > until_dt):
            continue
        acc = rec["accessionNumber"][i]
        out.append({"ticker": ticker.upper(), "cik": info["cik"], "company": info["name"], "form": form,
                    "filing_date": rec["filingDate"][i], "accepted_at": acc_et, "accession": acc,
                    "items": [x for x in str(rec.get("items", [""] * n)[i]).split(",") if x],
                    "report_date": rec.get("reportDate", [""] * n)[i], "primary_document": rec["primaryDocument"][i],
                    "url": _filing_url(info["cik"], acc, rec["primaryDocument"][i]),
                    "index_url": _filing_url(info["cik"], acc, f"{acc}-index.htm")})
    out.sort(key=lambda f: f["accepted_at"], reverse=True)
    return out


def filing_documents(filing: dict) -> list[dict]:
    """Documents listed on the filing's -index.htm page: seq, description, type (e.g. 'EX-99.1'), url, size."""
    page = cache.edgar_get(filing["index_url"], as_text=True) or ""
    table = page[page.find("tableFile"):]
    table = table[: table.find("</table>")]
    docs = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", table, re.S):
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        href = re.search(r'href="([^"]+)"', row)
        if len(cells) < 4 or not href:
            continue
        path = href.group(1).replace("/ix?doc=", "")
        docs.append({"seq": _text(cells[0]), "description": _text(cells[1]), "type": _text(cells[3]),
                     "url": "https://www.sec.gov" + path if path.startswith("/") else path,
                     "size": _text(cells[4]) if len(cells) > 4 else ""})
    return docs


def press_releases(filing: dict) -> list[dict]:
    """EX-99.x exhibits of a filing (8-K press releases): the free, filings-first substitute for news."""
    return [d for d in filing_documents(filing) if d["type"].upper().startswith("EX-99")]


def document(url: str) -> str:
    """Raw document text (HTML as filed). Converting to plain text is snapshot.py's job (#4); see html_to_text()."""
    text = cache.edgar_get(url, as_text=True)
    if text is None:
        raise LookupError(f"EDGAR document not found: {url}")
    return text


def html_to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw)
    return re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", raw))).strip()


def _text(cell: str) -> str:
    return html_to_text(cell)


def fetch(ticker: str, **kwargs) -> list[dict]:
    """Alias for recent_filings() (the stub's name)."""
    return recent_filings(ticker, **kwargs)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tickers", required=True)
    ap.add_argument("--since")
    ap.add_argument("--until", help="ISO time with offset, e.g. 2026-12-10T06:00:00-05:00")
    ap.add_argument("--forms", default=",".join(DEFAULT_FORMS))
    ap.add_argument("--exhibits", action="store_true", help="also list EX-99 press releases (1 request per filing)")
    a = ap.parse_args(argv)
    forms = tuple(f.strip() for f in a.forms.split(",") if f.strip())
    for t in [x.strip() for x in a.tickers.split(",") if x.strip()]:
        fs = recent_filings(t, forms=forms, since=a.since, until=a.until)
        print(f"{t}: {len(fs)} filings")
        for f in fs:
            print(f"  {f['accepted_at']}  {f['form']:6} items={','.join(f['items']) or '-'}  {f['url']}")
            if a.exhibits:
                for d in press_releases(f):
                    print(f"      {d['type']}: {d['description']}  {d['url']}")


if __name__ == "__main__":
    main()
