"""Live Yahoo Finance quote overlay for the MarketReport dashboard.

Maps every benchmark + watchlist key used in the morning-report JSONs to its
Yahoo Finance symbol, fetches last_price / previous_close in parallel, and
returns a {report_key: {price, chg_pct}} dict the dashboard can overlay onto
the static snapshot.

Designed to fail soft: a missing symbol, a thrown yfinance exception, or
yfinance not being installed at all returns an empty dict so the dashboard
falls back to the report-snapshot values.
"""
from __future__ import annotations

import concurrent.futures
import contextlib
import json
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from datetime import time as dtime
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st

_ET = ZoneInfo("America/New_York")

# US extended-hours windows (ET). Clock-based rather than asking Yahoo for
# marketState: no extra network call, and holidays self-correct because the
# prepost download simply has no bars inside today's window.
_PRE_START, _PRE_END = dtime(4, 0), dtime(9, 30)
_POST_START, _POST_END = dtime(16, 0), dtime(20, 0)
# The US night session (ET), since 2026-12-06: the exchanges' own runs 21:00 to
# 04:00, first opening on Sunday evening and last closing on Friday morning.
# Yahoo returns no bars for it (read 2026-12-06, the first night), so its price
# comes from one field of the chart metadata: see _night_price. That field
# already moves from 20:00 (logged Monday 2026-12-07, 20 names: back at the
# regular close by 20:01, the first night figures at 20:06), so the window
# here opens at 20:05, five minutes late in case the field still holds the
# after-hours session's last price at the turn of the hour. Yahoo's 1-minute
# bars are not final then: in that log an after-hours bar reached the feed up to
# 27 minutes after its minute, and SPY's 19:58 bar changed at 20:17. So what is
# kept before 20:35 (_NIGHT_SETTLED) is kept apart and dropped at 20:35, when the
# bars are downloaded again and every share is judged afresh against them
# (_night_session_id). A share wrongly taken for a night trade against an
# unfinished bar loses the tag then, not at 04:00. The window is by the clock
# and knows no holiday. PRE and POST correct themselves on a closed day because no bar falls
# inside the window; a night price has no bar and no time, so a share is first
# shown at one only when the figure differs from its regular close and from its
# last bar of the day (_merge_night), and the caption names a session only when
# a quote carries its tag.
_NIGHT_START = dtime(20, 5)
_NIGHT_SETTLED = dtime(20, 35)
_NIGHT_EVENINGS = (6, 0, 1, 2, 3)   # Sunday to Thursday evenings
# A night price this close to the day's last bar is taken to be that bar's
# price carried over, not a night trade. Half a cent: Yahoo gives the field to
# the cent or the tenth of a cent, a bar to four decimals (7.924 against 7.9239).
_SAME_PRINT = 0.0051
# What is kept for the night session now open, and dropped when the next opens
# (_night_state). Lost on a restart, after which each is learned again.
# - "seen": report keys already shown at a night price. Once a share has traded
#   at night, a later price that lands on its close or on the day's last bar is
#   still a night price: an $8 share crosses its close to the cent many times a
#   night, and without this its row would swap between "+0.00% NIGHT" and the
#   regular day's move.
# - "day_closes": each key's last bar of the day (_last_day_closes). Those bars
#   end at 20:00, so they are downloaded once for the first half hour and once
#   at 20:35 for the rest of the night (the bars are still arriving before
#   that), and again only for the symbols still missing.
_night: dict = {"id": None, "seen": set(), "day_closes": {}}


def _live_quotes_disabled() -> bool:
    """Test hook (mirrors lib/clock.py's TEST_DATE): LIVE_QUOTES_DISABLED=1
    skips the batch entirely. The visual harness needs this because its dead
    proxy only makes each fetch FAIL fast — yfinance's per-ticker fallback
    chain keeps the 12 worker threads hot-looping curl retries after the 4s
    deadline returns, starving the script thread and stalling first render
    past the harness's settle timeout."""
    return os.environ.get("LIVE_QUOTES_DISABLED", "").strip() not in ("", "0")

# Overall wall-clock budget for one live-quote batch. Live prices are on by
# default and fetched on first render, so an unreachable/slow Yahoo must never
# stall the page longer than this — we return whatever completed and fall back to
# the frozen snapshot for the rest. Kept tight (a healthy batch finishes in
# ~1-1.5s) so a struggling Yahoo can't hold the briefing hostage; the Briefing
# also fetches inside a fragment so even this bounded wait is off the main run.
_FETCH_DEADLINE_S = 4

# ── Yahoo symbol map ───────────────────────────────────────────────────
# Loaded from assets/catalog.json so dashboard.py and this module stay in sync.
# Benchmarks: spot index / front-month futures where Yahoo has no spot.
# Watchlist: report-key (underscore-encoded) → Yahoo symbol (dot-encoded).
_CATALOG_PATH = Path(__file__).parent / "assets" / "catalog.json"
TICKER_TO_YAHOO: dict[str, str] = json.loads(
    _CATALOG_PATH.read_text(encoding="utf-8")
)["tickers"]["yahoo"]


def _us_session_now(now: datetime | None = None) -> str | None:
    """"PRE" / "POST" / "NIGHT" when the US market is outside regular hours and
    a session is open by the clock, else None (regular hours, 20:00 to 20:05,
    Friday 20:00 to Sunday 20:05)."""
    now = (now or datetime.now(_ET)).astimezone(_ET)
    wd, t = now.weekday(), now.time()
    # Night: from 20:05 on Sunday to Thursday, and before 04:00 on Monday to
    # Friday (the session that opened the evening before).
    if (t >= _NIGHT_START and wd in _NIGHT_EVENINGS) or (t < _PRE_START and wd <= 4):
        return "NIGHT"
    if wd >= 5:
        return None
    if _PRE_START <= t < _PRE_END:
        return "PRE"
    if _POST_START <= t < _POST_END:
        return "POST"
    return None


def _us_symbols(mapping: dict[str, str]) -> dict[str, str]:
    """Subset of the catalog map that trades US extended hours.

    Plain Nasdaq/NYSE symbols only: a '.' means a foreign listing (D05.SI,
    IFX.DE), '=' a future (CL=F), '^' an index (^VIX), '-' Yahoo's composite
    symbols (DX-Y.NYB). SPY/QQQ/SOXX pass.
    """
    return {
        key: sym for key, sym in mapping.items()
        if not any(c in sym for c in ".=^-")
    }


def _session_window(session: str, now: datetime) -> tuple[datetime, datetime]:
    start, end = (_PRE_START, _PRE_END) if session == "PRE" else (_POST_START, _POST_END)
    day = now.astimezone(_ET).date()
    return (datetime.combine(day, start, tzinfo=_ET),
            datetime.combine(day, end, tzinfo=_ET))


def _fetch_ext_bars(symbols: list[str]):
    """Batched 1-minute prepost bars for the US names. None on any failure.

    One yf.download call (~0.9s for 26 symbols, measured 2026-07-13) instead of
    per-ticker .info (~0.6s each): the whole thing hides inside the fast_info
    batch's wall-clock, keeping the 4s deadline honest.
    """
    try:
        import yfinance as yf
        return yf.download(
            symbols, period="1d", interval="1m", prepost=True,
            progress=False, threads=True,
        )
    except Exception:
        return None


def _ext_quotes_from_bars(
    bars, session: str, now: datetime, sym_to_key: dict[str, str]
) -> dict[str, float]:
    """{report_key: extended-hours price} from a prepost download frame.

    Only bars stamped inside TODAY's current session window count — Friday's
    regular-session tail (or a holiday's stale bars) never leaks in as a fake
    pre-market print. Symbols with no in-window trade are simply absent.
    """
    out: dict[str, float] = {}
    if bars is None or getattr(bars, "empty", True):
        return out
    try:
        closes = bars["Close"]
    except Exception:
        return out
    win_start, win_end = _session_window(session, now)
    try:
        in_window = closes.loc[(closes.index >= win_start) & (closes.index < win_end)]
    except TypeError:
        return out  # tz-naive index — can't trust it against an ET window
    if in_window.empty:
        return out
    for sym, key in sym_to_key.items():
        if sym not in in_window.columns:
            continue
        col = in_window[sym].dropna()
        if col.empty:
            continue
        out[key] = float(col.iloc[-1])
    return out


def _pos_float(value) -> float | None:
    """``value`` as a finite number above zero, else None."""
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) and f > 0 else None


def _night_session_id(now: datetime) -> str:
    """The opening date of the night session ``now`` falls in (the evening it
    began: before 04:00 that is the day before), with "-early" from 20:05 to
    20:35. The first half hour has an id of its own, so what was kept while the
    day's last bars were still arriving is dropped at 20:35 (_night_state)."""
    et = now.astimezone(_ET)
    opened = (et - timedelta(hours=_PRE_START.hour)).date().isoformat()
    return f"{opened}-early" if _NIGHT_START <= et.time() < _NIGHT_SETTLED else opened


def _night_state(session_id: str) -> dict:
    """The kept state for this night session, started afresh when the session is
    new. A new dictionary, not the old one emptied: a batch still holding the
    last session's state goes on writing into that, which nothing reads again."""
    global _night
    if _night["id"] != session_id:
        _night = {"id": session_id, "seen": set(), "day_closes": {}}
    return _night


def _night_price(tkr, regular: float) -> tuple[float, bool] | None:
    """Yahoo's ``fulldayPrice`` for this ticker and whether it equals the
    regular close, or None when there is no usable figure.

    Yahoo's chart metadata carries a ``fulldayPrice`` that moves while the night
    session trades; its 1-minute bars, ``marketState`` and the quote endpoint do
    not (read 2026-12-06, the first night). fast_info has already made the chart
    requests, so reading the metadata here costs no request of its own (counted
    on yfinance 1.5.1, 1.6.0 and 1.8.0). The field has no time stamp: a share
    that trades little at night can show a price that is hours old, and nothing
    here can tell.

    Two cases return None, and the row then keeps the regular close as it did
    before the night session existed:
    - the read fails, or the field is missing or not a price;
    - the metadata's own ``regularMarketPrice`` and fast_info's close
      (``regular``, the base the move is measured from) are more than 1% apart:
      the two disagree about the close (a split day), so a move worked out from
      one against the other would be wrong.

    The flag is True when the field equals the regular close: Yahoo then holds
    no later price, or a night trade landed on the close, and the field alone
    cannot say which (_merge_night decides). The test is against the metadata's
    own close where it has one, since both are rounded alike and fast_info's is
    not (141.437 against 141.4365234375, seen 2026-12-07); only without it,
    against fast_info's close with room for that rounding (0.001%).
    """
    if _pos_float(regular) is None:
        return None
    try:
        md = tkr.get_history_metadata() or {}
        px = _pos_float(md.get("fulldayPrice"))
        meta_close = _pos_float(md.get("regularMarketPrice"))
    except Exception:
        return None
    if px is None:
        return None
    if meta_close is not None:
        if not math.isclose(meta_close, regular, rel_tol=0.01):
            return None
        return px, math.isclose(px, meta_close, rel_tol=1e-9)
    return px, math.isclose(px, regular, rel_tol=1e-5)


def _last_day_closes(bars, sym_to_key: dict[str, str]) -> dict[str, float] | None:
    """{report_key: close of the last 1-minute bar between 04:00 and 20:00 ET}.

    The price Yahoo's bars already hold for the latest trading day: for most
    names the last after-hours print. None when nothing can be read (the
    download failed, the frame is not one column a symbol, the index has no
    zone, no symbol has a bar inside those hours). A symbol with no bar of its
    own is absent, and a share with no entry is not shown at a new night price:
    without its last bar a night trade cannot be told from a price carried over.
    """
    if bars is None or getattr(bars, "empty", True):
        return None
    try:
        closes = bars["Close"]
        et = closes.index.tz_convert(_ET)   # a tz-naive index raises: its hours cannot be trusted
        minutes = et.hour * 60 + et.minute
        day = closes.loc[(minutes >= _PRE_START.hour * 60) & (minutes < _POST_END.hour * 60)]
        out: dict[str, float] = {}
        for sym, key in sym_to_key.items():
            if sym not in day.columns:
                continue
            last = _pos_float(day[sym].dropna().iloc[-1:].squeeze())
            if last is not None:
                out[key] = last
    except Exception:
        return None
    return out or None


def _keep_day_closes(bars, bar_syms: dict[str, str], state: dict) -> None:
    """Keep, for the session, the last bar of each symbol the download brought.
    By symbol first, then to every report key that shares the symbol (SKHY and
    its old alias)."""
    by_sym = _last_day_closes(bars, {sym: sym for sym in bar_syms.values()}) or {}
    state["day_closes"].update(
        {key: by_sym[sym] for key, sym in bar_syms.items() if sym in by_sym})


def _keep_late_day_closes(fut, bar_syms: dict[str, str], state: dict) -> None:
    """Done-callback of the night's bar download. A download that ends after
    its batch's deadline is not thrown away: its bars are kept for the next
    batch. (On the live server the first batches after a restart ran to the
    4-second limit and the bars missed it for several minutes, 2026-12-07.)"""
    # A failed or cancelled download raises here: nothing to keep.
    with contextlib.suppress(Exception):
        _keep_day_closes(fut.result(), bar_syms, state)


def _merge_night(out: dict[str, dict], state: dict) -> dict[str, int]:
    """Turn each quote's working night fields into the three ``ext_*`` fields a
    PRE / POST print uses, or drop them. In place; ``state`` is _night_state's.
    Returns four counts for the caption's hidden note (how many quotes carried
    the field, how many of those were away from the close, how many last bars
    are kept, how many night prices are shown), so a night with no tag can be
    told apart: Yahoo sent no figure, none had moved, or the bars never came.

    A share is first shown at a night price when the figure differs from both
    prices the day's bars end on: the regular close (the flag from _night_price)
    and its last bar's close (within _SAME_PRINT). A share whose last bar is not
    known is not shown at one. Whether Yahoo carries the after-hours price into
    the field on a weekday evening was not known when this was written (on the
    first Sunday night it did not), and on a night with no session nothing
    trades; in both cases the row keeps the regular close and no tag. Once a
    share has been shown at a night price in this session (``state["seen"]``),
    its figure is a night price whatever it equals.
    """
    # The working fields come off every quote before anything else, so none can
    # reach the page whatever happens below.
    pending = [(key, q, q.pop("night_price", None), q.pop("night_at_close", False))
               for key, q in out.items()]
    seen, day_closes = state["seen"], state["day_closes"]
    counts = {"field": 0, "moved": 0, "bars": len(day_closes), "shown": 0}
    for key, q, night_px, at_close in pending:
        night_px, base = _pos_float(night_px), _pos_float(q.get("price"))
        if night_px is None or base is None:
            continue
        counts["field"] += 1
        counts["moved"] += not at_close
        if key not in seen:
            held = day_closes.get(key)
            if at_close or held is None or abs(night_px - held) <= _SAME_PRINT:
                continue
            seen.add(key)
        q["ext_price"] = night_px
        q["ext_chg_pct"] = (night_px - base) / base * 100
        q["ext_session"] = "NIGHT"
        counts["shown"] += 1
    return counts


#: The fund whose last regular trade dates the US session on the page.
_DAY_KEY, _DAY_SYMBOL = "SPY", "SPY"


def _traded_on(tkr, zone):
    """The date, in ``zone``, of the last regular trade. The chart request fast_info has already made holds it, so this
    asks for nothing more. Raises when Yahoo gives none."""
    at = tkr.get_history_metadata()["regularMarketTime"]
    # Seconds in yfinance 1.5; older versions, one of which the site ran on 25 Dec 2026, hand on a time with its zone.
    return (at.astimezone(zone) if hasattr(at, "astimezone") else datetime.fromtimestamp(int(at), zone)).date()


def _session_day(tkr) -> str | None:
    """The New York date of the last regular trade, or None."""
    try:
        return _traded_on(tkr, _ET).isoformat()
    except Exception:
        return None


def _official_close_before(tkr, fi) -> float | None:
    """The official close the day's move is counted from, or None when there is no usable one.

    yfinance takes the last daily row but one. Yahoo can add an empty row for a day that has not traded: then that row
    is the very close ``last_price`` holds, and the move reads 0.00% (the VIX on 25 Dec 2026, a holiday: +0.00% for
    -5.48%). When the last row is empty and the last trade is older than it, the close before the last one is taken.
    The rows are those the figure was read from, so this costs no request.
    """
    prev = _pos_float(getattr(fi, "regular_market_previous_close", None))
    # The rows sit behind a private name of yfinance's: without it the figure stays as it was.
    with contextlib.suppress(Exception):
        closes = fi._get_1y_prices()["Close"]
        if math.isnan(closes.iloc[-1]) and _traded_on(tkr, closes.index.tz) < closes.index[-1].date():
            full = closes.dropna()
            prev = _pos_float(full.iloc[-2]) if len(full) > 1 else None
    return prev


def _fetch_one(yahoo_sym: str, night: bool = False) -> dict | None:
    """Pull last_price + previous_close for a single symbol. None on any error.

    ``night`` (a US symbol while the night session is open) adds the working
    fields ``night_price`` and ``night_at_close`` when Yahoo holds a figure: see
    _night_price. fetch_live_quotes turns them into ``ext_*`` or drops them.
    """
    try:
        import yfinance as yf
    except ImportError:
        return None
    try:
        tkr = yf.Ticker(yahoo_sym)
        fi = tkr.fast_info
        # yfinance FastInfo exposes attributes in snake_case but its .get()
        # uses camelCase keys — use attribute access for consistency across
        # versions.
        last = getattr(fi, "last_price", None)
        prev = getattr(fi, "previous_close", None)
        # yfinance's previous_close is the last hourly bar of the day before: after-hours trading
        # is in it for a US share, and elsewhere it is not the official close either. On 24 Dec 2026 SPY
        # read +0.66% here and +0.79% by the closes; the day after, SK Hynix -0.08% for +0.08%,
        # Infineon +0.74% for +1.12% and gold -0.30% for +0.78%. The daily bars' close is the
        # official one, on every market of the list. previous_close is still read first: its
        # chart request is the one the night figure below is read from.
        prev = _official_close_before(tkr, fi) or prev
        if last is None:
            return None
        last_f = float(last)
        if prev is None or float(prev) == 0:
            # Days-old listing (e.g. SKHYV the week of its IPO): Yahoo has a
            # live print but no previous_close yet. A live price with an
            # unknown Δ beats silently freezing the row at the snapshot.
            quote = {"price": last_f, "chg_pct": None}
        else:
            prev_f = float(prev)
            quote = {
                "price":   last_f,
                "chg_pct": (last_f - prev_f) / prev_f * 100,
            }
        if yahoo_sym == _DAY_SYMBOL:
            quote["us_day"] = _session_day(tkr)
        if night:
            held = _night_price(tkr, last_f)
            if held is not None:
                quote["night_price"], quote["night_at_close"] = held
        return quote
    except Exception:
        return None


@st.cache_data(ttl=60, show_spinner=False)
def fetch_live_quotes() -> dict:
    """Return {report_key: {price, chg_pct}} for every mapped ticker.

    Cached for 60s so a page rerun doesn't hammer Yahoo. Missing or failed
    symbols are simply absent from the dict (caller falls back to snapshot).
    Includes a synthetic "__meta__" entry with the fetch timestamp and the
    number of successful quotes for the freshness caption.
    """
    out: dict[str, dict] = {}
    items = list(TICKER_TO_YAHOO.items())
    if _live_quotes_disabled():
        out["__meta__"] = {
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "n_ok": 0,
            "n_total": len(items),
            "session": None,
        }
        return out
    # One clock read for the whole batch: the session and the night's id must
    # come from the same instant, or a batch that straddles 04:00 would file
    # tonight's shares under tomorrow evening's session.
    now_et = datetime.now(_ET)
    session = _us_session_now(now_et)
    us = _us_symbols(TICKER_TO_YAHOO) if session else {}
    night = session == "NIGHT"
    state = _night_state(_night_session_id(now_et)) if night else None
    # The library is loaded before the clock starts. Loaded by the first of the threads, it took 1.2 s of the 4 on a warm
    # laptop, and on a cold start one quote of 44 came back in time (25 Dec 2026): the page then showed the morning's
    # prices to the visitor who had woken it.
    with contextlib.suppress(ImportError):
        import yfinance  # noqa: F401
    t0 = time.monotonic()
    # Not using the context manager: its __exit__ calls shutdown(wait=True), which
    # would block on stragglers and defeat the deadline. We cancel/return instead.
    pool = ThreadPoolExecutor(max_workers=12)
    night_counts = None
    try:
        # The prepost download rides the same pool and deadline as the
        # fast_info batch; measured ~0.9s, it finishes well inside the batch.
        # At night the bars hold no night trade: the price rides each US
        # symbol's own fast_info fetch (_night_price) and the bars only say
        # which prices are not new (_merge_night). They are asked for only the
        # symbols whose last bar of the day is not yet kept.
        bar_syms = ({key: sym for key, sym in us.items() if key not in state["day_closes"]}
                    if night else us)
        # Two report keys can share one Yahoo symbol (SKHY and its old alias).
        ext_fut = (pool.submit(_fetch_ext_bars, list(dict.fromkeys(bar_syms.values())))
                   if bar_syms else None)
        if night and ext_fut is not None:
            ext_fut.add_done_callback(
                lambda fut: _keep_late_day_closes(fut, bar_syms, state))
        futures = {
            (pool.submit(_fetch_one, sym, night=True) if (night and key in us)
             else pool.submit(_fetch_one, sym)): key
            for key, sym in items
        }
        try:
            for fut in as_completed(futures, timeout=_FETCH_DEADLINE_S):
                quote = fut.result()
                if quote is not None:
                    out[futures[fut]] = quote
        except concurrent.futures.TimeoutError:
            pass  # Yahoo slow/unreachable — keep what completed, fall back for the rest.
        bars = None
        if ext_fut is not None:
            try:
                remaining = max(0.05, _FETCH_DEADLINE_S - (time.monotonic() - t0))
                bars = ext_fut.result(timeout=remaining)
            except Exception:
                bars = None  # ext quotes are garnish — never fail the batch over them
        sym_to_key = {sym: key for key, sym in bar_syms.items()}
        if night:
            # Same three fields as a PRE / POST print, so overlay_live and the
            # renderers need no night-specific branch: the price, its move
            # against the last regular close, and the tag.
            try:
                # Kept here as well as in the download's callback: the callback
                # can run a moment after the result is handed over.
                _keep_day_closes(bars, bar_syms, state)
                night_counts = _merge_night(out, state)
            except Exception:
                # Night prices are garnish too. The working fields must still
                # come off (_merge_night takes them off first; this covers a
                # failure before it ran).
                for q in out.values():
                    q.pop("night_price", None)
                    q.pop("night_at_close", None)
        elif ext_fut is not None:
            try:
                ext = _ext_quotes_from_bars(bars, session, now_et, sym_to_key)
            except Exception:
                ext = {}
            for key, ext_price in ext.items():
                q = out.get(key)
                base = (q or {}).get("price")
                if not q or not base:
                    continue  # no regular quote → no Δ base → skip
                q["ext_price"] = ext_price
                q["ext_chg_pct"] = (ext_price - base) / base * 100
                q["ext_session"] = session
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    # The caption names a session only when a quote on the page carries its tag:
    # on a US holiday, or if Yahoo stops filling the night field, the clock still
    # says PRE / POST / NIGHT and nothing shown is from that session.
    tagged = any(q.get("ext_session") for q in out.values())
    out["__meta__"] = {
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "n_ok": len(out),
        "n_total": len(items),
        "session": session if tagged else None,
    }
    # The date of the US session the regular prices are of, for the caption (None when Yahoo gives none).
    out["__meta__"]["us_day"] = (out.get(_DAY_KEY) or {}).pop("us_day", None)
    if night:
        # By the clock it is the night session: what the batch found, for the
        # caption's hidden note. None when the night step failed.
        out["__meta__"]["night"] = night_counts
    return out


def overlay_live(report: dict, live: dict) -> dict:
    """Return a shallow copy of `report` with live price + chg_pct overlaid.

    Mutates only the `price` and `chg_pct` fields inside each benchmark and
    watchlist entry. All other snapshot fields (sma50, rsi, 1mo_pct, …) are
    left as-is — they're computed off historical bars and would be misleading
    if we partially refreshed them.
    """
    if not live:
        return report

    def _apply(entry: dict, q: dict) -> dict:
        ne = dict(entry)
        if q.get("ext_price"):
            # Extended session: show the pre/post/night print, Δ vs last
            # regular close (matches IBKR / Yahoo's own pre-market %), and tag
            # the entry so renderers can mark it PRE/POST/NIGHT. The regular session's
            # own price and move stay beside it for the Watchlist, which shows both.
            ne["day_price"], ne["day_chg_pct"] = q.get("price"), q.get("chg_pct")
            ne["price"] = q["ext_price"]
            ne["chg_pct"] = q["ext_chg_pct"]
            ne["live_session"] = q.get("ext_session")
        else:
            ne["price"] = q["price"]
            ne["chg_pct"] = q["chg_pct"]
        return ne

    out = dict(report)
    benchmarks = dict(report.get("benchmarks", {}))
    for key, b in list(benchmarks.items()):
        q = live.get(key)
        if not q:
            continue
        benchmarks[key] = _apply(b, q)
    out["benchmarks"] = benchmarks

    watchlist = dict(report.get("watchlist", {}))
    for key, d in list(watchlist.items()):
        q = live.get(key)
        if not q:
            continue
        watchlist[key] = _apply(d, q)
    out["watchlist"] = watchlist
    return out
