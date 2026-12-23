"""The one briefing (record schema 3): one logged text drawn word for word, the numbers under it."""
import html
import re

from components.briefing.daily_briefing import briefing_card_html
from components.briefing.one_briefing import text_html

TEXT = """**Briefing for Friday 18 December 2026**
US prices: the close of Thursday 17 Dec.

## The big picture

**A broad rally: 27 of the 28 names rose.**

- **How wide:** the fund rose 3.3%, 2.5 × its usual day.
- **Why, as reported:** relief ([Reuters](https://www.reuters.com/a?b=1&c=$2), 17 Dec).

## What matters

**1. Micron beat its own forecast.**
- **Expected:** $61.5B.
- **What changed:** $63.61B.

**2. Rates.**
- **Expected:** nothing on file.

## The hope, and what is on record

| | |
|---|---|
| **The hope** | More chips into China. |
| **Not known** | Which chips, and *when*. |

## Names

- **AMD +11.6%, 1.9 ×.** The China hope.
- 15 more names rose.

*AP was read in part.*"""


def _latest(text=TEXT, **over):
    return {"schema": 3, "id": "x", "data_date": "2026-12-18", "ts_sgt": "2026-12-18T14:10:00+08:00",
            "what_matters": ["Micron beat its own forecast."], "sections": {"briefing": text}, "sources": [],
            "numbers": {"tape": [{"name": "SPY", "chg_pct": 3.3, "5d_pct": 1.0, "x_usual": 2.5}],
                        "calendar": [{"date": "2026-12-23", "time": "21:30", "kind": "macro", "impact": "high", "what": "US GDP"},
                                     {"date": "2026-12-25", "time": None, "kind": "event", "impact": "medium", "what": "US closed"}],
                        "also_moved": [{"key": "BE", "name": "Bloom", "chg_pct": 9.0, "x_usual": 1.2}],
                        "health": {"expected": 28, "fetched": 28}}, **over}


def _words(markup):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def test_every_word_of_the_text_is_drawn_in_its_order():
    said = re.sub(r"\]\([^)]*\)", "", TEXT.split("\n", 1)[1])
    said = " ".join(w for w in re.sub(r"[*#\[|]|^- |---", " ", said, flags=re.M).split())
    squeeze = lambda s: re.sub(r"[\s:]", "", s)                            # noqa: E731 - a label column drops its colon
    assert squeeze(_words(text_html(TEXT))) == squeeze(said)


def test_labels_take_a_column_only_when_every_line_has_one():
    out = text_html(TEXT)
    assert out.count('class="tp-tag"') == 5                                  # How wide, Why; Expected, What; Expected
    assert '<span class="tp-tag">Expected</span>' in out and "<strong>AMD +11.6%, 1.9 ×.</strong>" in out


def test_markup_and_odd_links_in_the_text_stay_text():
    out = text_html("## A\n\n<script>x</script> [a](javascript:alert(1)) [b](https://x.com/\"onclick=)")
    assert "<script" not in out and "javascript" not in out
    assert re.findall(r'href="([^"]*)"', out) == ["https://x.com/&quot;onclick="]          # the quote stays inside it
    assert "$" not in text_html(TEXT)                                        # Streamlit reads two of them as LaTeX
    assert "\n\n" not in text_html(TEXT)


def test_the_card_carries_the_text_then_what_nobody_typed():
    out = briefing_card_html({"latest": _latest()}, "2026-12-18", day_watchlist={
        k: {"chg_pct": v, "price": 1.0} for k, v in (("BE", 9.0), ("AMD", 11.6), ("MU", 7.2), ("NVDA", 11.8), ("INTC", 5.0))})
    order = [out.index(x) for x in ("Friday 18 December", "The big picture", "Names</h2>", "Markets", "Also moved", "Dates ahead",
                                    "Data notes")]
    assert order == sorted(order)
    assert "US GDP<small>21:30</small>" in out and "US closed</b>" in out
    assert "Written 14:10 SGT" in out and 'data-stale="1"' not in out
    assert 'data-stale="1"' in briefing_card_html({"latest": _latest()}, "2026-12-21")


def test_a_record_with_no_numbers_or_no_text_still_draws():
    assert "The big picture" in briefing_card_html({"latest": _latest(numbers=None)}, "2026-12-18")
    assert "DAILY BRIEFING" in briefing_card_html({"latest": _latest(sections=None)}, "2026-12-18")
