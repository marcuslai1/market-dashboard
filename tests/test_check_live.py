"""tools/check_live.py: the three faults of 25 December 2026 are named, and a right page is not."""
import math

from tools import check_live as c

SYM = {"SPY": "SPY", "VIX": "^VIX", "000660_KS": "000660.KS", "WTI": "CL=F"}
ROWS = {"SPY": [("2026-12-23", 734.43), ("2026-12-24", 740.23)],
        "^VIX": [("2026-12-23", 15.68), ("2026-12-24", 14.82), ("2026-12-25", math.nan)],
        "000660.KS": [("2026-12-23", 1177000.0), ("2026-12-24", 1178000.0)],
        "CL=F": [("2026-12-23", 81.29), ("2026-12-24", 80.93)]}
REPORT = {"meta": {"market_date": "2026-12-24"},
          "benchmarks": {"SPY": {"price": 740.23, "chg_pct": 0.79}, "VIX": {"price": 14.82, "chg_pct": -5.48}, "WTI": {"price": 79.0, "chg_pct": -3.0}},
          "watchlist": {"000660_KS": {"price": 1.0, "chg_pct": 9.0}}}


def page(**moves):
    right = {"SPY": (740.23, 0.79), "VIX": (14.82, -5.48), "000660_KS": (1178000.0, 0.085), "WTI": (80.93, -0.44)}
    out = {k: {"price": p, "chg_pct": moves.get(k, m)} for k, (p, m) in right.items()}
    return {**out, "__meta__": {"us_day": "2026-12-24"}}


def test_a_right_page_gives_no_line():
    assert c.against_rows(page(), ROWS, SYM) == []
    assert c.against_report(page(), REPORT, SYM) == ([], 2)          # Seoul and oil are not held against the report


def test_each_fault_of_the_day_is_named():
    after_hours = c.against_rows(page(SPY=0.66), ROWS, SYM)
    seoul = c.against_rows(page(**{"000660_KS": -0.08}), ROWS, SYM)
    holiday = c.against_rows(page(VIX=0.0), ROWS, SYM)
    assert [len(x) for x in (after_hours, seoul, holiday)] == [1, 1, 1]
    assert "from the close of 2026-12-23 (15.68) it is -5.48%" in holiday[0]
    assert c.against_report(page(VIX=0.0), REPORT, SYM)[0][0].startswith("VIX: the page shows 14.82 and +0.00%")


def test_the_report_is_left_out_once_new_york_has_traded_again():
    live = page()
    live["__meta__"]["us_day"] = "2026-12-28"
    assert c.against_report(live, REPORT, SYM) == ([], 0)


def test_a_quote_that_did_not_come_is_not_a_fault():
    live = page()
    del live["SPY"]
    live["VIX"]["chg_pct"] = None
    assert c.against_rows(live, ROWS, SYM) == []
    assert c.against_report(live, REPORT, SYM) == ([], 0)
