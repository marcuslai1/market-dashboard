"""The Briefing on a wide desktop window (owner 2026-12-03: "the calender is too thin, could be
wider given how much space is on the desktop version").

Three rules, each pinned here so a later edit cannot undo it quietly:

1. The page's content may reach 1,480px. At first only the Briefing's did; since 2026-12-08
   the three tabs share that width, so the masthead and the tabs stay where they are when the
   tab changes (owner: "moving from briefing to watchlist, the tabs are moving in location").
2. The card's left column stops at 665px and the right-hand column takes the rest. Up to a
   1,200px page the left column keeps the 1.45 : 1 share it had.
3. (Removed 2026-12-04.) Week ahead was held two days abreast in the right-hand column. Since
   the look pass it is one column of days there, and this block sets nothing on it.
"""
import re
from pathlib import Path

from tests.test_layout_batch2 import _block, _outside_media

_CSS = (Path(__file__).resolve().parent.parent / "assets" / "theme.css").read_text(encoding="utf-8")
_WIDE = _CSS[_CSS.index("A wide desktop window: the Briefing uses the empty sides"):
             _CSS.index("Long text set as lists")]
_RULES = re.sub(r"/\*.*?\*/", "", _WIDE.split("*/", 1)[1], flags=re.S)
_PC = _block(_RULES, "@media (min-width: 1220px)")


def test_every_tab_may_reach_1480px_by_the_one_rule():
    every_width = _outside_media(_CSS)
    assert "max-width: calc(1480px + 10rem) !important" in _block(every_width, '[data-testid="stMainBlockContainer"] {')
    # One rule sets the page's width, for every tab and at every window width: a second one,
    # on one tab only, is what made the masthead and the tabs jump sideways when the tab
    # changed. Any selector that names the page's container counts, in or out of a media block.
    setters = [sel.strip() for sel, body in re.findall(r"([^{}]*)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", _CSS, flags=re.S))
               if re.search(r"stMainBlockContainer|block-container", sel)
               and re.search(r"(?<![-\w])(?:max-)?width\s*:", body)]
    assert setters == ['[data-testid="stMainBlockContainer"]']
    assert "stMainBlockContainer" not in _RULES and ":has(.bf-cols)" not in _CSS


def test_the_left_column_stops_and_the_calendar_takes_the_rest():
    rule = ".bf .bf-cols { grid-template-columns: min(665px, calc((100% - 28px) * 1.45 / 2.45)) minmax(0, 1fr); }"
    assert rule in _PC
    assert "grid-template-columns" not in _outside_media(_RULES)    # no column rule below 1220px
    # The old share in a 1,200px page (the card is 1150.7px wide there) is under the stop,
    # so the left column is as wide as it was up to that page width.
    assert (1150.7 - 28) * 1.45 / 2.45 < 665
    # The gap the share allows for is the gap the two-column rule sets.
    assert "column-gap: 28px" in _block(_CSS[_CSS.index(".bf-cols, .bf-col { display: contents; }"):], ".bf-cols {")


def test_the_wide_window_block_sets_nothing_on_week_ahead():
    assert "bf-wk" not in _RULES and "bf-day" not in _RULES
    assert _RULES.count("@container") == 0 and _RULES.count("@media") == 1
