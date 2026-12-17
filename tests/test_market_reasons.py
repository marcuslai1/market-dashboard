"""The markets note's reason lines stand out from its other points (owner 2026-12-17).

The owner, reading the reason lines of the market-reasons trial (MarketReport
docs/evals/briefing-market-reasons-review.md, section 5): "I think the lines definitely makes
sense, but its not highlighted in a way that i knew that was the reasoning line for me to read".
Since 25 Nov 2026 the briefing writes each line about a Markets row as "<Row>: ...", one point a
line, with the note's other points (the RSI count, the high-yield spread, a release) after them.
The card now puts the row lines in a box headed "Reported reasons" under the tiles, each lead in bold,
and the other points after it as the list they were. Pinned here:

1. which leads are rows, and how many rows a lead names;
2. the pieces, their order on the card and the heading;
3. no word lost, changed or moved out of its piece; a note with no row line is drawn as before;
4. the stylesheet: ink only, the sentence size, a "no reported cause" row set like the movers'.

The notes below are the records' own, from MarketReport market_data/briefings.jsonl (the final
record of each date) and, for 24 Nov, the note the session rewrote under the 25 Nov rules
(~/agy-review/2026-11-24-card-filler/record_new_rules.json).
"""
import html as _html
import re
from pathlib import Path

from components.briefing.daily_briefing import briefing_card_html
from components.briefing.daily_briefing_v2 import (
    _ROW_NAMES,
    _note_points,
    _points,
    _row_lead,
    _tape_note,
)
from tests.test_briefing_card import _with_tape

ROOT = Path(__file__).resolve().parents[1]
CSS = re.sub(r"/\*.*?\*/", "", (ROOT / "assets" / "theme.css").read_text(encoding="utf-8"), flags=re.S)

DEC17 = ("Dollar index: Reuters ties the rise to growing bets that the gap between US and other countries' interest "
         "rates will widen, and calls it a fresh 21-month high; CNBC puts it down to markets pricing more Fed "
         "tightening next year after last week's Fed projections and producer prices that showed services costs "
         "picking up, on a day the 10-year yield rose 6bp.\n"
         "RSI: one name had an RSI under 30, against 14 in the 23 Nov report.")
NOV24 = ("Nasdaq 100 fund and chip fund: Reuters ties both to investors returning to AI-related shares after Nvidia "
         "reinstated Jensen Huang.\n"
         "Gold: Reuters says bargain hunters stepped in after last week's steep drop, and Bloomberg ties it to the "
         "wider rally after Huang's return (read through search results).\n"
         "VIX: no reported cause of its own found. Reuters' report on Monday's rally (item 1) says only that the "
         "index 'plunged'.\n"
         "Dollar index: Reuters says traders bet on a more hawkish Federal Reserve.\n"
         "US crude: Reuters puts the fall down to an increase in Middle East supplies.\n"
         "Singapore's MAS core inflation eased to 1.5% in the year to October from 2.0% in September, and all-items "
         "inflation slowed to 1.9% from 2.2% (MAS, released Monday 23 Nov).\n"
         "The high-yield credit spread was 3.76% on 20 Nov, the highest of its last seven monthly readings (low "
         "2.63%). That reading is from before Monday's rally.")
DEC11 = ("Dollar index: Reuters, in a report headed 'Higher rate expectations boost US dollar', says it reached its "
         "highest level since March 2025; Investing.com says a global equity sell-off, inflation concerns and "
         "expectations of further US rate rises drove haven demand, in the dollar's biggest daily percentage gain of "
         "the year, on a day the 10-year yield fell 1bp.\n"
         "USD/SGD: no reported cause found.\n"
         "RSI: none of the 28 names has an RSI under 30, against 14 in the 23 Nov report.\n"
         "High-yield spread: 3.65% on 9 Dec, the highest of the seven monthly readings shown (low 2.63%).")
DEC16 = ("10-year yield: AP says Treasury yields slipped after a report showed inflation at the wholesale level cooled "
         "a bit in November, though it remains stubbornly high.\n"
         "Oil: Reuters ties the fall to worries about economic growth and lower energy demand, which offset threats "
         "to shipping in the Middle East.\n"
         "US producer prices: final demand fell 0.1% in November, after a rise of 0.1% in October as BLS now shows "
         "it, and rose 5.7% over the year (6.3% in October); without food and energy they rose 0.4% on the month "
         "(0.3%) and 3.9% over the year (3.8%) (BLS). CNBC says hot core producer prices added to fears that the Fed "
         "will raise rates several times in 2027.")
DEC01 = ("Dollar index: Reuters says Monday's high of 104.59 was a 20-month high and that November's gain of 2.4% was "
         "the dollar's largest for a month since July 2025. It says the renewed rally in AI-related stocks has "
         "supported the dollar by drawing capital into US assets, on a day the chip fund rose 2.9%, and that traders "
         "see a quarter-point Fed rate rise on 9 Dec as a near certainty.\n"
         "RSI under 30: no name today, against 3 in the 24 Nov report and 18 in the 6 Nov report.\n"
         "High-yield credit spread: 3.68% on 27 Nov, down from 3.77% and above each of the six month-end readings "
         "before it.")
# Notes with no row line: the 25 Nov and 30 Nov records (other points only), 7 Dec (one line), and
# the 24 Nov record as logged, written before the "<Row>:" form.
NOV25 = ("RSI under 30: five names today, against 18 in the 6 Nov report.\n"
         "Singapore inflation: MAS core inflation eased to 1.5% in the year to October from 2.0% in September, and "
         "all-items inflation slowed to 1.9% from 2.2% (MAS, released Monday 23 Nov).\n"
         "High-yield credit spread: 3.63% on 23 Nov, down from 3.76% on 20 Nov, and the highest of its last seven "
         "monthly readings (low 2.63%).")
NOV30 = ("RSI under 30: no name today, against 14 in the 23 Nov report.\n"
         "US GDP and PCE inflation: released on Wednesday 25 Nov. Third-quarter growth was revised up to 4.3% at an "
         "annual rate from 3.4%; economists polled by Reuters had expected 3.5%.\n"
         "High-yield credit spread: 3.77% on 26 Nov, unchanged from the reading before it.")
DEC07 = "RSI: two names have an RSI under 30, against 14 in the 23 Nov report."
NOV24_LOGGED = ("The Nasdaq 100 fund rose 7.0%, about 4.1 × usual, and the chip fund 13.6%, about 3.8 × usual; Reuters "
                "ties both to investors returning to AI-related shares after Nvidia reinstated Jensen Huang.\n"
                "Gold rose 3.9%, about 2.3 × usual; Reuters says bargain hunters stepped in after last week's steep "
                "drop.\n"
                "The 10-year yield rose 1bp to 4.92%.")
WITH_ROWS = (DEC17, NOV24, DEC11, DEC16, DEC01)
WITHOUT_ROWS = (NOV25, NOV30, DEC07, NOV24_LOGGED, "Quiet tape.", "", None)
_TAPE = [{"name": "SPY", "chg_pct": 1.10, "5d_pct": -4.0, "x_usual": 0.8, "level": None, "bp": None},
         {"name": "DXY", "chg_pct": 0.85, "5d_pct": 1.9, "x_usual": 2.4, "level": None, "bp": None, "price": 106.62}]


def _items(fragment: str) -> list:
    """The text of each <li> in ``fragment``, tags out, entities read."""
    return [_html.unescape(re.sub(r"<[^>]+>", "", li)) for li in re.findall(r"<li[^>]*>(.*?)</li>", fragment)]


# ── 1. which leads are rows ──────────────────────────────────────────────────

def test_the_nine_row_names_the_skill_fixes_are_rows():
    """The `/briefing` skill (step 5, "What the card's notes leave out", rule 1) names them."""
    for name in ("S&P 500 fund", "Nasdaq 100 fund", "Chip fund", "VIX", "10-year yield", "Dollar index",
                 "USD/SGD", "Oil", "Gold"):
        assert name.lower() in _ROW_NAMES
        lead, rest, tiles = _row_lead(f"{name}: Reuters says so.")
        assert (lead, rest) == (name, "Reuters says so.") and len(tiles) == 1, name
    # Each names a different tile.
    assert len({next(iter(_row_lead(f"{n}: x.")[2])) for n in ("S&P 500 fund", "Nasdaq 100 fund", "Chip fund", "VIX",
                                                               "10-year yield", "Dollar index", "USD/SGD", "Oil",
                                                               "Gold")}) == 9


def test_a_lead_may_name_several_rows_and_takes_any_case():
    assert _row_lead("Nasdaq 100 fund and chip fund: Reuters ties both to X.")[2] == {"QQQ", "SOXX"}
    assert len(_row_lead("S&P 500 fund, Nasdaq 100 fund and Chip fund: AP ties all three to X.")[2]) == 3
    assert len(_row_lead("S&P 500 fund, Nasdaq 100 fund, and Chip fund: AP ties all three to X.")[2]) == 3
    assert _row_lead("The VIX: no reported cause found.")[:2] == ("The VIX", "no reported cause found.")
    assert _row_lead("US crude: Reuters puts the fall down to supply.")[2] == {"WTI"}  # the 24 Nov record's oil
    assert _row_lead("DOLLAR INDEX: Reuters says so.")[2] == {"DXY"}
    # Plain variants a writer could use (an outside check, 2026-12-17, ran each against the first build).
    assert _row_lead("Nasdaq 100 and chip funds: Reuters ties both to X.")[2] == {"QQQ", "SOXX"}
    assert _row_lead("S&P 500 fund & Nasdaq 100 fund: AP ties both to X.")[2] == {"SPY", "QQQ"}
    assert _row_lead("US dollar index: Reuters says so.")[2] == {"DXY"}
    assert _row_lead("Crude oil: Reuters says so.")[2] == {"WTI"}
    # Markdown bold, which the card drops from everything it prints.
    assert _row_lead("**Dollar index:** Reuters says so.")[:2] == ("Dollar index", "Reuters says so.")
    # More forms from the outside review of the build: codes, a code in brackets, "U.S.", a dash,
    # "Nasdaq-100", a lead that names every row.
    for lead, tiles in (("US10Y", {"US10Y"}), ("USDSGD", {"USDSGD"}), ("Dollar index (DXY)", {"DXY"}),
                        ("Oil (WTI)", {"WTI"}), ("U.S. crude", {"WTI"}), ("U.S. 10-year yield", {"US10Y"}),
                        ("10–year yield", {"US10Y"}), ("Nasdaq-100 fund", {"QQQ"}), ("WTI crude", {"WTI"}),
                        ("US 10-year Treasury yield", {"US10Y"}), ("Oil & gold", {"WTI", "Gold"}),
                        ("S&P 500 and Nasdaq 100 funds", {"SPY", "QQQ"}),
                        ("S&P 500 fund, Nasdaq 100 fund, Chip fund, VIX, 10-year yield, Dollar index, USD/SGD, Oil "
                         "and Gold", {"SPY", "QQQ", "SOXX", "VIX", "US10Y", "DXY", "USDSGD", "WTI", "Gold"})):
        assert _row_lead(f"{lead}: Reuters says so.")[2] == tiles, lead
    assert _row_lead("S&P 500, Nasdaq 100, & chip funds: AP ties all three to X.")[2] == {"SPY", "QQQ", "SOXX"}


def test_a_bracket_or_a_plural_does_not_make_a_row_of_something_else():
    """The second outside review found the first fixes read "Oil (Brent)" as the WTI tile and "Chip
    funds: investors pulled ..." as the chip fund's row."""
    for point in ("Oil (Brent): Reuters says Brent fell on softer demand.",
                  "10-year yield (Japan): Reuters says JGB yields hit a 15-year high.",
                  "US dollar (vs yen): Reuters says intervention warnings weighed.",
                  "Oil (EIA inventories): US crude stocks rose 4.1m barrels.",
                  "S&P 500 (breadth): only 38% closed above their 50-day average.",
                  "Chip funds: investors pulled $1.2B from semiconductor ETFs this week."):
        assert _row_lead(point) is None, point


def test_other_leads_and_other_colons_are_not_rows():
    for point in ("RSI: one name had an RSI under 30.", "RSI under 30: no name today.",
                  "High-yield spread: 3.65% on 9 Dec.", "Singapore inflation: MAS core inflation eased.",
                  "US GDP and PCE inflation: released on Wednesday 25 Nov.", "US producer prices: final demand fell.",
                  "Chip stocks: AP says they rose.", "Reuters: the dollar rose.",
                  "Gold and RSI: a lead that names one row and one other point.",
                  "Oil fell at 3:30 p.m. on the news.", "The dollar index rose 0.5% to 104.32: a high.",
                  "Gold:no space after the colon.", "Gold: "):
        assert _row_lead(point) is None, point


# ── 2. the pieces and their order ────────────────────────────────────────────

def test_the_17_dec_reason_is_in_the_box_and_the_rsi_count_follows_it():
    box, rest = _tape_note(DEC17)
    assert box.startswith('<div class="bf-rsn"><b class="bf-rsn-h">Reported reasons</b><ul><li><b>Dollar index:</b> '
                          "Reuters ties the rise")
    assert box.endswith("on a day the 10-year yield rose 6bp.</li></ul></div>") and box.count("<li") == 1
    assert rest == ('<ul class="bf-cap bf-pts"><li>RSI: one name had an RSI under 30, against 14 in the 23 Nov '
                    "report.</li></ul>")


def test_several_rows_share_the_box_and_a_sentence_with_no_cause_is_set_apart():
    box, rest = _tape_note(NOV24)
    assert '<b class="bf-rsn-h">Reported reasons</b>' in box
    assert [x.split(":")[0] for x in _items(box)] == ["Nasdaq 100 fund and chip fund", "Gold", "VIX", "Dollar index",
                                                      "US crude"]
    # Only the sentence that says so is set apart; the one after it keeps the line's ink.
    assert ('<li><b>VIX:</b> <span class="bf-rsn-none">no reported cause of its own found.</span> Reuters\' report '
            "on Monday's rally (item 1) says only that the index 'plunged'.</li>") in box
    assert box.count("bf-rsn-none") == 1                       # only the row whose text opens "no reported cause"
    assert [x[:20] for x in _items(rest)] == ["Singapore's MAS core", "The high-yield credi"]
    box11, _ = _tape_note(DEC11)
    assert '<li><b>USD/SGD:</b> <span class="bf-rsn-none">no reported cause found.</span></li>' in box11


def test_the_heading_is_one_noun_whatever_the_lines_say():
    """"Why it moved" was false over a line that found no cause, and its "it" sat under the last
    tile on a phone (outside review of the build, 2026-12-17)."""
    for note in ("Gold: Reuters says so.", "Nasdaq 100 fund and Chip fund: Reuters ties both to X.",
                 "USD/SGD: no reported cause found.", "Gold: Reuters says X.\nGold: Bloomberg says Y.", *WITH_ROWS):
        box = _tape_note(note)[0]
        assert box.count('<b class="bf-rsn-h">Reported reasons</b>') == 1 and "moved" not in box.split("</b>")[0]


def test_what_counts_as_saying_no_cause_was_found():
    for rest in ("no reported cause found.", "no reported cause of its own found.", "No cause reported.",
                 "no clear reported reason found.", "no separate reported cause found. AP says only it fell."):
        assert '<span class="bf-rsn-none">' in _tape_note(f"Gold: {rest}")[0], rest
    assert '<span class="bf-rsn-none">no reported cause was found.</span>' in _tape_note(
        "Gold: no reported cause was found.")[0]
    # A sentence that goes on to give a cause is not a "no cause" (second outside review).
    for rest in ("Reuters says bargain hunters stepped in.", "nobody gave a cause.", "None of the reports agree.",
                 "Reuters ties it to no single cause.",
                 "no single cause stood out; Reuters cites a firmer dollar and profit-taking.",
                 "no reported cause for the morning dip; Reuters ties the rebound to supply fears.",
                 "no fresh cause—Reuters says traders are still reacting to Friday's CPI.",
                 "no deal was the reason Reuters cited for crude falling.",
                 "no reported cause found for the dip; Reuters ties the rebound to supply fears."):
        assert "bf-rsn-none" not in _tape_note(f"Gold: {rest}")[0], rest


def test_a_reason_of_several_sentences_on_one_line_stays_one_row():
    """A note of one line is one point however many sentences it has (1 Dec's dollar line alone)."""
    first = DEC01.split("\n")[0]
    box, rest = _tape_note(first)
    assert box.count("<li") == 1 and "It says the renewed rally" in box and rest == ""
    # The writer's own lines are kept as they are: the 1 Dec note has three.
    assert _note_points(DEC01) == DEC01.split("\n")


def test_a_line_is_a_point_whatever_its_sentences_say():
    """The writer sets one point a line. A sentence inside a reason that opens with a name and a
    colon does not start a point (an outside check found the first build moved "CNBC: ..." out)."""
    box, rest = _tape_note("Dollar index: Reuters says it rose. CNBC: the move followed Fed bets.")
    assert _items(box) == ["Dollar index: Reuters says it rose. CNBC: the move followed Fed bets."] and rest == ""
    box, rest = _tape_note("Dollar index: Reuters says so. Investing.com, in a note headed 'Rates: up', agrees.")
    assert box.count("<li") == 1 and rest == ""
    # Two points left on one line: a later sentence that opens with a row's name starts its own row
    # (second outside review); one that opens with another lead stays where it is.
    box, rest = _tape_note("USD/SGD: no reported cause found. Gold: Reuters says bargain hunters stepped in.")
    assert _items(box) == ["USD/SGD: no reported cause found.", "Gold: Reuters says bargain hunters stepped in."]
    box, rest = _tape_note("RSI: one name. Dollar index: Reuters says it rose.")
    assert _items(box) == ["Dollar index: Reuters says it rose."] and _items(rest) == ["RSI: one name."]


def test_a_line_that_misses_its_full_stop_stays_its_own_point():
    """Read by its sentences, a note whose line ends without a full stop ran the next line into it:
    a second row's reason, or the note's other points, landed inside the row line before it (an
    outside check of the first build, 2026-12-17)."""
    box, rest = _tape_note("Gold: Reuters says bargain hunters stepped in (Reuters)\nOil: Reuters ties the fall to supply.")
    assert _items(box) == ["Gold: Reuters says bargain hunters stepped in (Reuters)",
                           "Oil: Reuters ties the fall to supply."]
    box, rest = _tape_note("Oil: Reuters ties the fall to supply (Reuters)\nSingapore inflation: MAS core eased (MAS)\n"
                           "High-yield spread: 3.76% on 20 Nov.")
    assert box.count("<li") == 1 and len(_items(rest)) == 2
    box, rest = _tape_note("Gold: Reuters says bargain hunters stepped in (Reuters)\nhigh-yield spread: 3.65% on 9 Dec.")
    assert box.count("<li") == 1 and _items(rest) == ["high-yield spread: 3.65% on 9 Dec."]
    # A line with no lead of its own, after a line that ends no sentence, is the same sentence
    # broken over two lines, whatever its first letter (second outside review); a full stop that
    # closes an abbreviation does not end the sentence.
    for broken, joined in (
            ("Gold: Reuters says bargain hunters stepped in after\nlast week's drop.",
             "Gold: Reuters says bargain hunters stepped in after last week's drop."),
            ("Dollar index: Reuters says traders bet on a more hawkish\nFederal Reserve.",
             "Dollar index: Reuters says traders bet on a more hawkish Federal Reserve."),
            ("Dollar index: Reuters says the move followed higher U.S.\nyields after jobs data.",
             "Dollar index: Reuters says the move followed higher U.S. yields after jobs data."),
            ("Dollar index: Reuters says Monday's high of\n104.59 was a 20-month high.",
             "Dollar index: Reuters says Monday's high of 104.59 was a 20-month high.")):
        box, rest = _tape_note(broken + "\nRSI: one name.")
        assert _items(box) == [joined] and _items(rest) == ["RSI: one name."], broken
    # ... unless it opens with a row's name.
    box, _ = _tape_note("Nasdaq 100 fund: Reuters ties it to X (Reuters)\nchip fund: Reuters ties it to Y.")
    assert box.count("<li") == 2


def test_on_the_card_the_box_follows_the_tiles_then_the_vix_note_then_the_other_points():
    def markets(payload) -> str:
        page = briefing_card_html(payload, "2026-09-28")
        assert "\n" not in page
        return page.split('id="sec-markets"', 1)[1].split("</section>", 1)[0]

    sec = markets(_with_tape(_TAPE, tape_note=DEC11, vix_note={"text": "Highest close since 26 Nov."}))
    order = [sec.index(s) for s in ('class="bf-tape"', 'class="bf-rsn"', 'class="bf-vix"', 'class="bf-cap bf-pts"',
                                    'class="bf-prov"')]
    assert order == sorted(order)
    assert sec.count('class="bf-rsn"') == 1
    # No row line: no box, and the note keeps its place before the VIX note (two outside checks of
    # the first build found it had moved below it).
    for note in (NOV25, NOV24_LOGGED, DEC07):
        sec = markets(_with_tape(_TAPE, tape_note=note, vix_note={"text": "Highest close."}))
        assert "bf-rsn" not in sec and sec.index('class="bf-cap') < sec.index('class="bf-vix"'), note[:30]


# ── 3. the words ─────────────────────────────────────────────────────────────

#: For each real note, which of its lines (by place) are row lines; the rest are other points.
#: Written out by hand from the records, not computed by the code under test.
_ROW_LINES = {DEC17: [0], NOV24: [0, 1, 2, 3, 4], DEC11: [0, 1], DEC16: [0, 1], DEC01: [0]}


def test_no_word_is_lost_changed_or_moved_out_of_its_piece():
    for note, rows in _ROW_LINES.items():
        lines = note.split("\n")
        box, rest = _tape_note(note)
        assert _items(box) == [lines[i] for i in rows], note[:40]          # each row line whole, in order
        assert _items(rest) == [ln for i, ln in enumerate(lines) if i not in rows], note[:40]
    assert set(_ROW_LINES) == set(WITH_ROWS)


def test_a_note_with_no_row_line_is_drawn_as_before():
    for note in WITHOUT_ROWS:
        assert _tape_note(note) == ("", _points(note, "bf-cap")), note


def test_a_note_is_escaped():
    box, rest = _tape_note("Gold: a <b>bold</b> claim & more.\nRSI: <i>one</i> name.")
    assert "<b>bold</b>" not in box and "&lt;b&gt;bold&lt;/b&gt;" in box and "&amp; more" in box
    assert "<i>" not in rest and "&lt;i&gt;one&lt;/i&gt;" in rest
    assert _tape_note("S&P 500 fund: AP says so.")[0].count("<b>S&amp;P 500 fund:</b>") == 1


# ── 4. the stylesheet ────────────────────────────────────────────────────────

def _rsn_rules() -> list:
    return [(" ".join(s.split()), b) for s, b in re.findall(r"([^{}]*bf-rsn[^{}]*)\{([^}]*)\}", CSS)]


def test_the_box_is_ink_only():
    """A reason is a report's words: no green or red, no kind hue (indigo marks price data in this
    section), no data-fault colour."""
    rules = _rsn_rules()
    assert rules
    for name, body in rules:
        for token in ("--up", "--down", "--bf-k", "--metric-input", "--metric-cache", "--metric-gen", "--brass",
                      "--calendar", "--stress", "--accent", "--eyebrow", "--tone-"):
            assert token not in body, (name, token)


def test_a_row_with_no_cause_is_set_like_the_movers_and_the_rows_are_sentences():
    rules = dict(_rsn_rules())
    assert "color: var(--ink-3); font-style: italic;" in rules[".bf .bf-rsn .bf-rsn-none"]
    assert ".bf-why.bf-none { color: var(--ink-3); font-style: italic; }" in CSS
    # The rows take the card's sentence size (15px on a 60ch line; tests/test_briefing_type.py
    # pins the order of sizes), on a phone the sentence's line height with no cap, and the box runs
    # the width of the tiles, as the VIX box does.
    groups = [({x.strip() for x in s.split(",")}, b) for s, b in re.findall(r"([^{}@]+)\{([^{}]*)\}", CSS)]
    sizes = [b for sels, b in groups if ".bf .bf-rsn li" in sels and ".bf .bf-vix p" in sels]
    assert len(sizes) == 2                                            # the PC rule and the phone rule
    assert "font-size: 15px" in sizes[0] and "max-width: 60ch" in sizes[0]
    assert "line-height: 1.58" in sizes[1] and "max-width: none" in sizes[1]
    assert not any("max-width" in b for s, b in _rsn_rules() if s in (".bf-rsn", ".bf .bf-rsn"))
    # The label sits inline, as the VIX box's does, so both frames have the same space above the text.
    assert not re.search(r"(?<![-\w])display:", rules[".bf-rsn-h"])


def test_the_box_wears_the_vix_box_frame():
    """A step stronger border and a brighter label than the VIX box beside it read as a slip
    (outside review of the build, 2026-12-17)."""
    rules = dict(_rsn_rules())
    assert ".bf-vix { margin: 12px 0 0; padding: 10px 12px 11px; border: 1px solid var(--rule); background: var(--paper-2); }" in CSS
    assert rules[".bf-rsn"].strip() == "border: 1px solid var(--rule); background: var(--paper-2);"
    assert "color: var(--ink-3);" in rules[".bf-rsn-h"]
    assert ".bf .bf-n, .bf .bf-vix b { color: var(--ink-3); }" in CSS
    assert ".bf .bf-rsn { margin-top: 16px; padding: 14px 16px; }" in CSS
    assert ".bf .bf-vix { margin-top: 16px; padding: 14px 16px; }" in CSS
