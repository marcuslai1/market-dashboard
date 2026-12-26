"""Briefing · the page of the one briefing (record schema 3).

Owner 2026-12-25: "can you go all out and then let's see the final result? What about the information within though".
So the page opens with the day as a picture, sets a drawing beside each main story whose figures make one, and tells
the dates as one line of time; and every word of the text is on it. The parts, in the order they stand:

1. the day in one picture under the summary's first sentence (``day_picture.py``);
2. the rest of the summary and the big picture, with the markets beside them;
3. the main stories: headline, answer, drawing (``drawings.py``), text;
4. the hope and what is on record, for and against side by side;
5. the companies the text names, and the others that moved;
6. what happened and what comes next: the text's dated events and the calendar on one line of time;
7. the shorter news, the list through time, the notes.

A heading this module does not know is drawn as plain text in its place, so a new part of the text is never lost.
"""
from __future__ import annotations

import datetime as _dt
import re

from components.briefing import drawings as dr
from components.briefing.daily_briefing_v2 import (
    _breadth,
    _date,
    _health,
    _num,
    _x,
    also_moved_html,
)
from components.briefing.day_picture import full_name, picture_html, short_name
from components.briefing.one_briefing import (
    FOOT,
    _blocks,
    _bullets,
    _inline,
    _plain,
    _verdict,
    first_sentence,
    markets_html,
    opening_of,
    split_text,
)
from components.briefing.sections import _txt
from lib.cards import card_container
from lib.formatters import _escape_attr
from lib.logos import logo_html

_ITEM = re.compile(r"(?m)^(?=\*\*\d+\. )")
_ITEM_HEAD = re.compile(r"\*\*(\d+)\. +(.+)\*\*")
#: A company's line under Names: its bold lead is the name, then the move and the size against its usual day.
_LEAD = re.compile(r"\*\*([^*]+?)\.?\*\*\s*(.*)", re.S)
#: ... and one lead may hold several companies: "AXT -3.8%, 0.4 ×, and Tower Semiconductor -3.7%, 0.6 ×".
_ONE = re.compile(r"(?:[;,] *(?:and )?)?([^;,%×]+?) ([+−-]\d[\d.]*%)(?:, (\d[\d.]* ×(?: (?:its )?usual(?: day)?)?))?(?=[;,]|$)")
#: Calendar rows further out than this many days stand in a closed list, unless the text itself gives the date.
_SOON = 8
#: ... and on a phone, where the list was the longest part of the page: tonight and tomorrow, as the text's own calendar does.
_SOON_PHONE = 1
#: a headline's own move and its size against a usual day: "Nvidia +4.4%, 0.8 ×: a report of ..."
_SIZE = re.compile(r"([^:]{2,40}? [+−-]\d[\d.]*%), (\d[\d.]* ×)(?: usual)?(?=[:.,;\s]|$)")
#: the briefing's three answers in words that stand alone beside a headline; the line below keeps the writer's
_ANSWER = {"driver": "The business", "mood": "Only the mood"}
_HOW = ("Business or mood? “The business”: the news touches what a company earns its money with. “Only the mood”: it moved "
        "buyers and sellers, not the business.")


def _words(body: str) -> str:
    return f'<div class="tp ob">{_blocks(body)}</div>' if body.strip() else ""


def _fold(label: str, inner: str) -> str:
    """Shown on a wide screen, one tap away on a phone. The page ran to 16 phone screens (25 Dec 2026); what a story or a
    date list can be read without is closed there. The markup carries it twice and the stylesheet shows one."""
    return (f'<details class="dp-more dp-tap"><summary>{_txt(label)}</summary>{inner}</details><div class="dp-wide">{inner}</div>') if inner else ""


def _section(title: str, body: str, cls: str = "", anchor: str = "") -> str:
    if not body:
        return ""
    at = f' id="sec-{anchor}"' if anchor else ""
    return f'<section class="dp-sec {cls}"{at}><h2 class="dp-h">{_plain(title)}</h2>{body}</section>'


def _keys() -> dict:
    """The printed names of the followed companies, and the short ones the text may use, to their report keys."""
    from lib.catalog import TICKER_NAMES

    out: dict = {}
    for key in TICKER_NAMES:
        for name in (full_name(key), short_name(key)):
            out.setdefault(name.lower(), key)
    return out


# ── the companies the text writes about ──────────────────────────────────────

def _named(body: str) -> tuple:
    """The lines of Names as ``[(key or None, name, move, size, words, line number)]``, a row for each company of a line, and
    what is not such a line. The words may run on from the bold lead (", a record close at $157"): the lead stands on a line
    of its own here, so they begin with a capital and without the comma."""
    keys, rows, rest = _keys(), [], []
    for number, line in enumerate(body.split("\n")):
        lead = _LEAD.fullmatch(line.strip().removeprefix("- ")) if line.strip().startswith("- ") else None
        found, at = [], 0
        while lead and (m := _ONE.match(lead.group(1), at)):
            found.append([m.group(1).strip(), m.group(2), m.group(3) or ""])
            at = m.end()
        tail = lead.group(1)[at:].strip(" ;,") if found else ""
        if not found or "%" in tail:
            rest.append(line)
            continue
        found[-1][2] = ", ".join(x for x in (found[-1][2], tail) if x)          # "all part-day" closes the lead's last line
        words = lead.group(2).lstrip(",;: ")
        words = words[:1].upper() + words[1:]
        rows += [(keys.get(name.lower()), name, move, size, words, number) for name, move, size in found]
    return rows, "\n".join(rest)


def _stories(body: str) -> tuple:
    """The numbered items of What matters as ``[(number, headline, body)]``, and anything before the first."""
    parts = _ITEM.split(body)
    items = []
    for part in parts[1:]:
        head, _, rest = part.partition("\n")
        m = _ITEM_HEAD.fullmatch(head.strip())
        if not m:
            return [], body
        items.append((m.group(1), m.group(2), rest))
    return items, parts[0]


def _said(names: list, stories: list, watchlist: dict | None) -> dict:
    """What the briefing says about each company, for its place in the picture: its line under Names, or the
    headline of the story that is about it."""
    out = {key: f"<p>{_inline(words)}</p>" for key, _, _, _, words, _ in names if key and words.strip()}
    for key in watchlist or {}:
        if key in out:
            continue
        for number, headline, _ in stories:
            if re.search(rf"\b{re.escape(short_name(key))}\b", headline, re.I):
                news = re.sub(rf"^{re.escape(short_name(key))} [+−-][^:]*: +", "", headline, flags=re.I)     # its move is said above
                out[key] = f'<p>{_inline(news[:1].upper() + news[1:])}</p><p><a class="ob-link" href="#sec-story-{number}">Read the story</a></p>'
                break
    return out


# ── the parts of the page ────────────────────────────────────────────────────

def _hero(day: str, chips: str, opening: str, picture: str, last: str = "") -> str:
    size = "" if len(opening) <= 62 else " dp-long" if len(opening) <= 90 else " dp-long dp-longer"
    # The day of the page is Singapore's, the prices are of New York's last session: "Thursday ... most rose" was read as
    # Thursday's result (a reader who had never seen the page, 25 Dec 2026).
    asof = f' <span>US prices: {_txt(_date(last, "%A"))}’s close</span>' if last else ""
    title = (f'<h2 class="dp-title{size}">{_inline(opening)}</h2>' if opening
             else f'<h2 class="dp-title">{_txt(_date(day, "%A %-d %B"))}</h2>')
    return (f'<section class="dp-hero" id="sec-day"><div class="dp-top"><p class="dp-date">{_txt(_date(day, "%A %-d %B"))}{asof}</p>'
            f'<div class="bf-chips">{chips}</div></div>{title}{picture}</section>')


def _story(number: str, headline: str, body: str, draw: dict | None, whole: str) -> str:
    lines = [ln for ln in body.split("\n") if ln.strip()]
    # "0.8 ×" in a headline is read as a multiple of something good: it stands below in full words.
    size = ""
    if m := _SIZE.match(headline):
        headline, size = m.group(1) + headline[m.end():], f'<span class="dp-st-x">a move of {_plain(m.group(2))} its usual day</span>'
    verdict = _verdict(lines)
    for kind, words in _ANSWER.items():
        verdict = re.sub(rf'(data-v="{kind}"[^>]*>)[^<]*', rf"\g<1>{words}", verdict)
    verdict = f'<p class="dp-ask">{f"<span>Business or mood?</span>{verdict}" if verdict else ""}{size}</p>' if verdict or size else ""
    drawing = dr.drawing_html(draw, whole)
    # The badge asks "Business or mood?" and answers "The business": the line it copies says the same words.
    text = re.sub(r'(<span class="tp-tag">)Driver or mood(</span><span class="tp-text">)(A driver\b|Mood\b)?',
                  lambda m: f"{m[1]}Business or mood{m[2]}" + {"A driver": "The business", "Mood": "Only the mood"}.get(m[3], ""), _words(body))
    # On a phone the story opens with its news alone; the whole text is one tap away. The markup carries both and the
    # stylesheet shows one, as the "As of" boxes do.
    lead = {m.group(1).lower(): m.group(2) for ln in lines
            if (m := re.match(r"- \*\*([^*]{1,16}):\*\*\s*(.*)", ln.strip(), re.S))}
    first, _ = first_sentence(lead.get("what changed", ""))
    brief = ""
    if first:
        before = "" if drawing or not lead.get("expected") else (
            f'<p class="dp-brief-l"><span class="tp-tag">Expected</span><span class="dp-brief-t">{_inline(lead["expected"])}</span></p>')
        brief = (f'<div class="dp-brief tp ob">{before}<p class="dp-brief-n">{_inline(first)}</p></div>'
                 f'<details class="dp-more"><summary>Read the full story</summary>{text}</details>')
    return (f'<article class="dp-story{"" if drawing else " dp-plain"}" id="sec-story-{_escape_attr(number)}"><div class="dp-st-l">'
            f'<h3 class="dp-st-h"><span class="dp-n">{_plain(number)}</span>{_inline(headline)}</h3><div class="ob">{verdict}</div>{drawing}</div>'
            f'<div class="dp-st-r">{brief}<div class="{"dp-full" if brief else ""}">{text}</div></div></article>')


def _what_matters(title: str, body: str, drawn: list) -> str:
    stories, before = _stories(body)
    if not stories:
        return _section(title, _words(body), anchor="today")
    wholes = _ITEM.split(body)[1:]
    draws = {str(s.get("story")): s.get("draw") for s in drawn if isinstance(s, dict)}
    shown = [d for (n, _, _), w in zip(stories, wholes, strict=True) if (d := draws.get(n)) and not dr.problems(d, w)]
    key = dr.key_html(set().union(*(dr.states(d) for d in shown))) if shown else ""
    if any(_verdict([ln for ln in b.split("\n") if ln.strip()]) for _, _, b in stories):
        key = f'<p class="dp-how">{_HOW}</p>' + key
    return _section(title, key + _words(before) + "".join(
        _story(n, h, b, draws.get(n), w) for (n, h, b), w in zip(stories, wholes, strict=True)), "dp-stories", "today")


def _hope(title: str, body: str) -> str:
    """The table of the hope or the fear, its two sides as two fields; any other table is drawn as it is."""
    rows = {}
    lines = [ln.strip() for ln in body.split("\n") if ln.strip()]
    for ln in lines:
        if not ln.startswith("|"):
            return _section(title, _words(body), anchor="hope")
        cells = [c.strip() for c in ln.strip("|").split("|", 1)]
        if len(cells) == 2 and cells[0].strip("*") and not re.fullmatch(r":?-+:?", cells[0]):
            rows[cells[0].strip("*").strip()] = cells[1].strip()
    sides = [k for k in ("For it", "Against it") if k in rows]
    if len(sides) != 2:
        return _section(title, _words(body), anchor="hope")
    # Beside a bill "for it" is read as for the bill: the two fields say for what.
    what = next((w for w in ("hope", "fear") if any(k.lower().startswith(f"the {w}") for k in rows)), "")

    def cell(k: str, cls: str) -> str:
        said = {"For it": f"For this {what}", "Against it": f"Against this {what}"}.get(k, k) if what else k
        return f'<div class="{cls}"><h3>{_inline(said)}</h3><p class="tp-text">{_inline(rows[k])}</p></div>'

    others = [k for k in rows if k not in sides]
    first = others[0] if others and others[0].lower().startswith(("the hope", "the fear")) else None
    return _section(title, '<div class="tp ob dp-hope">' + (cell(first, "dp-hope-w") if first else "")
                    + f'<div class="dp-sides">{cell("For it", "dp-for")}{cell("Against it", "dp-against")}</div>'
                    + _side_facts([(k, cell(k, "dp-fact")) for k in others if k != first]) + "</div>", anchor="hope")


def _side_facts(facts: list) -> str:
    return _fold(" · ".join(k for k, _ in facts), f'<div class="dp-rest">{"".join(html for _, html in facts)}</div>') if facts else ""


def _names(title: str, rows: list, rest: str, also: str) -> str:
    lines: dict = {}
    for r in rows:
        lines.setdefault(r[5], []).append(r)
    out = ""
    for told in lines.values():             # companies told in one line stand together over its one sentence
        logos = "".join(logo_html(key, name) for key, name, *_ in told if key)
        heads = "".join(
            f'<p class="dp-nm"><b>{_plain(name)}</b> <span class="{"bf-up" if move[0] == "+" else "bf-down"}">{_plain(move)}</span>'
            f'{f"<small>{_plain(size)}</small>" if size else ""}</p>' for _, name, move, size, _, _ in told)
        out += f'<li><div class="dp-lgs">{logos}</div><div>{heads}<p class="tp-text">{_inline(told[0][4])}</p></div></li>'
    return _section(title, (f'<ul class="dp-names tp ob">{out}</ul>' if out else "") + _words(rest) + also, anchor="movers")


def _day_of(value) -> _dt.date | None:
    try:
        return _dt.date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _time_line(title: str, body: str, latest: dict, nums: dict, line: list, text: str) -> str:
    """The text's dated events and the calendar on one line. An event of the text that names the calendar row it is
    (``same_as``, the row's own words; its date is the event's or a day beside it) stands in for it, so a date is not told
    twice."""
    today = _day_of(latest.get("data_date"))
    events = dr.events(line, text)
    told = {(str(w), _day_of(e["date"]) + _dt.timedelta(days=n)) for e in events for w in (e.get("same_as") or []) for n in (-1, 0, 1)}
    soon_rows, later_rows = [], []
    for r in (nums.get("calendar") or []) + (nums.get("further_out") or []):
        if not (isinstance(r, dict) and _day_of(r.get("date")) and r.get("what")) or (str(r["what"]), _day_of(r["date"])) in told:
            continue
        row = (str(r["date"])[:10], str(r.get("time") or ""), str(r["what"]), False, False)
        soon = today is None or (_day_of(r["date"]) - today).days <= _SOON
        if row not in soon_rows and row not in later_rows:
            (soon_rows if soon else later_rows).append(row)
    told_rows = [(str(e["date"])[:10], str(e.get("time") or ""), str(e["what"]), True, bool(e.get("about"))) for e in events if e["state"] == "coming"]
    past = [(str(e["date"])[:10], str(e.get("time") or ""), str(e["what"]), True, False) for e in events if e["state"] == "done"]

    def items(group: list, cls: str) -> str:
        days: dict = {}
        for r in sorted(group, key=lambda r: (r[0], r[1] or "99", not r[3])):
            days.setdefault(r[0], []).append(r)
        out = ""
        for d, rs in days.items():
            far = today and abs((_day_of(d) - today).days) > 200
            when = ("about " if all(r[4] for r in rs) else "") + _date(d, "%a %-d %b %Y" if far else "%a %-d %b")
            out += (f'<li class="{cls}"><time datetime="{_escape_attr(d)}">{_txt(when)}</time><div>'
                    + "".join(f'<p{" class=" + chr(34) + "dp-told" + chr(34) if r[3] else ""}>'
                              + (f"<b>{_txt(r[1])}</b> " if r[1] else "") + f"{_txt(r[2])}</p>" for r in rs) + "</div></li>")
        return out

    if not (soon_rows or later_rows or told_rows or past or body.strip()):
        return ""
    written = str(latest.get("ts_sgt") or "")
    here = (f'<li class="dp-now"><time>{_txt(_date(written, "%a %-d %b"))}{f" {_txt(written[11:16])}" if len(written) > 15 else ""}</time>'
            f'<div><p>You are here: this briefing was written</p></div></li>') if written else ""

    def coming(days: int) -> str:
        """The text's own dates, the calendar's for the next ``days`` days, and the rest of the calendar in a closed list."""
        near = [r for r in soon_rows if today is None or (_day_of(r[0]) - today).days <= days]
        later = [r for r in soon_rows if r not in near] + later_rows
        out = f'<ol class="dp-tl">{items(near + told_rows, "dp-next")}</ol>' if near or told_rows else ""
        if later:
            ends = [_date(f(r[0] for r in later), "%-d %B") for f in (min, max)]
            out += (f'<details class="dp-more dp-later"><summary>{len(later)} more date{"s" if len(later) != 1 else ""} from our calendar, '
                    f'{_txt(" to ".join(dict.fromkeys(ends)))}</summary><ol class="dp-tl">{items(later, "dp-next")}</ol></details>')
        return out

    wide, phone = coming(_SOON), coming(_SOON_PHONE)
    ahead = wide if wide == phone else f'<div class="dp-wide">{wide}</div><div class="dp-tap">{phone}</div>'
    note = ('<p class="bf-prov">Larger lines are from the text; the others are the calendar’s. Hours are Singapore time; a line without '
            "one has only its local date. Dates far out are often estimates and may move.</p>")
    return _section("What happened, and what comes next",
                    f'<div class="dp-time"><div><ol class="dp-tl">{items(past, "dp-done")}{here}</ol>'
                    + (f'<h3 class="dp-h3">{_plain(title)}</h3>{_words(body)}' if body.strip() else "")
                    + f"</div><div>{ahead}{note if ahead else ''}</div></div>", anchor="week")


def _through_time(nums: dict) -> str:
    """The two lines of the watchlist through time: on a phone a heading with today's two figures, the plots behind a tap."""
    html = _breadth(nums)
    m = re.fullmatch(r'(<section [^>]*>)(<div class="bf-sh">.*?</div>)(.*)(</section>)', html, re.S)
    figures = re.findall(r'<p class="bf-br-h"><b>(.*?)</b><span>(.*?) · [^<]*</span>', html, re.S)
    if not (m and figures):
        return html
    now = "".join(f"<li>{title}: <b>{figure}</b></li>" for title, figure in figures)
    return m.group(1) + m.group(2) + f'<ul class="dp-now-two dp-tap">{now}</ul>' + _fold("Show them through time", m.group(3)) + m.group(4)


_JUMP = (("The day", "day"), ("Markets", "markets"), ("Stories", "today"), ("Names", "movers"), ("Dates", "week"))


def _jump(page: str) -> str:
    links = "".join(f'<a href="#sec-{a}">{_txt(label)}</a>' for label, a in _JUMP if f'id="sec-{a}"' in page)
    return f'<nav class="dp-jump" aria-label="Sections of the briefing">{links}</nav>' if links.count("<a ") > 2 else ""


def one_briefing_html(latest: dict, report_date: str | None = None, day_watchlist: dict | None = None,
                      history: dict | None = None, live: dict | None = None, live_note: str = "") -> str:
    """The page for a schema 3 record. ``day_watchlist`` is the watchlist of the report the text was written from,
    ``history`` the stored closes; ``live`` and ``live_note`` are the Markets block's (``markets_html``)."""
    text = (latest.get("sections") or {}).get("briefing") if isinstance(latest.get("sections"), dict) else ""
    text = str(text or "")
    nums = latest.get("numbers") if isinstance(latest.get("numbers"), dict) else {}
    drawn = latest.get("drawings") if isinstance(latest.get("drawings"), dict) else {}
    day = str(latest.get("data_date") or "")
    stale = bool(report_date and day and day < str(report_date))
    chips = (f'<span class="bf-chip bf-state" data-stale="1">Stale · older than the report on screen ({_txt(_date(str(report_date), "%-d %b"))})</span>'
             if stale else "")
    chips += '<span class="bf-chip">Revised</span>' if latest.get("revises") else ""
    written = str(latest.get("ts_sgt") or "")[11:16]
    chips += f'<span class="bf-chip">Written {_txt(written)} SGT</span>' if written else ""
    held = bool(nums.get("hold") or (nums.get("health") or {}).get("latch_active"))
    record = {k: v for k, v in latest.items() if k in ("data_date", "ts_sgt")}      # the drawers get no typed text

    asof, written_points, parts = split_text(text)
    opening, points = opening_of(written_points)
    body = {h.strip().lower(): (h, b) for h, b in parts}
    # A note in italics that closes the text (what was read in part) belongs with the notes, not with the last section.
    closing = ""
    if parts:
        last = parts[-1][0].strip().lower()
        h, b = body[last]
        if m := re.search(r"(?:^|\n)(\*[^*\n][^\n]*[^*\n]\*)\s*$", b):
            closing, body[last] = m.group(1), (h, b[:m.start()])

    def take(start: str | tuple) -> tuple:
        key = next((k for k in body if k.startswith(start)), None)
        return body.pop(key) if key else ("", "")

    big, matters, hope, named, markets, since, short = (take(s) for s in (
        "the big picture", "what matters", ("the hope", "the fear"), "names", "markets", "since the close", "also in the news"))
    # A text without "In one minute" opens with the big picture's own headline, not with the date a second time.
    if not opening and (m := re.match(r"\s*\*\*([^*\n]{10,130})\*\*[ \t]*(?:\n|$)", big[1])):
        opening, big = m.group(1), (big[0], big[1][m.end():])
    rows, rest = _named(named[1])
    stories, _ = _stories(matters[1])
    # The day's main news is the page's title, and the count of risers and fallers opens the summary as it was written: the
    # picture under the title and its caption already say how many rose (outside look, 26 Dec 2026).
    if stories and written_points:
        opening, points = stories[0][1], written_points
        if m := _SIZE.match(opening):
            opening = m.group(1) + opening[m.end():]
    moved = {**{r.get("key"): r for r in nums.get("also_moved") or [] if isinstance(r, dict)}, **(nums.get("names") or {}), **(nums.get("movers") or {})}
    usual = {k: _x(n.get("x_usual")) for k, n in moved.items() if isinstance(n, dict) and _num(n.get("x_usual")) is not None}
    note = f'<div class="dp-asof">{_blocks(asof)}</div>' if asof else ""
    picture = ("" if held else picture_html(day_watchlist, _said(rows, stories, day_watchlist), usual, note)) or note

    minute = _section("In one minute", f'<div class="tp ob dp-points">{_bullets(points)}</div>', "dp-minute") if points else ""
    figures = markets_html(nums, day[:10], history, live, live_note)
    said = _words(markets[1]) if figures else _section(markets[0], _words(markets[1]))
    side = f'<div class="dp-side">{figures}{said}</div>' if figures or said else ""
    first = f'<div class="dp-first{"" if side else " dp-alone"}">{minute}{side}{_section(big[0], _words(big[1]), "dp-big")}</div>'
    page = (first
            + (_what_matters(matters[0], matters[1], drawn.get("stories") or []) if matters[1].strip() else "")
            + (_hope(hope[0], hope[1]) if hope[1].strip() else "")
            + _names(named[0] or "Names", rows, rest, also_moved_html(
                [r for r in nums.get("also_moved") or [] if isinstance(r, dict)], [r[1] for r in rows]).replace(
                "Also moved, not looked up:", "Next by size against the usual day, not looked up:"))
            + "".join(_section(h, _words(b)) for h, b in body.values())
            + _time_line(since[0], since[1], latest, nums, drawn.get("line") or [], text)
            + _section(short[0], _words(short[1]), "dp-short")
            + _through_time(nums) + _health(record, nums)
            + (f'<div class="tp ob dp-closing">{_blocks(closing)}</div>' if closing else "")
            + f'<div class="bf-foot">{_txt(FOOT)}</div>')
    hero = _hero(day, chips, opening, picture, str((nums.get("health") or {}).get("last_us_session") or ""))
    return card_container(eyebrow="DAILY BRIEFING", headline="", lane="lede",
                          body_html=f'<div class="bf dp"{" data-stale=" + chr(34) + "1" + chr(34) if stale else ""}>{hero}{_jump(hero + page)}{page}</div>')
