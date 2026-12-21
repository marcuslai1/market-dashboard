"""The share's usual day and its distance from the 50-day average in usual days
(MarketReport spec 2026-12-09-vs-50-day-in-usual-days): two numbers in an opened
row's Technicals, defined on Terminology. No colour, no mark, nothing sorted."""
from __future__ import annotations

import re

from components.terminology_content import SECTIONS, USUAL_DAY_SINCE
from components.watchlist.drilldown import _figure, _technicals_html, render_drilldown_detail_html

BASE = {"price": 100.0, "currency": "USD", "rsi_14": 44.0, "vs_sma50_pct": -7.3,
        "sma50_rising": False, "days_above_sma50": 0, "vol_ratio": 0.9,
        "5d_pct": -2.0, "1mo_pct": -1.5}


def _pair(html: str, label: str):
    m = re.search(r'<div class="dd-pair"><span class="dd-pair-lbl">' + re.escape(label)
                  + r'</span><span class="dd-pair-val">([^<]*)</span></div>', html)
    return m.group(1) if m else None


def test_an_opened_row_prints_both_figures():
    html = _technicals_html({**BASE, "usual_move_pct": 1.912, "vs_sma50_x_usual": -3.8})
    assert _pair(html, "vs 50-day") == "-7.3%"
    assert _pair(html, "vs 50-day, in usual days") == "-3.8"
    assert _pair(html, "Usual day (60 sessions)") == "1.9%"
    # the new rows follow the percent distance they restate
    assert html.index("vs 50-day, in usual days") < html.index("Usual day (60 sessions)") \
        < html.index("50-day average")


def test_a_price_above_its_average_keeps_a_plus_sign():
    html = _technicals_html({**BASE, "vs_sma50_pct": 9.6, "usual_move_pct": 4.0,
                             "vs_sma50_x_usual": 2.4})
    assert _pair(html, "vs 50-day, in usual days") == "+2.4"


def test_a_report_without_the_fields_reads_as_before():
    html = _technicals_html(dict(BASE))
    assert "usual day" not in html.lower()
    assert _pair(html, "vs 50-day") == "-7.3%"


def test_the_usual_day_alone_when_there_is_no_50_day_figure():
    html = _technicals_html({**BASE, "vs_sma50_pct": None, "usual_move_pct": 2.5})
    assert _pair(html, "Usual day (60 sessions)") == "2.5%"
    assert "in usual days" not in html


def test_a_value_that_is_not_a_figure_prints_nothing():
    for bad in (float("nan"), float("inf"), float("-inf"), True, "3.8", None, 0, 0.0, -1.9):
        html = _technicals_html({**BASE, "usual_move_pct": bad, "vs_sma50_x_usual": -3.8})
        assert "usual day" not in html.lower(), bad
    html = _technicals_html({**BASE, "usual_move_pct": 1.9, "vs_sma50_x_usual": float("nan")})
    assert "in usual days" not in html and _pair(html, "Usual day (60 sessions)") == "1.9%"
    assert _figure(2) == 2.0 and _figure(False) is None and _figure("2") is None


def test_a_price_on_its_average_prints_zero_never_minus_zero():
    for x in (0.0, -0.0, -0.04, 0.04, 0):
        html = _technicals_html({**BASE, "usual_move_pct": 6.0, "vs_sma50_x_usual": x})
        assert _pair(html, "vs 50-day, in usual days") == "0.0", x


def test_the_figures_carry_no_colour_and_no_mark_at_any_size():
    plain = _technicals_html(dict(BASE))
    classes = set(re.findall(r'class="([^"]+)"', plain))
    for x in (-3.8, -12.0, 12.0, -40.0, 0.0, 0.1):
        html = _technicals_html({**BASE, "usual_move_pct": 1.9, "vs_sma50_x_usual": x})
        assert set(re.findall(r'class="([^"]+)"', html)) == classes, x
        assert "style=" not in html and "<b" not in html and "<span class=\"dd-pair-val\">" in html
        # the value cell holds the number and nothing else: no word, no arrow, no mark
        assert re.fullmatch(r"[+-]?\d+\.\d", _pair(html, "vs 50-day, in usual days")), x


def test_the_whole_open_row_still_renders_with_and_without_them():
    with_f = render_drilldown_detail_html("MSFT", {**BASE, "usual_move_pct": 1.9,
                                                   "vs_sma50_x_usual": -3.8})
    without = render_drilldown_detail_html("MSFT", dict(BASE))
    assert "vs 50-day, in usual days" in with_f and "vs 50-day, in usual days" not in without


def test_terminology_defines_the_usual_day():
    tech = next(s for s in SECTIONS if s["id"] == "technicals")
    text = tech["body"]
    assert "vs 50-day, in usual days" in text
    assert "The standard deviation of the share's last 60 daily percent changes, close to close" in text
    assert "a share split or a dividend is not counted as a move" in text
    assert "is not a forecast" in text
    assert "fewer than 61 completed sessions of price history shows neither figure" in text
    assert "beyond 3, up or down, nearly half the time" in text
    assert "sharply after a share split" in text and "differ a little" not in text
    assert "usually moves" not in text                     # a standard deviation is not a usual move
    assert "RSI, usual day and volume ratio are a session behind" in " ".join(b for _t, b in tech["drawers"])
    assert USUAL_DAY_SINCE == "2026-12-10"
    assert "usual" in tech["kw"]
    assert any(d == USUAL_DAY_SINCE for d, _l, _b in tech["history"])
