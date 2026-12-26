"""The day's picture, the drawings beside the stories and the line of time: nothing on them that the report or the text
does not say."""
import copy
import json
import re
from pathlib import Path

import pytest

from components.briefing import day_page
from components.briefing import day_picture as dp
from components.briefing import drawings as dr
from components.briefing.daily_briefing import briefing_card_html

ROOT = Path(__file__).resolve().parent.parent
LIST = {k: {"chg_pct": v, "price": 1.0} for k, v in (
    ("NVDA", 4.36), ("ANT", 10.9), ("MU", -0.4), ("MSFT", 0.0), ("INTC", -6.2), ("AVGO", 2.75), ("TSM", 0.9), ("GOOG", 0.8))}


# ── the picture ──────────────────────────────────────────────────────────────

def _hits(view, places):
    size = places["size"]
    boxes = []
    for key, (x, y, named) in places["at"].items():
        wide = size + (dp._tag_width(key, view[1]) if named else 0)
        boxes.append((x / 100 * view[1], y, wide, size))
    return [(a, b) for i, a in enumerate(boxes) for b in boxes[:i]
            if a[0] < b[0] + b[2] - .01 and b[0] < a[0] + a[2] - .01 and a[1] < b[1] + b[3] - .01 and b[1] < a[1] + a[3] - .01]


def test_every_stored_day_can_be_drawn_and_a_height_is_a_move():
    """The last forty reports in every view: each company with a move is there, on one straight scale, inside the
    picture, on its own side of the waterline, and covered by nothing."""
    days = sorted((ROOT / "data").glob("morning_report_*.json"))[-40:]
    assert len(days) == 40
    for day in days:
        names = dp.moves(json.loads(day.read_text(encoding="utf-8")).get("watchlist"))
        for view in dp._VIEWS:
            p = dp.place(names, *view[1:])
            assert set(p["at"]) == {k for k, _, _ in names}, (day.name, view[0])
            assert not _hits(view, p), (day.name, view[0])
            # the edge nearest the line: the bottom of a riser, the top of a faller
            edge = {k: p["at"][k][1] + (p["size"] if v > 0 else 0) for k, v, _ in names}
            assert all(y >= 0 and y + p["size"] <= view[2] for _, y, _ in p["at"].values())
            per = [(p["zero"] - edge[k]) / v for k, v, _ in names if abs(v) > .5 and k not in p["off"]]
            assert max(per) - min(per) < 1e-6 and min(per) > 0                 # one scale, up is up


def test_a_move_that_dwarfs_the_rest_stands_at_the_edge_with_its_true_figure():
    names = {**LIST, "SITM": {"chg_pct": -70.2}}
    p = dp.place(dp.moves(names), *dp._VIEWS[-1][1:])
    assert p["off"] == {"SITM"} and p["at"]["SITM"][1] + p["size"] == pytest.approx(dp._VIEWS[-1][2] - 8)
    out = dp.picture_html(names)
    assert "<b>SiTime</b>−70.2% ↓</span>" in out and "An arrow marks" in out and 'title="SiTime −70.2%"' in out
    assert "arrow" not in dp.picture_html(LIST)


def test_the_picture_names_the_largest_moves_and_says_what_the_briefing_says():
    out = dp.picture_html(LIST, {"NVDA": "<p>A report.</p>"}, {"NVDA": "0.8×"})
    assert out.count('class="dp-co') == 8 and out.count('name="dp-day"') == 8
    assert "<b>Of all 8, 5 rose, 1 did not move and 2 fell.</b>" in out
    nvda = out.split('title="Nvidia +4.4%"')[1].split("</details>")[0]
    assert "<p>A report.</p>" in nvda and "0.8× its usual day" in nvda
    assert "gives no reason" in out.split('title="Intel −6.2%"')[1].split("</details>")[0]
    assert 'aria-label="Intel fell, −6.2%"' in out and 'aria-label="Microsoft did not move, 0.0%"' in out
    assert dp.picture_html({"NVDA": {"chg_pct": 1.0}}) == "" and dp.picture_html(None) == ""


def test_no_smaller_move_is_named_over_a_larger_one():
    """On a phone the name of the first company stood in the middle and blocked both sides: Nvidia's +4.4% had none, Tower's
    +3.2% had one (24 Dec 2026; 49 of the 70 reports to that day)."""
    moves = {"ANT": 10.9, "CRWV": 6.6, "AXTI": 5.8, "BE": 5.1, "NVDA": 4.4, "TSEM": 3.2, "AVGO": 2.8, "AMD": 2.5, "INTC": 2.1, "MU": 1.9, "TSM": 1.4,
             "MSFT": 0.6, "AMZN": 0.4, "GOOG": -0.4, "META": -0.7}
    names = dp.moves({k: {"chg_pct": v} for k, v in moves.items()})
    for view in dp._VIEWS:
        at = dp.place(names, *view[1:])["at"]
        tags = [at[k][2] for k, _, _ in sorted(names, key=lambda n: -abs(n[1]))]
        assert all(tags[:3]) and tags == sorted(tags, reverse=True), view[0]


def test_one_company_with_two_listings_says_which_is_which():
    two = {**LIST, "000660_KS": {"chg_pct": -0.1}, "SKHY": {"chg_pct": 1.7}}
    html = dp.picture_html(two)
    assert html.count('class="dp-list"') == 2 and '<i class="dp-list">Seoul</i>' in html and '<i class="dp-list">US</i>' in html
    assert "dp-list" not in dp.picture_html({**LIST, "SKHY": {"chg_pct": 1.7}})


def test_a_line_that_names_two_companies_or_runs_on_from_its_lead_is_set_whole():
    rows, rest = day_page._named("- **AXT -3.8%, 0.4 ×, and Tower Semiconductor -3.7%, 0.6 ×**, the two largest falls on the list.\n"
                                 "- **Anthropic +2.7%, 0.4 ×**, a record close at $157.05.\n"
                                 "- **DBS -1.6%, 1.5 ×; OCBC -1.4%, 1.0 ×; UOB -1.4%, 0.9 ×; all part-day.** We found no report.\n"
                                 "- **AMD +11.6%, 1.9 ×.** A broker.\n- **A quiet group.** Nothing moved 5%.")
    assert [(r[1], r[2], r[3], r[5]) for r in rows] == [
        ("AXT", "-3.8%", "0.4 ×", 0), ("Tower Semiconductor", "-3.7%", "0.6 ×", 0), ("Anthropic", "+2.7%", "0.4 ×", 1),
        ("DBS", "-1.6%", "1.5 ×", 2), ("OCBC", "-1.4%", "1.0 ×", 2), ("UOB", "-1.4%", "0.9 ×, all part-day", 2), ("AMD", "+11.6%", "1.9 ×", 3)]
    assert [r[4] for r in rows[:3]] == ["The two largest falls on the list."] * 2 + ["A record close at $157.05."]
    assert rest == "- **A quiet group.** Nothing moved 5%."
    html = day_page._names("Names", rows, "", "")
    assert html.count("<li>") == 4 and html.count("The two largest falls on the list.") == 1 and '<p class="tp-text">,' not in html


def test_a_panel_opens_away_from_the_company_it_is_about():
    out = dp.picture_html(LIST)
    top, low = (re.search(rf'<details class="dp-co([^"]*)"[^>]*><summary title="{n}', out).group(1) for n in ("Anthropic", "Intel"))
    assert top == "" and low.split() == [f"dp-up-{v[0]}" for v in dp._VIEWS]
    css = (ROOT / "assets" / "theme.css").read_text(encoding="utf-8")
    for v in dp._VIEWS:
        assert f".dp-up-{v[0]} .dp-sheet {{ top: auto;" in css and f".dp-tag-{v[0]} {{ display: block; }}" in css
        assert f"--s: var(--{v[0]}s); --z: var(--{v[0]}z);" in css and f"--x: var(--{v[0]}x); --y: var(--{v[0]}y);" in css


def test_a_day_whose_numbers_are_held_shows_no_picture():
    latest = {"schema": 3, "data_date": "2026-12-18", "sections": {"briefing": "**In one minute**\n- A. B.\n\n## A\n\nx"}, "numbers": {"hold": True}}
    assert "dp-pic" not in briefing_card_html({"latest": latest}, "2026-12-18", day_watchlist=LIST)
    assert "dp-pic" in briefing_card_html({"latest": {**latest, "numbers": {}}}, "2026-12-18", day_watchlist=LIST)


# ── the drawings ─────────────────────────────────────────────────────────────

STORY = """**1. A report of chips**
- **Expected:** Sales of [$700 billion](https://a.com/x) a year; prices **3.7% higher**. The truce ends on 10 January.
- **What changed:** It may buy about $250 billion of chips. Prices rose 3.8%, after 3.9% in October. The truce runs to 10 July."""


def _p(value, text, quote, state="expected", label="a year"):
    return {"value": value, "text": text, "label": label, "state": state, "quote": quote}


SHARE = {"kind": "share", "note": "", "whole": _p(700, "$700 billion", "Sales of $700 billion a year"),
         "part": _p(250, "about $250 billion", "It may buy about $250 billion of chips", "reported", "chips")}
BARS = {"kind": "bars", "title": "Sales", "note": "", "bars": [SHARE["whole"], SHARE["part"]]}
SCALE = {"kind": "scale", "note": "", "rows": [{"title": "Prices", "points": [
    _p(3.7, "3.7%", "prices 3.7% higher", label="expected"), _p(3.8, "3.8%", "Prices rose 3.8%", "happened", "now"),
    _p(3.9, "3.9%", "after 3.9% in October", "before", "October")]}]}
SPAN = {"kind": "span", "note": "", "start": {"date": "2026-12-24", "text": "Today"},
        "was": {"date": "2027-01-10", "text": "10 January", "label": "was", "quote": "The truce ends on 10 January"},
        "now": {"date": "2027-07-10", "text": "10 July", "label": "now", "quote": "The truce runs to 10 July"}}


def test_a_true_drawing_is_drawn_to_scale():
    for d in (SHARE, BARS, SCALE, SPAN):
        assert dr.problems(d, STORY) == []
    share = dr.drawing_html(SHARE, STORY)
    assert 'class="dr-reported" style="width:35.7%"' in share and 'class="dr-box dr-expected"' in share
    assert "<b><small>about</small> &#36;250 billion</b>" in share
    assert 'dr-reported" style="width:35.7%"' in dr.drawing_html(BARS, STORY) and "from zero" in dr.drawing_html(BARS, STORY)
    scale = dr.drawing_html(SCALE, STORY)
    assert '<i class="dr-way dr-back" style="left:50.0%;width:40.0%"></i>' in scale      # from 3.9% before to 3.8% now
    assert re.findall(r'dr-dot dr-(\w+)(?: dr-over)?" style="left:([\d.]+)%', scale) == [("happened", "50.0"), ("expected", "10.0"), ("before", "90.0")]
    assert "does not start at zero" in scale
    span = dr.drawing_html(SPAN, STORY)
    assert 'class="dr-expected" style="width:8.6%"' in span and 'class="dr-agreed"' in span   # 17 of 198 days
    assert "dr-happened" not in span and dr.states(SPAN) == {"agreed"}      # an agreed date has not "happened"
    assert "time added or cut" in dr.key_html({"agreed"})


@pytest.mark.parametrize("draw, change", [
    (SHARE, lambda d: d["part"].update(quote="It will buy about $250 billion of chips")),       # words the story does not have
    (SHARE, lambda d: d["part"].update(value=350)),                                           # a length that is not the figure
    (SHARE, lambda d: d["part"].update(text="$250 billion or more")),
    (SHARE, lambda d: d["part"].update(label="a third of 800 chips")),                        # a number of its own
    (SHARE, lambda d: d["part"].update(state="confirmed")),
    (SHARE, lambda d: d.update(whole=d["part"], part=d["whole"])),
    (SHARE, lambda d: d.update(note="It is 36% of the year.")),
    (SHARE, lambda d: d["part"].update(SCALE["rows"][0]["points"][0])),                       # per cent of dollars
    (BARS, lambda d: d.update(bars=d["bars"][:1])),
    (SCALE, lambda d: d["rows"][0].update(points=d["rows"][0]["points"][:1])),
    (SPAN, lambda d: d["now"].update(date="2027-08-10")),                                     # drawn on another day than printed
    (SPAN, lambda d: d["was"].update(date="2026-12-01")),
    (SPAN, lambda d: d.update(kind="pie")),
])
def test_a_drawing_that_says_more_than_the_story_is_not_drawn(draw, change):
    d = copy.deepcopy(draw)
    change(d)
    assert dr.problems(d, STORY) and dr.drawing_html(d, STORY) == ""


# ── the page ─────────────────────────────────────────────────────────────────

TEXT = f"""**Briefing for Thursday 24 December 2026**

**In one minute**
- Most rose. More words.

## What matters

{STORY}

**2. Nvidia +4.4%, 0.8 ×: a story with no drawing**
- **Expected:** Nothing.
- **What changed:** It rose. More.
- **Driver or mood:** Mood.

## Since the close, and tonight

- The report comes out on Thursday 31 December at 21:30. On 21 December the law passed."""
LINE = [{"date": "2026-12-21", "time": "", "what": "The law passed", "state": "done", "quote": "On 21 December the law passed"},
        {"date": "2026-12-31", "time": "21:30", "what": "The report", "state": "coming", "quote": "The report comes out on Thursday 31 December at 21:30",
         "same_as": ["Jobless Claims"]},
        {"date": "2027-01-10", "time": "", "what": "Made up", "state": "coming", "quote": "The truce will surely end"}]
NUMS = {"calendar": [{"date": "2026-12-31", "time": "21:30", "what": "Jobless Claims"}, {"date": "2026-12-25", "what": "US closed"}],
        "further_out": [{"date": "2027-01-07", "what": "Jobless Claims"}, {"date": "2027-02-14", "what": "A conference"}]}


def _page(**over):
    latest = {"schema": 3, "data_date": "2026-12-24", "ts_sgt": "2026-12-24T14:49:00+08:00", "sections": {"briefing": TEXT}, "numbers": NUMS,
              "drawings": {"stories": [{"story": 1, "draw": SHARE}, {"story": 2, "draw": SHARE}], "line": LINE}, **over}
    return briefing_card_html({"latest": latest}, "2026-12-24", day_watchlist=LIST)


def test_a_drawing_stands_beside_its_own_story_only():
    page = _page()
    first, second = page.split('id="sec-story-1"')[1].split('id="sec-story-2"')
    assert '<figure class="dr">' in first and '<figure class="dr">' not in second      # the second story does not hold its figures
    assert '<li><i class="dr-reported"></i>reported, not confirmed</li>' in page and '<li><i class="dr-before"></i>' not in page
    assert '<figure class="dr">' not in _page(drawings=None) and "dr-legend" not in _page(drawings=None)


def test_a_company_in_the_picture_leads_to_its_story():
    nvda = _page().split('title="Nvidia +4.4%"')[1].split("</details>")[0]
    assert "<p>A story with no drawing</p>" in nvda and 'href="#sec-story-2"' in nvda


def test_the_line_of_time_tells_a_date_once():
    page = _page()
    line = page.split("What happened, and what comes next")[1]
    assert line.index("The law passed") < line.index("You are here") < line.index("US closed") < line.index("The report</p>")
    assert "Made up" not in page                                                      # its quote is not in the text
    near, far = line.split('<details class="dp-more dp-later">')
    assert "Jobless Claims" not in near                                               # the text's own event stands in for it
    assert "Jobless Claims" in far and "2 more dates from our calendar, 7 January to 14 February" in far          # the same words a week later are another date


def test_the_section_links_lead_to_sections_on_the_page():
    page = _page()
    links = re.findall(r'href="#(sec-[\w-]+)"', page.split('class="dp-jump"')[1].split("</nav>")[0])
    assert links == ["sec-day", "sec-today", "sec-week"] and all(f'id="{a}"' in page for a in links)


def test_a_phone_gets_the_news_first_and_the_whole_story_on_a_tap():
    second = _page().split('id="sec-story-2"')[1].split("</article>")[0]
    brief = second.split('class="dp-brief', 1)[1].split("</div>")[0]
    assert "It rose." in brief and "More." not in brief and "Nothing." in brief       # no drawing, so what was expected is said
    assert second.count("More.") == 2                                                  # in the fold, and on a wide window


def test_a_goal_is_not_drawn_as_a_forecast():
    """The Fed's 2% beside a 3.8% reading would otherwise read as a forecast that was missed."""
    from components.briefing import drawings as dr
    story = "Prices rose 3.8% in the year to October, on the measure behind the Fed's 2% goal."
    points = [{"value": 2, "text": "2%", "label": "the Fed's goal", "state": "goal", "quote": "the Fed's 2% goal"},
              {"value": 3.8, "text": "3.8%", "label": "the year to October", "state": "happened", "quote": "Prices rose 3.8% in the year to October"}]
    page = dr.drawing_html({"kind": "scale", "rows": [{"title": "US prices", "points": points}]}, story)
    assert "dr-goal" in page and "dr-expected" not in page
    assert "a goal or a ceiling" in dr.key_html({"goal"})


def test_the_fear_has_the_same_two_sides_as_the_hope():
    """Six of ten finished briefings carry the fear and two the hope: both stand in the same place, in the same form."""
    from components.briefing.day_page import one_briefing_html
    for word in ("fear", "hope"):
        text = (f"**Briefing for Wednesday 23 December 2026**\n\n## The big picture\n\nA fall.\n\n## The {word}, and what is on record\n\n"
                f"| | |\n|---|---|\n| **The {word}** | Lost sales. |\n| **For it** | One side. |\n| **Against it** | The other. |\n| **How big** | 9%. |\n\n"
                "## Names\n\n- **AXT -15.0%, 1.7 ×.** Our largest fall.\n")
        page = one_briefing_html({"data_date": "2026-12-23", "sections": {"briefing": text}, "numbers": {}})
        assert 'class="dp-for"' in page and 'class="dp-against"' in page and "Lost sales." in page, word
        assert f"<h3>For this {word}</h3>" in page and f"<h3>Against this {word}</h3>" in page     # not for the bill it is about
        assert page.index("Lost sales.") < page.index("Our largest fall."), word


def test_points_below_a_point_stay_under_it():
    from components.briefing.one_briefing import _blocks
    page = _blocks("- **Expected:** a decision.\n- **Driver or mood:** Can't tell yet.\n  - *Signed:* the limits start.\n  - *Vetoed:* it goes back.")
    assert page.count('class="tp-tag"') == 2 and page.count("tp-sub") == 1
    assert "<li><em>Signed:</em> the limits start.</li>" in page


def test_a_story_says_what_its_answer_answers_and_keeps_a_multiple_out_of_the_headline():
    from components.briefing.day_page import one_briefing_html
    text = ("**Briefing for Thursday 24 December 2026**\n\n## The big picture\n\n**Chips led a broad rise.**\n\nMost rose.\n\n## What matters\n\n"
            "**1. Nvidia +4.4%, 0.8 ×: a report of a large order**\n- **What changed:** A report.\n- **Driver or mood:** A driver: orders.\n\n"
            "**2. The truce runs to July**\n- **What changed:** It was signed.\n")
    page = one_briefing_html({"data_date": "2026-12-24", "sections": {"briefing": text}, "numbers": {}})
    assert "Nvidia +4.4%: a report of a large order</h3>" in page and '<span class="dp-st-x">a move of 0.8 × its usual day</span>' in page
    assert page.count("<span>Business or mood?</span>") == 1 and page.count('class="dp-how"') == 1 and ">The business</span>" in page
    # the line it copies asks and answers in the same words
    assert '<span class="tp-tag">Business or mood</span><span class="tp-text">The business: orders.' in page and "Driver or mood" not in page
    # With no "In one minute" the page opens with the big picture's own headline, once.
    assert '<h2 class="dp-title">Chips led a broad rise.</h2>' in page and page.count("Chips led a broad rise.") == 1


# ── what a phone keeps behind a tap (25 Dec 2026: the page ran to 16 phone screens) ──

def test_a_folded_part_is_whole_on_a_wide_screen_and_behind_a_named_tap_on_a_phone():
    html = day_page._fold("How big · Not known", "<p>words</p>")
    assert html.count("<p>words</p>") == 2                                   # one copy for each width
    assert '<details class="dp-more dp-tap"><summary>How big · Not known</summary><p>words</p></details>' in html
    assert '<div class="dp-wide"><p>words</p></div>' in html
    assert day_page._fold("Nothing", "") == ""
    css = Path("assets/theme.css").read_text(encoding="utf-8")
    assert ".dp-wide { display: none; }" in css                              # a phone
    assert ".dp-wide { display: block; } .dp-tap { display: none; }" in css   # wider


def test_a_phone_lists_the_texts_own_dates_and_the_next_day_and_closes_the_rest():
    latest = {"data_date": "2026-12-24", "ts_sgt": "2026-12-24 14:49"}
    nums = {"calendar": [{"date": "2026-12-24", "what": "A deadline today"}, {"date": "2026-12-25", "what": "Paris closed"},
                         {"date": "2026-12-28", "what": "Comments due"}],
            "further_out": [{"date": "2027-01-20", "what": "Results of a chip maker"}]}
    text = "The bill becomes law on 1 January if he does nothing."
    line = [{"date": "2027-01-01", "time": "", "what": "If Trump does nothing, the bill becomes law", "state": "coming",
             "quote": "The bill becomes law on 1 January if he does nothing."}]
    html = day_page._time_line("Since the close, and tonight", "", latest, nums, line, text)
    wide, phone = html.split('<div class="dp-tap">')
    first, closed = phone.split("<details")
    assert "A deadline today" in first and "Paris closed" in first and "the bill becomes law" in first
    assert "Comments due" not in first and "Comments due" in closed and "Results of a chip maker" in closed
    assert "2 more dates from our calendar, 28 December to 20 January" in closed
    open_wide, closed_wide = wide.split("<details")
    assert "Comments due" in open_wide and "1 more date from our calendar, 20 January" in closed_wide


def test_the_list_through_time_gives_a_phone_todays_two_figures_first():
    rows = [{"date": f"2026-12-{d:02d}", "above": 9 + d % 3, "n": 27, "mid": -4.0 + d / 10} for d in range(1, 25)]
    whole = day_page._breadth({"breadth": rows})
    html = day_page._through_time({"breadth": rows})
    assert whole
    assert 'class="dp-now-two dp-tap"' in html and "Show them through time" in html
    assert "Above their 50-day average: <b>9 of 27</b>" in html
    assert html.count("bf-br-plot") == 2 * whole.count("bf-br-plot")
    assert day_page._through_time({}) == day_page._breadth({})


def test_a_move_the_report_before_told_is_not_drawn_again():
    """After a US holiday the morning report repeats every US move (27 Nov 2026: 27 of 35 names)."""
    from components.briefing.day_strip import day_strip_html
    names = {k: {"chg_pct": v, "stale_session": k not in ("D05_SI", "O39_SI", "U11_SI", "005930_KS", "000660_KS"), "cluster": "X"}
             for k, v in {"NVDA": 4.4, "AMD": -3.3, "D05_SI": 0.1, "O39_SI": 0.3, "U11_SI": 0.6, "005930_KS": 4.3, "000660_KS": 6.3}.items()}
    assert {k for k, _, _ in dp.moves(names)} == {"D05_SI", "O39_SI", "U11_SI", "005930_KS", "000660_KS"}
    pic, strip = dp.picture_html(names), day_strip_html(names)
    assert "Of the 5 with a new price, 5 rose" in pic and "2 more have no new price since the report before and are left out." in pic
    assert "5 of 7 names" in strip and "2 more have no new price" in strip and "+4.4%" not in pic + strip and "NVDA" not in pic + strip
    fresh = {k: {**v, "stale_session": False} for k, v in names.items()}
    assert "Of all 7, 6 rose" in dp.picture_html(fresh) and "no new price" not in dp.picture_html(fresh) + day_strip_html(fresh)
