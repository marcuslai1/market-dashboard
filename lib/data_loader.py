"""Cached data loaders.

All loaders use ``@st.cache_data`` so repeat reads inside one Streamlit
session are O(1). Cache keys are the function's qualified name + arg values
+ the function's source; keep signatures stable when moving files.

Every loader is **mtime-keyed** (public wrapper stats the file/dir, cached
impl takes ``(path, mtime)``): reruns pay a cheap ``stat()``, and a rewritten
file busts its cache entry on the next rerun — so a fresh pipeline run is
visible immediately, with no TTL lag and no manual Refresh (review P2-5).
Two contract notes: the mtime param must NOT be ``_``-prefixed
(``st.cache_data`` would drop it from the key and serve stale content), and
caches carry ``max_entries`` so mtime churn can't grow memory unbounded.

Paths are resolved relative to the project root (parent of ``lib/``).
"""
from __future__ import annotations

import datetime
import json
import re
from pathlib import Path

import pandas as pd
import streamlit as st

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = _PROJECT_ROOT / "data"


def _mtime(path: Path) -> float:
    """The file's mtime for cache keying, or ``0.0`` when it doesn't exist.

    ``0.0`` (rather than raising) keeps missing-file handling in the cached
    impls; when the file later appears its real mtime busts the stale entry.
    """
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


@st.cache_data(show_spinner=False, max_entries=8)
def _read_text_asset(path: str, mtime: float) -> str:
    """Read a UTF-8 text asset. Cached by (path, mtime).

    ``mtime`` is part of the cache key: editing the file changes its mtime and
    busts the entry, so an edited asset hot-reloads on the next rerun while an
    unchanged one skips the disk read entirely. (It must NOT be named with a
    leading underscore — ``st.cache_data`` excludes ``_``-prefixed params from
    the key, which would make the cache serve stale content.)
    """
    return Path(path).read_text(encoding="utf-8")


def load_text_asset(path: str | Path) -> str:
    """Return a text asset's contents, cached until the file's mtime changes.

    Used for the ~49KB ``assets/theme.css`` injected on every Streamlit rerun:
    the naive ``Path(...).read_text()`` at module scope re-read the whole file
    on each interaction. A ``stat()`` per rerun is orders of magnitude cheaper
    than decoding 49KB, and the content still reflects live edits.
    """
    p = Path(path)
    return _read_text_asset(str(p), p.stat().st_mtime)


def _safe_read_csv(csv_path: Path) -> pd.DataFrame:
    """Read a CSV, returning an empty frame (not raising) on any read failure.

    A truncated, locked, or malformed export used to crash the whole page; this
    fails soft the same way ``load_report`` does for bad JSON.
    """
    if not csv_path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(csv_path)
    except (OSError, ValueError, UnicodeDecodeError, pd.errors.ParserError,
            pd.errors.EmptyDataError):
        st.warning(f"Skipped unreadable data file: {csv_path.name}")
        return pd.DataFrame()


@st.cache_data(max_entries=8)
def _list_report_dates_cached(dir_str: str, dir_mtime: float) -> list[str]:
    return sorted(
        f.stem.replace("morning_report_", "")
        for f in Path(dir_str).glob("morning_report_*.json")
    )


def list_report_dates() -> list[str]:
    """Ascending list of available report dates, from filenames only.

    Hot-path pages (masthead, Briefing, Watchlist) need the set of dates but not
    every report body. Reading directory entries avoids decoding ~9MB of JSON
    just to learn which dates exist. Keyed by the directory's mtime — creating
    or deleting a report file updates it, so a new date appears on the next
    rerun; callers then ``load_report`` the one or two they actually render.
    """
    return _list_report_dates_cached(str(DATA_DIR), _mtime(DATA_DIR))


@st.cache_data(max_entries=128)
def _load_json_cached(path_str: str, mtime: float) -> dict:
    """JSON-parse one file, ``{}`` on any failure. Cached by (path, mtime)."""
    try:
        return json.loads(Path(path_str).read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def load_report(date_str: str) -> dict:
    """Load a single morning_report JSON by date. ``{}`` if missing/malformed.

    Cached per (date, mtime), so a page never parses more reports than it
    reads (the whole-corpus ``load_all_reports`` went with the Tracker on
    2026-10-01) — and a regenerated file is picked up on the next rerun. Fails soft
    (returns ``{}``) exactly like the other loaders so a truncated file degrades
    to an empty view rather than crashing the page.
    """
    path = DATA_DIR / f"morning_report_{date_str}.json"
    if not path.exists():
        return {}
    return _load_json_cached(str(path), _mtime(path))


@st.cache_data(max_entries=4)
def _load_earnings_history_cached(path_str: str, mtime: float) -> pd.DataFrame:
    return _safe_read_csv(Path(path_str))


def load_earnings_history() -> pd.DataFrame:
    """Quarter-on-quarter earnings archive (``data/earnings_history.csv``), or empty.

    Exported by the pipeline from its ``earnings_history`` table (spec
    2026-07-24-earnings-history-archive): per (ticker, quarter) EPS
    estimate/actual/surprise, revenue actual/estimate/YoY, margins. Raw frame —
    the watchlist page groups it per ticker for the drill-down table. Missing
    file (every checkout until the pipeline first exports it) → empty frame, and
    the drill-down section stays silent.
    """
    path = DATA_DIR / "earnings_history.csv"
    return _load_earnings_history_cached(str(path), _mtime(path))


@st.cache_data(max_entries=4)
def _load_price_history_cached(path_str: str, mtime: float) -> dict:
    df = _safe_read_csv(Path(path_str))
    need = {"date", "ticker", "last_price"}
    if df.empty or not need.issubset(df.columns):
        return {}
    # The export's ``signal`` column is never read (information only since
    # 2026-10-01); only the price and its two averages are kept.
    cols = {"date": "date", "last_price": "price", "sma_50": "sma50", "sma_200": "sma200"}
    out: dict = {}
    for ticker, grp in df.groupby("ticker", sort=False):
        key = re.sub(r"[^0-9A-Za-z]", "_", str(ticker))
        frame = grp[[c for c in cols if c in grp.columns]].rename(columns=cols)
        frame = frame.astype(object).where(frame.notna(), None)
        out[key] = frame.sort_values("date").to_dict("records")
    return out


def load_price_history() -> dict:
    """``{watchlist key: [{date, price, sma50, sma200}, …] in date order}`` from
    ``data/market_data.csv`` — the pipeline's daily export, one row per name per
    report date since 2026-03-12. Raw tickers are keyed the way the report keys
    its watchlist (``000660.KS`` → ``000660_KS``). Feeds the drill-down's price
    chart; ``{}`` when the file is missing or malformed (the chart stays silent).
    """
    path = DATA_DIR / "market_data.csv"
    return _load_price_history_cached(str(path), _mtime(path))


def load_revenue_estimates() -> dict:
    """Web-sourced past revenue estimates + a few missing actuals (``data/revenue_estimates.json``,
    hand-curated 2026-09-29, every value with its provider and source). ``{}`` when absent."""
    path = DATA_DIR / "revenue_estimates.json"
    if not path.exists():
        return {}
    return _load_json_cached(str(path), _mtime(path))


def load_earnings_map() -> dict:
    """``{ticker: records newest-first}`` — the earnings CSV with the revenue backfill folded in
    (``components.earnings_chart.merge_backfill``). The Watchlist drawer and the briefing read this
    one map, so both show the same numbers."""
    from components.earnings_chart import merge_backfill

    df = load_earnings_history()
    backfill = load_revenue_estimates()
    out: dict = {}
    if not df.empty and "ticker" in df.columns:
        for tkey, grp in df.groupby("ticker", sort=False):
            out[tkey] = grp.to_dict("records")
    for tkey in set(out) | {k for k in backfill if not k.startswith("_")}:
        out[tkey] = merge_backfill(out.get(tkey, []), backfill.get(tkey))
    return out


def load_company_profiles() -> dict:
    """Facts-only company cards (MarketReport ``scripts/company_profiles.py publish``), keyed by
    the pipeline ticker, plus ``_meta``. ``{}`` when absent — the drill-down then has no
    Company profile drawer."""
    path = DATA_DIR / "company_profiles.json"
    if not path.exists():
        return {}
    data = _load_json_cached(str(path), _mtime(path))
    return data if isinstance(data, dict) else {}


def load_company_cases() -> dict:
    """The case in four lines for each company with a page of its own (short forms of MarketReport ``docs/company-files``),
    plus ``_meta``. ``{}`` when absent: an opened company then starts with its five figures, as before."""
    path = DATA_DIR / "company_cases.json"
    if not path.exists():
        return {}
    data = _load_json_cached(str(path), _mtime(path))
    return data if isinstance(data, dict) else {}


def load_growth() -> dict:
    """Sales-growth figures per company (MarketReport ``scripts/growth_types.py publish``,
    numbers only), keyed by the pipeline ticker, plus ``_meta``. ``{}`` when absent — the
    Watchlist then has no growth sort and keeps its fixed order."""
    path = DATA_DIR / "growth.json"
    if not path.exists():
        return {}
    data = _load_json_cached(str(path), _mtime(path))
    return data if isinstance(data, dict) else {}


#: The trial page's file under ``data/`` (tests point it at a temporary file: an absolute
#: path joined to DATA_DIR is that path).
BRIEFING_PAGE_FILE = "briefing_page.json"


@st.cache_data(max_entries=4)
def _load_briefing_page_cached(path_str: str, mtime: float):
    """JSON-parse the trial page's file, ``None`` on any failure. Cached by (path, mtime)."""
    try:
        return json.loads(Path(path_str).read_text(encoding="utf-8"))
    except (OSError, ValueError):            # ValueError: bad JSON and bytes that are not UTF-8
        return None


def _iso_date(value) -> bool:
    if not (isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _is_one(value) -> bool:
    return type(value) is int and value == 1          # not True, not 1.0, not "1"


def load_briefing_page() -> dict | None:
    """The trial page (the day's briefing in a new layout, on trial beside the card), written by
    MarketReport ``scripts/briefing_page.py`` to ``data/briefing_page.json``, or ``None``.

    ``None`` means the Briefing page shows no second view at all. It fails closed: a missing or
    unreadable file, a value that is not an object, a ``format`` or ``layout`` other than 1, a
    ``status`` other than "page" or "none", a ``report_date`` that is not an ISO date, a
    ``briefing_id`` that is not a non-empty string, or status "page" with no ``page`` object or
    with a ``page`` whose ``data_date`` is not the file's ``report_date`` or whose ``layout`` is
    not 1 (an older day's page under today's date). Whether the file is for the card's day is
    the view's business (``components.briefing.trial_page.trial_view_html``), not the loader's.
    """
    path = DATA_DIR / BRIEFING_PAGE_FILE
    if not path.exists():
        return None
    data = _load_briefing_page_cached(str(path), _mtime(path))
    if not isinstance(data, dict):
        return None
    if not (_is_one(data.get("format")) and _is_one(data.get("layout"))):
        return None
    if data.get("status") not in ("page", "none") or not _iso_date(data.get("report_date")):
        return None
    briefing_id = data.get("briefing_id")
    if not (isinstance(briefing_id, str) and briefing_id.strip()):
        return None
    if data["status"] == "page":
        page = data.get("page")
        if not isinstance(page, dict):
            return None
        if page.get("data_date") != data["report_date"] or not _is_one(page.get("layout")):
            return None
    return data


def load_briefings() -> dict:
    """Daily briefing card payload (MarketReport `scripts/briefing.py publish`).

    ``{}`` when absent — the briefing is written by hand in the terminal, so "never
    published" is a normal state and the card is simply skipped.
    """
    path = DATA_DIR / "briefings.json"
    if not path.exists():
        return {}
    data = _load_json_cached(str(path), _mtime(path))
    return data if isinstance(data, dict) else {}
