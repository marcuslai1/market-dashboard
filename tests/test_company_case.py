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
    assert c["bet"].endswith(".") and c["worry"].endswith(".") and ("price" in c) != ("bars" in c)
    days = [date.fromisoformat(s["until"]) for s in c["next"]]
    assert days == sorted(days) and all(s["when"] and s["what"] and (s["counts"] or s["look"]) for s in c["next"])
    text = _text(company_case_html({**c, "as_of": "2026-12-24"}, 400.0, "2026-12-25"))
    for part in ("The bet", "The biggest worry", "Next date to watch", "What the price takes for granted", "Not advice."):
        assert part in text
    # no signal words and no view of the owner's on a public page
    assert not re.search(r"\b(buy|sell|accumulate|undervalued|overvalued|cheap|your|owner)\b(?! about| more)", text, re.I), text


def test_the_sum_is_worked_out_from_the_reports_own_price():
    text = _text(company_case_html(_case(price=PRICE), 348.11, "2026-12-25"))
    assert "about $30" in text and "the price of $348.11, less $47" in text
    assert "That is more than analysts expect in any year they forecast" in text
    lower = _text(company_case_html(_case(price=PRICE), 247.0, "2026-12-25"))
    assert "about $20" in lower and "That is more than the profit expected for 2026, but less than for 2027." in lower
    assert "less than the profit expected for 2026." in _text(company_case_html(_case(price=PRICE), 147.0, "2026-12-25"))


def test_a_price_below_the_cash_and_the_expected_profit_says_so():
    text = _text(company_case_html(_case(price=PRICE), 40, "2026-12-25"))
    assert "already cover the price" in text and "Needed in each" not in text


def test_a_memory_maker_is_set_beside_an_ordinary_year():
    price = {"covered": 60, "until": "June 2028", "this": ["year to June 2027", 28.27], "next": ["year to June 2028", 35.32], "past": 0.2}
    text = _text(company_case_html(_case(price=price), 87.46, "2026-12-25"))
    assert "about $2.7" in text and "$0.20" in text and "That is far less than the profit expected for the year to June 2027, but far more than it would earn at its past average margin." in text


@pytest.mark.parametrize("price", [None, float("nan"), 0, "n/a"])
def test_without_a_usable_price_the_sum_is_left_out_and_the_date_line_stays(price):
    text = _text(company_case_html(_case(price=PRICE), price, "2026-12-25"))
    assert "takes for granted" not in text and "The bet" in text and "Written 24 Dec 2026" in text


def test_the_next_date_moves_on_once_it_has_passed():
    steps = [{"until": "2027-01-08", "when": "Fri 8 Jan", "what": "December sales", "counts": "Below 545.", "look": ""},
             {"until": "2027-01-21", "when": "About 14 Jan", "what": "Results", "counts": "", "look": "Below 30%."}]
    on = lambda day: _text(company_case_html(_case(next=steps), None, day))      # noqa: E731
    assert "December sales" in on("2027-01-08") and "Worth a closer look" not in on("2027-01-08")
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
