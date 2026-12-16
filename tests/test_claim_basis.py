"""Where a claim comes from on the briefing card (MarketReport spec 2026-12-16-briefing-news-sourcing.md, R4)."""
from __future__ import annotations

import copy
import pathlib
import re

from components.briefing.daily_briefing import briefing_card_html
from tests.test_briefing_card import _v2


def _card(latest_over: dict) -> str:
    payload = _v2()
    latest = copy.deepcopy(payload["latest"])
    latest.update(latest_over)
    return briefing_card_html({"latest": latest}, latest["data_date"])


def _items(**basis):
    return [{"kind": "after", "head": "Report of a probe.", "detail": "Reuters, citing two people, says so.",
             "src": [1], "basis": basis}]


def test_an_unconfirmed_item_shows_its_word_its_response_and_the_key():
    html = _card({"what_matters": _items(tier="unconfirmed", via="Reuters", sourcing="two people familiar",
                                         response="declined to comment (Reuters)")})
    assert '<span class="bf-basis" data-tier="unconfirmed">Unconfirmed</span>Report of a probe.' in html
    assert '<span class="bf-resp">Response: declined to comment (Reuters)</span>' in html
    assert html.count('class="bf-basis-key"') == 1
    assert "say where a claim comes from, not whether it is true" in html


def test_official_and_reported_items_show_their_word_and_no_response():
    for tier, word in (("official", "Official"), ("reported", "Reported")):
        html = _card({"what_matters": _items(tier=tier, response="should not show")})
        assert f'data-tier="{tier}">{word}</span>' in html
        assert "bf-resp" not in html and "should not show" not in html


def test_a_data_item_and_a_record_without_basis_draw_as_before():
    plain = _card({})
    assert "bf-basis" not in plain and "bf-resp" not in plain                 # every briefing before the rule
    html = _card({"what_matters": _items(tier="data")})
    assert "bf-basis" not in html                                            # the day's own figures: no word


def test_after_the_data_items_carry_the_word_too():
    html = _card({"after_data": [{"lead": "Dinner:", "text": "Leaders met.", "src": [1],
                                  "basis": {"tier": "reported", "via": "Yahoo Finance"}}]})
    assert '<span class="bf-basis" data-tier="reported">Reported</span><b>Dinner:</b>' in html
    assert html.count('class="bf-basis-key"') == 1


def test_an_unknown_tier_or_an_empty_response_draws_nothing_extra():
    html = _card({"what_matters": _items(tier="rumour")})
    assert "bf-basis" not in html
    html = _card({"what_matters": _items(tier="unconfirmed", sourcing="x", response="  ")})
    assert "Unconfirmed</span>" in html and "bf-resp" not in html


def test_the_word_takes_no_colour():
    css = (pathlib.Path(__file__).resolve().parents[1] / "assets" / "theme.css").read_text(encoding="utf-8")
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    rules = [body for sel, body in re.findall(r"([^{}]*\.bf-(?:basis|resp)[^{}]*)\{([^}]*)\}", css)]
    assert rules, "the basis rules are missing"
    for body in rules:
        colours = re.findall(r"color:\s*([^;]+);", body)
        assert all(c.strip() in ("var(--ink-2)", "var(--ink-3)") for c in colours), body
        assert "--tone" not in body and "--up" not in body and "--down" not in body and "--stress" not in body
