"""Tests for the live-price overlay and the safe CSV reader."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

from lib.data_loader import _safe_read_csv
from live_prices import overlay_live

_ET = ZoneInfo("America/New_York")


def _report():
    return {
        "benchmarks": {"SPY": {"price": 500.0, "chg_pct": 0.1, "rsi": 55}},
        "watchlist": {
            "AMD": {"price": 100.0, "chg_pct": 1.0, "currency": "USD", "rsi_14": 60},
            "D05_SI": {"price": 40.0, "chg_pct": 0.5, "currency": "SGD"},
        },
    }


def test_overlay_updates_price_and_chg_only():
    rpt = _report()
    live = {"SPY": {"price": 510.0, "chg_pct": 2.0},
            "AMD": {"price": 105.0, "chg_pct": 5.0}}
    out = overlay_live(rpt, live)
    assert out["benchmarks"]["SPY"]["price"] == 510.0
    assert out["benchmarks"]["SPY"]["rsi"] == 55          # frozen field untouched
    assert out["watchlist"]["AMD"]["price"] == 105.0
    assert out["watchlist"]["AMD"]["rsi_14"] == 60        # frozen field untouched


def test_overlay_partial_fill_leaves_unmatched_frozen():
    rpt = _report()
    out = overlay_live(rpt, {"AMD": {"price": 105.0, "chg_pct": 5.0}})
    assert out["watchlist"]["D05_SI"]["price"] == 40.0    # no live → frozen


def test_overlay_does_not_mutate_input():
    rpt = _report()
    overlay_live(rpt, {"AMD": {"price": 999.0, "chg_pct": 9.0}})
    assert rpt["watchlist"]["AMD"]["price"] == 100.0      # original untouched


def test_overlay_empty_live_returns_report():
    rpt = _report()
    assert overlay_live(rpt, {}) is rpt


def test_fetch_live_quotes_disabled_by_env(monkeypatch):
    """LIVE_QUOTES_DISABLED=1 must skip every fetch attempt entirely.

    The visual harness relies on this: a dead proxy makes each fetch FAIL fast,
    but yfinance's per-ticker fallback chain keeps the worker threads hot-looping
    retries, starving the script thread and stalling first render past the
    harness's settle timeout."""
    import live_prices

    calls = []
    monkeypatch.setattr(live_prices, "_fetch_one", lambda sym: calls.append(sym))
    monkeypatch.setenv("LIVE_QUOTES_DISABLED", "1")
    live_prices.fetch_live_quotes.clear()  # st.cache_data — don't serve a stale entry
    out = live_prices.fetch_live_quotes()
    live_prices.fetch_live_quotes.clear()  # don't poison later tests' cache
    assert calls == [], "a fetch was attempted despite LIVE_QUOTES_DISABLED"
    assert out["__meta__"]["n_ok"] == 0
    assert {k: v for k, v in out.items() if k != "__meta__"} == {}


# ── Extended-hours (PRE/POST) quotes ───────────────────────────────────

def test_us_session_now_windows():
    from live_prices import _us_session_now
    mon = 13  # 2026-07-13 is a Monday
    assert _us_session_now(datetime(2026, 7, mon, 4, 0, tzinfo=_ET)) == "PRE"
    assert _us_session_now(datetime(2026, 7, mon, 9, 29, tzinfo=_ET)) == "PRE"
    assert _us_session_now(datetime(2026, 7, mon, 9, 30, tzinfo=_ET)) is None
    assert _us_session_now(datetime(2026, 7, mon, 15, 59, tzinfo=_ET)) is None
    assert _us_session_now(datetime(2026, 7, mon, 16, 0, tzinfo=_ET)) == "POST"
    assert _us_session_now(datetime(2026, 7, mon, 19, 59, tzinfo=_ET)) == "POST"
    assert _us_session_now(datetime(2026, 7, mon, 20, 0, tzinfo=_ET)) is None
    # Before 04:00 on a weekday is the night session since 2026-12-06
    # (tests/test_night_session.py has its windows).
    assert _us_session_now(datetime(2026, 7, mon, 3, 59, tzinfo=_ET)) == "NIGHT"
    # Sunday morning: no session of any kind
    assert _us_session_now(datetime(2026, 7, 12, 5, 0, tzinfo=_ET)) is None


def test_us_symbols_excludes_foreign_futures_indices():
    from live_prices import _us_symbols
    mapping = {
        "NVDA": "NVDA", "SPY": "SPY",
        "D05_SI": "D05.SI", "IFX_DE": "IFX.DE",   # foreign listings
        "WTI": "CL=F", "VIX": "^VIX",              # futures / index
        "DXY": "DX-Y.NYB",                          # dash + dot
    }
    assert _us_symbols(mapping) == {"NVDA": "NVDA", "SPY": "SPY"}


def _bars(index, data):
    """Synthetic yf.download-shaped frame: (field, ticker) MultiIndex columns."""
    cols = pd.MultiIndex.from_product([["Close"], list(data)])
    return pd.DataFrame(
        {("Close", sym): vals for sym, vals in data.items()},
        index=pd.DatetimeIndex(index),
    )[cols]


def test_ext_quotes_from_bars_picks_in_window_only():
    from live_prices import _ext_quotes_from_bars
    now = datetime(2026, 7, 13, 5, 30, tzinfo=_ET)  # Monday, PRE session
    idx = [
        datetime(2026, 7, 10, 15, 59, tzinfo=_ET),  # Friday regular (stale)
        datetime(2026, 7, 13, 4, 30, tzinfo=_ET),   # Monday pre-market
        datetime(2026, 7, 13, 5, 0, tzinfo=_ET),    # Monday pre-market (later)
    ]
    bars = _bars(idx, {
        "NVDA": [210.9, 209.0, 208.0],
        "AMD": [557.9, None, None],       # no in-window trade → absent
        "MU": [979.3, 930.0, None],       # NaN tail → earlier in-window bar
    })
    out = _ext_quotes_from_bars(bars, "PRE", now, {"NVDA": "NVDA", "AMD": "AMD", "MU": "MU"})
    assert out == {"NVDA": 208.0, "MU": 930.0}


def test_ext_quotes_from_bars_all_stale_returns_empty():
    from live_prices import _ext_quotes_from_bars
    now = datetime(2026, 7, 13, 5, 30, tzinfo=_ET)
    idx = [datetime(2026, 7, 10, 15, 59, tzinfo=_ET)]
    bars = _bars(idx, {"NVDA": [210.9]})
    assert _ext_quotes_from_bars(bars, "PRE", now, {"NVDA": "NVDA"}) == {}


def test_fetch_one_missing_prev_close_falls_back_to_price_only(monkeypatch):
    """A days-old listing (SKHYV) has last_price but no previous_close yet:
    show the live price with an unknown Δ instead of dropping the quote."""
    import sys
    import types

    import live_prices

    class _FI:
        last_price = 168.01
        previous_close = None

    class _Ticker:
        def __init__(self, sym):
            self.fast_info = _FI()

    stub = types.SimpleNamespace(Ticker=_Ticker)
    monkeypatch.setitem(sys.modules, "yfinance", stub)
    assert live_prices._fetch_one("SKHYV") == {"price": 168.01, "chg_pct": None}


def test_a_days_move_is_counted_from_the_official_close_on_every_market(monkeypatch):
    """previous_close is the last hourly bar of the day before (yfinance), not the official close: SPY read +0.66% for
    +0.79% on 24 Dec 2026, SK Hynix -0.08% for +0.08% on the 25th. Without a usable official one the old figure stays."""
    import sys
    import types

    import live_prices

    class _FI:
        last_price, previous_close, regular_market_previous_close = 740.23, 735.36, 734.44

    monkeypatch.setitem(sys.modules, "yfinance", types.SimpleNamespace(Ticker=lambda sym: types.SimpleNamespace(fast_info=_FI())))
    for symbol in ("SPY", "000660.KS", "IFX.DE", "D05.SI", "GC=F", "^VIX"):
        assert round(live_prices._fetch_one(symbol)["chg_pct"], 2) == 0.79
    for missing in (None, float("nan"), 0.0):
        monkeypatch.setattr(_FI, "regular_market_previous_close", missing)
        assert round(live_prices._fetch_one("SPY")["chg_pct"], 2) == 0.66


def test_an_empty_row_for_a_day_not_traded_is_not_the_day_before(monkeypatch):
    """25 Dec 2026, a holiday: Yahoo had an empty row for the VIX, and Thursday's close was compared with itself (+0.00% for
    -5.48%). Once the new day trades, the last full row is the close before it."""
    import sys
    import types

    import live_prices

    days = pd.DatetimeIndex(["2026-12-23", "2026-12-24", "2026-12-25"], tz="America/New_York")

    def ticker(rows, last, traded, index=days):
        fi = types.SimpleNamespace(last_price=last, previous_close=None, regular_market_previous_close=rows[-2],
                                   _get_1y_prices=lambda: pd.DataFrame({"Close": rows}, index=index))
        at = datetime.fromisoformat(traded).replace(tzinfo=ZoneInfo("America/New_York"))
        # yfinance 1.5 gives seconds, an older version a time with its zone
        for stamp in (int(at.timestamp()), pd.Timestamp(at)):
            tkr = types.SimpleNamespace(fast_info=fi, get_history_metadata=lambda stamp=stamp: {"regularMarketTime": stamp})
            monkeypatch.setitem(sys.modules, "yfinance", types.SimpleNamespace(Ticker=lambda sym, tkr=tkr: tkr))
            yield round(live_prices._fetch_one("^VIX")["chg_pct"], 2)

    nan = float("nan")
    assert set(ticker([15.68, 14.82, nan], 14.82, "2026-12-24T13:15")) == {-5.48}
    # the new day trades and its row is still empty: the last full row is the day before
    assert set(ticker([15.68, 14.82, nan], 15.00, "2026-12-25T09:31")) == {1.21}
    # an ordinary day, every row full
    assert set(ticker([17.35, 15.68, 14.82], 14.82, "2026-12-25T13:15")) == {-5.48}
    # one full row only: no close before it, so no move is made up
    fi = types.SimpleNamespace(last_price=14.82, previous_close=None, regular_market_previous_close=14.82,
                               _get_1y_prices=lambda: pd.DataFrame({"Close": [14.82, nan]}, index=days[1:]))
    tkr = types.SimpleNamespace(fast_info=fi, get_history_metadata=lambda: {
        "regularMarketTime": int(datetime(2026, 12, 24, 13, 15, tzinfo=ZoneInfo("America/New_York")).timestamp())})
    assert live_prices._official_close_before(tkr, fi) is None


def test_fetch_live_quotes_merges_ext_quotes(monkeypatch):
    import live_prices as lp

    monkeypatch.setattr(lp, "_us_session_now", lambda now=None: "PRE")
    monkeypatch.setattr(lp, "_fetch_one", lambda sym: {"price": 100.0, "chg_pct": 1.0})
    monkeypatch.setattr(lp, "_fetch_ext_bars", lambda syms: object())
    monkeypatch.setattr(
        lp, "_ext_quotes_from_bars",
        lambda bars, session, now, sym_to_key: {"NVDA": 98.0},
    )
    lp.fetch_live_quotes.clear()
    out = lp.fetch_live_quotes()
    lp.fetch_live_quotes.clear()
    assert out["NVDA"]["ext_price"] == 98.0
    assert out["NVDA"]["ext_session"] == "PRE"
    assert abs(out["NVDA"]["ext_chg_pct"] - (-2.0)) < 1e-9
    assert out["__meta__"]["session"] == "PRE"
    # non-US names got no ext fields
    assert "ext_price" not in out.get("D05_SI", {})


def test_fetch_live_quotes_no_session_skips_ext(monkeypatch):
    import live_prices as lp

    called = []
    monkeypatch.setattr(lp, "_us_session_now", lambda now=None: None)
    monkeypatch.setattr(lp, "_fetch_one", lambda sym: {"price": 100.0, "chg_pct": 1.0})
    monkeypatch.setattr(lp, "_fetch_ext_bars", lambda syms: called.append(syms))
    lp.fetch_live_quotes.clear()
    out = lp.fetch_live_quotes()
    lp.fetch_live_quotes.clear()
    assert called == []
    assert out["__meta__"]["session"] is None


def test_overlay_ext_fields_win_and_tag_session():
    rpt = _report()
    live = {"AMD": {"price": 105.0, "chg_pct": 5.0,
                    "ext_price": 103.0, "ext_chg_pct": 3.0, "ext_session": "PRE"},
            "SPY": {"price": 510.0, "chg_pct": 2.0}}
    out = overlay_live(rpt, live)
    assert out["watchlist"]["AMD"]["price"] == 103.0
    assert out["watchlist"]["AMD"]["chg_pct"] == 3.0
    assert out["watchlist"]["AMD"]["live_session"] == "PRE"
    assert out["watchlist"]["AMD"]["rsi_14"] == 60          # frozen field untouched
    assert "live_session" not in out["benchmarks"]["SPY"]   # no ext → no tag
    assert rpt["watchlist"]["AMD"]["price"] == 100.0        # input not mutated


def test_overlay_none_chg_pct_is_carried():
    """SKHYV-style quote: live price, unknown Δ."""
    rpt = _report()
    out = overlay_live(rpt, {"AMD": {"price": 105.0, "chg_pct": None}})
    assert out["watchlist"]["AMD"]["price"] == 105.0
    assert out["watchlist"]["AMD"]["chg_pct"] is None


def test_safe_read_csv_missing_file_returns_empty(tmp_path):
    assert _safe_read_csv(tmp_path / "nope.csv").empty


def test_safe_read_csv_malformed_returns_empty(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_bytes(b"\xff\xfe\x00\x00 not,a,valid\ncsv\x00file")
    out = _safe_read_csv(bad)
    assert isinstance(out, pd.DataFrame)  # never raises


def test_the_us_sessions_date_comes_from_the_fund_that_dates_the_page():
    import live_prices

    class _Dated:
        def __init__(self, stamp):
            self.stamp = stamp

        def get_history_metadata(self):
            return {"regularMarketTime": self.stamp}

    assert live_prices._session_day(_Dated(1798135200)) == "2026-12-24"        # 13:00 New York, an early close
    assert live_prices._session_day(_Dated(None)) is None
    assert live_prices._session_day(object()) is None


def test_the_session_date_is_read_from_seconds_and_from_a_time_with_its_zone():
    """yfinance 1.5 gives seconds, older versions a Timestamp: the live page had no session date on 25 Dec 2026."""
    import live_prices

    class Tkr:
        def __init__(self, at):
            self.at = at

        def get_history_metadata(self):
            return {"regularMarketTime": self.at}

    seconds = 1798135200                                                     # 24 Dec 2026, 13:00 New York
    assert live_prices._session_day(Tkr(seconds)) == "2026-12-24"
    for zone in ("America/New_York", "UTC", "Asia/Singapore"):               # in Singapore it is the 25th by then
        assert live_prices._session_day(Tkr(pd.Timestamp(seconds, unit="s", tz=zone))) == "2026-12-24"
    assert live_prices._session_day(Tkr(None)) is None


def test_the_library_is_loaded_before_the_clock_of_the_batch_starts():
    from pathlib import Path

    import live_prices
    src = Path(live_prices.__file__).read_text(encoding="utf-8")
    body = src[src.index("def fetch_live_quotes"):]
    assert body.index("import yfinance") < body.index("t0 = time.monotonic()")
