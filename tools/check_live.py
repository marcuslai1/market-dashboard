"""Do the dashboard's live prices agree with the official closes and with the morning report?

    python tools/check_live.py          from the repository's root, with its own interpreter

It asks for the live quotes the way the page does, and holds each against two things the page does not use:

1. Yahoo's daily rows, downloaded apart: the close a day's move is counted from must be the last full row but one.
2. The morning report, for US shares, US funds, the VIX and the 10-year yield, as long as New York has not traded since the report:
   the same price and the same move for the day.

It prints one line for each figure that does not agree and changes nothing. It ends with 0 when all agree, 1 when one does not, 2 when
it could not look. Why it exists: on 25 December 2026 three faults of this kind were on the live page, each found only by a
comparison made by hand (the move counted from after-hours trades, from the wrong close outside the US, and a VIX at 0.00%).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

MOVE_OFF = 0.05          # percentage points of a day's move
PRICE_OFF = 0.0005       # of the price: a rounded figure in the report
US_INDEXES = ("^VIX", "^TNX")


def _full(rows) -> list[tuple[str, float]]:
    """[(date, close)] of the rows that hold a close, oldest first. An empty row is a day that has not traded."""
    return [(d, float(c)) for d, c in rows if c is not None and not math.isnan(float(c)) and float(c) > 0]


def against_rows(live: dict, rows: dict, symbols: dict) -> list[str]:
    """The move each live quote shows, beside the move from the official close before its day."""
    out = []
    for key, sym in symbols.items():
        q, full = live.get(key), _full(rows.get(sym) or [])
        if not q or q.get("chg_pct") is None:
            continue
        if len(full) < 2:
            out.append(f"{key}: no two daily closes to hold it against")
            continue
        (before, prev), (day, _) = full[-2], full[-1]
        right = (q["price"] / prev - 1) * 100
        if abs(right - q["chg_pct"]) > MOVE_OFF:
            out.append(f"{key}: the page shows {q['chg_pct']:+.2f}% for {day}; from the close of {before} ({prev:g}) it is {right:+.2f}%")
    return out


def against_report(live: dict, report: dict, symbols: dict) -> tuple[list[str], int]:
    """(what does not agree, how many figures were held against the report). None is when New York has traded since."""
    if (live.get("__meta__") or {}).get("us_day") != (report.get("meta") or {}).get("market_date"):
        return [], 0
    told, out, n = {**report.get("benchmarks", {}), **report.get("watchlist", {})}, [], 0
    for key, sym in symbols.items():
        q, r = live.get(key), told.get(key)
        if not q or not r or r.get("price") is None or r.get("chg_pct") is None or q.get("chg_pct") is None:
            continue
        if sym not in US_INDEXES and any(c in sym for c in ".=^-"):
            continue                                        # another market, or one that trades round the clock
        n += 1
        if abs(q["price"] - r["price"]) > max(PRICE_OFF * r["price"], 0.0051) or abs(q["chg_pct"] - r["chg_pct"]) > MOVE_OFF:
            out.append(f"{key}: the page shows {q['price']:g} and {q['chg_pct']:+.2f}%; the morning report says {r['price']:g} and {r['chg_pct']:+.2f}%")
    return out, n


def daily_rows(symbols: list[str]) -> dict:
    import yfinance as yf
    got = yf.download(symbols, period="15d", interval="1d", auto_adjust=False, group_by="ticker", progress=False, threads=True)
    return {s: [(str(i.date()), c) for i, c in got[s]["Close"].items()] for s in symbols if s in got.columns.get_level_values(0)}


def main() -> int:
    import live_prices as lp
    symbols = lp.TICKER_TO_YAHOO
    fetch = getattr(lp.fetch_live_quotes, "__wrapped__", lp.fetch_live_quotes)
    live = fetch()
    if len(live) < len(symbols) + 1:                        # the first call on a cold machine can run out of its four seconds
        live = fetch()
    asked = [k for k in symbols if k not in live]
    if len(asked) == len(symbols):
        print("could not look: no live quote came back")
        return 2
    report = json.loads(sorted((ROOT / "data").glob("morning_report_????-??-??.json"))[-1].read_text(encoding="utf-8"))
    rows = daily_rows(list(dict.fromkeys(symbols.values())))
    if not rows:
        print("could not look: no daily rows came back")
        return 2
    wrong = against_rows(live, rows, symbols)
    other, n = against_report(live, report, symbols)
    for line in wrong + other:
        print(line)
    if asked:
        print(f"no live quote for {', '.join(asked)} (the page shows the report's figure)")
    print(f"{len(symbols) - len(asked)} live figures held against the daily closes: {len(wrong)} do not agree. "
          + (f"{n} held against the report of {report['meta']['report_date']}: {len(other)} do not agree." if n else
             "None held against the report: New York has traded since."))
    return 1 if wrong or other else 0


if __name__ == "__main__":
    raise SystemExit(main())
