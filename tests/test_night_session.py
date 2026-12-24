"""The US night session (shown 20:05 to 04:00 New York, since 2026-12-06) on the live overlay.

Yahoo returns no bars for the session; the price is the chart metadata's
``fulldayPrice``, read through ``live_prices._night_price``. These tests pin the
clock window, the read, which night prices are shown (``_merge_night``), what is
kept for the session (``_night_state``), the merge into the same three ``ext_*``
fields a PRE / POST print uses, and the words each surface shows.
"""
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pandas as pd
import pytest
import streamlit as st

import live_prices as lp

_ET = ZoneInfo("America/New_York")
_SID = "2026-12-06"     # a night session's id: its opening date
_PLAIN = {"price": 100.0, "chg_pct": 1.0}


@pytest.fixture(autouse=True)
def _forget_the_night(monkeypatch):
    """Each test starts with nothing kept from a night session."""
    monkeypatch.setattr(lp, "_night", {"id": None, "seen": set(), "day_closes": {}})


def _at(day, hour, minute=0):
    """December 2026: the 6th is a Sunday, the 7th a Monday ... the 12th a Saturday."""
    return datetime(2026, 12, day, hour, minute, tzinfo=_ET)


# ── The clock ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("when, expected", [
    (_at(6, 19, 59), None),      # Sunday, before the week's first session
    (_at(6, 20, 4), None),
    (_at(6, 20, 5), "NIGHT"),    # Sunday 20:05: the window opens
    (_at(6, 21, 0), "NIGHT"),
    (_at(7, 0, 0), "NIGHT"),     # midnight
    (_at(7, 0, 5), "NIGHT"),     # Monday 00:05, the daily report's run time
    (_at(7, 3, 59), "NIGHT"),
    (_at(7, 4, 0), "PRE"),       # pre-market takes over at 04:00
    (_at(7, 9, 30), None),       # regular hours
    (_at(7, 16, 0), "POST"),
    (_at(7, 19, 59), "POST"),
    (_at(7, 20, 0), None),       # five minutes with no session named
    (_at(7, 20, 4), None),
    (datetime(2026, 12, 7, 20, 4, 59, tzinfo=_ET), None),    # to the second
    (_at(7, 20, 5), "NIGHT"),    # Yahoo's figure moves from 20:00 (logged 2026-12-07)
    (_at(7, 20, 59), "NIGHT"),
    (_at(7, 21, 0), "NIGHT"),
    (_at(8, 20, 30), "NIGHT"),   # Tuesday evening, inside the first hour
    (_at(8, 21, 0), "NIGHT"),
    (_at(9, 20, 4), None),       # Wednesday
    (_at(9, 20, 30), "NIGHT"),
    (_at(10, 20, 5), "NIGHT"),   # Thursday
    (_at(9, 2, 0), "NIGHT"),     # Wednesday before 04:00
    (_at(9, 21, 30), "NIGHT"),   # Wednesday evening
    (_at(10, 23, 0), "NIGHT"),   # Thursday evening: the week's last session
    (_at(11, 3, 59), "NIGHT"),   # Friday before 04:00: still that session
    (_at(11, 19, 59), "POST"),
    (_at(11, 20, 0), None),      # Friday 20:00: the week is over
    (_at(11, 20, 5), None),      # Friday evening: none opens
    (_at(11, 21, 0), None),
    (_at(12, 2, 0), None),       # Saturday
    (_at(12, 22, 0), None),
    (_at(6, 3, 0), None),        # Sunday before dawn
])
def test_session_by_the_clock(when, expected):
    assert lp._us_session_now(when) == expected


def test_session_is_read_on_the_new_york_clock_whatever_zone_is_passed():
    # 02:30 UTC on Tuesday 8 Dec is 21:30 Monday in New York (winter, UTC-5)
    assert lp._us_session_now(datetime(2026, 12, 8, 2, 30, tzinfo=timezone.utc)) == "NIGHT"
    # 13:05 in Singapore on Monday 7 Dec is 00:05 in New York
    sgt = ZoneInfo("Asia/Singapore")
    assert lp._us_session_now(datetime(2026, 12, 7, 13, 5, tzinfo=sgt)) == "NIGHT"
    # summer time (UTC-4): 00:02 UTC on Tuesday 14 Jul 2026 is 20:02 Monday, before the
    # window; at 00:30 UTC it is 20:30 and the window is open
    assert lp._us_session_now(datetime(2026, 7, 14, 0, 2, tzinfo=timezone.utc)) is None
    assert lp._us_session_now(datetime(2026, 7, 14, 0, 30, tzinfo=timezone.utc)) == "NIGHT"


@pytest.mark.parametrize("when, expected", [
    (_at(6, 20, 5), "2026-12-06-early"),   # Sunday evening: the window opens
    (_at(6, 20, 34), "2026-12-06-early"),
    (datetime(2026, 12, 6, 20, 34, 59, tzinfo=_ET), "2026-12-06-early"),
    (_at(6, 20, 35), "2026-12-06"),    # the bars have settled: the night's own id
    (_at(6, 21, 0), "2026-12-06"),
    (_at(7, 0, 5), "2026-12-06"),      # after midnight it is still Sunday's session
    (_at(7, 3, 59), "2026-12-06"),
    (_at(7, 20, 5), "2026-12-07-early"),   # Monday evening: a new one
    (_at(7, 20, 35), "2026-12-07"),
    (_at(7, 21, 0), "2026-12-07"),
    (datetime(2026, 7, 14, 0, 30, tzinfo=timezone.utc), "2026-07-13-early"),  # 20:30 Monday, summer
    (datetime(2026, 12, 7, 5, 5, tzinfo=timezone.utc), "2026-12-06"),   # 00:05 New York
    (datetime(2026, 7, 14, 1, 30, tzinfo=timezone.utc), "2026-07-13"),  # 21:30 Monday, summer
    (datetime(2026, 7, 14, 7, 30, tzinfo=timezone.utc), "2026-07-13"),  # 03:30 Tuesday, summer
])
def test_night_session_id_is_the_evening_it_opened(when, expected):
    assert lp._night_session_id(when) == expected


def test_what_was_kept_before_the_bars_settled_is_dropped_at_2035():
    """Yahoo's 1-minute bars are still arriving for half an hour after 20:00, so a share
    taken for a night trade against an unfinished bar must not keep the tag all night."""
    early = lp._night_state(lp._night_session_id(_at(7, 20, 6)))
    early["seen"].add("KLIC")
    early["day_closes"]["KLIC"] = 58.76          # the 16:00 bar: the 19:14 bar had not arrived
    assert lp._night_state(lp._night_session_id(_at(7, 20, 34))) is early
    settled = lp._night_state(lp._night_session_id(_at(7, 20, 35)))
    assert settled is not early
    assert settled == {"id": "2026-12-07", "seen": set(), "day_closes": {}}
    # and that state is the one kept to 04:00
    assert lp._night_state(lp._night_session_id(_at(8, 3, 59))) is settled


def test_night_state_is_kept_for_a_session_and_emptied_for_the_next():
    state = lp._night_state(_SID)
    state["seen"].add("NOK")
    state["day_closes"]["NOK"] = 7.75
    again = lp._night_state(_SID)
    assert again["seen"] == {"NOK"} and again["day_closes"] == {"NOK": 7.75}
    nxt = lp._night_state("2026-12-07")
    assert nxt == {"id": "2026-12-07", "seen": set(), "day_closes": {}}
    # a new dictionary: one still held from the last session is left as it was
    assert nxt is not state and state["seen"] == {"NOK"} and state["id"] == _SID
    assert lp._night_state("2026-12-07") is nxt


# ── Reading the field ──────────────────────────────────────────────────

class _Tkr:
    """A yfinance Ticker stand-in: only the metadata read."""

    def __init__(self, md):
        self._md = md
        self.reads = 0

    def get_history_metadata(self):
        self.reads += 1
        if isinstance(self._md, Exception):
            raise self._md
        return self._md


def test_night_price_reads_the_fullday_field():
    assert lp._night_price(_Tkr({"fulldayPrice": 136.46}), 138.81) == (136.46, False)
    md = {"fulldayPrice": 136.46, "regularMarketPrice": 138.81}
    assert lp._night_price(_Tkr(md), 138.80999755859375) == (136.46, False)


def test_night_price_flags_a_figure_equal_to_the_regular_close():
    # fast_info hands back 138.80999755859375 for a 138.81 close
    assert lp._night_price(_Tkr({"fulldayPrice": 138.81}), 138.80999755859375) == (138.81, True)
    # Yahoo rounds its own two fields alike, fast_info's close differently
    # (seen on SITM, 2026-12-07): at the close, not a move of 0.00%.
    md = {"fulldayPrice": 141.437, "regularMarketPrice": 141.437}
    assert lp._night_price(_Tkr(md), 141.4365234375) == (141.437, True)
    # and with no close in the metadata, the rounding allowance alone decides
    assert lp._night_price(_Tkr({"fulldayPrice": 141.437}), 141.4365234375) == (141.437, True)


def test_night_price_with_a_metadata_close_is_tested_against_it_exactly():
    # One cent on a $728 fund (0.0014%) is a night price. An allowance wide
    # enough for fast_info's rounding must not be applied here (first outside
    # review, finding 1).
    md = {"fulldayPrice": 728.09, "regularMarketPrice": 728.08}
    assert lp._night_price(_Tkr(md), 728.0800170898438) == (728.09, False)
    md = {"fulldayPrice": 7.97, "regularMarketPrice": 7.96}
    assert lp._night_price(_Tkr(md), 7.96) == (7.97, False)
    # The two cases that tell this branch from the rounding allowance (second
    # outside review, finding 8): one cent on a $1,500 share is 0.0007%, inside
    # the allowance, and still a night price;
    md = {"fulldayPrice": 1500.01, "regularMarketPrice": 1500.00}
    assert lp._night_price(_Tkr(md), 1500.00) == (1500.01, False)
    # and a figure equal to the metadata's close is at the close even when
    # fast_info's close sits 0.03% away, outside the allowance.
    md = {"fulldayPrice": 141.44, "regularMarketPrice": 141.44}
    assert lp._night_price(_Tkr(md), 141.40) == (141.44, True)


def test_night_price_without_a_metadata_close_allows_only_for_rounding():
    # 141.437 against 141.4365234375 is 0.0003% apart: rounding, at the close.
    assert lp._night_price(_Tkr({"fulldayPrice": 141.437}), 141.4365234375) == (141.437, True)
    # 728.12 against 728.08 is 0.005% apart: a night price.
    md = {"fulldayPrice": 728.12, "regularMarketPrice": "n/a"}
    assert lp._night_price(_Tkr(md), 728.08) == (728.12, False)


def test_night_price_is_refused_when_the_two_closes_disagree():
    # A split day: the metadata's close is already in new shares (141.44), the
    # base the move would be measured from is not (424.31). No night price.
    md = {"fulldayPrice": 140.0, "regularMarketPrice": 141.44}
    assert lp._night_price(_Tkr(md), 424.31) is None
    # within 1% the two agree
    md = {"fulldayPrice": 140.0, "regularMarketPrice": 141.44}
    assert lp._night_price(_Tkr(md), 141.0) == (140.0, False)


@pytest.mark.parametrize("md", [
    {}, None, {"fulldayPrice": None}, {"fulldayPrice": "n/a"},
    {"fulldayPrice": float("nan")}, {"fulldayPrice": 0}, {"fulldayPrice": -1.0},
    {"fulldayPrice": float("inf")},
    RuntimeError("Yahoo unreachable"),
])
def test_night_price_fails_soft(md):
    assert lp._night_price(_Tkr(md), 138.81) is None


@pytest.mark.parametrize("regular", [float("nan"), 0.0, -5.0, None])
def test_night_price_needs_a_usable_close_to_measure_from(regular):
    tkr = _Tkr({"fulldayPrice": 136.46})
    assert lp._night_price(tkr, regular) is None
    assert tkr.reads == 0


def _stub_yfinance(monkeypatch, tickers, md, prev=150.57):
    """A yfinance stand-in whose Ticker records the order of its reads."""
    import sys
    import types

    class _FI:
        def __init__(self, order):
            self._order = order

        @property
        def last_price(self):
            self._order.append("last_price")
            return 138.81

        @property
        def previous_close(self):
            self._order.append("previous_close")
            return prev

    class _Ticker(_Tkr):
        def __init__(self, sym):
            super().__init__(md)
            self.order = []
            self.fast_info = _FI(self.order)
            tickers.append(self)

        def get_history_metadata(self):
            self.order.append("metadata")
            return super().get_history_metadata()

    monkeypatch.setitem(sys.modules, "yfinance", types.SimpleNamespace(Ticker=_Ticker))


def test_fetch_one_adds_the_night_fields_only_when_asked(monkeypatch):
    made = []
    _stub_yfinance(monkeypatch, made, {"fulldayPrice": 136.46})
    plain = lp._fetch_one("NVDA")
    assert "night_price" not in plain and "night_at_close" not in plain
    assert made[-1].reads == 0            # no metadata read outside the night session
    night = lp._fetch_one("NVDA", night=True)
    assert night["night_price"] == 136.46 and night["night_at_close"] is False
    assert night["price"] == 138.81      # the regular close stays the base
    assert night["chg_pct"] == plain["chg_pct"]
    assert len(made) == 2                 # one Ticker a call: the metadata read is its own
    # The metadata is read after fast_info has made the chart requests: read
    # first, it would cost a request of its own for each symbol.
    assert made[-1].order == ["last_price", "previous_close", "metadata"]


def test_fetch_one_keeps_the_regular_quote_when_the_night_read_fails(monkeypatch):
    made = []
    _stub_yfinance(monkeypatch, made, RuntimeError("Yahoo unreachable"))
    assert lp._fetch_one("NVDA", night=True) == lp._fetch_one("NVDA")
    _stub_yfinance(monkeypatch, made, {})
    assert "night_price" not in lp._fetch_one("NVDA", night=True)


def test_fetch_one_night_fields_on_a_listing_with_no_previous_close(monkeypatch):
    _stub_yfinance(monkeypatch, [], {"fulldayPrice": 136.46}, prev=None)
    assert lp._fetch_one("NVDA", night=True) == {
        "price": 138.81, "chg_pct": None, "night_price": 136.46, "night_at_close": False}


# ── The day's last bar ─────────────────────────────────────────────────

def _bars(index, data):
    """Synthetic yf.download-shaped frame: (field, ticker) MultiIndex columns."""
    cols = pd.MultiIndex.from_product([["Close"], list(data)])
    return pd.DataFrame(
        {("Close", sym): vals for sym, vals in data.items()},
        index=pd.DatetimeIndex(index),
    )[cols]


def test_last_day_closes_takes_the_last_bar_between_0400_and_2000():
    idx = [_at(4, 15, 59), _at(4, 16, 0), _at(4, 19, 59),
           _at(4, 21, 30)]              # a bar after 20:00, should Yahoo ever send one
    bars = _bars(idx, {
        "NVDA": [138.9, 138.81, 133.63, 136.0],   # the 19:59 after-hours print
        "KLIC": [60.4, 61.5, None, None],         # last traded at 16:00
        "PLAB": [None, None, None, 26.0],         # no bar inside the hours
    })
    out = lp._last_day_closes(bars, {"NVDA": "NVDA", "KLIC": "KLIC", "PLAB": "PLAB",
                                     "MU": "MU"})
    assert out == {"NVDA": 133.63, "KLIC": 61.5}


def test_last_day_closes_reads_the_hours_on_the_new_york_clock():
    # Yahoo's frames are indexed in UTC: 00:59 UTC on Saturday is Friday 19:59
    # in New York (the last after-hours minute), 02:30 UTC is 21:30.
    idx = [datetime(2026, 12, 5, 0, 59, tzinfo=timezone.utc),
           datetime(2026, 12, 5, 2, 30, tzinfo=timezone.utc)]
    bars = _bars(idx, {"NVDA": [133.63, 136.0]})
    assert lp._last_day_closes(bars, {"NVDA": "NVDA"}) == {"NVDA": 133.63}


def test_last_day_closes_none_when_nothing_can_be_read():
    assert lp._last_day_closes(None, {"NVDA": "NVDA"}) is None
    assert lp._last_day_closes(pd.DataFrame(), {"NVDA": "NVDA"}) is None
    assert lp._last_day_closes(object(), {"NVDA": "NVDA"}) is None
    naive = _bars([datetime(2026, 12, 4, 19, 59)], {"NVDA": [133.63]})
    assert lp._last_day_closes(naive, {"NVDA": "NVDA"}) is None      # no zone on the index
    late = _bars([_at(4, 21, 30)], {"NVDA": [136.0]})
    assert lp._last_day_closes(late, {"NVDA": "NVDA"}) is None       # nothing inside the hours
    # rows inside the hours and not one price in them (second review, finding 1)
    blank = _bars([_at(4, 16, 0), _at(4, 19, 59)], {"NVDA": [None, None]})
    assert lp._last_day_closes(blank, {"NVDA": "NVDA"}) is None
    # none of the symbols asked for is in the frame
    other = _bars([_at(4, 19, 59)], {"AMD": [441.0]})
    assert lp._last_day_closes(other, {"NVDA": "NVDA"}) is None


def test_last_day_closes_never_raises_on_a_frame_of_another_shape():
    # one symbol, flat columns: "Close" is a Series, which has no columns
    flat = pd.DataFrame({"Close": [133.63], "Open": [133.0]},
                        index=pd.DatetimeIndex([_at(4, 19, 59)]))
    assert lp._last_day_closes(flat, {"NVDA": "NVDA"}) is None
    # the same column twice, and a price that is not a number: each is left
    # out, and a good column beside them is still read
    cols = pd.MultiIndex.from_tuples([("Close", "NVDA"), ("Close", "NVDA"), ("Close", "AMD"),
                                      ("Close", "MU")])
    odd = pd.DataFrame([[133.63, 133.7, "n/a", 709.2]], columns=cols,
                       index=pd.DatetimeIndex([_at(4, 19, 59)]))
    assert lp._last_day_closes(odd, {"NVDA": "NVDA", "AMD": "AMD", "MU": "MU"}) == {"MU": 709.2}
    assert lp._last_day_closes(odd, {"NVDA": "NVDA", "AMD": "AMD"}) is None
    # a zero or negative close is not a price
    bad = _bars([_at(4, 19, 59)], {"NVDA": [0.0], "AMD": [-1.0], "MU": [709.2]})
    assert lp._last_day_closes(bad, {"NVDA": "NVDA", "AMD": "AMD", "MU": "MU"}) == {"MU": 709.2}


# ── Which night prices are shown ───────────────────────────────────────

def _state(day_closes=None, seen=()):
    return {"id": _SID, "seen": set(seen), "day_closes": dict(day_closes or {})}


def _q(night_price=None, at_close=False):
    q = dict(_PLAIN)
    if night_price is not None:
        q["night_price"], q["night_at_close"] = night_price, at_close
    return q


def test_merge_night_shows_a_price_that_differs_from_the_close_and_the_last_bar():
    out = {"NVDA": _q(98.0), "KLIC": _q(101.5), "PLAB": _q(), "AMZN": _q(97.0),
           "MSFT": _q(100.0, at_close=True)}
    state = _state({"NVDA": 97.2, "KLIC": 101.4961, "MSFT": 99.0})
    lp._merge_night(out, state)
    assert out["NVDA"] == {"price": 100.0, "chg_pct": 1.0, "ext_price": 98.0,
                           "ext_chg_pct": pytest.approx(-2.0), "ext_session": "NIGHT"}
    # within half a cent of the last after-hours bar: that bar's price carried
    # over, not a night trade. The row keeps the regular close and no tag.
    assert out["KLIC"] == _PLAIN
    assert out["PLAB"] == _PLAIN
    # at the regular close, and not seen trading tonight: no night price known
    assert out["MSFT"] == _PLAIN
    # its last bar is not known (a partial download): a night trade cannot be
    # told from a price carried over, so none is shown (second review, finding 2)
    assert out["AMZN"] == _PLAIN
    assert state["seen"] == {"NVDA"}


def test_merge_night_counts_what_it_found():
    out = {"NVDA": _q(98.0), "KLIC": _q(101.5), "PLAB": _q(), "AMZN": _q(97.0),
           "MSFT": _q(100.0, at_close=True), "BAD": _q(float("nan"))}
    counts = lp._merge_night(out, _state({"NVDA": 97.2, "KLIC": 101.4961, "MSFT": 99.0}))
    # four quotes carried a figure (not PLAB, not the NaN), three of them away
    # from the close; three last bars kept; one night price shown
    assert counts == {"field": 4, "moved": 3, "bars": 3, "shown": 1}
    assert lp._merge_night({}, _state()) == {"field": 0, "moved": 0, "bars": 0, "shown": 0}


def test_merge_night_a_cent_from_the_last_bar_is_a_night_price():
    out = {"NVDA": _q(133.64)}
    lp._merge_night(out, _state({"NVDA": 133.63}))
    assert out["NVDA"]["ext_session"] == "NIGHT"


def test_merge_night_with_no_bars_kept_shows_no_new_night_price():
    out = {"NVDA": _q(98.0), "AMZN": _q(97.0)}
    state = _state()
    lp._merge_night(out, state)
    assert out == {"NVDA": _PLAIN, "AMZN": _PLAIN}
    assert state["seen"] == set()


def test_merge_night_a_share_seen_tonight_stays_tagged_whatever_its_price_equals():
    """An $8 share crosses its close to the cent many times a night: once it has
    traded at night its row must not swap between the night move and the day's."""
    state = _state({"NOK": 7.75})
    first = {"NOK": _q(7.85)}
    lp._merge_night(first, state)
    assert first["NOK"]["ext_session"] == "NIGHT" and state["seen"] == {"NOK"}
    # back on its regular close
    at_close = {"NOK": {"price": 7.92, "chg_pct": -3.9, "night_price": 7.92,
                        "night_at_close": True}}
    lp._merge_night(at_close, state)
    assert at_close["NOK"] == {"price": 7.92, "chg_pct": -3.9, "ext_price": 7.92,
                               "ext_chg_pct": 0.0, "ext_session": "NIGHT"}
    # on the day's last bar
    again = {"NOK": _q(7.75)}
    lp._merge_night(again, state)
    assert again["NOK"]["ext_session"] == "NIGHT"
    # and with its last bar no longer kept
    state["day_closes"].clear()
    once_more = {"NOK": _q(7.80)}
    lp._merge_night(once_more, state)
    assert once_more["NOK"]["ext_session"] == "NIGHT"


def test_merge_night_what_was_seen_last_night_does_not_count_tonight():
    last_night = lp._night_state(_SID)
    last_night["day_closes"]["NOK"] = 7.75
    lp._merge_night({"NOK": _q(7.85)}, last_night)
    assert last_night["seen"] == {"NOK"}
    tonight = lp._night_state("2026-12-07")
    assert tonight["seen"] == set() and tonight["day_closes"] == {}
    tonight["day_closes"].update({"NOK": 7.70, "AMD": 99.0})
    out = {"NOK": _q(7.92, at_close=True), "AMD": _q(98.0)}
    lp._merge_night(out, tonight)
    assert out["NOK"] == _PLAIN                    # at its close: not shown until it moves
    assert out["AMD"]["ext_session"] == "NIGHT"    # a new night trade is learned
    assert tonight["seen"] == {"AMD"}


@pytest.mark.parametrize("price, night_price", [
    (0.0, 5.0), (None, 5.0), (float("nan"), 5.0), (float("inf"), 5.0), (-3.0, 5.0),
    (100.0, float("nan")), (100.0, float("inf")), (100.0, 0.0), (100.0, -5.0), (100.0, "n/a"),
])
def test_merge_night_needs_two_usable_prices_and_leaves_no_working_field(price, night_price):
    for seen in ((), ("A",)):
        out = {"A": {"price": price, "chg_pct": None, "night_price": night_price,
                     "night_at_close": False}}
        lp._merge_night(out, _state({"A": 50.0}, seen=seen))
        assert set(out["A"]) == {"price", "chg_pct"}


# ── The batch ──────────────────────────────────────────────────────────

def _night_batch(monkeypatch, quote_for, day_closes, fetch_bars=None, sid=_SID):
    """Run one fetch_live_quotes batch with the clock in the night session.

    ``day_closes`` is what ``_last_day_closes`` returns, keyed by Yahoo symbol
    (a dict, None, or a callable given the symbols asked for)."""
    asked = {}
    bars_calls = []
    seen = {}

    def fake_fetch_one(sym, night=False):
        asked[sym] = night
        return quote_for(sym, night)

    def fake_bars(syms):
        bars_calls.append(list(syms))
        return "the frame"

    def fake_day_closes(bars, sym_to_key):
        if bars is None:            # as the real one: no frame, nothing read
            return None
        seen["bars"], seen["sym_to_key"] = bars, sym_to_key
        return day_closes(sym_to_key) if callable(day_closes) else day_closes

    monkeypatch.setattr(lp, "_us_session_now", lambda now=None: "NIGHT")
    monkeypatch.setattr(lp, "_night_session_id", lambda now: sid)
    monkeypatch.setattr(lp, "_fetch_one", fake_fetch_one)
    monkeypatch.setattr(lp, "_fetch_ext_bars", fetch_bars or fake_bars)
    monkeypatch.setattr(lp, "_last_day_closes", fake_day_closes)
    lp.fetch_live_quotes.clear()
    out = lp.fetch_live_quotes()
    lp.fetch_live_quotes.clear()
    return out, asked, bars_calls, seen


def _night_quote(sym, night):
    q = {"price": 100.0, "chg_pct": 1.0}
    if night:
        q["night_price"], q["night_at_close"] = 98.0, False
    return q


def _far_bars(sym_to_key):
    """Every symbol asked for has a last bar nowhere near its night price."""
    return dict.fromkeys(sym_to_key, 50.0)


def _us_syms():
    """The catalog's US Yahoo symbols, each once (two keys can share one)."""
    return list(dict.fromkeys(lp._us_symbols(lp.TICKER_TO_YAHOO).values()))


def _quotes(out):
    return {k: v for k, v in out.items() if k != "__meta__"}


def test_night_batch_tags_us_names_and_asks_no_one_else(monkeypatch):
    out, asked, bars_calls, seen = _night_batch(monkeypatch, _night_quote, _far_bars)
    us = lp._us_symbols(lp.TICKER_TO_YAHOO)
    assert us, "the catalog has no US symbol"
    for key, sym in lp.TICKER_TO_YAHOO.items():
        assert asked[sym] is (key in us), sym   # night read for US symbols only
    assert bars_calls == [_us_syms()]           # one bar download, each US symbol once
    assert seen["bars"] == "the frame"
    assert seen["sym_to_key"] == {sym: sym for sym in _us_syms()}
    assert len(us) > len(_us_syms()), "no two keys share a symbol: the alias case is untested"
    assert out["__meta__"]["session"] == "NIGHT"
    assert out["__meta__"]["night"] == {"field": len(us), "moved": len(us), "bars": len(us),
                                        "shown": len(us)}
    for key in us:
        q = out[key]
        assert q["ext_price"] == 98.0
        assert q["ext_session"] == "NIGHT"
        assert abs(q["ext_chg_pct"] - (-2.0)) < 1e-9   # against the regular close
        assert "night_price" not in q and "night_at_close" not in q   # working fields
    for key in set(lp.TICKER_TO_YAHOO) - set(us):
        assert "ext_price" not in out[key]


def test_night_batch_downloads_the_bars_once_a_session_then_only_what_is_missing(monkeypatch):
    us = lp._us_symbols(lp.TICKER_TO_YAHOO)
    # The symbol two report keys share, so the retry is tested where a key is
    # not its own symbol.
    counts: dict[str, int] = {}
    for sym in us.values():
        counts[sym] = counts.get(sym, 0) + 1
    shared = next(sym for sym, n in counts.items() if n > 1)
    missing = [key for key, sym in us.items() if sym == shared]
    assert len(missing) > 1 and any(key != shared for key in missing)

    def all_but_one(sym_to_key):
        return {sym: 50.0 for sym in sym_to_key if sym != shared}

    out, _asked, bars_calls, _seen = _night_batch(monkeypatch, _night_quote, all_but_one)
    assert bars_calls == [_us_syms()]
    assert all("ext_session" not in out[key] for key in missing)   # last bar not known yet
    assert all(out[key]["ext_session"] == "NIGHT" for key in us if key not in missing)
    # the next minute: only the symbol still missing is asked for, once, and
    # both keys that share it are learned
    out, _asked, bars_calls, seen = _night_batch(monkeypatch, _night_quote, _far_bars)
    assert bars_calls == [[shared]]
    assert seen["sym_to_key"] == {shared: shared}
    assert all(out[key]["ext_session"] == "NIGHT" for key in missing)
    # and after that, no download at all
    out, _asked, bars_calls, _seen = _night_batch(monkeypatch, _night_quote, _far_bars)
    assert bars_calls == []
    assert all(out[k]["ext_session"] == "NIGHT" for k in us)


def test_night_batch_drops_a_price_the_days_last_bar_already_holds(monkeypatch):
    us = lp._us_symbols(lp.TICKER_TO_YAHOO)
    carried = sorted(us)[0]

    def bars(sym_to_key):
        return {sym: (98.0 if sym == us[carried] else 50.0) for sym in sym_to_key}

    out, *_ = _night_batch(monkeypatch, _night_quote, bars)
    assert out[carried] == _PLAIN
    others = [k for k in us if k != carried]
    assert others and all(out[k]["ext_session"] == "NIGHT" for k in others)
    assert out["__meta__"]["session"] == "NIGHT"


def test_night_batch_without_a_night_price_names_no_session(monkeypatch):
    """A US holiday, or Yahoo no longer filling the field: the clock says NIGHT,
    no quote is a night price, and the caption must not claim the session."""
    out, *_ = _night_batch(monkeypatch, lambda sym, night: dict(_PLAIN), _far_bars)
    assert out["__meta__"]["session"] is None
    assert _quotes(out) and all(q == _PLAIN for q in _quotes(out).values())


@pytest.mark.parametrize("day_closes", [None, {}])
def test_night_batch_without_usable_bars_names_no_session(monkeypatch, day_closes):
    out, *_ = _night_batch(monkeypatch, _night_quote, day_closes)
    assert out["__meta__"]["session"] is None
    assert _quotes(out) and all(q == _PLAIN for q in _quotes(out).values())


def test_night_batch_survives_a_failed_bar_download(monkeypatch):
    def boom(syms):
        raise RuntimeError("Yahoo unreachable")

    out, *_ = _night_batch(monkeypatch, _night_quote, None, fetch_bars=boom)
    assert out["__meta__"]["session"] is None and out["__meta__"]["n_ok"] == len(_quotes(out))
    assert _quotes(out) and all(q == _PLAIN for q in _quotes(out).values())


def test_night_batch_survives_a_failure_in_the_night_merge(monkeypatch):
    def boom(sym_to_key):
        raise RuntimeError("an unexpected frame")

    out, *_ = _night_batch(monkeypatch, _night_quote, boom)
    assert out["__meta__"]["session"] is None
    assert out["__meta__"]["night"] is None         # the hidden note says "failed"
    assert _quotes(out) and all(q == _PLAIN for q in _quotes(out).values())


def test_night_batch_keeps_shares_already_seen_when_their_quote_alone_comes_back(monkeypatch):
    us = lp._us_symbols(lp.TICKER_TO_YAHOO)
    _night_batch(monkeypatch, _night_quote, _far_bars)        # every US name seen
    lp._night["day_closes"].clear()                           # as after a failed download
    out, _asked, bars_calls, _seen = _night_batch(monkeypatch, _night_quote, None)
    assert bars_calls == [_us_syms()]                         # asked again, nothing came
    assert out["__meta__"]["session"] == "NIGHT"
    assert all(out[k]["ext_session"] == "NIGHT" for k in us)


def test_night_bars_that_miss_the_deadline_are_kept_for_the_next_batch(monkeypatch):
    """Seen on the live server, 2026-12-07: after a restart the batches ran to
    the limit and the bars missed it minute after minute, so no night price was
    shown. A download that ends late now counts for the next batch."""
    import time

    us = lp._us_symbols(lp.TICKER_TO_YAHOO)
    monkeypatch.setattr(lp, "_FETCH_DEADLINE_S", 0.3)

    def slow_bars(syms):
        time.sleep(0.8)
        return "the frame"

    out, _asked, _calls, _seen = _night_batch(monkeypatch, _night_quote, _far_bars,
                                              fetch_bars=slow_bars)
    assert out["__meta__"]["session"] is None           # the bars were not back in time
    assert all(q == _PLAIN for q in _quotes(out).values())
    for _ in range(40):                                 # the download ends on its own
        if len(lp._night["day_closes"]) == len(us):
            break
        time.sleep(0.1)
    assert len(lp._night["day_closes"]) == len(us)
    # the next batch needs no download and shows the night prices
    out, _asked, bars_calls, _seen = _night_batch(monkeypatch, _night_quote, _far_bars)
    assert bars_calls == []
    assert all(out[k]["ext_session"] == "NIGHT" for k in us)


def _near_bars(sym_to_key):
    """Every symbol's last bar is its night price: nothing new to show."""
    return dict.fromkeys(sym_to_key, 98.0)


def test_batches_either_side_of_2035_do_not_share_what_is_kept(monkeypatch):
    """The whole batch, not only the id: before 20:35 every US name is tagged against bars
    that were still arriving; the first batch after it downloads the bars again and judges
    every name afresh, so with the settled bars at the night price none keeps the tag."""
    us = lp._us_symbols(lp.TICKER_TO_YAHOO)
    out, _asked, bars_calls, _seen = _night_batch(monkeypatch, _night_quote, _far_bars,
                                                  sid="2026-12-07-early")
    assert bars_calls == [_us_syms()]
    assert all(out[k]["ext_session"] == "NIGHT" for k in us)
    # still before 20:35: the bars are kept and the names remembered
    out, _asked, bars_calls, _seen = _night_batch(monkeypatch, _night_quote, _near_bars,
                                                  sid="2026-12-07-early")
    assert bars_calls == [] and all(out[k]["ext_session"] == "NIGHT" for k in us)
    # 20:35: a new download, nothing remembered
    out, _asked, bars_calls, _seen = _night_batch(monkeypatch, _night_quote, _near_bars,
                                                  sid="2026-12-07")
    assert bars_calls == [_us_syms()]
    assert out["__meta__"]["session"] is None
    assert all(q == _PLAIN for q in _quotes(out).values())
    assert lp._night["id"] == "2026-12-07" and lp._night["seen"] == set()


def test_a_bar_download_begun_before_2035_never_lands_in_the_state_after_it(monkeypatch):
    """A slow download asked for at 20:34 can end after 20:35. Its bars belong to the half
    hour that asked for them: written into the night's own state they would be the unfinished
    bars the reset exists to drop."""
    import time

    us = lp._us_symbols(lp.TICKER_TO_YAHOO)
    monkeypatch.setattr(lp, "_FETCH_DEADLINE_S", 0.3)

    def slow_bars(syms):
        time.sleep(0.8)
        return "the frame"

    _night_batch(monkeypatch, _night_quote, _far_bars, fetch_bars=slow_bars,
                 sid="2026-12-07-early")
    early = lp._night
    assert early["id"] == "2026-12-07-early" and early["day_closes"] == {}
    settled = lp._night_state("2026-12-07")             # 20:35 arrives before the download ends
    for _ in range(40):
        if len(early["day_closes"]) == len(us):
            break
        time.sleep(0.1)
    assert len(early["day_closes"]) == len(us)          # it landed where it was asked for
    assert settled["day_closes"] == {} and settled["seen"] == set()
    assert lp._night is settled


def test_a_late_bar_download_that_failed_or_was_cancelled_keeps_nothing():
    from concurrent.futures import Future

    state = _state()
    failed = Future()
    failed.set_exception(RuntimeError("Yahoo unreachable"))
    lp._keep_late_day_closes(failed, {"NVDA": "NVDA"}, state)
    cancelled = Future()
    cancelled.cancel()
    lp._keep_late_day_closes(cancelled, {"NVDA": "NVDA"}, state)
    unreadable = Future()
    unreadable.set_result(object())
    lp._keep_late_day_closes(unreadable, {"NVDA": "NVDA"}, state)
    assert state["day_closes"] == {}
    good = Future()
    good.set_result(_bars([_at(4, 19, 59)], {"SKHY": [129.0]}))
    lp._keep_late_day_closes(good, {"SKHY": "SKHY", "SKHYV": "SKHY"}, state)
    assert state["day_closes"] == {"SKHY": 129.0, "SKHYV": 129.0}   # both keys of the symbol


def test_batch_reads_the_clock_once(monkeypatch):
    """The session and the night's id come from one instant. Read twice, a batch
    that straddles 04:00 would be NIGHT by the first read and tomorrow evening's
    session by the second, and tonight's shares would count as seen tomorrow
    (second outside review, finding 3)."""
    got = {}

    def fake_session(now=None):
        got["session"] = now
        return "NIGHT"

    def fake_id(now):
        got["id"] = now
        return _SID

    monkeypatch.setattr(lp, "_us_session_now", fake_session)
    monkeypatch.setattr(lp, "_night_session_id", fake_id)
    monkeypatch.setattr(lp, "_fetch_one", lambda sym, night=False: dict(_PLAIN))
    monkeypatch.setattr(lp, "_fetch_ext_bars", lambda syms: None)
    lp.fetch_live_quotes.clear()
    lp.fetch_live_quotes()
    lp.fetch_live_quotes.clear()
    assert isinstance(got["session"], datetime) and got["session"] is got["id"]


def test_pre_batch_with_no_bar_in_the_window_names_no_session(monkeypatch):
    """The same rule for PRE / POST: on a closed day the clock says PRE and no
    bar falls in the window."""
    monkeypatch.setattr(lp, "_us_session_now", lambda now=None: "PRE")
    monkeypatch.setattr(lp, "_fetch_one", lambda sym: dict(_PLAIN))
    monkeypatch.setattr(lp, "_fetch_ext_bars", lambda syms: object())
    monkeypatch.setattr(lp, "_ext_quotes_from_bars", lambda *a, **k: {})
    lp.fetch_live_quotes.clear()
    out = lp.fetch_live_quotes()
    lp.fetch_live_quotes.clear()
    assert out["__meta__"]["session"] is None
    assert "night" not in out["__meta__"]            # no night note outside the night
    assert lp._night == {"id": None, "seen": set(), "day_closes": {}}   # untouched by day


def test_overlay_shows_the_night_price_and_tags_the_row():
    report = {"benchmarks": {"SPY": {"price": 728.08, "chg_pct": -1.5}},
              "watchlist": {"NVDA": {"price": 138.81, "chg_pct": -7.8, "rsi_14": 41}}}
    live = {"NVDA": {"price": 138.81, "chg_pct": -7.8, "ext_price": 136.46,
                     "ext_chg_pct": -1.69, "ext_session": "NIGHT"},
            "SPY": {"price": 728.08, "chg_pct": -1.5}}
    out = lp.overlay_live(report, live)
    assert out["watchlist"]["NVDA"]["price"] == 136.46
    assert out["watchlist"]["NVDA"]["chg_pct"] == -1.69
    assert out["watchlist"]["NVDA"]["live_session"] == "NIGHT"
    assert out["watchlist"]["NVDA"]["rsi_14"] == 41
    assert "live_session" not in out["benchmarks"]["SPY"]


# ── What the page says ─────────────────────────────────────────────────

@pytest.fixture
def markdown_capture(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(st, "markdown", lambda body, **kw: calls.append(str(body)))
    return calls


def _caption(markdown_capture, session, n_ok=40):
    from lib.pills import _render_live_caption
    _render_live_caption({"__meta__": {"fetched_at": "2026-12-07T04:47:00+00:00",
                                       "n_ok": n_ok, "n_total": 41, "session": session}},
                         enabled=True)
    return "".join(markdown_capture)


def test_live_caption_names_the_night_session_and_says_the_age_is_not_known(markdown_capture):
    html = _caption(markdown_capture, "NIGHT")
    assert "Live prices · US overnight ·" in html and "night session" not in html.lower()
    assert ('40 of 41 fetched <span style="white-space:nowrap;">'
            "· age of overnight prices not known</span>") in html


@pytest.mark.parametrize("session", ["PRE", "POST", None])
def test_live_caption_says_nothing_of_night_prices_in_other_sessions(markdown_capture, session):
    html = _caption(markdown_capture, session)
    assert "NIGHT" not in html and "night" not in html


def test_live_caption_failed_fetch_at_night_says_only_that(markdown_capture):
    html = _caption(markdown_capture, "NIGHT", n_ok=0)
    assert "could not be fetched" in html and "night" not in html.lower()


def test_live_caption_carries_the_nights_counts_out_of_sight(markdown_capture):
    from lib.pills import _render_live_caption
    meta = {"fetched_at": "2026-12-07T04:47:00+00:00", "n_ok": 40, "n_total": 41,
            "session": None, "night": {"field": 31, "moved": 0, "bars": 31, "shown": 0}}
    _render_live_caption({"__meta__": meta}, enabled=True)
    html = "".join(markdown_capture)
    assert '<div data-night="field=31 moved=0 bars=31 shown=0" style=' in html
    assert "field" not in html.split(">", 1)[1]      # in the attribute only, never in the text
    markdown_capture.clear()
    _render_live_caption({"__meta__": dict(meta, night=None)}, enabled=True)
    assert 'data-night="failed"' in "".join(markdown_capture)
    markdown_capture.clear()
    del meta["night"]
    _render_live_caption({"__meta__": meta}, enabled=True)
    assert "data-night" not in "".join(markdown_capture)


def test_pulse_cell_tags_and_reads_out_the_night_session(markdown_capture):
    from components.briefing.pulse import render_pulse
    render_pulse({"SPY": {"price": 726.09, "chg_pct": -0.27, "live_session": "NIGHT"},
                  "QQQ": {"price": 651.3, "chg_pct": -0.48, "live_session": "PRE"},
                  "SOXX": {"price": 135.33, "chg_pct": -1.65, "live_session": "POST"}})
    html = "".join(markdown_capture)
    assert ">overnight</span>" in html
    assert "(overnight)" in html and "night session" not in html
    assert "(pre-market)" in html and "(after-hours)" in html
    assert html.count('class="ext-tag"') == 3
    assert html.count('class="ext-tag" title="') == 3      # drawn by the shared helper
    assert "its age is not known" in html


def test_watchlist_row_tags_the_night_session():
    from components.watchlist.row import render_ticker_details_html
    html = render_ticker_details_html(
        "NVDA", {"price": 136.46, "chg_pct": -1.69, "live_session": "NIGHT"})
    assert 'class="ext-tag"' in html and ">overnight</span>" in html
    assert 'title="Overnight price, shown 20:05 to 04:00 New York.' in html
    assert "its age is not known" in html


def test_the_night_tag_says_its_age_is_not_known_where_it_is_shown():
    from lib.formatters import ext_tag_html
    night = ext_tag_html("NIGHT")
    assert night.startswith('<span class="ext-tag" title="Overnight price, shown 20:05 to 04:00 New York. ')
    assert "21:00" not in night and "ession" not in night
    assert "its age is not known" in night and night.endswith(">overnight</span>")
    assert "Pre-market price" in ext_tag_html("PRE")
    assert "After-hours price" in ext_tag_html("POST")
    assert "age" not in ext_tag_html("PRE") + ext_tag_html("POST")
    assert ext_tag_html(None) == "" and ext_tag_html("") == ""
    # an unknown session still prints, escaped, with no title
    assert ext_tag_html('X"><b>') == '<span class="ext-tag">X&quot;&gt;&lt;b&gt;</span>'


def test_terminology_defines_the_three_session_tags():
    from components.terminology_content import SECTIONS
    by_id = {s["id"]: s for s in SECTIONS}
    levels, pulse = repr(by_id["levels"]), repr(by_id["pulse"])
    for tag in ("<b>pre-market</b>", "<b>after hours</b>", "<b>overnight</b>"):
        assert tag in levels and tag in pulse
    assert ("<b>overnight</b> (overnight trading, shown 20:05 to 04:00, Sunday evening to "
            "Friday morning). Its move") in levels
    for text in (levels.lower(), pulse.lower()):
        # "overnight session" in the search words is not "night session": whole word only
        assert "21:00" not in text and not re.search(r"(?<![a-z])night[ -]session", text)
    assert "Yahoo gives an overnight price no time, so its age is not known." in levels
    assert "own price and move; the quote strip above an older briefing shows it in their place" in levels
    # the strip's sentence claims a tag only when the quote is from a session
    assert "when their live quote is from one of those US sessions" in pulse
    for word in ("night", "overnight", "pre-market", "after-hours", "tag"):
        assert word in by_id["levels"]["kw"].split()
    assert {"night", "overnight"} <= set(by_id["pulse"]["kw"].split())
