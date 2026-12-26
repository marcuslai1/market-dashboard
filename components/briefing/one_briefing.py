"""Briefing · the one briefing (record schema 3): one text, the same in chat and here.

MarketReport ``scripts/one_briefing.py`` writes it: ``sections.briefing`` is the text as the writer logged it
(headings, bold, bullets, one table, links), and ``numbers`` holds what nobody typed (Markets tiles, the other movers,
the count above the 50-day average, the dates). This module turns the text into markup word for word and draws the
Markets table; ``day_page.py`` lays the page out. Nothing in it reads a schema 1 or 2 record.

The text takes the ``tp-`` styles made for the layout trial and the rest the card's ``bf-`` ones. Anything outside the
few marks above is printed as plain text; only http and https links are made links.
"""
from __future__ import annotations

import re

from components.briefing.daily_briefing_v2 import (
    _LEVEL_TILES,
    _PRICE_TILES,
    _SPARK,
    _SPARK_N,
    _SUB_LEVEL,
    _date,
    _dir,
    _mark,
    _num,
    _sec,
    _signed,
    _spark,
    _x,
)
from components.briefing.sections import _txt
from lib.formatters import _escape_attr, _escape_dollars, _safe_href, ext_tag_html

_LINK = r"\[[^\]]+\]\([^)\s]+\)"
#: Where a fact comes from, in brackets after it: links and "our notes", with at most a few words such as a date.
_CITE = rf"\((?:{_LINK}|our notes)[^()\[\]]{{0,24}}(?:{_LINK}[^()\[\]]{{0,24}})*\)"
_MARK = re.compile(rf"({_CITE})|\[([^\]]+)\]\(([^)\s]+)\)|\*\*(.+?)\*\*|\*(.+?)\*")
#: A bullet's bold lead that ends with a colon and is short enough for the label column ("Expected:").
_LEAD = re.compile(r"\*\*([^*]{1,16}):\*\*\s*(.*)", re.S)
#: The line of an item that holds the news: its first sentence is set heavier than everything around it.
_NEWS, _NEWS_MAX = "what changed", 260
#: Where a sentence may end: not after an initial ("U.S.") or a short title.
_END = re.compile(r"(?<=[.!?])(?<!\b[A-Z]\.)(?<!\bMr\.)(?<!\bMs\.)(?<!\bDr\.)(?<!\bSt\.)(?<!\bNo\.)(?<!\bInc\.)(?<!\bCo\.)(?<!\bvs\.)\s+(?=[A-Z0-9“\[])")
#: The text's first line, which the masthead replaces.
_TITLE = re.compile(r"\s*\*\*Briefing for [^*\n]+\*\*[ \t]*\n?")

#: The heading of the short summary, which opens the page.
_MINUTE = re.compile(r"(?m)^\*\*(In one minute)\*\*[ \t]*$")
#: Where the summary's first sentence ends; a longer one than ``_OPENING_MAX`` is set like the rest.
_STOP = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9“])")
_OPENING_MAX = 130
#: The answer a What-matters item gives under "Driver or mood", in the writer's own first words.
_VERDICT = re.compile(r"- \*\*Driver or mood:\*\*\s*(a driver|driver|mood|can[’']t tell yet)\b", re.I)
_VERDICT_TITLE = "Does the news change the business (a driver) or only the mood? The lines below say why."

FOOT = ("Information, not advice: no directional call and no signal labels. Written by Claude from the day’s data and "
        "the linked reports. A published briefing is never edited; a correction is a new, revised entry.")


def _plain(text: str) -> str:
    """Escaped for the page, a run of spaces or line breaks as one space, the ends kept as they are."""
    return _escape_dollars(re.sub(r"\s+", " ", text))


def _inline(text: str) -> str:
    """Bold, italic, links and bracketed sources of one line; everything else is escaped text."""
    out, at = "", 0
    for m in _MARK.finditer(text):
        out += _plain(text[at:m.start()])
        at = m.end()
        cite, words, url, bold, slant = m.groups()
        if cite is not None:
            out += f'<span class="ob-cite">({_inline(cite[1:-1])})</span>'
        elif url is not None:
            href = _safe_href(url) if url.startswith(("http://", "https://")) else ""
            out += (f'<a class="ob-link" href="{href.replace("$", "%24")}" target="_blank" rel="noopener noreferrer">'
                    f'{_plain(words)}</a>' if href else _plain(words))
        elif bold is not None:
            out += f"<strong>{_inline(bold)}</strong>"
        else:
            out += f"<em>{_inline(slant)}</em>"
    return out + _plain(text[at:])


def first_sentence(text: str) -> tuple:
    """The sentence that holds the news, and the rest; ``("", text)`` when it is too long to stand out."""
    for m in _END.finditer(text):
        first = text[:m.start()]
        if first.count("[") == first.count("]") and first.count("(") == first.count(")") and first.count("*") % 2 == 0:
            break                                                                # not a stop inside a link, a bracket or bold
    else:
        first = text
    if len(re.sub(rf"{_CITE}|\]\([^)\s]+\)|[\[*]", "", first)) > _NEWS_MAX:
        return "", text
    return first, text[len(first):]


def _news(text: str) -> str:
    """The line that holds the news, its first sentence marked."""
    first, rest = first_sentence(text)
    return (f'<span class="ob-first">{_inline(first)}</span>' if first else "") + _inline(rest)


def _bullets(items: list, under: dict | None = None) -> str:
    """A list; when every item opens with a short label, the labels stand in a column of their own. ``under`` holds the
    points set below an item, by its place in the list."""
    leads = [_LEAD.match(i) for i in items]
    below = {n: '<ul class="tp-sub">' + "".join(f"<li>{_inline(t)}</li>" for t in sub) + "</ul>" for n, sub in (under or {}).items()}
    if all(leads):
        rows = "".join(f'<li class="tp-line{" ob-news" if m.group(1).lower() == _NEWS else ""}"><span class="tp-tag">{_plain(m.group(1))}</span>'
                       f'<span class="tp-text">{(_news if m.group(1).lower() == _NEWS else _inline)(m.group(2))}{below.get(n, "")}</span></li>'
                       for n, m in enumerate(leads))
    else:
        rows = "".join(f'<li><span class="tp-text">{_inline(i)}{below.get(n, "")}</span></li>' for n, i in enumerate(items))
    return f'<ul class="tp-lines">{rows}</ul>'


def _table(rows: list) -> str:
    """A two-column table: what the row is, then the text. The empty head row and its rule are dropped."""
    cells = [[c.strip() for c in r.strip().strip("|").split("|", 1)] for r in rows]
    cells = [c for c in cells if any(c) and not all(re.fullmatch(r":?-*:?", x.strip()) for x in "|".join(c).split("|"))]
    return '<table class="tp-fear">' + "".join(
        f'<tr><th>{_inline(c[0].strip("*"))}</th><td>{_inline(c[1] if len(c) > 1 else "")}</td></tr>' for c in cells) + "</table>"


def _verdict(lines: list) -> str:
    """The answer of one item, set beside its headline; ``""`` when the item gives none. The words stay in their
    line below, so a screen reader skips this copy."""
    for line in lines:
        if re.fullmatch(r"\*\*(.+)\*\*", line.strip()):
            return ""
        m = _VERDICT.match(line.strip())
        if m:
            said = m.group(1)
            kind = "driver" if "driver" in said.lower() else "mood" if said.lower() == "mood" else "open"
            return (f'<span class="ob-verdict" data-v="{kind}" title="{_escape_attr(_VERDICT_TITLE)}" aria-hidden="true">'
                    f'{_plain(said[:1].upper() + said[1:])}</span>')
    return ""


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
            group, under = [], {}
            while i < len(lines) and lines[i].strip().startswith(kind):
                if kind == "- " and group and lines[i][:1] in " \t":
                    under.setdefault(len(group) - 1, []).append(lines[i].strip()[2:])
                else:
                    group.append(lines[i].strip())
                i += 1
            out += _bullets([g[2:] for g in group], under) if kind == "- " else _table(group)
        else:
            head = re.fullmatch(r"\*\*(.+)\*\*", line)
            title = f'<h3 class="tp-headline">{_inline(head.group(1))}</h3>' if head else ""
            answer = _verdict(lines[i + 1:]) if head else ""
            out += (f'<div class="ob-head">{title}{answer}</div>' if answer else title) or f'<p class="tp-text">{_inline(line)}</p>'
            i += 1
    return out


def split_text(text: str) -> tuple:
    """The text in its parts: what each price is as of, the points of the summary, the headings with their bodies."""
    parts = re.split(r"(?m)^## +(.+?) *$", _TITLE.sub("", str(text or "").replace("\r\n", "\n"), count=1))
    above = _MINUTE.split(parts[0], maxsplit=1)
    points = [p.strip().removeprefix("- ") for p in above[2].strip().split("\n") if p.strip()] if len(above) == 3 else []
    return above[0].strip(), points, list(zip(parts[1::2], parts[2::2], strict=True))


def opening_of(points: list) -> tuple:
    """The summary's first sentence, and the points without it; a first sentence too long to be a headline stays."""
    if not points:
        return "", []
    cut = _STOP.split(points[0], maxsplit=1)
    return (cut[0], cut[1:] + points[1:]) if len(cut[0]) <= _OPENING_MAX else ("", points)


def text_html(text: str) -> str:
    """The whole text in one column, every word in its order: the page's own check, and what it falls back on."""
    asof, points, parts = split_text(text)
    top = (_blocks(asof) if asof else "") + (f'<h2 class="tp-h">In one minute</h2>{_bullets(points)}' if points else "")
    return top + "".join(f'<section class="tp-sec"><h2 class="tp-h">{_plain(h)}</h2>{_blocks(body)}</section>' for h, body in parts)


#: the markets by the names the text gives them: "SPY" beside "the S&P 500 fund" left a reader to join the two
_NAMES = {"SPY": "S&P 500 fund", "QQQ": "Nasdaq 100 fund", "SOXX": "Chip fund", "US10Y": "US 10-year yield", "DXY": "Dollar index",
          "USDSGD": "US dollar in S$", "WTI": "Oil (WTI)"}
_FUNDS = {"SPY", "QQQ", "SOXX"}


def _figure(name: str, value, move, bp) -> str:
    """One market's level (where it has one worth reading) and its move. The rate moves in points, as the text says it (0.02 points, never "2bp"); only the
    price of something a reader can hold takes a colour (the tiles' own class and rule: ``bf-v``)."""
    v, unit = _num(value), _SUB_LEVEL.get(name)
    bp = round(bp) or 0 if _num(bp) is not None else bp         # no "−0bp"
    move = round(move, 2) or 0 if _num(move) is not None else move
    if name == "US10Y":
        level, change = (f"{v:.2f}%" if v is not None else ""), _signed(bp / 100 if _num(bp) is not None else None, 2, " points")
    else:
        level = ("" if v is None else f"{v:.{_LEVEL_TILES[name]}f}" if name in _LEVEL_TILES
                 else f"{unit[0]}{v:,.{unit[1]}f}" if unit else "")
        change = _signed(move)
    tone = _dir(move) if name in _PRICE_TILES else ""
    return (f'<span class="ob-lv">{level}</span>' if level else "") + f'<span class="bf-v{tone} ob-mv">{change}</span>'


def markets_html(nums: dict, data_date: str, history: dict | None = None, live: dict | None = None,
                 live_note: str = "") -> str:
    """The markets, once: each at the close the briefing was written from, and where it is now.

    ``live`` is ``{key: {"price", "session"}}`` for the markets with a live quote. The move under "Now" is counted
    from the close beside it, so the two columns read as one story: what the day did, and what happened since."""
    rows, drawn, marked = "", 0, False
    for r in nums.get("tape") or []:
        name = r.get("name", "")
        close = _num(r.get("level")) if _num(r.get("level")) is not None else _num(r.get("price"))
        q = (live or {}).get(name) or {}
        now = _num(q.get("price"))
        if now is None or not close:
            after = '<span class="ob-mv ob-none">—</span>'
        else:
            after = _figure(name, now, (now / close - 1) * 100, (now - close) * 100) + ext_tag_html(q.get("session"), "incl. ")
        # The yield's longer moves in points like its day's: a percentage of a percentage is read as points.
        far = [f"{label} " + (_signed(close - close / (1 + p / 100), 2, " points") if name == "US10Y" and close else _signed(p, 1))
               for label, key in (("5d", "5d_pct"), ("1mo", "mo_pct")) if (p := _num(r.get(key))) is not None]
        spark = (_spark((history or {}).get(_SPARK[name]), data_date, close, _SPARK[name].startswith("_"))
                 if name in _SPARK and data_date else "")
        drawn += bool(spark)
        marked = marked or bool(_mark(r.get("mark")))
        usual = f'<span class="ob-sub">{_x(r.get("x_usual"))} usual</span>' if _num(r.get("x_usual")) is not None else ""
        gauge = " ob-gauge" if name in _LEVEL_TILES or name in ("US10Y", "DXY") else ""      # its level is the figure to read first
        rows += (f'<div class="ob-mk-row" role="row"><div class="ob-mk-name" role="rowheader">{_txt(_NAMES.get(name, name))}{f" <small>{name}</small>" if name in _FUNDS else ""}'
                 f'<span class="ob-sub">' + '<span class="ob-dot"> · </span>'.join(f'<span class="bf-nw">{f}</span>' for f in far) + "</span>"
                 f'{_mark(r.get("mark"))}</div>'
                 f'<div class="ob-mk-fig{gauge}" role="cell">{_figure(name, close, r.get("chg_pct"), r.get("bp"))}{usual}</div>'
                 f'<div class="ob-mk-fig{gauge}" role="cell">{after}</div>'
                 f'<div class="ob-mk-line" role="cell">{spark}</div></div>')
    if not rows:
        return ""
    last = (nums.get("health") or {}).get("last_us_session")
    head = ('<div class="ob-mk-row ob-mk-head" role="row"><div role="columnheader">Market</div>'
            f'<div role="columnheader">At the close<small>{_txt(_date(last)) if last else "last session"}</small></div>'
            f'<div role="columnheader">Now<small>since {_txt(_date(last, "%A")) if last else "that close"}</small></div>'
            f'<div class="ob-mk-line" role="columnheader">{"3 months" if drawn else ""}</div></div>')
    prov = ("“At the close” is from the morning report. “Now” is a live quote, counted from that close; “—” means there "
            "is none." + (" “Highest” / “lowest” compares with this site’s own earlier daily reports." if marked else "")
            )
    line = f'<p class="bf-prov ob-mk-prov">The line is the last {_SPARK_N} morning reports.</p>' if drawn else ""      # not on a phone
    return _sec("Markets", f'<div class="ob-mk" role="table" aria-label="Markets">{head}{rows}</div>{live_note}{line}',
                prov=prov, cls="ob-markets", anchor="markets")
