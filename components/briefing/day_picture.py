"""Briefing · the day in one picture: every followed company as far from the line as its move.

Owner 2026-12-25, on a sketch of it: "Wow that looks kinda impressive, can you go all out". The waterline is no
change; a company above it rose and one below it fell, and how far it stands from the line is the size of its move, on
one scale, measured from the logo's edge nearest the line, so a riser never reaches below it (a figure at the right edge
stands at the height of a logo with that move). Only the place across the page is free: it is chosen so that no two
companies cover each other. The five or so largest moves carry their name and figure, every other company says both when it is tapped, with the briefing's own
words on it.

It takes the place of the dot strip (``day_strip.py``) on the one briefing, with the same rules: the moves of the
morning report the text was written from, never live ones; no ranking, no threshold, no reading of the picture.

Tried and left out: the groups of the list side by side on a wide window. Over the 70 reports to 24 Dec 2026 they fitted
at a logo of 40px or more on about half the days, so the picture would have changed its form from day to day.

HTML and CSS only (Streamlit drops scripts). The places are worked out here for the narrowest width of each of five
views and given in percent across and pixels down, so a wider window only pulls the companies further apart.
"""
from __future__ import annotations

from components.briefing.day_strip import _num, _part_day, _pct, unmoved, unmoved_note
from components.briefing.sections import _txt
from lib.catalog import SHORT_NAMES, TICKER_NAMES
from lib.formatters import _escape_attr, display_ticker
from lib.logos import logo_html

#: view, its narrowest width, the picture's height, the logo sizes tried, how many moves are named, the right margin
#: (over the 70 reports to 24 Dec 2026 a phone's logos are 28px or more on 59 days, and one day's go down to 20)
_VIEWS = (("s", 288, 560, tuple(range(32, 14, -2)), 5, 36), ("p", 326, 560, tuple(range(36, 14, -2)), 6, 36),
          ("m", 560, 480, tuple(range(40, 18, -2)), 5, 44), ("l", 900, 480, tuple(range(50, 22, -2)), 6, 52),
          ("w", 1180, 480, tuple(range(52, 22, -2)), 7, 52))
_GAP = 4
#: On a crowded day the logos keep their size and fewer moves are named, down to this many.
_NAMED = 3
#: The scale always reaches this far on each side, so a quiet day does not look like a wild one.
_LEAST_UP, _LEAST_DOWN = 3.0, -1.5
#: A move beyond this many times the third largest (and beyond ``_FAR`` percent) would press all the others into a few
#: pixels: SiTime's −70% of 7 Dec 2026. It stands at the edge with an arrow and its true figure; 10 days of 211 have one.
_BEYOND, _FAR = 2.5, 8.0
_TICKS = (20, 15, 10, 5, -5, -10, -15, -20)
#: Fewer companies with a move than this make no picture.
_LEAST = 5


def full_name(key: str) -> str:
    return str(TICKER_NAMES.get(key) or display_ticker(key))


def short_name(key: str) -> str:
    return SHORT_NAMES.get(key) or full_name(key)


#: One company, two listings, one logo: a mark says which is which.
_LISTING = {"000660_KS": "Seoul", "SKHY": "US", "SKHYV": "US"}


def moves(watchlist: dict | None) -> list:
    """``[(key, move, part-day)]`` for every company of the report that has a move of a new session."""
    return [(k, v, _part_day(d)) for k, d in (watchlist or {}).items()
            if isinstance(d, dict) and (v := _num(d.get("chg_pct"))) is not None and not d.get("stale_session")]


def _hit(a: tuple, b: tuple) -> bool:
    return (a[0] < b[0] + b[2] + _GAP and b[0] < a[0] + a[2] + _GAP
            and a[1] < b[1] + b[3] + _GAP and b[1] < a[1] + a[3] + _GAP)


def _tag_width(key: str, width: int) -> float:
    """The room a name takes beside its logo: the widest letters of its size (14px, 15.5px on a wide window) and the gap."""
    return max(len(short_name(key)) * (9.9 if width >= 900 else 8.9), 54) + 8


def place(names: list, width: int, height: int, sizes: tuple, named: int, right: int) -> dict:
    """Where each company stands in one view: ``{"size", "zero", "ticks", "off", "at": {key: (x %, y px, named)}}``;
    ``off`` are the moves too large for the scale.

    ``y`` is the top of the logo; its edge nearest the line is the move, exactly. The largest moves choose first. A name
    is dropped before a logo is made smaller for it, and the logos of one picture share one size."""
    sizes_of = sorted((abs(v) for _, v, _ in names), reverse=True)
    limit = max(_FAR, _BEYOND * sizes_of[2]) if len(sizes_of) > 2 else float("inf")
    hi = min(limit, max([_LEAST_UP] + [v for _, v, _ in names]))
    lo = max(-limit, min([_LEAST_DOWN] + [v for _, v, _ in names]))
    order = sorted(names, key=lambda n: (-abs(n[1]), n[0]))
    for size, most in ((s, n) for s in sizes for n in range(named, _NAMED - 1, -1)):
        top, low = 8 + size / 2, height - 8 - size / 2
        per = (low - top - size) / (hi - lo)
        line = top + size / 2 + per * hi

        def y(v: float, per=per, line=line, half=size / 2) -> float:
            """The middle of a logo with this move; one that did not move stands on the line."""
            v = round(min(max(v, lo), hi), 2)
            return line - per * v - (half if v > 0 else -half if v < 0 else 0)

        taken, at = [], {}
        for rank, (key, move, _) in enumerate(order):
            spot = None
            for tag in ((1, 0) if rank < most else (0,)):
                w, h = size + (_tag_width(key, width) if tag else 0), max(size, 38) if tag else size
                middle = (width - right - w) / 2
                # On a phone a named company starts at an edge, left and right in turn: in the middle one name blocked both sides.
                edge = 0 if rank % 2 == 0 else width - right - w
                for step in range(0, int(width / 2) + 2, 2):
                    away = 2 * step if rank % 2 == 0 else -2 * step
                    for x in ((edge + away,) if tag and width < 560 else (middle,) if not step else (middle + step, middle - step)):
                        box = (x, y(move) - h / 2, w, h)
                        if 0 <= x <= width - right - w and not any(_hit(box, t) for t in taken):
                            spot = (box, bool(tag))
                            break
                    if spot:
                        break
                if spot:
                    break
            if not spot:
                break
            if not spot[1]:
                most = min(most, rank)          # no smaller move is named once a larger one is not
            taken.append(spot[0])
            at[key] = (spot[0][0] / width * 100, y(move) - size / 2, spot[1])
        if len(at) == len(order):
            break
    else:                                       # so crowded that even the smallest logos meet: they may overlap
        for key, move, _ in order:
            at.setdefault(key, ((width - right - size) / 2 / width * 100, y(move) - size / 2, False))
    return {"size": size, "zero": y(0.0), "off": {k for k, v, _ in names if not lo <= v <= hi}, "at": at, "ticks": [(t, y(t)) for t in (_TICKS if any(lo < t < hi for t in _TICKS) else (2, -2)) if lo < t < hi]}


def picture_html(watchlist: dict | None, said: dict | None = None, usual: dict | None = None, note: str = "") -> str:
    """The picture for one report's watchlist, or ``""`` with too few moves. ``said`` is ``{key: html}``: what the
    briefing itself says about a company; ``usual`` its move against its usual day, in the text's own form; ``note`` stands
    under the caption."""
    names = moves(watchlist)
    if len(names) < _LEAST:
        return ""
    views = {v[0]: place(names, *v[1:]) for v in _VIEWS}
    ticks = "".join(
        f'<span class="dp-tick dp-in-{v}" style="top:{y:.1f}px">{"+" if t > 0 else "−"}{abs(t)}%</span>'
        for v, p in views.items() for t, y in p["ticks"])
    out, off = "", next(iter(views.values()))["off"]            # the scale's ends are the same in every view
    both = len({_LISTING[k] for k, _, _ in names if k in _LISTING}) > 1
    for key, move, part in sorted(names, key=lambda n: (-n[1], n[0])):
        where = "".join(f"--{v}x:{p['at'][key][0]:.2f}%;--{v}y:{p['at'][key][1]:.1f}px;" for v, p in views.items())
        shown = "".join(f" dp-tag-{v}" for v, p in views.items() if p["at"][key][2])
        # What the briefing says opens beside the logo: under it in the upper half of the picture, over it in the lower,
        # so that on a phone it is on the screen and never on the company that was tapped.
        above = "".join(f" dp-up-{v[0]}" for v in _VIEWS if views[v[0]]["at"][key][1] > v[2] / 2)
        name, figure = full_name(key), _pct(move)
        tag = f'<span class="dp-tag{shown}"><b>{_txt(short_name(key))}</b>{figure}{(" ↑" if move > 0 else " ↓") if key in off else ""}</span>' if shown else ""
        words = (said or {}).get(key) or "<p>This briefing gives no reason for the move.</p>"
        size = (usual or {}).get(key)
        facts = " · ".join(x for x in (f"{_txt(size)} its usual day" if size else "",
                                       "market still open when the price was taken" if part else "") if x)
        way = "rose" if round(move, 2) > 0 else "fell" if round(move, 2) < 0 else "did not move"
        out += (f'<details class="dp-co{above}" name="dp-day" style="{where}">'
                f'<summary title="{_escape_attr(name)} {figure}" aria-label="{_escape_attr(name)} {way}, {figure}">'
                f'{logo_html(key, name)}{f"""<i class="dp-list">{_LISTING[key]}</i>""" if both and key in _LISTING else ""}{tag}</summary>'
                f'<div class="dp-sheet"><p class="dp-sheet-h"><b>{_txt(name)}</b> {figure}{f"<small>{facts}</small>" if facts else ""}</p>'
                f'{words}</div></details>')
    up, down = sum(round(v, 2) > 0 for _, v, _ in names), sum(round(v, 2) < 0 for _, v, _ in names)
    flat, old = len(names) - up - down, unmoved(watchlist)
    far = "An arrow marks a move too large for this scale. " if off else ""
    size = "".join(f"--{v}s:{p['size']}px;--{v}z:{p['zero']:.1f}px;" for v, p in views.items())
    return (f'<div class="dp-pic" style="{size}"><p class="dp-cue">Above the line rose, below it fell.</p><div class="dp-sea"></div><div class="dp-plot">{ticks}{out}</div>'
            f'<p class="dp-cap"><b>Of {"the " if old else "all "}{len(names)}{" with a new price" if old else ""}, {up} rose{f", {flat} did not move" if flat else ""} and {down} fell.</b> Above the line rose, '
            f'below it fell; the further from the line, the bigger the move. Side to side means nothing. {far}Tap or click a company.{unmoved_note(old)}</p>{note}</div>')
