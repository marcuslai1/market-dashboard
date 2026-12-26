"""Briefing · the whole list's day: one dot per followed name, on one shared scale.

Owner 2026-12-14, on the inspiration research (pack ``~/agy-review/2026-12-14-dashboard-inspiration``,
``triage.md``): "go ahead with your recommendations". The table under "Names that moved" lists a
few names in words; this strip puts every name's day move on one axis first, so "how did my list
do" is a glance. Position on a common scale is the encoding people read most accurately
(Cleveland & McGill 1984, repeated by Heer & Bostock 2010), which is why this is a dot strip and
not a heat map of coloured tiles.

What it shows, and what it does not:
- The day move each name carries in the morning report the card was written from: the frozen
  report, never the live overlay, so the dots agree with the card's own figures. The caller leaves
  it out on a day the card withholds its numbers (the pipeline's price check tripped).
- Green / red by the direction of the move only (the site's colour rule); a move that prints as
  0.00 takes neither. A hollow dot is a name whose market was still open when the report ran (Korea
  and Singapore), so its move is part of a day.
- Rows by cluster, in the Watchlist's order; clusters with one dot share the last row, so the
  strip stays a few rows tall on a phone.
- The largest rise and the largest fall, when there are both, are named at the two ends. No other
  label, no median, no threshold, no ranking.

HTML, not SVG: the dots are positioned spans, so they stay round at any width (a stretched SVG
would draw ellipses) and no script is needed.
"""
from __future__ import annotations

import html
import math

from components.watchlist.grid import ordered_groups
from lib.catalog import TICKER_NAMES
from lib.formatters import display_ticker

#: Half-width of the axis, in percent: the smallest step that holds the largest move. Even steps
#: only, so the inner gridlines (at half the step) fall on whole percents and print exactly (an outside
#: review of the build: with a step of 5 the gridline at 2.5% printed as "2%").
_STEPS = (2, 4, 6, 8, 10, 12, 16, 20, 24, 30, 40, 50, 60, 80, 100)
#: The plot's dots run from 2% to 98% of its width, so a dot at the scale's end stays inside it.
_INSET = 2.0
#: Two dots closer than this share of the plot's width are stacked, not overlapped: a 9px dot with its
#: 1.5px ring is 12px, about 5% of the plot on a 390px phone (on a wide PC they stack early).
_GAP = 5.0
#: Pixels between two stacked levels (more than the ringed dot, so stacked dots do not bite each other),
#: and a row's least height.
_LEVEL_PX = 12
_ROW_PX = 26
#: A cluster with fewer dots than this shares the last row.
_OWN_ROW = 2
#: Market states in which the session is still running when the report is taken; with no state, the
#: volume basis the report uses for a session in progress says the same (as the drill-down reads it).
_OPEN = frozenset({"REGULAR"})
_OPEN_BASIS = frozenset({"same_time_of_day", "session_open"})
_MINUS = "−"


def _num(x):
    if isinstance(x, bool):
        return None
    try:
        f = float(x)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _pct(v: float, nd: int = 1) -> str:
    """Signed percent at ``nd`` decimals; the sign is the rounded figure's, so 0.004 prints "0.00%"."""
    r = round(v, nd)
    return ("+" if r > 0 else _MINUS if r < 0 else "") + f"{abs(r):.{nd}f}%"


def _scale(moves: list[float]) -> float:
    top = max((abs(v) for v in moves), default=0.0)
    return next((s for s in _STEPS if s >= top), math.ceil(top / 20) * 20)


def _levels(xs: list[float]) -> list[int]:
    """A stacking level for each position (in the order given): 0 for the row's line, then
    +1, −1, +2, −2 … — the first level where no dot already placed sits within ``_GAP``."""
    placed: dict[int, list[float]] = {}
    out = []
    for x in xs:
        k = 0
        while True:
            level = (k + 1) // 2 * (1 if k % 2 else -1) if k else 0
            if all(abs(x - p) >= _GAP for p in placed.get(level, [])):
                break
            k += 1
        placed.setdefault(level, []).append(x)
        out.append(level)
    return out


def _dir(v: float) -> str:
    return "ds-up" if round(v, 2) > 0 else "ds-down" if round(v, 2) < 0 else "ds-flat"


def _part_day(d: dict) -> bool:
    """Either sign of a session in progress. In the November and December 2026 reports US names
    never carried a session volume basis, and Korean names in session carried both signs."""
    return (str(d.get("market_state") or "").upper() in _OPEN
            or str(d.get("vol_basis") or "") in _OPEN_BASIS)


def unmoved(watchlist: dict | None) -> int:
    """How many names have no new price in this report: their last session is the one the report before told. After a US
    holiday the file repeats every US move, and drawn again it reads as today's."""
    return sum(1 for d in (watchlist or {}).values() if isinstance(d, dict) and d.get("stale_session"))


def unmoved_note(n: int) -> str:
    return (f" {n} more {'has' if n == 1 else 'have'} no new price since the report before and {'is' if n == 1 else 'are'} left out."
            if n else "")


def _name(tk: str) -> str:
    return str(TICKER_NAMES.get(tk) or display_ticker(tk))


def day_strip_html(watchlist: dict | None) -> str:
    """The strip for one report's watchlist, or ``""`` with fewer than five names that carry a
    day move (a strip of two dots tells nothing the table does not)."""
    groups = ordered_groups(watchlist or {})
    total = sum(len(members) for _, members in groups)
    rows: list[tuple[str, list[tuple[str, float, bool]]]] = []
    shared: list[tuple[str, float, bool]] = []
    shared_groups: list[str] = []
    shared_whole = True                  # every cluster in the shared row has one name in all
    for cluster, members in groups:
        dots = [(tk, v, _part_day(d or {}))
                for tk, d in members if (v := _num((d or {}).get("chg_pct"))) is not None and not (d or {}).get("stale_session")]
        if not dots:
            continue
        if len(dots) >= _OWN_ROW:
            rows.append((str(cluster), dots))
        else:
            shared += dots
            shared_groups.append(str(cluster))
            shared_whole = shared_whole and len(members) == 1
    if shared:
        label = shared_groups[0] if len(shared_groups) == 1 else (
            "One-name groups" if shared_whole else "Other groups")
        rows.append((label, shared))
    moves = [v for _, dots in rows for _, v, _ in dots]
    if len(moves) < 5:
        return ""
    half = _scale(moves)

    def x_of(v: float) -> float:
        return _INSET + (v + half) / (2 * half) * (100 - 2 * _INSET)

    grid = "".join(f'<i class="ds-grid" style="left:{x_of(t):.2f}%"></i>'
                   for t in (-half, -half / 2, half / 2, half))
    body = ""
    for label, dots in rows:
        dots = sorted(dots, key=lambda d: d[1])
        lv = _levels([x_of(v) for _, v, _ in dots])
        reach = max((abs(level) for level in lv), default=0)
        height = max(_ROW_PX, 2 * reach * _LEVEL_PX + 18)
        marks = "".join(
            f'<i class="ds-dot {_dir(v)}{" ds-open" if part else ""}" '
            f'style="left:{x_of(v):.2f}%;top:calc(50% - {level * _LEVEL_PX}px)" '
            f'title="{html.escape(display_ticker(tk))} · {html.escape(_name(tk))} · {_pct(v, 2)}'
            f'{" · part of a day" if part else ""}"></i>'
            for (tk, v, part), level in zip(dots, lv, strict=True))
        body += (f'<div class="ds-row" style="min-height:{height}px">'
                 f'<span class="ds-lab"><span class="ds-lab-n">{html.escape(label)}</span>'
                 f'<small>{len(dots)}</small></span>'
                 f'<div class="ds-plot">{grid}<i class="ds-zero"></i>{marks}</div></div>')

    every = [(tk, v) for _, dots in rows for tk, v, _ in dots]
    hi_tk, hi_v = max(every, key=lambda d: d[1])
    lo_tk, lo_v = min(every, key=lambda d: d[1])
    named = []
    ends = ""
    if round(lo_v, 1) < 0:
        ends += f'<span class="ds-end ds-end-l">{html.escape(display_ticker(lo_tk))} {_pct(lo_v)}</span>'
        named.append(("fall", lo_tk, lo_v))
    if round(hi_v, 1) > 0:
        ends += f'<span class="ds-end ds-end-r">{html.escape(display_ticker(hi_tk))} {_pct(hi_v)}</span>'
        named.append(("rise", hi_tk, hi_v))
    ticks = "".join(
        f'<span style="left:{x_of(t):.2f}%">{_pct(t, 0) if t else "0"}</span>'
        for t in (-half, -half / 2, 0, half / 2, half))

    up = sum(1 for v in moves if round(v, 2) > 0)
    down = sum(1 for v in moves if round(v, 2) < 0)
    flat = len(moves) - up - down
    count = f"{up} rose · {down} fell" + (f" · {flat} unchanged" if flat else "")
    head = f"All {len(moves)} names" if len(moves) == total else f"{len(moves)} of {total} names"
    any_open = any(part for _, dots in rows for _, _, part in dots)
    kinds = " and ".join(f"largest {k}" for k, _, _ in reversed(named))
    note = "Each dot is one name's day move in the morning report, on one scale" + (
        f"; the {kinds} {'are' if len(named) > 1 else 'is'} named at the {'ends' if len(named) > 1 else 'end'}."
        if named else ".")
    if any_open:
        note += " Hollow: the name's market was still open when the report ran, so the move is part of a day."
    note += unmoved_note(unmoved(watchlist))
    said = "; ".join(f"largest {k} {display_ticker(tk)} {_pct(v)}" for k, tk, v in reversed(named))
    aria = html.escape(f"Day moves of {len(moves)} names: {count}" + (f"; {said}." if said else "."))
    return (f'<div class="ds" role="img" aria-label="{aria}">'
            f'<p class="ds-h"><b>{head}</b> <span>{count}</span></p>'
            + (f'<div class="ds-row ds-ends"><span class="ds-lab"></span><div class="ds-plot">{ends}</div></div>'
               if ends else "")
            + f'{body}'
            f'<div class="ds-row ds-axis"><span class="ds-lab"></span><div class="ds-plot">{ticks}</div></div>'
            f'<p class="ds-note">{note}</p></div>')
