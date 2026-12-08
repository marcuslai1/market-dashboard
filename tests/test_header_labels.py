"""Watchlist column labels over their figures on a PC row (owner 2026-12-08: "the numbers
arent lining up with the headers").

From 1160px a row is one line and three of its cells hold two things in fixed slots: the price
and the day's move (with a slot for the PRE / POST / NIGHT tag), the 50-day bar and its figure,
the earnings date and its distance. The label row repeats those slots, so each label sits over
its own figure. The slot widths are written twice in theme.css, once for the rows and once for
the labels: these tests read both and fail when they part.
"""
import re
from pathlib import Path

from components.watchlist.grid import column_header_html
from tests.test_layout_batch2 import _block, _outside_media

_CSS = (Path(__file__).resolve().parent.parent / "assets" / "theme.css").read_text(encoding="utf-8")
_ROWS = _block(_CSS[_CSS.index("/* A PC row on one line"):], "@media (min-width: 1160px)")
_LABELS_AT = _CSS.index("/* Column labels over their figures")
_LABEL_CSS = re.sub(r"/\*.*?\*/", "", _CSS[_LABELS_AT:_CSS.index("/* 720 to 1159px: the name sits under the ticker")], flags=re.S)
_LABELS = re.sub(r"/\*.*?\*/", "", _block(_LABEL_CSS, "@media (min-width: 1160px)"), flags=re.S)


def _rule(css: str, selector: str) -> str:
    """The declarations of the rule whose selector is exactly ``selector``."""
    found = re.findall(r"(?:^|\})\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert len(found) == 1, (selector, len(found))
    return " ".join(found[0].split())


def _px(text: str, pattern: str) -> float:
    return float(re.search(pattern, text).group(1))


def _cells() -> list[tuple[str, str]]:
    """(class attribute, inner HTML) of the seven label cells, in order."""
    return re.findall(r'<div role="columnheader" class="([^"]*)">(.*?)</div>', column_header_html())


def test_the_label_cells_carry_their_classes_on_their_own_columns():
    cells = _cells()
    assert [c for c, _ in cells] == [
        "tk-h-left", "tk-h-right tk-h-last", "tk-h-right", "tk-h-right",
        "tk-h-center tk-h-ext", "tk-h-right", "tk-h-right tk-h-earn"]
    assert [re.sub(r"<[^>]+>", "", inner) for _, inner in cells] == [
        "Ticker", "Last · Δ", "5 d", "1 mo", "vs 50-day", "RSI", "Earnings"]


def test_the_last_label_is_two_parts_and_a_separator():
    last = _cells()[1][1]
    assert last == ('<span class="tk-h-px">Last</span><span class="tk-h-sep"> · </span>'
                    '<span class="tk-h-chg">Δ</span>')
    # the bar's label sits in a box of its own; the other four are plain text
    assert _cells()[4][1] == '<span class="tk-h-bar">vs 50-day</span>'
    for i in (0, 2, 3, 5, 6):
        assert "<" not in _cells()[i][1]


def test_the_label_rules_hold_only_on_a_pc_row():
    assert "tk-h-" not in _outside_media(_LABEL_CSS)      # nothing below 1160px
    assert _LABEL_CSS.count("@media") == 1


def test_last_and_its_move_repeat_the_row_cells_slots():
    row = _rule(_ROWS, "details.tk-details > summary > .tk-last")
    label = _rule(_LABELS, ".tk-row.tk-head > .tk-h-last")
    slots = "display: grid; grid-template-columns: minmax(0, 1fr) 92px; column-gap: 9px;"
    assert slots in row and label == slots
    # the move's slot inside the 92px (the rest is the tag's slot and its gap)
    chg = _rule(_ROWS, "details.tk-details > summary .tk-last-chg")
    move = _px(chg, r"grid-template-columns: (\d+)px \d+px")
    tag, gap = _px(chg, r"grid-template-columns: \d+px (\d+)px"), _px(chg, r"column-gap: (\d+)px")
    assert move + gap + tag == 92
    assert _rule(_LABELS, ".tk-row.tk-head > .tk-h-last > .tk-h-chg") == f"width: {move:g}px;"
    # the separator is not shown, or "Δ" would fall to a second grid line
    assert _rule(_LABELS, ".tk-row.tk-head > .tk-h-last > .tk-h-sep") == "display: none;"


def test_earnings_ends_where_the_date_ends_and_stays_on_one_line():
    row = _rule(_ROWS, "details.tk-details > summary > .tk-earn")
    distance, gap = _px(row, r"minmax\(0, 1fr\) (\d+)px"), _px(row, r"column-gap: (\d+)px")
    label = _rule(_LABELS, ".tk-row.tk-head > .tk-h-earn")
    assert f"padding-right: {distance + gap:g}px;" in label
    # At the track's 140px minimum the word is wider than what the padding leaves. Packed
    # to the line's end and unbreakable, it overflows to the left and keeps its right edge;
    # as a right-aligned block it broke as "EARNING / S" (outside review, 2026-12-08).
    assert "display: flex;" in label and "justify-content: flex-end;" in label
    assert "white-space: nowrap;" in label
    assert "minmax(140px, 1fr)" in _rule(_ROWS, ".tk-row, details.tk-details > summary")


def test_the_bars_label_is_centred_on_the_bar_alone():
    track = _rule(_CSS, ".tk-ext-track")
    cap = _px(track, r"max-width: (\d+)px")
    num = _px(_rule(_ROWS, "details.tk-details > summary .tk-ext-num"), r"width: (\d+)px")
    gap = _px(_rule(_ROWS, "details.tk-details > summary > .tk-ext"), r"gap: (\d+)px")
    assert "flex: 1 1 auto;" in _rule(_ROWS, "details.tk-details > summary .tk-ext-track")
    assert _rule(_LABELS, ".tk-row.tk-head > .tk-h-ext") == f"display: flex; gap: {gap:g}px;"
    assert _rule(_LABELS, ".tk-row.tk-head > .tk-h-ext > .tk-h-bar") == f"flex: 1 1 auto; max-width: {cap:g}px;"
    assert _rule(_LABELS, ".tk-row.tk-head > .tk-h-ext::after") == f'content: ""; flex: none; width: {num:g}px;'
    # centred by the cell's own class: nothing here may set the label to one side
    assert "text-align" not in _LABELS
    assert _rule(_CSS, ".tk-h-center") == "text-align: center;"
