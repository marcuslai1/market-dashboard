"""The case for a company in four lines, at the top of its opened row (components/watchlist/company_case.py)."""
import json
import re
from datetime import date
from pathlib import Path

import pytest

from components.watchlist.company_case import cases_by_key, company_case_html, with_cases
from components.watchlist.drilldown import render_drilldown_detail_html

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "data" / "company_cases.json").read_text(encoding="utf-8"))
NAMES = [k for k in DATA if not k.startswith("_")]


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).replace("&#36;", "$").strip()


def _case(**kw):
    return {"bet": "It sells more.", "worry": "It sells less.", "as_of": "2026-12-24", **kw}


PRICE = {"covered": 47, "until": "December 2027", "this": ["2026", 17.5], "next": ["2027", 23.42]}


@pytest.mark.parametrize("name", NAMES)
def test_each_case_has_its_lines_and_its_dates_in_order(name):
    c = DATA[name]
    assert c["bet"].endswith(".") and c["worry"].endswith(".") and ("price" in c) != ("words" in c)
    days = [date.fromisoformat(s["until"]) for s in c["next"]]
    assert days == sorted(days) and all(s["when"] and s["what"] and (s["counts"] or s["look"]) for s in c["next"])
    text = _text(company_case_html({**c, "as_of": "2026-12-24"}, 400.0, "2026-12-25"))
    for part in ("The bet", "The biggest worry", "Next date to watch", "What the price takes for granted", "Written 24 Dec 2026."):
        assert part in text
    assert "not advice" in text.lower()
    # no signal words and no view of the owner's on a public page
    assert not re.search(r"\b(buy|sell|accumulate|undervalued|overvalued|cheap|your|owner)\b(?! about| more)", text, re.I), text


def test_the_sum_is_worked_out_from_the_reports_own_price():
    text = _text(company_case_html(_case(price=PRICE), 348.11, "2026-12-25"))
    assert "About $30 of profit a share in each of the ten years after December 2027" in text and "The price of $348.11, less $47" in text
    assert "That is more than analysts expect for 2026 or the year after. To earn the price back in ten years from profit alone" in text
    between = _text(company_case_html(_case(price=PRICE), 247.0, "2026-12-25"))
    assert "About $20 of" in between and "That is more than analysts expect for 2026, but less than for 2027." in between and "mean cheap" not in between
    left = _text(company_case_html(_case(price=PRICE), 147.0, "2026-12-25"))
    assert "That is about 57% of the profit analysts expect for 2026." in left and "A low figure doesn't mean cheap" in left


def test_the_expected_figures_say_which_years_they_are_for():
    from components.watchlist.company_case import _when
    assert [_when(x) for x in ("2026", "year to June 2027", "year to May 2028")] == ["in 2026", "to Jun 2027", "to May 2028"]


def test_a_forecast_that_falls_is_named_the_right_way_round():
    price = {**PRICE, "this": ["2026", 30.0], "next": ["2027", 12.0]}
    html = company_case_html(_case(price=price), 247.0, "2026-12-25")
    assert "That is more than analysts expect for 2027, but less than for 2026." in _text(html)
    assert "expected $30.00 in 2026, $12.00 in 2027" in _text(html) and 'style="left:40.0%;width:60.0%"' in html


def test_a_memory_maker_is_set_beside_its_past_average_margin():
    price = {"covered": 60, "until": "June 2028", "this": ["year to June 2027", 28.27], "next": ["year to June 2028", 35.32], "past": 0.2}
    text = _text(company_case_html(_case(price=price), 87.46, "2026-12-25"))
    assert "About $2.70 of profit" in text and "needed $2.70" in text
    assert ("That is about 10% of the profit analysts expect for the year to June 2027. But at its past average margin, on today's volume, "
            "it would earn only about $0.20.") in text


def test_a_price_below_the_cash_and_the_expected_profit_says_so():
    html = company_case_html(_case(price=PRICE), 40, "2026-12-25")
    assert "already cover the price" in _text(html) and "cc-scale" not in html


@pytest.mark.parametrize(("price", "need", "expected"), [
    (348.11, ("end", 100.0), ("mid", 68.0)),       # needs more than either year: the mark closes the line
    (61.0, ("start", 6.0), ("end", 100.0)),        # needs little: the block closes it
])
def test_the_line_runs_from_zero_to_the_largest_and_its_labels_stay_inside(price, need, expected):
    html = company_case_html(_case(price=PRICE), price, "2026-12-25")
    for tag, (side, at) in (("need", need), ("exp", expected)):
        got = re.search(rf'cc-tag-{tag}" data-at="(\w+)" style="--x:([\d.]+)%', html)
        assert got and got[1] == side and abs(float(got[2]) - at) < 0.6, (tag, got and got.groups())
    pin = float(re.search(r'cc-pin" style="--x:([\d.]+)%', html)[1])
    band = [float(x) for x in re.search(r'cc-band" style="left:([\d.]+)%;width:([\d.]+)%', html).groups()]
    assert 0 <= pin <= 100 and band[0] >= 0 and sum(band) <= 100.1
    assert 'role="img" aria-label="Needed each year: about' in html


def test_a_company_without_a_profit_has_words_and_no_line():
    html = company_case_html({**DATA["NBIS"], "as_of": "2026-12-24"}, 95.17, "2026-12-25")
    assert "cc-scale" not in html and "cc-how" not in html and "$7.4bn in cash" in _text(html) and "Not advice." in _text(html)


@pytest.mark.parametrize("price", [None, float("nan"), 0, "n/a"])
def test_without_a_usable_price_the_sum_is_left_out_and_the_date_line_stays(price):
    text = _text(company_case_html(_case(price=PRICE), price, "2026-12-25"))
    assert "takes for granted" not in text and "The bet" in text and "Written 24 Dec 2026" in text


def test_the_next_date_moves_on_once_it_has_passed():
    steps = [{"until": "2027-01-08", "when": "Fri 8 Jan", "what": "December sales", "counts": "Below 545.", "look": ""},
             {"until": "2027-01-21", "when": "About 14 Jan", "what": "Results", "counts": "", "look": "Below 30%."}]
    on = lambda day: _text(company_case_html(_case(next=steps), None, day))      # noqa: E731
    assert "December sales" in on("2027-01-08") and "Raises a question" not in on("2027-01-08")
    assert "December sales" not in on("2027-01-09") and "Results" in on("2027-01-09") and "Counts against" not in on("2027-01-09")
    assert "Next date to watch" not in on("2027-01-22")


def test_an_older_report_does_not_show_lines_written_after_it():
    assert cases_by_key(DATA, "2026-12-23") == {} and set(cases_by_key(DATA, "2026-12-24")) == set(NAMES)
    assert cases_by_key({}, "2026-12-25") == {} and cases_by_key(None, "2026-12-25") == {}


def test_the_case_joins_the_card_and_leaves_the_others_alone():
    cards = {"TSM": {"what_they_do": "It makes chips."}, "AMD": {"what_they_do": "It designs chips."}}
    out = with_cases(cards, {"TSM": _case()})
    assert out["AMD"] is cards["AMD"] and "_case" not in cards["TSM"] and out["TSM"]["what_they_do"]
    opened = render_drilldown_detail_html("TSM", {"price": 348.11}, profile=out["TSM"], report_date="2026-12-25")
    assert opened.index("dd-what") < opened.index('class="cc"')
    assert 'class="cc"' not in render_drilldown_detail_html("AMD", {"price": 480.0}, profile=out["AMD"], report_date="2026-12-25")


def test_a_dollar_sign_never_reaches_streamlit_as_maths_and_no_verdict_colour_is_used():
    html = "".join(company_case_html({**DATA[n], "as_of": "2026-12-24"}, 400.0, "2026-12-25") for n in NAMES)
    assert "$" not in html
    css = (ROOT / "assets" / "theme.css").read_text(encoding="utf-8")
    rules = re.findall(r"[^{}]*\.cc[\s\-:>.][^{}]*\{[^}]*\}", css)
    assert len(rules) > 15 and not any(t in r for r in rules for t in ("--up", "--down", "--stress", "#"))
