"""The one briefing (record schema 3): one logged text drawn word for word, the numbers under it."""
import html
import re

from components.briefing.daily_briefing import briefing_card_html
from components.briefing.one_briefing import markets_html, text_html, top_html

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
    markup = re.sub(r'<span class="ob-verdict".*?</span>', "", markup)      # the copy beside a headline, not a word more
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


MINUTE = TEXT.replace("## The big picture", """**In one minute**
- Most of our names rose, 27 of 28. The fund gained 3.3%.
- Micron beat its own forecast. Can't tell yet.

## The big picture""", 1).replace("- **What changed:** $63.61B.", "- **What changed:** $63.61B.\n- **Driver or mood:** A driver: prices.")


def test_the_summary_opens_the_page_with_its_first_sentence_large():
    out = top_html(MINUTE)
    assert '<p class="ob-opening">Most of our names rose, 27 of 28.</p><p class="ob-point">The fund gained 3.3%.</p>' in out
    assert out.count('<li class="ob-point">') == 1 and "ob-asof" in out
    card = briefing_card_html({"latest": _latest(MINUTE)}, "2026-12-18")
    assert card.index("ob-minute") < card.index("bf-cols") < card.index("The big picture")
    long = top_html("**In one minute**\n" + "A very long opening sentence " * 6 + "ends here. Then more.\n\n## A\n")
    assert "ob-opening" not in long and "ends here. Then more." in long
    assert "ob-minute" not in top_html(TEXT)                                 # a text without one draws as before


def test_an_answer_stands_beside_its_own_headline_only():
    out = text_html(MINUTE)
    assert out.count('class="ob-verdict"') == 1                              # Micron's; "Rates" gives none
    assert re.search(r"Micron beat its own forecast\.</h3><span class=\"ob-verdict\" data-v=\"driver\"[^>]*>A driver</span>", out)
    said = " ".join(w for w in re.sub(r"[*#\[|]|^- |---", " ", re.sub(r"\]\([^)]*\)", "", MINUTE.split("\n", 1)[1]), flags=re.M).split())
    squeeze = lambda s: re.sub(r"[\s:]", "", s)                            # noqa: E731
    assert squeeze(_words(out)) == squeeze(said)


def test_now_is_counted_from_the_close_beside_it():
    nums = {"tape": [{"name": "SPY", "chg_pct": 0.79, "price": 734.44, "5d_pct": 5.84, "mo_pct": 2.0, "x_usual": 0.6},
                     {"name": "VIX", "chg_pct": -9.63, "price": 15.68, "5d_pct": -34.0},
                     {"name": "US10Y", "chg_pct": 0.34, "level": 5.03, "bp": 2, "price": 5.03, "5d_pct": 2.7},
                     {"name": "USDSGD", "chg_pct": 0.04, "price": 1.3011, "5d_pct": -0.24}],
            "health": {"last_us_session": "2026-12-23"}}
    live = {"SPY": {"price": 740.23, "session": "NIGHT"}, "VIX": {"price": 14.77, "session": None},
            "US10Y": {"price": 5.032, "session": None}}
    out = markets_html(nums, "2026-12-24", live=live)
    spy, vix, ten, sgd = re.split(r'(?=<div class="ob-mk-row" role="row">)', out)[1:]
    assert spy.count('bf-v bf-up ob-mv">+0.79%') == 2 and "NIGHT" in spy          # 740.23 / 734.44, not the quote's own change
    assert "14.77" in vix and "−5.80%" in vix and "bf-down" not in vix       # a gauge takes no colour
    assert "5.03%" in ten and ">0bp<" in ten and "ob-none" in sgd
    assert "Wed 23 Dec" in out and "since that close" in out
    assert markets_html({}, "2026-12-24") == "" and "ob-none" in markets_html(nums, "2026-12-24")


def test_a_record_with_no_numbers_or_no_text_still_draws():
    assert "The big picture" in briefing_card_html({"latest": _latest(numbers=None)}, "2026-12-18")
    assert "DAILY BRIEFING" in briefing_card_html({"latest": _latest(sections=None)}, "2026-12-18")
