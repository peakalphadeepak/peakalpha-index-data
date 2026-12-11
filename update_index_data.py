#!/usr/bin/env python3
"""
update_index_data.py
--------------------
Appends the latest daily index closes to ``index-data.js`` so the Benchmarking
tool always has fresh valuation-date values.

Historical index levels never change, so this script only fetches the *tail*:
for every index it asks Yahoo Finance for closes from the last date already on
file up to today, and appends anything new.

- Pure standard library (urllib / json) -- no ``pip install`` needed.
- Indices Yahoo does not cover are skipped with a warning; the rest still update.
- Exit code is always 0; the GitHub Action decides whether anything changed.

Run locally:   python update_index_data.py
"""

import json
import sys
import time
import urllib.parse
import urllib.request
import urllib.error
from datetime import datetime, timezone, date
from pathlib import Path

# --- index name (as used in index-data.js) -> Yahoo Finance ticker ----------
# Edit this map if a ticker stops working. Run the script and read the summary
# it prints to see which indices fetched successfully.
YAHOO_TICKERS = {
    "Nifty 50":           "^NSEI",
    "Nifty 100":          "^CNX100",
    "Nifty 200":          "^CNX200",
    "Nifty 500":          "^CRSLDX",
    "BSE Sensex":         "^BSESN",
    "Nifty Midcap 150":   "NIFTYMIDCAP150.NS",
    "Nifty Smallcap 250": "NIFTYSMLCAP250.NS",
}

DATA_FILE = Path(__file__).resolve().parent / "index-data.js"  # sits next to this script

CHART_URL = (
    "https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
    "?period1={p1}&period2={p2}&interval=1d&events=history"
)
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/json",
}


def load_data_file():
    """Return (index_dict, raw_text). index-data.js looks like:
       window.INDEX_DATA = {...};
       window.INDEX_DATA_LASTUPDATE = "YYYY-MM-DD";
    """
    text = DATA_FILE.read_text(encoding="utf-8")
    start = text.index("=") + 1
    end = text.index(";", start)
    data = json.loads(text[start:end].strip())
    return data, text


def write_data_file(data, last_update):
    body = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    out = (
        f"window.INDEX_DATA = {body};\n"
        f'window.INDEX_DATA_LASTUPDATE = "{last_update}";\n'
    )
    DATA_FILE.write_text(out, encoding="utf-8")


def fetch_yahoo(ticker, period1, period2):
    """Return {iso_date: close} for the ticker between the two epoch seconds."""
    url = CHART_URL.format(ticker=urllib.parse.quote(ticker), p1=period1, p2=period2)
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    result = payload["chart"]["result"]
    if not result:
        return {}
    res = result[0]
    timestamps = res.get("timestamp") or []
    closes = (res.get("indicators", {}).get("quote") or [{}])[0].get("close") or []
    out = {}
    for ts, close in zip(timestamps, closes):
        if close is None:
            continue
        d = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
        out[d] = round(float(close), 2)
    return out


def main():
    if not DATA_FILE.exists():
        print(f"ERROR: {DATA_FILE} not found", file=sys.stderr)
        return 0  # nothing to do; let the workflow treat it as no-change

    data, _ = load_data_file()
    today = date.today()
    period2 = int(time.time()) + 86400  # include today
    total_added = 0
    summary = []

    for name, ticker in YAHOO_TICKERS.items():
        series = data.get(name)
        if series is None:
            summary.append(f"  {name:<22} SKIP  (not present in index-data.js)")
            continue

        last_iso = max(series.keys()) if series else "2000-01-01"
        last_dt = datetime.strptime(last_iso, "%Y-%m-%d").date()
        # start a couple of days before the last date to be safe; merge dedupes
        period1 = int(datetime(last_dt.year, last_dt.month, last_dt.day,
                               tzinfo=timezone.utc).timestamp()) - 5 * 86400

        try:
            fetched = fetch_yahoo(ticker, period1, period2)
        except (urllib.error.URLError, urllib.error.HTTPError, KeyError,
                ValueError, TimeoutError) as exc:
            summary.append(f"  {name:<22} FAIL  ({ticker}: {exc})")
            continue

        if not fetched:
            summary.append(f"  {name:<22} FAIL  ({ticker}: empty response)")
            continue

        added = 0
        newest = last_iso
        for d, close in fetched.items():
            if d > last_iso and close > 0:
                series[d] = close
                added += 1
                if d > newest:
                    newest = d
        total_added += added
        summary.append(
            f"  {name:<22} OK    +{added:<4} rows  (now through {newest})"
        )
        time.sleep(0.6)  # be polite to Yahoo

    print(f"Index data update @ {today.isoformat()}")
    print("\n".join(summary))

    if total_added:
        # last_update = the most recent date present across all indices
        newest_overall = max(
            (max(s.keys()) for s in data.values() if s), default=today.isoformat()
        )
        write_data_file(data, newest_overall)
        print(f"\n{total_added} new rows written. Data now current through {newest_overall}.")
    else:
        print("\nNo new rows -- index-data.js unchanged.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
