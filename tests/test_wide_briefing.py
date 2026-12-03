"""The Briefing on a wide desktop window (owner 2026-12-03: "the calender is too thin, could be
wider given how much space is on the desktop version").

Three rules, each pinned here so a later edit cannot undo it quietly:

1. On the Briefing, when the card is in two columns, the page's content may reach 1,480px. The
   other two tabs keep the 1,200px rule.
2. The card's left column stops at 665px and the right-hand column takes the rest. Up to a
   1,200px page the left column keeps the 1.45 : 1 share it had.
3. In the right-hand column Week ahead stays two days abreast past 560px, and an odd last day
   takes the whole row. Neither rule may reach a tablet, where the card itself is the container.
"""
import re
from pathlib import Path

from tests.test_layout_batch2 import _block, _outside_media

_CSS = (Path(__file__).resolve().parent.parent / "assets" / "theme.css").read_text(encoding="utf-8")
_WIDE = _CSS[_CSS.index("A wide desktop window: the Briefing uses the empty sides"):
             _CSS.index("Long text set as lists")]
_RULES = re.sub(r"/\*.*?\*/", "", _WIDE.split("*/", 1)[1], flags=re.S)
_PC = _block(_RULES, "@media (min-width: 1220px)")


def test_the_briefing_page_may_reach_1480px_and_only_the_briefing():
    wider = '[data-testid="stMainBlockContainer"]:has(.bf-cols) { max-width: calc(1480px + 10rem) !important; }'
    assert wider in _outside_media(_RULES)
    # The site's own rule is untouched: a page with no two-column card keeps 1,200px.
    assert "max-width: calc(1200px + 10rem) !important" in _block(_CSS, '[data-testid="stMainBlockContainer"] {')
    # One rule widens the page, and it names the card's two columns.
    assert len(re.findall(r'\[data-testid="stMainBlockContainer"\][^{]*\{[^}]*max-width', _CSS)) == 2
    # It comes after the site's rule, so with equal weight on the property it wins.
    assert _CSS.index(wider) > _CSS.index('[data-testid="stMainBlockContainer"] {')


def test_the_left_column_stops_and_the_calendar_takes_the_rest():
    rule = ".bf .bf-cols { grid-template-columns: min(665px, calc((100% - 28px) * 1.45 / 2.45)) minmax(0, 1fr); }"
    assert rule in _PC
    assert "grid-template-columns" not in _outside_media(_RULES)    # no column rule below 1220px
    # The old share in a 1,200px page (the card is 1150.7px wide there) is under the stop,
    # so the left column is as wide as it was up to that page width.
    assert (1150.7 - 28) * 1.45 / 2.45 < 665
    # The gap the share allows for is the gap the two-column rule sets.
    assert "column-gap: 28px" in _block(_CSS[_CSS.index(".bf-cols, .bf-col { display: contents; }"):], ".bf-cols {")


def test_week_ahead_stays_two_abreast_in_the_right_hand_column_only():
    wide = _block(_PC, "@container (min-width: 560.01px)")
    assert ".bf .bf-col-coming .bf-wk { grid-template-columns: repeat(2, minmax(0, 1fr)); }" in wide
    assert ".bf .bf-col-coming .bf-wk > .bf-day:last-child:nth-child(odd) { grid-column: 1 / -1; }" in _PC
    # Below 1220px the wrappers take no box and the card is the container: a rule outside the
    # window rule would set a tablet's Week ahead two abreast in place of its three to five.
    assert "bf-wk" not in _outside_media(_RULES)
    assert _RULES.count("@container") == 1 and _RULES.count("@media") == 1
    # The tablet's rule is still the wide card's own.
    assert ".bf .bf-wk { grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); }" in _CSS
