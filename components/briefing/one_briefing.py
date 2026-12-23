"""Briefing · the one briefing (record schema 3): one text, the same in chat and here.

MarketReport ``scripts/one_briefing.py`` writes it: ``sections.briefing`` is the text as the writer logged it
(headings, bold, bullets, one table, links), and ``numbers`` holds what nobody typed (Markets tiles, the other movers,
the count above the 50-day average, the dates). This module draws the text word for word and the numbers under it, with
the card's own drawers. Nothing in it reads a schema 1 or 2 record.

The text takes the ``tp-`` styles made for the layout trial and the rest the card's ``bf-`` ones. Anything outside the
few marks above is printed as plain text; only http and https links are made links.
"""
from __future__ import annotations

import re

from components.briefing.daily_briefing_v2 import (
    _breadth,
    _date,
    _further,
    _health,
    _movers,
    _sec,
    _tape,
)
from components.briefing.sections import _txt
from lib.cards import card_container
from lib.formatters import _escape_attr, _escape_dollars, _safe_href

_MARK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)|\*\*(.+?)\*\*|\*(.+?)\*")
#: A bullet's bold lead that ends with a colon and is short enough for the label column ("Expected:").
_LEAD = re.compile(r"\*\*([^*]{1,16}):\*\*\s*(.*)", re.S)
#: The text's first line, which the masthead replaces.
_TITLE = re.compile(r"\s*\*\*Briefing for [^*\n]+\*\*[ \t]*\n?")

FOOT = ("Information, not advice: no directional call and no signal labels. Written by Claude from the day’s data and "
        "the linked reports. A published briefing is never edited; a correction is a new, revised entry.")


def _plain(text: str) -> str:
    """Escaped for the page, a run of spaces or line breaks as one space, the ends kept as they are."""
    return _escape_dollars(re.sub(r"\s+", " ", text))


def _inline(text: str) -> str:
    """Bold, italic and links of one line; everything else is escaped text."""
    out, at = "", 0
    for m in _MARK.finditer(text):
        out += _plain(text[at:m.start()])
        at = m.end()
        words, url, bold, slant = m.groups()
        if url is not None:
            href = _safe_href(url) if url.startswith(("http://", "https://")) else ""
            out += (f'<a class="ob-link" href="{href.replace("$", "%24")}" target="_blank" rel="noopener noreferrer">'
                    f'{_plain(words)}</a>' if href else _plain(words))
        elif bold is not None:
            out += f"<strong>{_inline(bold)}</strong>"
        else:
            out += f"<em>{_inline(slant)}</em>"
    return out + _plain(text[at:])


def _bullets(items: list) -> str:
    """A list; when every item opens with a short label, the labels stand in a column of their own."""
    leads = [_LEAD.match(i) for i in items]
    if all(leads):
        rows = "".join(f'<li class="tp-line"><span class="tp-tag">{_plain(m.group(1))}</span>'
                       f'<span class="tp-text">{_inline(m.group(2))}</span></li>' for m in leads)
    else:
        rows = "".join(f'<li><span class="tp-text">{_inline(i)}</span></li>' for i in items)
    return f'<ul class="tp-lines">{rows}</ul>'


def _table(rows: list) -> str:
    """A two-column table: what the row is, then the text. The empty head row and its rule are dropped."""
    cells = [[c.strip() for c in r.strip().strip("|").split("|", 1)] for r in rows]
    cells = [c for c in cells if any(c) and not all(re.fullmatch(r":?-*:?", x.strip()) for x in "|".join(c).split("|"))]
    return '<table class="tp-fear">' + "".join(
        f'<tr><th>{_inline(c[0].strip("*"))}</th><td>{_inline(c[1] if len(c) > 1 else "")}</td></tr>' for c in cells) + "</table>"


def _blocks(body: str) -> str:
    """The paragraphs, lists and tables of one part, in their order."""
    out, lines = "", body.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        kind = "- " if line.startswith("- ") else "|" if line.startswith("|") else ""
        if not line:
            i += 1
        elif kind:
            group = []
            while i < len(lines) and lines[i].strip().startswith(kind):
                group.append(lines[i].strip())
                i += 1
            out += _bullets([g[2:] for g in group]) if kind == "- " else _table(group)
        else:
            head = re.fullmatch(r"\*\*(.+)\*\*", line)
            out += f'<h3 class="tp-headline">{_inline(head.group(1))}</h3>' if head else f'<p class="tp-text">{_inline(line)}</p>'
            i += 1
    return out


def text_html(text: str) -> str:
    """The whole text under its headings. The lines above the first heading say what each price is as of."""
    parts = re.split(r"(?m)^## +(.+?) *$", _TITLE.sub("", str(text or "").replace("\r\n", "\n"), count=1))
    top = f'<div class="ob-asof">{_blocks(parts[0])}</div>' if parts[0].strip() else ""
    return top + "".join(f'<section class="tp-sec"><h2 class="tp-h">{_plain(h)}</h2>{_blocks(body)}</section>'
                         for h, body in zip(parts[1::2], parts[2::2], strict=True))


def _dates(rows) -> str:
    """The dated rows of the next days, one line a day; an hour is Singapore time."""
    days: dict = {}
    for r in rows if isinstance(rows, list) else []:
        if isinstance(r, dict) and r.get("date") and r.get("what"):
            days.setdefault(str(r["date"])[:10], []).append(r)
    items = "".join(
        f'<li><time datetime="{_escape_attr(d)}">{_txt(_date(d))}</time><span>'
        + "".join(f'<b data-kind="{_escape_attr(r.get("kind"))}">{_txt(r["what"])}'
                  + (f'<small>{_txt(r["time"])}</small>' if r.get("time") else "") + "</b>" for r in rs)
        + "</span></li>" for d, rs in sorted(days.items()))
    return _sec("Dates ahead", f'<ul class="bf-far">{items}</ul>' if items else "",
                "hours in SGT; a row without one has only its local date", cls="bf-cal", anchor="week",
                prov="From the calendar, not typed: results due within 14 days, everything else within 7.")


def one_briefing_html(latest: dict, report_date: str | None = None, day_watchlist: dict | None = None,
                      history: dict | None = None) -> str:
    """The card for a schema 3 record. ``day_watchlist`` and ``history`` are what ``briefing_v2_html`` takes."""
    text = (latest.get("sections") or {}).get("briefing") if isinstance(latest.get("sections"), dict) else ""
    nums = latest.get("numbers") if isinstance(latest.get("numbers"), dict) else {}
    day = str(latest.get("data_date") or "")
    stale = bool(report_date and day and day < str(report_date))
    chips = (f'<span class="bf-chip bf-state" data-stale="1">Stale · older than the report on screen ({_txt(report_date)})</span>'
             if stale else '<span class="bf-chip bf-state bf-live">Today</span>')
    chips += '<span class="bf-chip">Revised</span>' if latest.get("revises") else ""
    written = str(latest.get("ts_sgt") or "")[11:16]
    chips += f'<span class="bf-chip">Written {_txt(written)} SGT</span>' if written else ""
    held = bool(nums.get("hold") or (nums.get("health") or {}).get("latch_active"))
    record = {k: v for k, v in latest.items() if k in ("data_date", "ts_sgt")}      # the drawers get no typed text
    beside = (_tape(record, nums, [], history) + _movers(record, nums, [], None if held else day_watchlist)
              + _dates(nums.get("calendar")) + _further(nums))
    # The card's own two columns: the text left and the numbers right on a wide window, one under the other below that.
    words = f'<div class="tp ob">{text_html(text)}</div>'
    middle = (f'<div class="bf-cols"><div class="bf-col bf-col-today">{words}</div>'
              f'<div class="bf-col bf-col-coming">{beside}</div></div>' if beside else words)
    body = (f'<section class="bf-sec bf-mast"><div class="bf-mast-top"><h2 class="bf-date">{_txt(_date(day, "%A %-d %B"))}</h2>'
            f'<div class="bf-chips">{chips}</div></div></section>'
            f'{middle}{_breadth(nums)}{_health(record, nums)}<div class="bf-foot">{_txt(FOOT)}</div>')
    return card_container(eyebrow="DAILY BRIEFING", headline="", lane="lede",
                          body_html=f'<div class="bf"{" data-stale=" + chr(34) + "1" + chr(34) if stale else ""}>{body}</div>')
