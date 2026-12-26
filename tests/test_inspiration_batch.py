"""The inspiration batch of 2026-12-14 (owner: "go ahead with your recommendations"; research and
triage in ~/agy-review/2026-12-14-dashboard-inspiration; the build reviewed outside in
~/agy-review/2026-12-14-inspiration-build): the strip of every name's day move, the small lines in
five Markets tiles, the share against its fund in an opened row, and the cap on a vs 50-day bar cut
off at the scale's end."""
from __future__ import annotations

import pathlib
import re

from components.briefing.daily_briefing import briefing_card_html
from components.briefing.daily_briefing_v2 import _SPARK, _SPARK_N, _spark, _tape, briefing_v2_html
from components.briefing.day_strip import day_strip_html
from components.terminology_content import SECTIONS
from components.watchlist.gauge import EXT_MAX, extension_gauge_html
from components.watchlist.grid import method_note_html
from components.watchlist.price_chart import (
    benchmark_for,
    price_chart_html,
    relative_chart_html,
    split_adjusted,
    split_adjusted_rows,
    split_note,
)
from tests.test_briefing_card import _v2

CSS = (pathlib.Path(__file__).resolve().parents[1] / "assets" / "theme.css").read_text(encoding="utf-8")


def _wl(moves: dict, cluster: dict | None = None, state: dict | None = None) -> dict:
    return {k: {"chg_pct": v, "cluster": (cluster or {}).get(k, "Semis"),
                "market_state": (state or {}).get(k, "PREPRE")} for k, v in moves.items()}


def _dots(html: str) -> list[str]:
    return re.findall(r'<i class="ds-dot ([^"]+)"', html)


def _ticks(html: str) -> list[str]:
    axis = html.split('class="ds-row ds-axis"', 1)[1]
    return re.findall(r'<span style="left:[0-9.]+%">([^<]+)</span>', axis)


# ── 1. The strip ──────────────────────────────────────────────────────────────────────────────

def test_one_dot_per_name_with_a_move_coloured_by_direction_only():
    wl = _wl({"NVDA": 2.5, "AMD": -1.25, "MU": 0.0, "INTC": 0.004, "TSM": None, "ASML": 4.0, "AVGO": -3.0})
    out = day_strip_html(wl)
    classes = _dots(out)
    assert len(classes) == 6                          # TSM has no move: no dot
    assert sorted(c.split()[0] for c in classes) == ["ds-down", "ds-down", "ds-flat", "ds-flat", "ds-up", "ds-up"]
    assert re.search(r'class="ds-dot ds-up"[^>]*title="NVDA ', out)
    assert re.search(r'class="ds-dot ds-down"[^>]*title="AMD ', out)
    # seven names, one without a move: the heading says how many it shows, and never "today"
    assert "<b>6 of 7 names</b>" in out and "today" not in out
    assert "2 rose · 2 fell · 2 unchanged" in out
    assert "· 0.00%" in out and "+0.00%" not in out   # a 0.004 move prints with no sign


def test_every_name_shown_says_all():
    out = day_strip_html(_wl({"NVDA": 1.0, "AMD": -1.0, "MU": 2.0, "INTC": 0.5, "TSM": 3.0}))
    assert "<b>All 5 names</b>" in out


def test_too_few_names_draw_nothing():
    assert day_strip_html(_wl({"NVDA": 1.0, "AMD": -1.0, "MU": 2.0, "INTC": 0.5})) == ""
    assert day_strip_html({}) == "" and day_strip_html(None) == ""


def test_a_market_still_open_draws_a_hollow_dot_and_says_why():
    wl = _wl({"NVDA": 1.0, "AMD": -1.0, "MU": 2.0, "INTC": 0.5, "000660_KS": 3.0},
             state={"000660_KS": "REGULAR"})
    out = day_strip_html(wl)
    assert sum("ds-open" in c for c in _dots(out)) == 1
    assert "part of a day" in out
    closed = day_strip_html(_wl({"NVDA": 1.0, "AMD": -1.0, "MU": 2.0, "INTC": 0.5, "TSM": 3.0}))
    assert "ds-open" not in closed and "Hollow" not in closed


def test_rows_follow_clusters_and_one_dot_clusters_share_the_last_row():
    wl = _wl({"NVDA": 1.0, "AMD": -1.0, "MSFT": 0.5, "META": 2.0, "PLTR": -2.0, "ANT": 1.5, "AMZN": None},
             cluster={"NVDA": "Semis", "AMD": "Semis", "MSFT": "BigTech", "META": "BigTech", "AMZN": "Neocloud",
                      "PLTR": "Defense AI", "ANT": "AI Labs"})
    labels = re.findall(r'<span class="ds-lab-n">([^<]+)</span><small>(\d+)</small>', day_strip_html(wl))
    assert [lab for lab, _ in labels] == ["Semis", "BigTech", "One-name groups"]   # the report's own order
    assert [int(n) for _, n in labels] == [2, 2, 2]


def test_the_scale_is_even_symmetric_and_names_both_ends():
    out = day_strip_html(_wl({"NVDA": 8.72, "AMD": -7.24, "MU": 0.3, "INTC": 1.0, "TSM": -0.5}))
    assert _ticks(out) == ["−10%", "−5%", "0", "+5%", "+10%"]
    lefts = [float(x) for x in re.findall(r'ds-dot[^"]*" style="left:([0-9.]+)%', out)]
    assert all(2 <= x <= 98 for x in lefts)            # a dot at the scale's end stays inside the plot
    assert '<span class="ds-end ds-end-r">NVDA +8.7%</span>' in out
    assert '<span class="ds-end ds-end-l">AMD −7.2%</span>' in out


def test_no_gridline_falls_between_whole_percents():
    # the largest move 4.6%: the old steps picked 5 and printed the 2.5% gridline as "2%"
    for top in (1.3, 2.9, 4.6, 7.7, 13.0, 22.0, 27.0):
        ticks = _ticks(day_strip_html(_wl({"NVDA": top, "AMD": -0.5, "MU": 0.3, "INTC": 0.1, "TSM": -0.2})))
        values = [float(t.replace("−", "-").replace("%", "") or 0) for t in ticks]
        assert all(v == int(v) for v in values) and values[-1] >= top, (top, ticks)


def test_an_all_up_day_names_only_the_rise():
    out = day_strip_html(_wl({"NVDA": 3.0, "AMD": 0.2, "MU": 1.0, "INTC": 0.5, "TSM": 2.0}))
    assert "ds-end-l" not in out and "largest fall" not in out
    assert "the largest rise is named at the end." in out and "largest rise NVDA +3.0%" in out


def test_close_dots_stack_instead_of_overlapping_and_stay_centred():
    out = day_strip_html(_wl({"NVDA": 1.0, "AMD": 1.01, "MU": 1.02, "INTC": 5.0, "TSM": -5.0}))
    tops = re.findall(r'top:calc\(50% - (-?\d+)px\)', out)
    assert len(set(tops)) >= 3                      # three dots at about 1% sit on three levels
    steps = sorted({abs(int(t)) for t in tops} - {0})
    assert steps and steps[0] >= 12                 # levels clear a 9px dot and its ring


def test_the_card_takes_the_strip_from_the_stored_report():
    wl = _wl({"NVDA": 1.0, "AMD": -1.0, "MU": 2.0, "INTC": 0.5, "TSM": 3.0})
    quiet = {"data_date": "2026-12-14", "numbers": {"movers": {}}, "movers": []}
    alone = briefing_v2_html(quiet, "2026-12-14", {}, wl, {})
    # a strip and no table: no aside about the table, no "× usual" note for figures not shown
    assert 'class="ds"' in alone and "grouped by when" not in alone and "× usual =" not in alone
    assert 'class="ds"' not in briefing_v2_html(quiet, "2026-12-14", {}, None, {})
    busy = {"data_date": "2026-12-14",
            "numbers": {"movers": {"NVDA": {"name": "Nvidia", "market": "US", "chg_pct": 1.0, "x_usual": 0.4}}},
            "movers": [{"key": "NVDA", "why": "No reported cause found.", "why_state": "none_found"}]}
    both = briefing_v2_html(busy, "2026-12-14", {}, wl, {})
    assert "table grouped by when the price was taken" in both and "× usual =" in both


def test_a_withheld_day_draws_no_strip():
    # the latched-day card of tests/test_briefing_card.py, given the day's report as dashboard.py does
    payload = _v2(what_matters=[{"kind": "data", "head": "Today's numbers are withheld.",
                                 "detail": "The data failed the pipeline's own check."}])
    latest = payload["latest"]
    for k in ("tape_note", "movers", "group_notes"):
        latest.pop(k)
    latest["numbers"].update(tape=[], movers={}, also_moved=[], breadth=[], hold=True)
    latest["numbers"]["health"]["latch_active"] = True
    wl = _wl({"NVDA": 1.0, "AMD": -1.0, "MU": 2.0, "INTC": 0.5, "TSM": 3.0})
    html = briefing_card_html(payload, "2026-09-28", None, wl, {})
    assert 'class="ds"' not in html and "<h3>Names that moved</h3>" not in html


# ── 2. The small lines in the Markets tiles ───────────────────────────────────────────────────

def _hist(n: int, last: str = "2026-12-14", start: float = 100.0, step: float = 0.1) -> list[dict]:
    days = [f"2026-{9 + i // 28:02d}-{1 + i % 28:02d}" for i in range(n - 1)] + [last]
    return [{"date": d, "price": round(start + i * step, 4)} for i, d in enumerate(days)]


def _tile(name, figure):
    level = figure if name == "US10Y" else None
    return {"name": name, "chg_pct": 1.0, "5d_pct": 1.0, "price": figure, "level": level}


def test_only_the_five_tiles_whose_history_is_the_tiles_price_get_a_line():
    assert set(_SPARK) == {"SPY", "QQQ", "SOXX", "VIX", "US10Y"}
    h = _hist(70)
    end = h[-1]["price"]
    tape = [_tile(n, end) for n in ("SPY", "QQQ", "SOXX", "VIX", "US10Y", "DXY", "USDSGD", "WTI", "Gold")]
    hist = dict.fromkeys(("SPY", "QQQ", "SOXX", "_VIX", "_TNX", "DX_Y_NYB", "SGD_X", "CL_F", "GC_F"), h)
    out = _tape({"data_date": "2026-12-14"}, {"tape": tape}, [], hist)
    assert out.count('<svg class="bf-spark"') == 5
    assert "its price or level over the last 60 morning reports" in out


def test_a_line_ends_on_the_cards_day_at_the_tiles_figure_with_sixty_reports():
    h = _hist(70)
    end = h[-1]["price"]
    assert _spark(_hist(70, last="2026-12-11"), "2026-12-14", end) == ""   # history stops short of the card
    assert _spark(_hist(_SPARK_N - 1), "2026-12-14", end) == ""            # fewer than 60 reports
    assert _spark(h, "2026-12-14", end * 1.01) == ""                       # 1% away from the tile's figure
    assert _spark(h, "2026-12-14", None) == ""
    line = _spark(h, "2026-12-14", end)
    pts = re.search(r'points="([^"]+)"', line).group(1).split()
    assert len(pts) == _SPARK_N and pts[-1].startswith("100.0,")


def test_a_quiet_series_stays_flat():
    flat = [{"date": f"2026-{10 + i // 28:02d}-{1 + i % 28:02d}", "price": 100.0 + (i % 2) * 0.01} for i in range(70)]
    flat.append({"date": "2026-12-14", "price": 100.0})
    pts = re.search(r'points="([^"]+)"', _spark(flat, "2026-12-14", 100.0)).group(1).split()
    ys = [float(p.split(",")[1]) for p in pts]
    assert max(ys) - min(ys) < 1.0                   # a 0.01 wobble on a level of 100 is under 1 of 30 units


def test_an_index_is_never_split_adjusted():
    # the VIX's +70% on 6 Nov 2026, with an average that happens to step: an index line stays as stored
    h = _hist(70, step=0.0)
    for r in h[:40]:
        r["price"], r["sma50"] = 16.0, 20.0
    for r in h[40:]:
        r["price"], r["sma50"] = 32.0, 40.0
    ys = [float(p.split(",")[1]) for p in re.search(r'points="([^"]+)"', _spark(h, "2026-12-14", 32.0, index=True)).group(1).split()]
    assert max(ys) - min(ys) > 20                    # the jump is drawn, not taken out


def test_no_tile_line_without_history():
    out = _tape({"data_date": "2026-12-14"}, {"tape": [_tile("SPY", 10.0)]}, [], None)
    assert "bf-spark" not in out and "small line" not in out


# ── 3. The share against its fund ─────────────────────────────────────────────────────────────

def _rows(prices: list[float], start_day: int = 1, sma=None) -> list[dict]:
    return [{"date": f"2026-10-{start_day + i:02d}", "price": p, "sma50": (sma[i] if sma else None), "sma200": None}
            for i, p in enumerate(prices)]


def test_the_fund_follows_the_pipelines_map():
    assert benchmark_for("NVDA") == "SOXX" and benchmark_for("000660_KS") == "SOXX"
    assert benchmark_for("META") == "QQQ" and benchmark_for("PLTR") == "QQQ" and benchmark_for("ANT") == "QQQ"
    assert benchmark_for("XYZ") == "SPY"


def test_both_lines_start_at_zero_on_the_first_shared_report():
    own = _rows([100, 110, 120, 130, 140, 150, 160, 170, 180, 190, 200, 150])
    fund = _rows([50, 50, 55, 50, 50, 50, 50, 50, 50, 50, 60], start_day=2)   # starts a report later
    out = relative_chart_html("NVDA", own, fund, "2026-10-31")
    assert "Since 2 Oct: NVDA +36.4% · SOXX (the chip fund) +20.0%" in out
    assert "Both start at 0% on 2 Oct" in out and "Against the chip fund (SOXX)" in out
    assert "rc-end" not in out                        # no labels over the lines' last weeks
    assert out.count('class="pc-xlab"') >= 1          # its own month row


def test_both_lines_stop_on_the_last_shared_report():
    own = _rows([100 + i for i in range(14)])
    fund = _rows([50 + i for i in range(12)])          # the fund's history ends two reports early
    out = relative_chart_html("NVDA", own, fund, None)
    assert "1 Oct → 12 Oct: NVDA +11.0%" in out and "so both lines stop there" in out


def test_too_little_shared_history_draws_no_fund_chart():
    own = _rows([100 + i for i in range(12)])
    assert relative_chart_html("NVDA", own, _rows([50 + i for i in range(9)]), None) == ""
    assert relative_chart_html("NVDA", own, None, None) == ""
    assert "Against" not in price_chart_html("NVDA", own, None, lambda v: f"${v:.2f}")


def test_the_fund_chart_lives_inside_the_price_block_on_the_same_steps():
    own = _rows([100 + i for i in range(12)])
    fund = _rows([50 + i for i in range(12)])
    block = price_chart_html("NVDA", own, None, lambda v: f"${v:.2f}", fund)
    assert block.startswith('<div class="pc">') and block.count('<div class="rc">') == 1
    rc = block.split('<div class="rc">', 1)[1]
    xs = re.findall(r'(\d+),\d+', rc.split('<polyline class="rc-own" points="', 1)[1].split('"', 1)[0])
    assert xs[0] == "0" and xs[-1] == "1000"          # the first and last report, as in the price chart


def test_axis_figures_keep_their_decimals_on_a_quiet_window():
    own = _rows([100 + i * 0.6 for i in range(12)])      # 0% to +6.6%: a step of 2.5
    fund = _rows([100 + i * 0.01 for i in range(12)])
    labels = re.findall(r'class="pc-ylab[^"]*"[^>]*>([^<]+)</span>', relative_chart_html("NVDA", own, fund, None))
    assert "+2.5%" in labels and "+2%" not in labels and "+3%" not in labels


def test_a_zero_line_near_the_top_puts_its_label_under_the_line():
    own = _rows([100 - i * 5 for i in range(12)])          # everything below 0%
    fund = _rows([100 - i * 3 for i in range(12)])
    out = relative_chart_html("NVDA", own, fund, None)
    assert re.search(r'class="pc-ylab rc-below"[^>]*>0%</span>', out)


def test_a_share_in_another_currency_says_so():
    own = _rows([100 + i for i in range(12)])
    fund = _rows([50 + i for i in range(12)])
    assert "in its own currency (KRW), the fund's in US dollars" in relative_chart_html("000660_KS", own, fund, None, "KRW")
    assert "own currency" not in relative_chart_html("NVDA", own, fund, None, "USD")


def test_the_fund_chart_takes_no_verdict_colour_and_dashes_the_fund():
    rules = re.findall(r"([^{}]*\.rc[-\w]*[^{}]*)\{([^}]*)\}", re.sub(r"/\*.*?\*/", "", CSS, flags=re.S))
    assert rules
    for _, body in rules:
        for token in ("--up", "--down", "--stress", "--tone-"):
            assert token not in body
    assert ".tk-drilldown .pc-svg .rc-fund { stroke: var(--ink-2); stroke-width: 1.5; stroke-dasharray: 10 4; }" in CSS


# ── 4. The cap on a bar cut off at the scale's end ────────────────────────────────────────────

def test_only_a_bar_past_the_scale_carries_the_cap_on_its_own_end():
    assert "tk-ext-cut" not in extension_gauge_html(-EXT_MAX)
    assert "tk-ext-cut" not in extension_gauge_html(-20.04)      # prints "-20.0%": not past the end
    assert "tk-ext-cut" not in extension_gauge_html(12.0)
    assert "tk-ext-cut tk-ext-cut-l" in extension_gauge_html(-35.7)
    assert "tk-ext-cut tk-ext-cut-r" in extension_gauge_html(20.1)
    assert ".tk-ext-fill.tk-ext-cut-l { box-sizing: border-box; border-left: 3px solid var(--ink); }" in CSS
    assert ".tk-ext-fill.tk-ext-cut-r { box-sizing: border-box; border-right: 3px solid var(--ink); }" in CSS
    assert "bright cap" in method_note_html()


# ── 5. Terminology defines each new piece ─────────────────────────────────────────────────────

def test_terminology_defines_the_new_pieces():
    text = " ".join(str(s) for s in SECTIONS).replace("\\'", "'")
    assert "All names (older briefings)" in text and "The day's companies" in text and "the last 60 morning reports" in text
    assert "Against its fund" in text
    assert "ends in a bright cap" in text and "<b>SPY</b> (the S&amp;P 500 fund) for any other name" in text


# ── 6. Share splits are taken out of the two new pictures only ────────────────────────────────

def _pts(prices, smas):
    return [{"date": f"2026-11-{i + 1:02d}", "price": p, "sma50": a, "sma200": None}
            for i, (p, a) in enumerate(zip(prices, smas, strict=True))]


def test_a_split_the_average_confirms_is_taken_out():
    # SOXX on 6 Nov 2026: 450.41 -> 131.90, average 525.6 -> 174.41 (a 3-for-1 split and a 12% fall)
    adj = split_adjusted(_pts([465.0, 450.41, 131.90, 136.53], [526.87, 525.6, 174.41, 173.64]))
    assert abs(adj[1] - 150.137) < 0.01 and adj[2] == 131.90
    assert abs(adj[2] / adj[1] - 1 + 0.1215) < 0.001          # the day's real move survives


def test_a_split_day_with_a_blank_average_is_still_found():
    # SiTime on 7 Dec 2026: the split day's average is blank; the next report's is 165.16
    adj = split_adjusted(_pts([472.5, 141.44, 130.09], [505.3, None, 165.16]))
    assert abs(adj[0] - 157.5) < 0.01


def test_one_step_of_the_average_is_used_once():
    # the review's case: a blank split-day average, then a real +62.6% day
    adj = split_adjusted(_pts([472.5, 141.44, 230.0], [505.3, None, 165.16]))
    assert abs(adj[0] - 157.5) < 0.01 and adj[1] == 141.44 and adj[2] == 230.0


def test_an_average_a_report_behind_is_still_found():
    adj = split_adjusted(_pts([300.0, 100.0, 101.0], [300.0, 300.0, 100.0]))
    assert abs(adj[0] - 100.0) < 0.01


def test_a_three_for_two_split_counts_and_a_wrong_way_step_does_not():
    assert abs(split_adjusted(_pts([150.0, 99.0, 100.0], [150.0, 100.0, 100.0]))[0] - 100.0) < 0.01
    # the price fell by half but the average doubled: not a split
    assert split_adjusted(_pts([100.0, 50.0], [100.0, 200.0])) == [100.0, 50.0]


def test_a_jump_the_average_does_not_confirm_is_left_alone():
    # the VIX on 6 Nov 2026: 16.61 -> 28.18, average 20.27 -> 20.62
    assert split_adjusted(_pts([16.61, 28.18], [20.27, 20.62])) == [16.61, 28.18]
    assert split_adjusted(_pts([100.0, 45.0], [None, None])) == [100.0, 45.0]   # no average: no guess


def test_a_report_dated_on_the_split_day_still_sees_it():
    # a past report picked on SiTime's split day: the average after it is in the stored history
    own = [{"date": f"2026-11-{i + 1:02d}", "price": 472.5, "sma50": 505.3, "sma200": None} for i in range(11)]
    own += [{"date": "2026-11-12", "price": 141.44, "sma50": None, "sma200": None},
            {"date": "2026-11-13", "price": 130.09, "sma50": 165.16, "sma200": None}]
    fund = [{"date": r["date"], "price": 100.0, "sma50": None, "sma200": None} for r in own]
    out = relative_chart_html("SITM", own, fund, "2026-11-12")
    assert "SITM −" not in out and "SITM -10.2%" in out      # a 10% day, not a 70% fall


def test_the_price_chart_shows_earlier_prices_in_after_split_prices():
    # owner, 2026-12-14: "treat the all time prices with the after split prices"
    own = _pts([465.0, 450.41, 131.90, 136.53] + [136.0 + i for i in range(10)],
               [526.87, 525.6, 174.41, 173.64] + [173.0] * 10)
    block = price_chart_html("SOXX", own, None, lambda v: f"${v:.2f}")
    assert "$155.00 → $145.00" in block and "high $150.14" not in block
    assert "Before the 3-for-1 split on 3 Nov, prices and averages are divided by 3, so the line" in block


def test_a_real_fall_after_a_blank_average_split_is_not_taken_for_a_second_split():
    # 7 Dec-style split with a blank average, then a real 50% fall the next report: the same step of
    # the average (505.3 -> 165.16) fits the second jump too, in direction and size; it is used once.
    adj = split_adjusted(_pts([472.5, 141.44, 70.0], [505.3, None, 165.16]))
    assert abs(adj[0] - 157.5) < 0.01 and adj[1] == 141.44 and adj[2] == 70.0


# ── 7. After the second outside review (pack 2026-12-14-inspiration-build-r2) ─────────────────

def test_one_step_of_the_average_is_one_split_whatever_follows():
    # its three cases: a blank split-day average then a real fall and an ordinary day; an average a
    # report behind then a real fall; a real fall a few reports before a clean split
    a = split_adjusted(_pts([472.5, 141.44, 70.0, 71.0], [505.3, None, 165.16, 164.0]))
    assert abs(a[0] - 157.5) < 0.01 and a[1:] == [141.44, 70.0, 71.0]
    b = split_adjusted(_pts([300.0, 100.0, 60.0], [300.0, 300.0, 100.0]))
    assert abs(b[0] - 100.0) < 0.01 and b[1:] == [100.0, 60.0]
    c = split_adjusted(_pts([100.0, 68.0, 69.0, 34.5], [100.0, 99.0, 98.0, 49.0]))
    assert [round(x, 2) for x in c] == [50.0, 34.0, 34.5, 34.5]


def test_a_three_for_two_split_on_an_up_day_is_found():
    adj = split_adjusted(_pts([150.0, 105.5, 106.0], [150.0, 100.0, 100.0]))   # +5.5% on the split day
    assert abs(adj[0] - 100.0) < 0.01


def test_month_labels_never_sit_on_top_of_each_other():
    own = ([{"date": f"2026-06-{d}", "price": 100.0, "sma50": None, "sma200": None} for d in (26, 29, 30)]
           + [{"date": f"2026-{m:02d}-{d:02d}", "price": 100.0 + d, "sma50": None, "sma200": None}
              for m in (7, 8, 9) for d in range(1, 29)])
    fund = [dict(r, price=50.0 + i * 0.1) for i, r in enumerate(own)]
    out = relative_chart_html("SNDK", own, fund, None)
    lefts = [float(x) for x in re.findall(r'class="pc-xlab" style="left:([0-9.]+)%"', out)]
    labels = re.findall(r'class="pc-xlab"[^>]*>([A-Z][a-z]{2})<', out)
    assert labels[0] == "Jul" and all(b - a >= 9.0 for a, b in zip(lefts, lefts[1:], strict=False))


def test_the_shared_row_says_other_groups_when_a_bigger_cluster_lost_a_move():
    wl = _wl({"NVDA": 1.0, "AMD": -1.0, "MU": 2.0, "CRWV": -7.0, "NBIS": None, "BE": 3.0, "VRT": None},
             cluster={"NVDA": "Semis", "AMD": "Semis", "MU": "Semis", "CRWV": "Neocloud", "NBIS": "Neocloud",
                      "BE": "AI Power", "VRT": "AI Power"})
    assert '<span class="ds-lab-n">Other groups</span>' in day_strip_html(wl)


def test_part_of_a_day_is_read_from_the_volume_basis_when_the_state_is_missing():
    wl = _wl({"NVDA": 1.0, "AMD": -1.0, "MU": 2.0, "INTC": 0.5, "000660_KS": 3.0})
    wl["000660_KS"].pop("market_state")
    wl["000660_KS"]["vol_basis"] = "same_time_of_day"
    assert sum("ds-open" in c for c in _dots(day_strip_html(wl))) == 1


def test_the_tile_footnote_names_the_terminology_section_as_titled():
    h = _hist(70)
    out = _tape({"data_date": "2026-12-14"}, {"tape": [_tile("SPY", h[-1]["price"])]}, [], {"SPY": h})
    title = next(s["title"] for s in SECTIONS if s["id"] == "briefing-charts")
    assert f"Terminology, “{title}”, says why" in out and "never carry one" in out


def test_averages_far_apart_are_not_read_as_a_split():
    # seven reports with no stored average while the price halves on its own: not a split
    prices = [100.0, 100.0, 60.0, 58.0, 55.0, 52.0, 50.0, 50.0]   # a 40% fall inside the gap
    assert split_adjusted(_pts(prices, [100.0, None, None, None, None, None, None, 50.0])) == prices


def test_the_jump_nearest_the_ratio_wins_over_an_earlier_fall():
    # an average a report behind, a real 5% fall first and the 2-for-1 after it
    adj = split_adjusted(_pts([100.0, 95.0, 47.5], [100.0, 100.0, 50.0]))
    assert [round(x, 2) for x in adj] == [50.0, 47.5, 47.5]
    # blank averages: a real 35% fall and the split both fit; the split's jump is nearer the ratio
    adj = split_adjusted(_pts([100.0, 65.0, 60.0, 30.0, 30.0], [100.0, None, None, 50.0, 50.0]))
    assert [round(x, 2) for x in adj] == [50.0, 32.5, 30.0, 30.0, 30.0]


def test_a_step_of_the_average_with_no_same_way_jump_in_reach_changes_nothing():
    # the average two reports late: in its span only rises, which a 3-for-2 split cannot be
    prices = [150.0, 100.0, 110.0, 112.0]
    assert split_adjusted(_pts(prices, [150.0, 150.0, 150.0, 100.0])) == prices


def test_a_fall_far_smaller_than_the_ratio_is_not_taken_for_the_split():
    # the average steps by a tenth; the only fall in reach is 5%
    prices = [100.0, 95.0, 96.0]
    assert split_adjusted(_pts(prices, [100.0, 100.0, 10.0])) == prices
    prices = [100.0, 100.0, 25.0]   # a 75% fall against a tenth: nearer the ratio than no move, still too far
    assert split_adjusted(_pts(prices, [100.0, 100.0, 10.0])) == prices


# ── 8. After the third outside review (pack 2026-12-14-inspiration-build-r3) ──────────────────

def test_an_ordinary_day_is_never_taken_for_a_split():
    # its three inputs: a 5% fall, a 0.09% fall and a 1% fall, each the only same-way move in reach
    for prices, smas in (([100.0, 95.0, 96.0], [100.0, 100.0, 50.0]),
                         ([150.0, 100.0, 110.0, 109.9], [150.0, 150.0, 150.0, 100.0]),
                         ([200.0, 198.0, 197.0], [200.0, 100.0, 100.0])):
        assert split_adjusted(_pts(prices, smas)) == prices


def test_a_real_fall_the_report_before_does_not_take_a_clean_split():
    adj = split_adjusted(_pts([100.0, 70.0, 50.0], [100.0, 99.0, 66.0]))   # -30%, then 3-for-2 on +7.1%
    assert [round(x, 2) for x in adj] == [66.67, 46.67, 50.0]


def test_one_jump_is_never_taken_out_twice():
    adj = split_adjusted(_pts([100.0, 50.0, 51.0], [100.0, 50.0, 25.0]))   # a second, false halving
    assert adj == [50.0, 50.0, 51.0]


def test_the_aside_is_about_the_table_even_when_only_also_moved_names_are_listed():
    latest = {"data_date": "2026-12-14", "movers": [],
              "numbers": {"movers": {}, "also_moved": [{"key": "WRD", "name": "WeRide", "chg_pct": -5.2,
                                                        "x_usual": 2.1, "vol_ratio": 1.3}]}}
    wl = _wl({"NVDA": 1.0, "AMD": -1.0, "MU": 2.0, "INTC": 0.5, "TSM": 3.0})
    out = briefing_v2_html(latest, "2026-12-14", {}, wl, {})
    assert "<table" not in out.split('id="sec-movers"')[1].split("</section>")[0]
    assert "grouped by when" not in out and "Also moved, not looked up" in out and "× usual =" in out


def test_a_fund_chart_label_never_stands_out_of_the_plot():
    own = [{"date": f"2026-11-{d:02d}", "price": 100 + i * 9.727, "sma50": None, "sma200": None}
           for i, d in enumerate(range(1, 13))]
    fund = [dict(r, price=100.0) for r in own]
    out = relative_chart_html("NVDA", own, fund, None)
    tops = [float(x) for x in re.findall(r'class="pc-ylab" style="top:([0-9.]+)%"', out)]
    assert tops and all(t >= 16.0 for t in tops) and "+100%" not in out


# ── 9. The price chart in after-split prices (owner, 2026-12-14) ──────────────────────────────

def test_averages_are_scaled_up_to_the_first_one_at_the_new_count():
    # SiTime-style: the split day's averages are blank, the next report's are at the new count
    pts = [{"date": f"2026-12-0{i + 1}", "price": p, "sma50": a, "sma200": b}
           for i, (p, a, b) in enumerate([(472.5, 505.3, 552.13), (141.44, None, None), (130.09, 165.16, 184.06)])]
    rows, done = split_adjusted_rows(pts)
    assert [round(r["price"], 2) for r in rows] == [157.5, 141.44, 130.09]
    assert round(rows[0]["sma50"], 2) == 168.43 and round(rows[0]["sma200"], 2) == 184.04
    assert rows[1]["sma50"] is None and rows[2]["sma50"] == 165.16 and done == [("2026-12-02", 1 / 3)]
    # an average a report behind: the split day's own average is still at the old count
    lag = [{"date": f"2026-11-0{i + 1}", "price": p, "sma50": a, "sma200": None}
           for i, (p, a) in enumerate([(300.0, 300.0), (100.0, 300.0), (60.0, 100.0)])]
    rows, _ = split_adjusted_rows(lag)
    assert [round(r["sma50"], 2) for r in rows] == [100.0, 100.0, 100.0]
    assert pts[0]["price"] == 472.5                     # the stored rows are not changed


def test_a_past_report_before_the_split_shows_the_prices_it_recorded():
    own = _pts([800.0, 790.0, 776.0, 94.39, 79.24, 87.71], [1422.0, 1404.0, None, 170.69, 168.19, 166.06])
    before = price_chart_html("SNDK", own, "2026-11-03", lambda v: f"${v:.2f}")
    assert "$800.00 → $776.00" in before and "after-split" not in before and "split" not in before
    on = price_chart_html("SNDK", own, "2026-11-04", lambda v: f"${v:.2f}")
    assert "$100.00 → $94.39" in on and "Before the 8-for-1 split on 4 Nov, prices and averages are divided by 8" in on


def test_the_split_sentence_reads_every_kind_of_split():
    assert split_note([("2026-11-20", 0.125)]) == ("Before the 8-for-1 split on 20 Nov, prices and averages are "
                                                   "divided by 8, so the line is in after-split prices throughout.")
    assert "3-for-2 split on 1 Dec, prices and averages are divided by 1.5," in split_note([("2026-12-01", 2 / 3)])
    assert "1-for-10 reverse split on 1 Dec, prices and averages are multiplied by 10," in split_note(
        [("2026-12-01", 10.0)])
    two = split_note([("2026-11-06", 1 / 3), ("2026-03-02", 0.5)])
    assert two == ("Before the 3-for-1 split on 6 Nov, prices and averages are divided by 3. Before the 2-for-1 "
                   "split on 2 Mar, prices and averages are divided by 6 in all. The line is in after-split "
                   "prices throughout.")
    back = split_note([("2026-11-06", 2.0), ("2026-03-02", 0.5)])
    assert "1-for-2 reverse split on 6 Nov, prices and averages are multiplied by 2." in back
    assert "2-for-1 split on 2 Mar, prices and averages are as recorded." in back
    assert split_note([]) == ""


def test_the_fund_chart_note_says_each_thing_once():
    own = _pts([100.0 + i for i in range(12)], [None] * 12)
    out = relative_chart_html("NVDA", own, [dict(r, price=50.0 + i) for i, r in enumerate(own)], None)
    note = re.search(r'class="pc-note">(.*?)</div>', out).group(1)
    assert note.count("as in the chart above") + note.count("As in the chart above") == 1
    assert "share split" not in note                      # there was none
    halved = _pts([200.0] * 6 + [100.0 + i for i in range(6)], [190.0] * 6 + [95.0] * 6)
    fund = [dict(r, price=50.0 + i, sma50=None) for i, r in enumerate(halved)]
    assert "a share split is taken out, here from both lines" in relative_chart_html("NVDA", halved, fund, None)
    # SOXX's of 6 Nov 2026 stood under companies that had none
    assert "the fund's own share split is taken out" in (relative_chart_html("NVDA", [dict(r, price=50.0 + i, sma50=None) for i, r in enumerate(halved)], halved, None))


# ── 10. After the fourth outside review (pack 2026-12-14-inspiration-build-r4) ────────────────

def test_an_exact_split_on_the_report_before_wins_over_a_real_fall_after_it():
    # a 3-for-2 with the average a report behind, then a real 20% fall
    adj = split_adjusted(_pts([150.0, 100.0, 80.0], [150.0, 150.0, 100.0]))
    assert [round(x, 2) for x in adj] == [100.0, 100.0, 80.0]


def test_a_fund_chart_keeps_a_scale_when_the_only_other_gridline_is_near_the_top():
    vals = [100.0, 96.0, 98.0, 102.0, 105.0, 108.0, 111.0, 114.0, 117.0, 120.0, 122.0, 123.0]
    own = [{"date": f"2026-11-{i + 1:02d}", "price": v, "sma50": None, "sma200": None} for i, v in enumerate(vals)]
    out = relative_chart_html("NVDA", own, [dict(r, price=100.0) for r in own], None)
    assert re.search(r'class="pc-ylab rc-below" style="top:1[0-5]\.\d%">\+20%<', out)


# ── 11. After the fifth outside review (pack 2026-12-14-inspiration-build-r5) ─────────────────

def test_a_twenty_for_one_with_drift_is_not_read_as_twenty_one_for_one():
    pts = [{"date": "2026-11-18", "price": 2000.0, "sma50": 2000.0, "sma200": 2000.0},
           {"date": "2026-11-19", "price": 1950.0, "sma50": None, "sma200": None},
           {"date": "2026-11-20", "price": 97.5, "sma50": 97.5, "sma200": 97.5}]
    rows, done = split_adjusted_rows(pts)
    assert [round(r["price"], 2) for r in rows] == [100.0, 97.5, 97.5] and done == [("2026-11-20", 1 / 20)]


def test_an_average_a_report_ahead_of_the_price_still_finds_the_split():
    adj = split_adjusted(_pts([200.0, 198.0, 100.0], [200.0, 100.0, 100.0]))
    assert [round(x, 2) for x in adj] == [100.0, 99.0, 100.0]
    rows, _ = split_adjusted_rows(_pts([200.0, 198.0, 100.0], [200.0, 100.0, 100.0]))
    assert [r["sma50"] for r in rows] == [100.0, 100.0, 100.0]      # the new average is not scaled again


def test_rows_without_a_200_day_average_are_read():
    rows, _ = split_adjusted_rows([{"date": "2026-11-01", "price": 300.0, "sma50": 300.0},
                                   {"date": "2026-11-02", "price": 100.0, "sma50": 100.0}])
    assert rows[0]["price"] == 100.0


def test_a_price_gridline_on_a_half_step_keeps_its_decimal():
    own = _pts([24.0 + i * 0.5 for i in range(13)], [None] * 13)
    out = price_chart_html("NVDA", own, None, lambda v: f"${v:.2f}")
    labels = re.findall(r'class="pc-ylab"[^>]*>([^<]+)<', out)
    assert "27.5" in labels and "28" not in labels
