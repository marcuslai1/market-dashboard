"""Briefing · Daily briefing card, record v2 (MarketReport spec 2026-09-28-briefing-card-v2).

A v2 record is typed items rather than five prose sections: Claude writes the words and
picks the names; ``scripts/briefing.py publish`` joins the numbers (tape, moves, × usual,
volume, the count of names above their 50-day average in each stored report, data health,
display names) from the morning reports into ``latest.numbers``. This module only lays
them out.

Reading order: masthead (date, what each number is as of, next timed events) → what
matters → after the data → markets → names that moved (grouped by the market whose session
the price is from) → the watchlist through time → week ahead → earnings → upcoming events
(dates only, to two months; the second month under a "less certain" label) → data notes →
sources. That is the markup's order and the order on a phone and a tablet. On a PC
the four "today" sections and the three "coming" sections sit in two columns
(``bf-cols``, layout review 2026-11-24) with the chart under both: in the markup the chart
sits between the two groups (2026-11-24), so below that width it follows names that moved.

Constraints, all upstream decisions:

1. **Information, not advice.** No directional call, no signal label; the log and publish
   steps refuse both. Nothing here adds a judgment.
2. **Colour is a claim.** Hues encode the kind of item (``data-kind``: macro teal, earnings
   violet, after-the-data brass, price data from the report indigo; rechecks and data
   notes stay ink); ``--stress`` marks a real data fault and nothing else. Since
   2026-11-24 (owner) a figure that is the percentage move of a price takes the
   Watchlist's up / down pair (``_dir``: ``bf-up`` / ``bf-down``): the direction of a
   move, never a verdict. It was one ink for every move until then, and a 10.55% fall
   looked like a 0.09% one. In Markets only the rows in ``_PRICE_TILES`` take it (three
   funds, oil, gold): the VIX, the 10-year yield and the two dollar rows stay ink, so a
   jump in the VIX is never green. The 5-day and 1-month figures, the chart and
   every sentence stay as they were.
3. **No rule lines.** The chart draws its scale (none, half, all of the list) and nothing
   that reads as a threshold to act on; +5 % / +20 % are gate rules.
4. **Searched ≠ not looked up.** "No reported cause found" and the publish-listed names
   nobody looked up render differently.
5. **Server-side only.** Everything is static HTML + ``.bf-`` CSS in assets/theme.css (no
   script), so it survives ``st.markdown(unsafe_allow_html=True)``.
"""
from __future__ import annotations

import datetime as _dt
import math
import re

from components.briefing.day_strip import day_strip_html
from components.briefing.sections import _txt
from components.earnings_chart import (
    block_html,
    eps_chart_html,
    eps_currency,
    quarter_series,
    revenue_chart_html,
    revenue_currency,
)
from components.watchlist.price_chart import adjusted_by_date, series_until
from lib.cards import card_container
from lib.formatters import _escape_attr
from lib.logos import logo_html

_MARKET_ORDER = ("US", "SGX", "KRX", "Europe")
_MARKET_LABEL = {"US": "US", "SGX": "Singapore", "KRX": "Korea", "Europe": "Europe"}
_KIND_LABEL = {"earnings": "Earnings", "after": "After the data", "move": "Biggest move",
               "macro": "Macro", "check": "Recheck", "data": "Data"}
_BENCH_LABEL = {"SOXX": "SOXX · semis", "US10Y": "US 10-year", "DXY": "Dollar · DXY",
                "USDSGD": "US$ vs S$ · USD/SGD", "WTI": "Oil · WTI", "Gold": "Gold"}
_MINUS = "−"
# Tiles whose headline is the LEVEL, with the day's change beside it (decimals shown). Owner 2026-11-20: the
# VIX at 28.44, up 70% in a month, was on the card as "+15.80%"; a change alone does not say whether the level
# is high. The 10-year yield has always shown its level (`level` / `bp`).
_LEVEL_TILES = {"VIX": 2, "USDSGD": 4}
# The Markets rows whose figure is coloured by direction: the price of something a reader can hold (three
# funds, oil, gold). Every other row stays ink, whatever its figure shows: a gauge (the VIX), a rate (the
# 10-year yield) and the two dollar rows (the index and USD/SGD), where a rise is not a gain. A list of the
# rows that ARE coloured, so a row added later is ink until someone puts it here (outside review of the
# build, 2026-11-24: a list of exceptions coloured the dollar index and would have coloured any new rate).
_PRICE_TILES = {"SPY", "QQQ", "SOXX", "WTI", "Gold"}
# Rows whose headline is the day's change and whose level a reader still needs: the tile's small line
# opens with it (unit, decimals). Until 2026-11-25 the markets note carried these ("the dollar index rose
# 0.5% to 104.32"); the note no longer repeats a tile, and a tile marked "Lowest since the 10 Aug report"
# then showed no level at all (outside review of the build). The three funds are left out: a fund's
# share price says nothing about the market it tracks.
_SUB_LEVEL = {"DXY": ("", 2), "WTI": ("$", 2), "Gold": ("$", 0)}
# The watchlist through time: fewer reports than this draw no chart (a line of two days says nothing).
#: "Also moved, not looked up" shows up to this many names open; a longer list is a closed
#: drawer whose line gives the count (owner 2026-11-24, on an outside review: twenty rows,
#: about 650px on a phone, on a day one event moved the list).
_ALSO_OPEN = 6
_BREADTH_MIN = 5
# A run of reports on one side of half the list is named in the chart's facts from this length.
_BREADTH_RUN = 5


# ── formatting ───────────────────────────────────────────────────────────────

def _num(x):
    # A NaN is not a figure: it printed "nan%" and compared false both ways.
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None


def _signed(v, nd: int = 2, unit: str = "%") -> str:
    v = _num(v)
    if v is None:
        return "—"
    sign = "+" if v > 0 else (_MINUS if v < 0 else "")
    return f"{sign}{abs(v):.{nd}f}{unit}"


def _dir(v) -> str:
    """The class for a price's percentage move: `` bf-up`` for a rise, `` bf-down`` for a
    fall, nothing for no figure or for a move that prints as 0.00 (a move of 0.004% is
    not a green figure)."""
    v = _num(v)
    v = round(v, 2) if v is not None else 0
    if not v:
        return ""
    return " bf-up" if v > 0 else " bf-down"


def _vol(n: dict) -> str:
    """The mover's volume ratio. On a market still trading when the report ran
    (SGX / KRX at 12:05 SGT, MarketReport 2026-10-10) it is against the usual
    volume at that time of day, so it reads "so far"."""
    v = f'{n["vol_ratio"]:.2f}×'
    return f"{v} usual so far" if n.get("vol_basis") == "same_time_of_day" else v

def _x(v) -> str:
    v = _num(v)
    return "" if v is None else f"{v:.1f}×"


def _date(iso: str, fmt: str = "%a %-d %b") -> str:
    try:
        d = _dt.date.fromisoformat(str(iso)[:10])
    except ValueError:
        return _txt(iso)
    return d.strftime(fmt.replace("%-d", str(d.day)))


def _hm(sgt: str) -> str:
    return str(sgt)[11:16]


def _outlet(src: dict) -> str:
    m = re.search(r"\(([^()]+)\)\s*$", str(src.get("title") or ""))
    if m:
        return m.group(1).replace(".com", "")
    host = re.sub(r"^https?://(www\.)?", "", str(src.get("url") or "")).split("/")[0]
    return host.split(".")[-2] if host.count(".") else host or "source"


def _chips(idx, sources: list) -> str:
    """An item's sources as one quiet line under its text: "Sources  AP 3 Dec · Yahoo 2 Dec",
    each outlet a link. They were boxed chips set in the last line of the paragraph (30 on
    the card of 4 Dec 2026, five after one item), which broke up the text and read as the
    last sentence's own (look pass 2026-12-04). Every source is still one tap away."""
    out = ""
    for i in idx or []:
        if not isinstance(i, int) or not 0 <= i < len(sources):
            continue
        s = sources[i] if isinstance(sources[i], dict) else {}
        url = str(s.get("url") or "")
        if not url.startswith(("https://", "http://")):
            continue
        date = f' <sup>{_txt(_date(s["date"], "%-d %b"))}</sup>' if s.get("date") else ""
        out += (f'<a class="bf-src" href="{_escape_attr(url)}" target="_blank" rel="noopener noreferrer">'
                f'{_txt(_outlet(s))}{date}</a>')
    if not out:
        return ""
    label = "Sources" if out.count("<a ") > 1 else "Source"
    return f'<span class="bf-srcl"><span class="bf-srcl-l">{label}</span>{out}</span>'


#: A first sentence up to this many characters is set as the paragraph's lead (about three
#: lines of a phone, two of a PC column).
_LEAD_MAX = 200


def _lead(text) -> str:
    """A paragraph with its first sentence marked (``bf-lead``, set in the brighter ink).
    Used for the Tonight paragraph only, which has no headline of its own. It was tried on
    the text under each What-matters headline and taken out the same day (outside review of
    the build, 2026-12-04): on that day's card one item's first sentence was a note on how
    the names are counted, set brighter than the news in the sentence after it, and
    another's was too long to mark, so the three items looked unlike each other. Those
    paragraphs are not written lead-first, and their headline already is the lead.
    Nothing is cut, moved or folded. A paragraph of one sentence carries no mark, and neither does one
    whose first sentence is longer than ``_LEAD_MAX`` characters: on the 4 Dec 2026 card one
    opened with a sentence of about 330, six bright lines of a PC column, which is not a lead."""
    parts = _sentences(text)
    if len(parts) < 2 or len(parts[0]) > _LEAD_MAX:
        return _txt(" ".join(parts))
    return f'<span class="bf-lead">{_txt(parts[0])}</span> {_txt(" ".join(parts[1:]))}'


#: The pinned strip of section links (phone and tablet): the label, and the section it jumps to.
#: Each label is a word of its section's own heading ("What matters", "Names that moved",
#: "Upcoming events"): "Today" stood beside the masthead's "Today" chip and "Later" is the
#: name of a block inside Upcoming events (outside review of the build).
_JUMP = (("Matters", "today"), ("Markets", "markets"), ("Movers", "movers"), ("Week", "week"),
         ("Earnings", "earnings"), ("Upcoming", "later"))


def _jump(body: str) -> str:
    """Links to the card's sections that are on it today, as one row that stays pinned at
    the top of the window while the card scrolls (the stylesheet shows it below 1220px,
    where the card is one column: 20 phone screens on 4 Dec 2026, with the coming dates
    starting almost ten screens down). Plain links to anchors, no script."""
    links = "".join(f'<a href="#sec-{a}">{_txt(label)}</a>' for label, a in _JUMP if f'id="sec-{a}"' in body)
    return f'<nav class="bf-jump" aria-label="Sections of the briefing">{links}</nav>' if links.count("<a ") > 2 else ""


#: Words that end in a full stop without ending a sentence ("3:30 p.m. Central", "Sec. 232",
#: "J.P. Morgan"): known abbreviations, and a single capital letter (an initial, "D.C.").
_NOT_AN_END = re.compile(r"\b(?:p\.m|a\.m|e\.g|i\.e|vs|approx|est|incl|Inc|Corp|Co|Ltd|St|No|Mr|Ms|Mrs|Dr|Sec|Fig"
                         r"|Sen|Rep|Gov|Pres|Prof|U\.S|U\.K|[A-Z])\.$")
#: A month cut short is not an end when a day number follows ("Dec. 9"); before a capital it
#: usually is one ("... shut Friday 9 Oct. Intel has not ...", the usual form in these notes).
_MONTH_DAY = re.compile(r"\b(?:Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.$")
_SENTENCE_END = re.compile(r"""[.!?]["'”’)\]]*\s+(?=[A-Z0-9“"'‘(\[])""")
#: A note of this many sentences or more is set as a list, one sentence a line.
_POINTS_FROM = 3
# A calendar row whose clock time is a stand-in (the usual release time, or the time it
# is due by): the briefing's writer says so in the row's text, by its instructions with
# the words "time not announced". Of the 186 "Next" items in the 66 briefings logged to
# 2026-11-23, 55 say it that way and 5 say "time not set" or "usual release time, not
# confirmed". The other 126 were searched for words such as "time", "usual", "expected"
# and "about": none of the 20 different rows found says its time is a stand-in.
# "time TBC", "time TBA", "time TBD" and "time not yet announced" are matched too; none is in the log.
_NO_TIME = re.compile(r"\btime[,:]?\s+(?:not\s+(?:yet\s+)?(?:announced|set|confirmed|given|known)|unannounced|tbc|tba|tbd)\b", re.IGNORECASE)


def _sentences(text) -> list:
    """``text`` cut into its sentences. A sentence ends at ``. `` / ``! `` / ``? `` before a
    capital, a digit, a quote or a bracket, unless the word before it is a known
    abbreviation or initial. It never loses or changes a word; a wrong cut costs a line
    break in the wrong place. Tried on the notes of the 66 briefings logged to 23 Nov 2026
    (tests/test_readable_text.py says what was counted)."""
    text = " ".join(str(text or "").split())     # one space for any run of spaces or line breaks
    parts, start = [], 0
    for m in _SENTENCE_END.finditer(text):
        head = text[start:m.end()].rstrip()
        if _NOT_AN_END.search(head) or (_MONTH_DAY.search(head) and text[m.end():m.end() + 1].isdigit()):
            continue
        parts.append(head)
        start = m.end()
    if text[start:].strip():
        parts.append(text[start:].strip())
    return parts


def _lines(text) -> list:
    """The writer's own points: the text's non-empty lines, when it has more than one.
    The briefing's writer is to be told to put each separate point of a markets note or
    a data note on a line of its own once this page is published (no briefing is
    written that way as of 2026-11-24); a point may be more than one sentence. One
    line, or a record written as one block, gives ``[]``. Blank lines between points
    are dropped. The lines are taken as points only when every one of them ends a
    sentence: a stray line break in the middle of a sentence gives ``[]``, and the note
    is cut by sentence like a note written as one block."""
    parts = [" ".join(ln.split()) for ln in str(text or "").splitlines() if ln.strip()]
    if len(parts) < 2 or not all(re.search(r"""[.!?]["'”’)\]]*$""", ln) for ln in parts):
        return []
    return parts


def _points(text, cls: str) -> str:
    """A writer's note: a paragraph when it is short, a list when it is long. The list is
    the writer's own lines when the note has them (``_lines``); a note written as one
    block is cut at its sentences. Set as one paragraph, a nine-sentence data note ran 14
    lines on a phone with nothing to hold the eye (owner 2026-11-24: "text dumps with no
    structuring"). The words are not changed, only where the lines break. ``cls`` is the
    class the paragraph has always had; the list keeps it."""
    parts = _lines(text)
    if not parts:
        parts = _sentences(text)
        if len(parts) < _POINTS_FROM:
            # The sentences joined again, not the text as it came: a line break in the
            # text would reach the page's HTML. One line break changes nothing there, but
            # a blank line splits the paragraph, and the half after it is set as a plain
            # <p> without this class (one test page, 2026-11-24, Streamlit 1.58; the
            # sections after it were unchanged in that test).
            return f'<p class="{cls}">{_txt(" ".join(parts))}</p>' if parts else ""
    return f'<ul class="{cls} bf-pts">' + "".join(f"<li>{_txt(x)}</li>" for x in parts) + "</ul>"


#: The Markets rows a line of the markets note can be about, by the names a record gives them, each
#: with the tile it belongs to: the nine the `/briefing` skill fixes (step 5, "What the card's notes
#: leave out", rule 1: a line "starts with the row's name and a colon"), "US crude" (used for oil in
#: a 24 Nov record written under that rule), the tiles' codes and a few plain variants. Each name is
#: read in lower case after ``_row_name`` tidies it ("The", "U.S.", "Nasdaq-100", a dash, a closing
#: "funds", a code in brackets). A lead not listed here ("RSI", "High-yield spread", "Singapore
#: inflation") is one of the note's other points, so a new row name the writer uses draws as an
#: other point, as the whole note did before.
_ROW_NAMES = {
    "s&p 500 fund": "SPY", "s&p 500": "SPY", "spy": "SPY",
    "nasdaq 100 fund": "QQQ", "nasdaq 100": "QQQ", "qqq": "QQQ",
    "chip fund": "SOXX", "soxx": "SOXX",
    "vix": "VIX",
    "10-year yield": "US10Y", "us 10-year yield": "US10Y", "10-year treasury yield": "US10Y",
    "us 10-year treasury yield": "US10Y", "us 10-year": "US10Y", "10-year": "US10Y", "us10y": "US10Y",
    "dollar index": "DXY", "us dollar index": "DXY", "us dollar": "DXY", "dxy": "DXY",
    "usd/sgd": "USDSGD", "usdsgd": "USDSGD",
    "oil": "WTI", "us crude": "WTI", "crude oil": "WTI", "crude": "WTI", "wti crude": "WTI", "wti": "WTI",
    "gold": "Gold",
}
#: The words before a point's first colon, followed by a space ("3:30 p.m." is not a lead). Long
#: enough for a lead that names every row.
_ROW_HEAD = re.compile(r"([^:]{1,160}):\s+(?=\S)")
#: Names in one lead: "Nasdaq 100 fund and Chip fund", "S&P 500 fund, Nasdaq 100 fund(,) and Chip
#: fund", "S&P 500 fund & Nasdaq 100 fund" (an "&" with a space each side: "S&P" has none).
_NAME_SPLIT = re.compile(r"\s*,\s*(?:(?:and|&)\s+)?|\s+and\s+|\s+&\s+", re.IGNORECASE)
#: A line that ends a sentence (its last mark, before any closing quote or bracket).
_ENDS = re.compile(r"""[.!?]["'”’)\]]*$""")
#: A line that opens with a short lead of its own ("RSI: ...", "High-yield spread: ...").
_LEAD = re.compile(r"[^:]{1,40}:\s+\S")


def _row_name(name: str, shared: bool = False) -> str:
    """One name of a lead, tidied for ``_ROW_NAMES``. A code in closing brackets is dropped only
    when it names the same row ("Dollar index (DXY)"), so "Oil (Brent)" or "10-year yield (Japan)"
    stays a name no row has; "funds" reads as "fund" only in a lead that names several rows
    ("Nasdaq 100 and chip funds"), so "Chip funds: investors pulled ..." is not the chip fund's row
    (outside review of the fixes, 2026-12-17)."""
    name = re.sub(r"[‐-―−]", "-", name.strip().lower())           # any dash is a hyphen
    name = re.sub(r"^the\s+", "", name)
    name = re.sub(r"\bu\.s\.(?=\s|$)", "us", name)                # "u.s. crude"
    name = name.replace("nasdaq-100", "nasdaq 100")
    if shared:
        name = re.sub(r"\bfunds$", "fund", name)
    m = re.match(r"(.+?)\s*\(([^()]+)\)$", name)
    if m and _ROW_NAMES.get(m.group(1)) and _ROW_NAMES.get(m.group(1)) == _ROW_NAMES.get(m.group(2).strip()):
        name = m.group(1)
    return name


def _row_lead(point: str):
    """``(lead, rest, rows)`` when ``point`` opens with the names of Markets rows and a colon,
    else ``None``. ``lead`` is the names as written, ``rest`` the text after the colon, ``rows``
    the set of tiles the lead names. Markdown bold is dropped first, as ``_txt`` drops it from
    everything it prints ("**Dollar index:** ...")."""
    point = point.replace("**", "")
    m = _ROW_HEAD.match(point)
    if not m:
        return None
    parts = _NAME_SPLIT.split(m.group(1))
    names = [_row_name(n, len(parts) > 1) for n in parts]
    if not names or not all(n in _ROW_NAMES for n in names):
        return None
    return m.group(1).strip(), point[m.end():], {_ROW_NAMES[n] for n in names}


def _ends_sentence(line: str) -> bool:
    """Whether ``line`` ends a sentence: a full stop that closes an abbreviation ("U.S.", "p.m.")
    does not (``_NOT_AN_END``)."""
    return bool(_ENDS.search(line)) and not _NOT_AN_END.search(re.sub(r"""["'”’)\]]+$""", "", line))


def _note_points(text) -> list:
    """The markets note's points: one a line, as the writer is told to set them, so a note of one
    line is one point however many sentences it has ("Dollar index: Reuters says ... It says ...").

    Two repairs, both for a slip of the writer's (none in the records logged to 17 Dec 2026):
    a line that opens with no lead of its own, after a line that ends no sentence, is the same
    sentence broken by a stray line break and is joined back to it; and a later sentence of any line
    that itself opens with a row's name and a colon starts a point of its own (two points left on
    one line). A line that misses its full stop stays a point when the next line opens with a lead.
    Reading such a note by its sentences instead (as ``_points`` does when a line ends no
    sentence) put the next line's reason, or the note's other points, inside the row line before
    it (two outside checks of the first build, 2026-12-17)."""
    lines: list = []
    for line in str(text or "").splitlines():
        line = " ".join(line.split())
        if not line:
            continue
        if lines and not _ends_sentence(lines[-1]) and not (_row_lead(line) or _LEAD.match(line)):
            lines[-1] += " " + line
        else:
            lines.append(line)
    out: list = []
    for line in lines:
        parts = _sentences(line) or [line]
        out.append(parts[0])
        for s in parts[1:]:
            if _row_lead(s):
                out.append(s)
            else:
                out[-1] += " " + s
    return out


def _tape_note(text) -> tuple:
    """The markets note as two pieces: the lines that say why a Markets row moved, and the rest.

    Owner, 2026-12-17, on the reason lines (MarketReport docs/evals/briefing-market-reasons-review.md,
    section 5): "I think the lines definitely makes sense, but its not highlighted in a way that i
    knew that was the reasoning line for me to read". They sat in one plain list with the note's
    other points (the RSI count, the high-yield spread, a release). A line that opens with a row's
    name and a colon (``_row_lead``) now goes in a box headed "Reported reasons", its lead in bold;
    a sentence that says no cause was reported is set like the movers' "No reported cause found"
    (``bf-rsn-none``). The other points follow the box as the list they were. The words and their
    order within each piece are the writer's.

    The heading is a fixed noun (outside review of the build, 2026-12-17): "Why it moved" was false
    over a line that found no cause, and on a phone its "it" sat under the last tile (gold on
    17 Dec) while the line below was about the dollar.

    A note with no such line (every record before 25 Nov 2026, when the skill fixed the form) is set
    by ``_points`` as before, and comes back as ``("", <that>)``; ``_tape`` keeps it where it was."""
    points = _note_points(text)
    leads = [_row_lead(p) for p in points]
    if not any(leads):
        return "", _points(text, "bf-cap")
    why, other = "", ""
    for p, lead in zip(points, leads, strict=True):
        if not lead:
            other += f"<li>{_txt(p)}</li>"
            continue
        names, rest, _tiles = lead
        why += f"<li><b>{_txt(names)}:</b> {_no_cause(rest)}</li>"
    return (f'<div class="bf-rsn"><b class="bf-rsn-h">Reported reasons</b><ul>{why}</ul></div>',
            f'<ul class="bf-cap bf-pts">{other}</ul>' if other else "")


#: A row line's first sentence that says, and only says, that no cause was reported or found: "no
#: reported cause found.", "no reported cause of its own found.", "No cause reported.", "no clear
#: reported reason found.", "no reported cause was found." A sentence that goes on to give a cause
#: ("no single cause stood out; Reuters cites ...") does not match (outside review of the fixes).
_NO_CAUSE = re.compile(r"no(?:\s+(?!(?:was|were|is|are)\b)[\w-]+){0,2}?\s+(?:cause|reason)s?(?:\s+of\s+its\s+own)?"
                       r"(?:\s+(?:was|were|has\s+been|have\s+been))?\s+(?:reported|found|cited|given)\.?$",
                       re.IGNORECASE)


def _no_cause(rest: str) -> str:
    """A row line's text, with its first sentence set as a "no reported cause" when it says so. Only
    that sentence: what follows it ("Reuters' report on Monday's rally says only that the index
    'plunged'.") is read at the line's own ink (outside review of the build: the whole line in grey
    italics was three lines of it on a phone)."""
    first, *more = _sentences(rest) or [rest]
    if not _NO_CAUSE.match(first):
        return _txt(rest)
    tail = f" {_txt(' '.join(more))}" if more else ""
    return f'<span class="bf-rsn-none">{_txt(first)}</span>{tail}'


def _sec(title: str, body: str, aside: str = "", cls: str = "", prov="", kind: str = "",
         prov_title: str = "", anchor: str = "") -> str:
    """One card section. ``kind`` tags a section that holds one kind of item (its heading
    marker takes that kind's hue); mixed sections leave it empty and stay ink. ``prov`` (the
    small source note under the section) is a sentence, or a list of ``(lead, text)`` rows
    when the note covers several kinds of row; the lead is the row's own first words, set
    bold. ``prov_title`` puts a note in rows inside a closed drawer of that name: a note
    that reads the same on every card is there for the reader who asks for it."""
    if not body:
        return ""
    aside_html = f'<span class="bf-aside">{_txt(aside)}</span>' if aside else ""
    if isinstance(prov, (list, tuple)) and not prov:
        prov_html = ""
    elif isinstance(prov, (list, tuple)):
        prov_html = '<ul class="bf-prov bf-prov-list">' + "".join(
            f'<li><b>{_txt(lead)}</b> {_txt(text)}</li>' for lead, text in prov) + "</ul>"
        if prov_title:
            prov_html = f'<details class="bf-about"><summary>{_txt(prov_title)}</summary>{prov_html}</details>'
    else:
        prov_html = f'<p class="bf-prov">{_txt(prov)}</p>' if prov else ""
    kind_attr = f' data-kind="{_escape_attr(kind)}"' if kind else ""
    if anchor:
        kind_attr += f' id="sec-{_escape_attr(anchor)}"'
    return (f'<section class="bf-sec {cls}"{kind_attr}><div class="bf-sh"><h3>{_txt(title)}</h3>{aside_html}</div>'
            f'{body}{prov_html}</section>')


# ── sections ─────────────────────────────────────────────────────────────────

def _masthead(latest: dict, state: str, when: str) -> str:
    date = _date(latest.get("data_date"), "%A %-d %B")
    rows = ""
    short = ""
    for a in latest.get("as_of") or []:
        if not isinstance(a, dict):
            continue
        note = f'<small>{_txt(a["note"])}</small>' if a.get("note") else ""
        rows += f'<div><dt>{_txt(a.get("label"))}</dt><dd>{_txt(a.get("when"))}{note}</dd></div>'
        # The folded line keeps every entry's label and its time as written; only the
        # note stays behind the tap. (A first version dropped a closing bracket such as
        # "(New York)"; it would have dropped "(preliminary)" just the same.)
        short += f'<span><b>{_txt(a.get("label"))}</b> {_txt(a.get("when")) or "—"}</span>'
    # Two copies of the same lines: the boxes as they always were, and a folded form
    # for a phone, where the four boxes pushed "What matters" off the first screen
    # (layout review 2026-11-24, P4). The stylesheet shows one of the two by window
    # width. A <details> cannot be opened by a stylesheet, hence the second copy.
    asof = (f'<dl class="bf-asof bf-asof-wide">{rows}</dl>'
            f'<details class="bf-asof-fold"><summary><i>As of</i>{short}</summary>'
            f'<dl class="bf-asof">{rows}</dl></details>') if rows else ""
    written = str(latest.get("ts_sgt") or "")[:16].replace("T", " ")
    upcoming = [c for c in latest.get("calendar") or []
                if isinstance(c, dict) and str(c.get("sgt", "")) > written.replace(" ", "T")][:3]
    # On a narrow card the stylesheet sets each item on one line, its time first and its
    # text cut with an ellipsis: three wrapped items were 201px on a phone and kept "What
    # matters" off the first screen. Nothing is lost, Week ahead prints the same rows in
    # full. A row whose time is a stand-in says so in its text ("time not announced",
    # the briefing skill's wording, at the end of the text), and the end is the part
    # the cut drops, so such a row is marked and its one-line form shows the day
    # without the clock.
    nxt = ""
    if upcoming:
        nxt = ('<div class="bf-next"><b>Next<small>SGT</small></b><div class="bf-next-list">'
               + "".join(f'<span data-kind="{_escape_attr(c.get("kind"))}"'
                         f'{" data-notime" if _NO_TIME.search(str(c.get("what") or "")) else ""}>'
                         f'<strong>{_txt(c.get("what"))}</strong> '
                         f'<time datetime="{_escape_attr(c["sgt"])}+08:00">{_txt(_date(c["sgt"], "%a"))} '
                         f'<span class="bf-next-hm">{_txt(_hm(c["sgt"]))}</span></time></span>' for c in upcoming)
               + '</div></div>')
    return (f'<section class="bf-sec bf-mast"><div class="bf-mast-top"><h2 class="bf-date">{_txt(date)}</h2>'
            f'<div class="bf-chips">{state}<span class="bf-chip">{_txt(when)}</span></div></div>'
            f'{asof}{nxt}</section>')


#: Where a top-block item's headline claim comes from (MarketReport spec 2026-12-16-briefing-news-sourcing.md,
#: R4; the writer's rules are its .claude/skills/briefing/sourcing.md). The word says where a claim comes from,
#: never whether it is true, so it takes no colour (colour is a claim); a `data` item, which rests on the day's
#: own figures, carries none. A record without `basis` (every briefing before the rule) draws as before.
_BASIS_LABEL = {"official": "Official", "reported": "Reported", "unconfirmed": "Unconfirmed"}
_BASIS_KEY = "Official, Reported and Unconfirmed say where a claim comes from, not whether it is true."


def _basis(it: dict) -> tuple:
    """(the word before the headline, the response line under an unconfirmed item), each "" when absent."""
    b = it.get("basis") if isinstance(it.get("basis"), dict) else {}
    tier = b.get("tier")
    label = _BASIS_LABEL.get(tier)
    if not label:
        return "", ""
    word = f'<span class="bf-basis" data-tier="{tier}">{label}</span>'
    resp = str(b.get("response") or "").strip() if tier == "unconfirmed" else ""
    return word, (f'<span class="bf-resp">Response: {_txt(resp)}</span>' if resp else "")


def _basis_key(any_word: bool) -> str:
    return f'<p class="bf-basis-key">{_BASIS_KEY}</p>' if any_word else ""


def _what_matters(latest: dict, sources: list) -> str:
    items, any_word = "", False
    for it in latest.get("what_matters") or []:
        if isinstance(it, str):
            it = {"head": it}
        if not isinstance(it, dict) or not it.get("head"):
            continue
        kind = it.get("kind") or ""
        tag = _KIND_LABEL.get(kind, "")
        note = f'<small>{_txt(it.get("tag_note"))}</small>' if it.get("tag_note") else ""
        det = it.get("detail") or ""
        chips = _chips(it.get("src"), sources)
        word, resp = _basis(it)
        any_word = any_word or bool(word)
        det_html = (f'<span class="bf-det">{_txt(det)} {resp}{chips}</span>' if det or chips or resp else "")
        items += (f'<li data-kind="{_escape_attr(kind)}"><span class="bf-tag">{_txt(tag)}{note}</span>'
                  f'<span class="bf-head">{word}{_txt(it["head"])}</span>{det_html}</li>')
    body = f'<ul class="bf-wm">{items}</ul>{_basis_key(any_word)}' if items else ""
    return _sec("What matters", body, anchor="today")


def _after(latest: dict, sources: list) -> str:
    rows, any_word = "", False
    for it in latest.get("after_data") or []:
        if not isinstance(it, dict) or not it.get("text"):
            continue
        word, resp = _basis(it)
        any_word = any_word or bool(word)
        lead = f'<b>{_txt(it["lead"])}</b> ' if it.get("lead") else ""
        rows += f'<li>{word}{lead}{_txt(it["text"])} {resp}{_chips(it.get("src"), sources)}</li>'
    if not rows:
        return ""
    return _sec("After the data", f'<div class="bf-box"><ul>{rows}</ul></div>{_basis_key(any_word)}',
                "since the US close",
                cls="bf-after", kind="after", prov="Not in the US prices below. Later sessions (SGX, KRX) may already include it.")


def _mark(m) -> str:
    """"Highest since the 31 Mar report": the level against this site's own stored reports (MarketReport
    `bench_extreme_facts`, 20 or more earlier reports). A fact about the level; it takes no colour."""
    if not isinstance(m, dict) or m.get("word") not in ("highest", "lowest"):
        return ""
    if m.get("since"):
        text = f'{m["word"]} since the {_date(m["since"], "%-d %b")} report'
    elif m.get("basis_from"):
        text = f'{m["word"]} in {m.get("reports")} reports, back to {_date(m["basis_from"], "%-d %b")}'
    else:
        text = f'{m["word"]} in the {m.get("reports")} reports before it'
    return f'<span class="bf-s bf-mark">{_txt(text[:1].upper() + text[1:])}</span>'


#: Markets tiles that get a small line, and the key of their history in ``load_price_history``.
#: Only where the stored history is the same price the tile states: on 2026-12-14 these five
#: matched on every stored report (188 to 197 each). For oil, gold and the dollar index the stored
#: price differs from the tile's on many reports (oil 45 of 199, 13 of the last 15; gold 40 and 10;
#: the dollar 25 and 5; 77.99 against 77.20 for oil that day: the tile uses the settled daily
#: price), so a line could end away from the tile's figure. USD/SGD matches but is stored to two
#: decimals from 30 Sep only, so its line would be steps. Those four get none.
_SPARK = {"SPY": "SPY", "QQQ": "QQQ", "SOXX": "SOXX", "VIX": "_VIX", "US10Y": "_TNX"}
_SPARK_N = 60          # reports, about three months
_SPARK_FLOOR = 0.02    # the line's height spans at least 2% of the level, so a quiet series stays flat


def _spark(rows, data_date: str, figure=None, index: bool = False) -> str:
    """A tile's small line: its last ``_SPARK_N`` stored prices up to the card's day, or ``""``
    when the history does not reach that day, holds fewer than ``_SPARK_N`` reports, or ends more
    than 0.5% away from the tile's own ``figure`` (a line must end where the tile does). A fund's
    share split (SOXX's, 6 Nov 2026) is taken out over the whole history first; an index
    (``index``: the VIX, the 10-year yield) cannot split and is drawn as stored."""
    pts = series_until(rows, data_date)
    if len(pts) < _SPARK_N or pts[-1]["date"] != data_date:
        return ""
    last = pts[-1]["price"]
    want = _num(figure)
    if want is None or not want or abs(last / want - 1) > 0.005:
        return ""
    if index:
        vals = [r["price"] for r in pts][-_SPARK_N:]
    else:
        adj = adjusted_by_date(rows)
        vals = [adj[r["date"]] for r in pts][-_SPARK_N:]
    lo, hi = min(vals), max(vals)
    span = max(hi - lo, abs(sum(vals) / len(vals)) * _SPARK_FLOOR) or 1.0
    mid = (hi + lo) / 2
    lo = mid - span / 2
    n = len(vals)
    line = " ".join(f"{i / (n - 1) * 100:.1f},{(1 - (v - lo) / span) * 26 + 2:.1f}" for i, v in enumerate(vals))
    return (f'<svg class="bf-spark" viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true">'
            f'<polyline points="{line}" vector-effect="non-scaling-stroke"/></svg>')


def _tape(latest: dict, nums: dict, sources: list | None = None, history: dict | None = None) -> str:
    tiles = ""
    data_date = str(latest.get("data_date") or "")[:10]
    drawn = 0
    for r in nums.get("tape") or []:
        name = r.get("name", "")
        price = _num(r.get("price"))
        moved = ""
        level = _num(r.get("level"))
        if level is not None:
            val = f'{level:.2f}%<small>{_signed(r.get("bp"), 0, "bp")}</small>'
        elif name in _LEVEL_TILES and price is not None:
            val = f'{price:.{_LEVEL_TILES[name]}f}<small>{_signed(r.get("chg_pct"))}</small>'
        else:
            val = _signed(r.get("chg_pct"))
            moved = _dir(r.get("chg_pct")) if name in _PRICE_TILES else ""
        # Each figure with its label is one unbreakable piece: on a phone five of nine
        # tiles broke "1mo" from its figure (outside review, 2026-11-24).
        unit, nd = _SUB_LEVEL.get(name, ("", 0))
        at = [f'at {unit}{price:,.{nd}f}'] if name in _SUB_LEVEL and price is not None else []
        parts = at + ([f'{_x(r.get("x_usual"))} usual'] if _num(r.get("x_usual")) is not None else []) + [
            f'5d {_signed(r.get("5d_pct"), 1)}'] + (
            [f'1mo {_signed(r.get("mo_pct"), 1)}'] if _num(r.get("mo_pct")) is not None else [])
        sub = " · ".join(f'<span class="bf-nw">{p}</span>' for p in parts)
        figure = level if level is not None else price
        spark = (_spark((history or {}).get(_SPARK[name]), data_date, figure, _SPARK[name].startswith("_"))
                 if name in _SPARK and data_date else "")
        drawn += bool(spark)
        tiles += (f'<div class="bf-tile"><span class="bf-n">{_txt(_BENCH_LABEL.get(name, name))}</span>'
                  f'<span class="bf-v{moved}">{val}</span><span class="bf-s">{sub}</span>'
                  f'{_mark(r.get("mark"))}{spark}</div>')
    if not tiles:
        return ""
    # The reason lines first, then the VIX note (also about one row), then the note's other points.
    # A note with no reason line keeps its place before the VIX note, as it was drawn until 2026-12-17.
    note, rest = _tape_note(latest.get("tape_note"))
    if not note:
        note, rest = rest, ""
    vix = latest.get("vix_note")
    if isinstance(vix, dict) and str(vix.get("text") or "").strip():
        # The writer's short note, only on a day a report says something about the VIX itself (its own
        # cause, a level it reached, a later session). Until 2026-11-25 it ran whenever the VIX or the
        # S&P 500 fund moved 2 x usual, opened with what the VIX is and repeated the tile.
        note += (f'<div class="bf-vix"><b>The VIX</b><p>{_txt(vix["text"])} '
                 f'{_chips(vix.get("src"), sources or [])}</p></div>')
    note += rest
    last = (nums.get("health") or {}).get("last_us_session")
    # "Markets", not "The tape" (owner 2026-09-29: trader shorthand a reader should not need).
    aside = "stocks, rates, dollar, oil, gold" + (f" · US close {_date(last)}" if last else "")
    # Only when a tile carries the marker, and with no start month: the rows' stored series differ in length
    # (USD/SGD joined in September 2026), and each marker already says how far back it looks.
    marked = any(isinstance(r.get("mark"), dict) for r in nums.get("tape") or [])
    prov = "Numbers: morning report" + (
        ". “Highest” / “lowest” compares the level with this site’s own earlier daily reports, not with all "
        "history." if marked else "") + (
        f"{'' if marked else '.'} The small line in a tile: its price or level over the last {_SPARK_N} morning "
        "reports. Oil, gold, the dollar index and USD/SGD never carry one (Terminology, “Briefing: Strip and "
        "Tile Lines”, says why)."
        if drawn else "")
    return _sec("Markets", f'<div class="bf-tape">{tiles}</div>{note}', aside, prov=prov, kind="price",
                anchor="markets")


def _why_key(text) -> str:
    """A reason as it is compared: spaces, the kind of quote mark and a closing full stop do
    not make two sentences differ. MarketReport's ``why_key`` reads it the same way (its
    ``log`` refuses a plural left on one row); keep the two alike."""
    text = " ".join(str(text or "").split())
    for curly, plain in (("\u2019", "'"), ("\u2018", "'"), ("\u201c", '"'), ("\u201d", '"')):
        text = text.replace(curly, plain)
    return text.rstrip(". ")


def _shared(items: list) -> list:
    """The rows of one market, with the names that carry the same reported reason set
    together: a list of lists, in the order each reason first appears. Two rows share a
    reason when both are ``found`` and their ``why`` reads the same (``_why_key``); the
    briefing's writer gives such names one sentence (owner 2026-11-24: on a day one event
    moved the list, five of seven rows said the same thing in different words).

    Rows with no reported cause never share: "No reported cause found." under a name that
    rose 12% and one that fell 8% would set the two together as if they had moved together
    (outside review of the build). A row with no text stands alone."""
    out, seen = [], {}
    for it in items:
        key = _why_key(it.get("why"))
        if key and it.get("why_state") == "found" and key in seen:
            seen[key].append(it)
            continue
        out.append([it])
        if key and it.get("why_state") == "found":
            seen[key] = out[-1]
    return out


def also_moved_html(also: list, shown: list) -> str:
    """The other names that moved, one row a name; ``shown`` are the names the card already prints above it."""
    if not also:
        return ""
    # One row a name (name, move, size against its usual day, volume). It was one
    # sentence of names joined by middots: fourteen of them ran 14 lines on a phone.
    # A size or a volume that is not a figure is left out: "usual" alone said nothing.
    # Two listings of one company read as one name ("SK Hynix" in Korea and its US listing):
    # a name the card shows more than once carries its ticker here.
    shown = shown + [str(a.get("name") or "") for a in also]

    def also_name(a: dict) -> str:
        name = str(a.get("name") or a.get("key") or "")
        tick = str(a.get("key") or "").split("_")[0]
        twice = name and shown.count(name) > 1 and tick and tick != name
        return logo_html(a.get("key"), name) + _txt(name) + (f' <small>{_txt(tick)}</small>' if twice else "")

    also_rows = "".join(
        f'<li><span class="bf-also-n">{also_name(a)}</span>'
        f'<span class="bf-also-m{_dir(a.get("chg_pct"))}">{_signed(a.get("chg_pct"))}</span>'
        f'<span class="bf-also-x">' + " · ".join(
            ([f'{_x(a.get("x_usual"))} usual'] if _num(a.get("x_usual")) is not None else [])
            + ([f'vol {_vol(a)}'] if _num(a.get("vol_ratio")) is not None else [])) + '</span></li>'
        for a in also)
    if len(also) > _ALSO_OPEN:
        return (f'<details class="bf-also"><summary><b>Also moved, not looked up:</b> {len(also)} names'
                f'</summary><ul>{also_rows}</ul></details>')
    return f'<div class="bf-also"><b>Also moved, not looked up:</b><ul>{also_rows}</ul></div>'


def _movers(latest: dict, nums: dict, sources: list, watchlist: dict | None = None) -> str:
    # Every name's day move on one scale, above the few the table names (day_strip.py).
    strip = day_strip_html(watchlist) if watchlist else ""
    mv = nums.get("movers") or {}
    groups: dict = {}
    for it in latest.get("movers") or []:
        if isinstance(it, dict) and it.get("key"):
            groups.setdefault((mv.get(it["key"]) or {}).get("market", "US"), []).append(it)
    last = (nums.get("health") or {}).get("last_us_session")
    notes = latest.get("group_notes") if isinstance(latest.get("group_notes"), dict) else {}
    rows = ""
    for market in sorted(groups, key=lambda m: _MARKET_ORDER.index(m) if m in _MARKET_ORDER else 99):
        label = _MARKET_LABEL.get(market, market)
        if market == "US" and last:
            label += f" · {_date(last)} close"
        note = f'<small>{_txt(notes[market])}</small>' if notes.get(market) else ""
        rows += f'<tr class="bf-grp"><th colspan="3" scope="colgroup">{_txt(label)}{note}</th></tr>'
        for items in _shared(groups[market]):
            none = items[0].get("why_state") == "none_found"
            src = [i for it in items for i in (it.get("src") or [])]
            src = [i for n, i in enumerate(src) if i not in src[:n]]
            # The inner block carries the line cap: `max-width` does not bind on a table cell,
            # and at 768 to 1024px a reason ran about 86 characters a line.
            inner = f'<div class="bf-why-in">{_txt(items[0].get("why"))} {_chips(src, sources)}</div>'
            cls = f'bf-why{" bf-none" if none else ""}'
            for pos, it in enumerate(items):
                n = mv.get(it["key"]) or {}
                size = _txt(it["size_note"]) if it.get("size_note") else (
                    f'{_x(n.get("x_usual"))} usual' if _num(n.get("x_usual")) is not None else "")
                vol = f'vol {_vol(n)}' if _num(n.get("vol_ratio")) is not None else ""
                cells = (f'<td class="bf-nm"><b>{logo_html(it["key"], n.get("name"))}{_txt(n.get("name") or it["key"])}</b>'
                         f'<span>{_txt(it["key"].split("_")[0])}</span></td>'
                         f'<td class="bf-mv{_dir(n.get("chg_pct"))}">{_signed(n.get("chg_pct"))}'
                         # joined, not run together: with no size the line began " · vol"
                         f'<small>{" · ".join(x for x in (size, vol) if x)}</small></td>')
                if len(items) == 1:
                    rows += f'<tr>{cells}<td class="{cls}">{inner}</td></tr>'
                    continue
                # Several names, one reason. On a wide card the reason is one cell beside all of
                # them; on a narrow card a row is a name over its reason, so the reason is a row
                # of its own under the last name. The markup carries both and the stylesheet
                # shows one, as the "As of" boxes do.
                place = " bf-sh-first" if pos == 0 else " bf-sh-last" if pos == len(items) - 1 else ""
                span = f'<td class="{cls} bf-why-span" rowspan="{len(items)}">{inner}</td>' if pos == 0 else ""
                rows += f'<tr class="bf-sh-row{place}">{cells}{span}</tr>'
            if len(items) > 1:
                rows += f'<tr class="bf-sh-why"><td class="{cls}" colspan="3">{inner}</td></tr>'
    if not rows and not strip:
        return ""
    table = strip + (f'<table class="bf-movers"><thead><tr><th scope="col">Name</th><th scope="col">Move</th>'
                     f'<th scope="col">Why</th></tr></thead><tbody>{rows}</tbody></table>' if rows else "")
    also = [a for a in nums.get("also_moved") or [] if isinstance(a, dict)]
    table += also_moved_html(also, [str((mv.get(it["key"]) or {}).get("name") or "") for g in groups.values() for it in g])
    aside = ("table grouped by when the price was taken" if strip else "grouped by when the price was taken") if rows else ""
    return _sec("Names that moved", table, aside, kind="price", anchor="movers",
                # "Moves of 2x or more are always looked up" stood here until 2026-11-25, under fifteen
                # names at 2.2x to 4.0x that nobody had looked up (outside review of the build).
                prov=("× usual = the move divided by the name's typical daily swing (one standard deviation "
                      "over recent reports). The largest moves are looked up, a few each day; other names "
                      "that moved 2× usual or more, or 5% or more, are listed without a reason. Prices: "
                      "morning report.") if rows or also else "Prices: morning report.")


def _week(latest: dict) -> str:
    cal = [c for c in latest.get("calendar") or [] if isinstance(c, dict) and c.get("sgt")]
    today = str(latest.get("ts_sgt") or latest.get("data_date") or "")[:10]
    days: dict = {}
    for c in sorted(cal, key=lambda c: c["sgt"]):
        days.setdefault(c["sgt"][:10], []).append(c)
    cols = ""
    if latest.get("tonight") or today in days:
        evs = "".join(_event(c) for c in days.pop(today, []))
        quiet = f'<div class="bf-quiet">{_lead(latest["tonight"])}</div>' if latest.get("tonight") else ""
        cols += (f'<div class="bf-day bf-today"><div class="bf-dh">Tonight<b>{_txt(_date(today))}</b></div>'
                 f'{quiet}{evs}</div>')
    for day, evs in days.items():
        cols += (f'<div class="bf-day"><div class="bf-dh">{_txt(_date(day, "%a"))}'
                 f'<b>{_txt(_date(day, "%-d %b"))}</b></div>{"".join(_event(c) for c in evs)}</div>')
    # The key names what each kind holds on the card, not what the kind was first made for
    # (owner 2026-12-03: "make it clearer whats an event and whats a news"). On that day's
    # card 15 of 23 rows were kind "event" and 4 of them named a conference or a keynote;
    # the rest were a Senate hearing and company, court and filing dates. Three of the 7
    # "macro" rows were policy dates (a tariff's start, a comment deadline, the Fed's rate
    # decision), not data releases. It sits above the rows it explains since 2026-12-04
    # (it was under the last of them, up to four phone screens below the first coloured mark).
    key = ('<div class="bf-key"><span data-kind="macro">Economy &amp; policy</span>'
           '<span data-kind="earnings">Earnings</span>'
           '<span data-kind="event">Company &amp; other dates</span></div>')
    body = f'{key}<div class="bf-wk">{cols}</div>' if cols else ""
    rchk = [r for r in latest.get("rechecks") or [] if isinstance(r, dict) and r.get("items")]
    if rchk:
        n = sum(len(r["items"]) for r in rchk)
        li = "".join(
            f'<li><time datetime="{_escape_attr(r.get("date"))}">{_txt(_date(r.get("date")))}</time><span>'
            + "".join(f'<span class="bf-rq"><b>{_txt(i.get("name"))}</b> {_txt(i.get("q"))}</span>'
                      for i in r["items"] if isinstance(i, dict))
            + '</span></li>' for r in rchk)
        body += (f'<details class="bf-rchk"><summary><b>Catalyst rechecks due:</b> {n} item{"s" if n != 1 else ""} '
                 f'across {len(rchk)} date{"s" if len(rchk) != 1 else ""}</summary><ul>{li}</ul></details>')
    if body and not cols:
        body = key + body
    return _sec("Week ahead", body, "all times SGT", cls="bf-cal", anchor="week",
                prov="Calendar: morning report · Rechecks: catalysts.json")


def _event(c: dict) -> str:
    hi = " bf-hi" if c.get("impact") == "high" else ""
    # A row whose text says its time is not announced carries a stand-in clock in the data
    # (the usual release time, or the hour it is due by). "Next" has shown a dash for such a
    # row on a phone since 2026-11-24 while this block printed "00:00", "05:00" or "23:00"
    # beside the words "time not announced" (outside review, 2026-12-04). The row keeps its
    # place in the day's order; only the clock is not printed.
    if _NO_TIME.search(str(c.get("what") or "")):
        when = f'<time datetime="{_escape_attr(c["sgt"][:10])}" aria-label="time not announced">—</time>'
        hi += " bf-notime"
    else:
        when = f'<time datetime="{_escape_attr(c["sgt"])}+08:00">{_txt(_hm(c["sgt"]))}</time>'
    return (f'<div class="bf-ev{hi}" data-kind="{_escape_attr(c.get("kind"))}">'
            f'{when}<span>{_txt(c.get("what"))}</span></div>')


def _range_bar(fig: dict, label: str, unit: str, nd: int) -> str:
    vals = [_num(fig.get(k)) for k in ("consensus", "guide_low", "guide_high", "range_low", "range_high")]
    vals = [v for v in vals if v is not None]
    cons = _num(fig.get("consensus"))
    if cons is None or len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.06 or 1
    lo, hi = lo - pad, hi + pad

    def pos(v):
        return f"{(v - lo) / (hi - lo) * 100:.2f}%"

    def lab(v, text: str, row: str) -> str:
        # One label per row (consensus above, range ends below, guide under those), so
        # labels never collide; one near an edge anchors inward instead of centring
        # (~1.4 % of a phone-width bar per character, half of it each side).
        p = (v - lo) / (hi - lo) * 100
        half = len(text) * 0.7
        align = "" if p < half else " bf-r" if p > 100 - half else " bf-c"
        return f'<span class="bf-lab {row}{align}" style="left:{p:.2f}%">{_txt(text)}</span>'

    parts = '<span class="bf-axis"></span>'
    labels = ""
    rl, rh = _num(fig.get("range_low")), _num(fig.get("range_high"))
    if rl is not None and rh is not None:
        parts += f'<span class="bf-range" style="left:{pos(rl)};width:{(rh - rl) / (hi - lo) * 100:.2f}%"></span>'
        labels += (f'<span class="bf-lab bf-bot" style="left:{pos(rl)}">{rl:.{nd}f}</span>'
                   f'<span class="bf-lab bf-bot bf-r" style="left:{pos(rh)}">{rh:.{nd}f}</span>')
    gl, gh = _num(fig.get("guide_low")), _num(fig.get("guide_high"))
    if gl is not None and gh is not None:
        parts += f'<span class="bf-guide" style="left:{pos(gl)};width:{(gh - gl) / (hi - lo) * 100:.2f}%"></span>'
        labels += lab((gl + gh) / 2, f"company {gl:.{nd}f}–{gh:.{nd}f}", "bf-gd")
    parts += f'<span class="bf-cons" style="left:{pos(cons)}"></span>'
    labels += lab(cons, f"analysts {cons:.{nd}f}", "bf-top")    # whose number, not "expected" (reads as ours)
    aria = f"{label}: analysts expect {cons}" + (f", company forecast {gl} to {gh}" if gl is not None else "") + (
        f", analyst estimates {rl} to {rh}" if rl is not None else "")
    return (f'<div class="bf-rng"><div class="bf-rlab"><b>{_txt(label)}</b>, {_txt(unit)}</div>'
            f'<div class="bf-rbar" role="img" aria-label="{_escape_attr(aria)}">{parts}{labels}</div></div>')


def _figures(rev: dict) -> str:
    # Plain labels, not analyst shorthand (owner 2026-09-29, after "the tape"): "consensus" →
    # what analysts expect, "guide" → the company's own forecast, "range" → lowest to highest.
    cells = []
    if _num(rev.get("consensus")) is not None:
        an = f'<small>average of {rev["analysts"]}</small>' if rev.get("analysts") else ""
        cells.append(("Analysts expect", f'~${rev["consensus"]:.1f}B{an}'))
    gl, gh = _num(rev.get("guide_low")), _num(rev.get("guide_high"))
    if gl is not None and gh is not None:
        cells.append(("Company forecast", f'${(gl + gh) / 2:.1f}B ± {(gh - gl) / 2:.1f}<small>its own guidance</small>'))
    rl, rh = _num(rev.get("range_low")), _num(rev.get("range_high"))
    if rl is not None and rh is not None:
        cells.append(("Analyst estimates", f'${rl:.1f}–{rh:.1f}B<small>lowest to highest</small>'))
    if not cells:
        return ""
    return '<dl class="bf-nums">' + "".join(f'<div><dt>{_txt(k)}</dt><dd>{v}</dd></div>' for k, v in cells) + "</dl>"


def _b(fig: dict, *keys) -> tuple | None:
    """(low, high) in full units from a record figure given in billions, or None."""
    vals = [_num(fig.get(k)) for k in keys]
    return None if None in vals else tuple(v * 1e9 for v in vals)


def _detail_charts(key: str, rev: dict, eps: dict, earnings: dict) -> str:
    """Revenue + EPS charts for a written-up name; "" when the history is not on file.
    The coming bar uses the briefing's own consensus so the chart and the figures above agree."""
    s = quarter_series(earnings.get(key) or [])
    if s.get("coming") and _num(rev.get("consensus")) is not None and revenue_currency(key) == "US$":
        s["coming"] = dict(s["coming"], rev_est=rev["consensus"] * 1e9)
    company = _b(rev, "guide_low", "guide_high") if revenue_currency(key) == "US$" else None
    whisker = _b(rev, "range_low", "range_high") if revenue_currency(key) == "US$" else None
    eps_co = (_num(eps.get("guide_low")), _num(eps.get("guide_high")))
    rev_chart = revenue_chart_html(s, revenue_currency(key), company=company, whisker=whisker)
    eps_chart = eps_chart_html(s, eps_currency(key), company=eps_co if None not in eps_co else None)
    if rev_chart and eps_chart:
        # Revenue open, earnings per share behind a tap: the two charts with their small
        # tables made one company's card about 1,200px on a phone (look pass 2026-12-04).
        return (block_html(rev_chart, company=bool(company))
                + '<details class="bf-more"><summary>Earnings per share by quarter</summary>'
                # no second key: the one over the revenue chart is a few lines above it
                + f'<div class="ec-block">{eps_chart}</div></details>')
    return block_html(rev_chart + eps_chart, company=bool(company))


def _week_grid(latest: dict, nums: dict, earnings: dict, skip: set) -> str:
    """Small revenue charts for every name reporting in the next 7 days (not already written up)."""
    try:
        start = _dt.date.fromisoformat(str(latest.get("data_date"))[:10])
    except ValueError:
        return ""
    names = nums.get("names") or {}
    rows = []
    for key, recs in earnings.items():
        if key in skip:
            continue
        # A quarter not yet reported has NaN for its actual in the loaded earnings file (None in a
        # hand-built record). `_num` reads both as "no figure", which is what this needs: testing
        # for None alone would find no coming quarter on the live site.
        nxt = next((r for r in recs if _num(r.get("eps_actual")) is None and r.get("announce_date")
                    and (_num(r.get("revenue_estimate")) is not None or _num(r.get("eps_estimate")) is not None)), None)
        if not nxt:
            continue
        try:
            when = _dt.date.fromisoformat(str(nxt["announce_date"])[:10])
        except ValueError:
            continue
        if 0 <= (when - start).days <= 7:
            rows.append((when, key))
    cells = ""
    for when, key in sorted(rows):
        chart = revenue_chart_html(quarter_series(earnings[key]), revenue_currency(key), mini=True)
        cells += (f'<div class="bf-eg"><div class="bf-eg-h"><b>{logo_html(key, names.get(key))}{_txt(names.get(key, key))}</b>'
                  f'<time datetime="{when.isoformat()}">{_txt(_date(when.isoformat()))}</time></div>'
                  f'{chart or "<p class=ec-note>Not enough reported quarters on file.</p>"}</div>')
    if not cells:
        return ""
    return ('<p class="bf-eg-t">Reporting in the next 7 days · revenue by quarter, own currency · '
            'full charts on the Watchlist tab</p><div class="bf-egrid">' + cells + '</div>')


def _earnings(latest: dict, nums: dict, sources: list, earnings: dict | None = None) -> str:
    earnings = earnings or {}
    earn = latest.get("earnings") if isinstance(latest.get("earnings"), dict) else {}
    names = nums.get("names") or {}
    body = ""
    written = set()
    for e in earn.get("coming") or []:
        if not isinstance(e, dict) or not e.get("key"):
            continue
        rev = e.get("revenue") if isinstance(e.get("revenue"), dict) else {}
        eps = e.get("eps") if isinstance(e.get("eps"), dict) else {}
        sgt = str(e.get("when_sgt") or "")
        period = f'<span>{_txt(e["key"])} · {_txt(e.get("period"))}</span>' if e.get("period") else ""
        when_note = f'<small>{_txt(e["when_note"])}</small>' if e.get("when_note") else ""
        facts = f'<p class="bf-facts">{_txt(e["facts"])} {_chips(e.get("src"), sources)}</p>' if e.get("facts") else ""
        written.add(e["key"])
        charts = _detail_charts(e["key"], rev, eps, earnings)
        bars = charts or (_range_bar(rev, "Revenue", "US$ billions", 1)
                          + _range_bar(eps, "Earnings per share", "US$", 2))
        body += (f'<div class="bf-ec"><div class="bf-ec-top"><div class="bf-ec-name">'
                 f'{logo_html(e["key"], names.get(e["key"]))}{_txt(names.get(e["key"], e["key"]))}{period}</div>'
                 f'<div class="bf-ec-when"><b><time datetime="{_escape_attr(sgt)}+08:00">'
                 f'{_txt(_date(sgt))} · {_txt(_hm(sgt))} SGT</time></b>{when_note}</div></div>'
                 f'{_figures(rev)}{bars}{facts}</div>')
    body += _week_grid(latest, nums, earnings, written)
    out = [e for e in earn.get("out") or [] if isinstance(e, dict) and e.get("text")]
    if out:
        body += '<ul class="bf-out">' + "".join(
            f'<li><b>{logo_html(e.get("key"), names.get(e.get("key")))}{_txt(names.get(e.get("key"), e.get("key")))}</b> {_txt(e["text"])} '
            f'{_chips(e.get("src"), sources)}</li>' for e in out) + "</ul>"
    elif body:
        body += '<p class="bf-cap">Reported since the last run: none.</p>'
    if not body and not earn.get("note"):
        return ""
    return _sec("Earnings", body or '<p class="bf-cap">None reported and none due.</p>', "next 14 days",
                prov=earn.get("note") or "", kind="earnings", anchor="earnings")


def _far_item(r: dict) -> str:
    """One further-out row: a conference carries its last day, a read-across print
    (a company off the watchlist) says it is not held and which names it moves."""
    extra = ""
    if r.get("end_date"):
        extra = f'<small>to {_txt(_date(r["end_date"]))}</small>'
    elif isinstance(r.get("read_across"), list):
        moves = ", ".join(str(m) for m in r["read_across"][:4])
        extra = f'<small>not held{" · moves " + _txt(moves) if moves else ""}</small>'
    # A hand-pinned row (2026-11-23) carries its whole text: "Samsung preliminary results", not "... earnings".
    suffix = " earnings" if r.get("kind") == "earnings" and not r.get("pinned") else ""
    return f'<b data-kind="{_escape_attr(r.get("kind"))}">{_txt(r["what"])}{suffix}{extra}</b>'


def _far_list(rows: list) -> str:
    days: dict = {}
    for r in rows:
        days.setdefault(str(r["date"])[:10], []).append(r)
    return '<ul class="bf-far">' + "".join(
        f'<li><time datetime="{_escape_attr(d)}">{_txt(_date(d))}</time><span>'
        + "".join(_far_item(r) for r in evs)
        + '</span></li>' for d, evs in sorted(days.items())) + "</ul>"


def _further(nums: dict) -> str:
    """Dated events past the week-ahead and 14-day earnings windows, out to two months (owner
    2026-09-29; 60 days = the earnings feed's reach). publish joins them from the data into
    ``numbers.further_out``; dates only. The second month (``later``) shows open under a
    "less certain" label (owner 09-29: visible at once, not a fold): more of its earnings dates
    are the feed's estimates. Its earnings rows take a dashed edge — a line style, not a hue.
    Headed "Upcoming events" since 2026-09-30 (owner: "Further out" named the distance, not what
    is in it); the data key stays ``further_out``."""
    rows = [r for r in nums.get("further_out") or [] if isinstance(r, dict) and r.get("date") and r.get("what")]
    if not rows:
        return ""
    soon = [r for r in rows if not r.get("later")]
    later = [r for r in rows if r.get("later")]
    body = _far_list(soon) if soon else ""
    if later:
        # Two forms of the same rows, and the stylesheet shows one (a <details> cannot be
        # opened by a stylesheet; the "As of" boxes do the same). Where the card is one
        # column (below 1220px) the second month is a closed drawer whose line says how
        # many dates it holds and their span: on the 4 Dec 2026 card it was the last
        # 1,100px of a 17,000px phone page. In the two-column card it stays open under its
        # "less certain" label, as the owner asked on 2026-09-29: closed there, the
        # right-hand column ended 670px above the left one at a 1440px window.
        days = sorted(str(r["date"])[:10] for r in later)
        span = _date(days[0], "%-d %b") + (f' to {_date(days[-1], "%-d %b")}' if days[-1] != days[0] else "")
        note = 'Earnings dates this far out are often estimates and may move. A policy date can be moved or renewed.'
        rows_html = _far_list(later)
        body += (f'<div class="bf-later bf-later-wide"><p class="bf-later-h"><b>Later · 31–60 days · less certain</b> '
                 f'{note}</p>{rows_html}</div>'
                 f'<details class="bf-later bf-later-fold"><summary><b>Later · 31–60 days · less certain</b> '
                 f'<span class="bf-nw">{len(later)} date{"s" if len(later) != 1 else ""}, {_txt(span)}</span></summary>'
                 f'<p class="bf-later-h">{note}</p>{rows_html}</details>')
    # The aside says the one thing the closed note holds that changes how a row is read:
    # the blocks above are in Singapore time and these dates are not (outside review of the
    # build, 2026-11-25: with the note closed nothing said so).
    return _sec("Upcoming events", body, "to two months · dates only, not converted to SGT", cls="bf-cal",
                anchor="later",
                # The same words as before 2026-11-24, one row for each kind of date instead of
                # one 700-character paragraph; the leads are the note's own. In a closed drawer
                # since the same day (owner, on an outside review: five rows that read the same
                # on every card). Not moved to Terminology: the rows above use the note's terms.
                prov_title="About these dates",
                prov=[("Earnings dates", "past 14 days are the exchange's local date. Most come from Yahoo "
                                         "Finance's calendar: “estimated date” marks one Yahoo itself calls an "
                                         "estimate, and an unmarked one can still move. “date confirmed” marks a "
                                         "date the project took from the company's own announcement."),
                      ("Macro:", "high-impact releases only, dated in New York time, so a Singapore-morning "
                                 "release (MAS) shows the day before."),
                      ("Policy dates", "(a tariff taking effect, a deadline) and company releases the calendar "
                                       "feed does not carry: entered by hand from the official notice, in that "
                                       "authority's own date."),
                      ("Conferences:", "the pipeline's tech-events list."),
                      ("Not held:", "results from a company off the watchlist that move names on it (looked up "
                                    "21 days ahead).")])


def _panel(rows: list, pts: list, title: str, now: str, lines: list, aria: str, zero=None) -> str:
    """One of the chart's two panels: its heading with the latest figure, the plot with its
    scale words, and the latest point marked. ``pts`` are (x, y) in the plot's 0-1000 by
    0-100 box, None for a report with no figure; ``lines`` are (y, word) for the scale."""
    last = rows[-1]
    head = (f'<p class="bf-br-h"><b>{_txt(title)}</b><span>{now} · '
            f'{_txt(_date(last["date"], "%-d %b"))}</span></p>')
    grid = "".join(
        f'<line class="bf-br-grid{" bf-br-zero" if y == zero else ""}" x1="0" x2="1000" y1="{y:.1f}" '
        f'y2="{y:.1f}" vector-effect="non-scaling-stroke"/>' for y, _ in lines)
    runs = [[]]
    for p in pts:                                  # a report with no figure breaks the line
        if p is None:
            if runs[-1]:
                runs.append([])
        else:
            runs[-1].append(f"{p[0]:.1f},{p[1]:.1f}")
    marks = "".join(f'<polyline class="bf-br-line" points="{" ".join(run)}" vector-effect="non-scaling-stroke"/>'
                    for run in runs if len(run) > 1)
    dot = (f'<i class="bf-br-dot" style="left:{pts[-1][0] / 10:.2f}%;top:{pts[-1][1]:.1f}%"></i>'
           if pts[-1] is not None else "")
    words = "".join(f'<span class="bf-br-y" style="top:{y:.1f}%">{t}</span>' for y, t in lines)
    return (f'{head}<div class="bf-br-plot" role="img" aria-label="{_escape_attr(aria)}">'
            f'<svg viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">{grid}{marks}</svg>'
            f'{words}{dot}</div>')


def _breadth(nums: dict) -> str:
    """The watchlist through time: for every stored report, how many of the list's names sit
    above their 50-day average, and how far the middle name is from its own (MarketReport
    ``breadth_series``, joined at publish). Two small panels over one row of months. The
    upper one is the share of the list, because the list grew over these reports; the
    lower one is a percentage on its own scale, so the two heights do not compare and
    nothing says they do.

    It replaces "Chart facts" (owner 2026-11-24: that chart "doesnt really tell me much of
    anything"), which showed five or so names the writer picked, each with its distance from
    its 50-day average and its RSI: over twelve report dates nearly the same names with nearly
    the same note, and the two ends of two Watchlist columns. This one shows where today
    stands in the months before it, which no other part of the site does.

    The first build drew the names with an RSI under 30 in the lower panel. An outside
    review: that count was zero in about four reports of five, and the count above the
    average barely moved on a day the list rose 10% to 30% (0 of 34 to 1 of 34), while the
    middle name's distance went from -26.6% to -18.6%.

    Figures, never a reading: no "oversold", no line a reader could take for a rule (the
    lower panel's one marked line is the average itself), and one ink for both panels (the
    hue of price data from the report)."""
    rows = []
    for r in nums.get("breadth") or []:
        if not isinstance(r, dict):
            continue
        n, above, mid = _num(r.get("n")), _num(r.get("above")), _num(r.get("mid"))
        try:
            _dt.date.fromisoformat(str(r.get("date"))[:10])
        except ValueError:
            continue
        if n is None or above is None or n < 1 or not 0 <= above <= n:
            continue
        rows.append({"date": str(r["date"])[:10], "n": int(n), "above": int(above), "mid": mid})
    if len(rows) < _BREADTH_MIN:
        return ""
    first, last = rows[0], rows[-1]
    years = first["date"][:4] != last["date"][:4]

    def day(r: dict) -> str:
        # a day of another year than the last report's says which year
        return _txt(_date(r["date"], "%-d %b %Y" if r["date"][:4] != last["date"][:4] else "%-d %b"))

    def of(r: dict) -> str:
        return f'{r["above"]} of {r["n"]}'

    def pct(v) -> str:
        return _signed(v, 1)

    def xs(i: int) -> float:                       # the middle of a report's own band: a weekend takes no width
        return (i + 0.5) / len(rows) * 1000

    # the upper panel: the share of the list, none to all
    top_pts = [(xs(i), 98 - r["above"] / r["n"] * 96) for i, r in enumerate(rows)]
    hi_r = max(rows, key=lambda r: (r["above"] / r["n"], r["date"]))
    lo_r = min(rows, key=lambda r: (r["above"] / r["n"], _dt.date.max.toordinal() - _dt.date.fromisoformat(r["date"]).toordinal()))

    def ties(r: dict) -> str:
        same = sum(x["above"] * r["n"] == r["above"] * x["n"] for x in rows)
        return f'last on {day(r)}' if same > 1 else f'on {day(r)}'

    # the lower panel: the middle name's distance, on a scale of whole tens that holds zero
    mids = [r for r in rows if r["mid"] is not None]
    low_html, mid_fact, mid_before = "", "", ""
    if len(mids) > 1:
        lo = min(0, int(min(r["mid"] for r in mids) // 10) * 10)
        hi = max(0, -int(-max(r["mid"] for r in mids) // 10) * 10)
        if lo == hi:
            lo, hi = lo - 10, hi + 10

        def ym(v: float) -> float:
            return 2 + (hi - v) / (hi - lo) * 96

        low_pts = [None if r["mid"] is None else (xs(i), ym(r["mid"])) for i, r in enumerate(rows)]
        lines = [(ym(v), "0" if v == 0 else pct(v).replace(".0", "")) for v in dict.fromkeys((hi, 0, lo))]
        far_lo, far_hi = min(mids, key=lambda r: r["mid"]), max(mids, key=lambda r: r["mid"])
        mid_fact = (f'The middle name ran from {pct(far_lo["mid"])} ({day(far_lo)}) to {pct(far_hi["mid"])} '
                    f'({day(far_hi)}).')
        now = pct(last["mid"]) if last["mid"] is not None else "no figure"
        low_html = _panel(
            rows, low_pts, "Middle name, from its 50-day average", now, lines,
            f'Line chart, {len(mids)} reports from {day(mids[0])} to {day(mids[-1])}: the distance of the '
            f'list\'s middle name from its 50-day average, in percent. Latest: {now}. {mid_fact}', zero=ym(0))
        if len(rows) > 1 and rows[-2]["mid"] is not None:
            mid_before = f', the middle name {pct(rows[-2]["mid"])}'

    # The facts a reader would otherwise have to measure off the plot. The first two change
    # with the day; the range of these reports is one line each.
    prev = rows[-2]
    facts = [f'The report before ({day(prev)}): {of(prev)} above{mid_before}.']
    side = (last["above"] * 2 > last["n"]) - (last["above"] * 2 < last["n"])
    run = 0
    for r in reversed(rows):
        if (r["above"] * 2 > r["n"]) - (r["above"] * 2 < r["n"]) != side:
            break
        run += 1
    if side and run >= _BREADTH_RUN:
        word = "More" if side > 0 else "Fewer"
        since = (f'every report since {day(rows[-run])}' if run < len(rows)
                 else "every report in this chart")
        facts.append(f'{word} than half above in {since}.')
    # The share, not the count: 27 of 27 is a higher share than 30 of 33, and the list was smaller then.
    facts.append(f'Highest share above in these reports: {of(hi_r)}, {ties(hi_r)}. Lowest: {of(lo_r)}, {ties(lo_r)}.')
    if mid_fact:
        facts.append(mid_fact)

    # Month starts along the bottom, a new year by its number. A first month of only a few
    # reports gives its place to the month after it (a chart from 31 Aug is September's), and
    # a start at the right edge is left out. When the months are close together (a year of
    # reports), every second one from the right is marked and a narrow card hides it.
    starts, seen = [], None
    for i, r in enumerate(rows):
        if r["date"][:7] != seen:
            seen = r["date"][:7]
            jan = years and r["date"][5:7] == "01"
            starts.append((i / len(rows) * 100, r["date"][:4] if jan else _date(r["date"], "%b")))
    if len(starts) > 1 and starts[1][0] - starts[0][0] < 9:
        starts = starts[1:]
    starts = [st for st in starts if st[0] <= 93]
    close = any(b[0] - a[0] < 10 for a, b in zip(starts, starts[1:], strict=False))
    months = "".join(
        f'<span{" class=" + chr(34) + "bf-br-alt" + chr(34) if close and (len(starts) - 1 - k) % 2 else ""} '
        f'style="left:{left:.1f}%">{label}</span>' for k, (left, label) in enumerate(starts))

    top_html = _panel(
        rows, top_pts, "Above their 50-day average", of(last), [(2, "all"), (50, "half"), (98, "none")],
        f'Line chart, {len(rows)} reports from {day(first)} to {day(last)}: the share of the list\'s names '
        f'above their 50-day average. Latest: {of(last)}. {facts[-2] if mid_fact else facts[-1]}')
    body = (f'<div class="bf-br">{top_html}{low_html}'
            f'<div class="bf-br-x" aria-hidden="true">{months}</div></div>'
            + '<ul class="bf-br-facts">' + "".join(f"<li>{f}</li>" for f in facts) + "</ul>")
    sizes = sorted({r["n"] for r in rows})
    grew = (f' The list had between {sizes[0]} and {sizes[-1]} names with a 50-day average over these reports, '
            f'so the upper plot shows the share of the list.' if len(sizes) > 1 else "")
    since = _date(first["date"], "%-d %b %Y" if years else "%-d %b")
    return _sec("The watchlist through time", body, f'each report since {since}', cls="bf-brsec",
                prov="Counted from each morning report: a US or European name at its last close, a Singapore or "
                     "Seoul name part-day. The middle name: with the list in order of distance from the 50-day "
                     "average, the one in the middle, so half the list is further below and half further above."
                     + grew, kind="price")


def _health(latest: dict, nums: dict) -> str:
    h = nums.get("health") or {}
    chips = []
    if h.get("expected"):
        chips.append(("Names fetched", f'{h.get("fetched")}/{h.get("expected")}', h.get("fetched") != h.get("expected")))
    stale = h.get("stale_tickers") or []
    # Plain labels since 2026-12-04: "Stale bars", "Latch off" and "History holes" were the
    # pipeline's own words (outside review). The latch is the run's check on its own prices:
    # when it trips, the report withholds figures it cannot stand behind.
    chips.append(("Prices not updated", str(len(stale)), bool(stale)))
    chips.append(("Price sanity check", "TRIPPED" if h.get("latch_active") else "passed", bool(h.get("latch_active"))))
    if h.get("no_new_us_session"):
        chips.append(("US session", "no new session", True))
    if h.get("holes"):
        chips.append(("Gaps in price history", str(len(h["holes"])), True))
    faults = sum(f for _, _, f in chips)
    html = '<div class="bf-dn">' + "".join(
        f'<span class="bf-ok{" bf-fault" if f else ""}">{_txt(k)} <b>{_txt(v)}</b></span>' for k, v, f in chips) + "</div>"
    html += _points(latest.get("data_notes"), "bf-dntext")
    return _sec("Data notes", html, "all clear" if not faults else f"{faults} to check", anchor="notes")


def _sources(sources: list) -> str:
    li = ""
    for s in sources:
        if not isinstance(s, dict) or not s.get("title"):
            continue
        url = str(s.get("url") or "")
        title = _txt(s["title"])
        if url.startswith(("https://", "http://")):
            title = (f'<a href="{_escape_attr(url)}" target="_blank" rel="noopener noreferrer">{title}</a>')
        date = f'<span class="bf-dim"> · {_txt(_date(s["date"], "%-d %b"))}</span>' if s.get("date") else ""
        li += f"<li>{title}{date}</li>"
    if not li:
        return ""
    return (f'<section class="bf-sec"><details class="bf-srcs"><summary><h3>All sources</h3>'
            f'<span class="bf-aside">{len(sources)} · each is also linked where it is used</span></summary>'
            f'<ol>{li}</ol></details></section>')


def briefing_v2_html(latest: dict, report_date: str | None = None, earnings: dict | None = None,
                     day_watchlist: dict | None = None, history: dict | None = None) -> str:
    """``day_watchlist`` is the watchlist of the morning report the card was written from (its
    ``data_date``), as stored, never with live prices laid over it: it feeds the strip of every
    name's day move. ``history`` is ``load_price_history()``: the small lines in the Markets tiles.
    Either may be absent; the card then draws without that piece."""
    sources = latest.get("sources") if isinstance(latest.get("sources"), list) else []
    nums = latest.get("numbers") if isinstance(latest.get("numbers"), dict) else {}
    data_date = str(latest.get("data_date") or "")
    stale = bool(report_date and data_date and data_date < str(report_date))
    stale_attr = ' data-stale="1"' if stale else ""
    state = (f'<span class="bf-chip bf-state" data-stale="1">Stale · older than the report on screen '
             f'({_txt(report_date)})</span>' if stale else '<span class="bf-chip bf-state bf-live">Today</span>')
    if latest.get("revises"):
        state += '<span class="bf-chip">Revised</span>'
    when = f"Written {str(latest.get('ts_sgt') or '')[11:16]} SGT" if latest.get("ts_sgt") else "undated"
    # Two groups in the reading order: what happened (what matters, after the data,
    # markets, names that moved) and what is coming (week ahead, earnings, upcoming
    # events). On a PC the stylesheet sets them side by side, today left and the
    # coming dates right (layout review 2026-11-24, P5: the card's right half was
    # empty beside capped text, and the coming dates sat three screens down). Below
    # that width the two wrappers take no box and the sections stack as before. A
    # day with only one of the two groups gets no wrappers.
    # The chart runs the card's full width under both columns. On 2026-11-24 the old "Chart
    # facts" block was moved into the right-hand column (owner, on an outside review: with the
    # larger text the left column ran about 550px past the right). The next change the same
    # day cut the left column's text (the VIX box, the markets note, the movers' reasons) and
    # made the chart taller, and on that day's briefing the right column then ran 629px past
    # the left at a 1440px window. Under both columns the two are 78px apart there, and a
    # line through nine months reads better wide.
    # In the markup the chart sits BETWEEN the two wrappers (owner 2026-11-24, on the same
    # review: under the dated blocks it was about nine screens down a phone, and it carries
    # the 50-day count the markets note used to give). Below 1220px the wrappers take no
    # box, so the card reads today, chart, coming; from 1220px the stylesheet puts the
    # chart in the grid's second row, across both columns. One copy of the chart.
    # A day the pipeline's price check tripped withholds every price on the card (owner 2026-11-20):
    # the strip would bring the report's prices back, so it is left out (outside review of the build).
    held = bool(nums.get("hold") or (nums.get("health") or {}).get("latch_active"))
    today = (_what_matters(latest, sources) + _after(latest, sources)
             + _tape(latest, nums, sources, history)
             + _movers(latest, nums, sources, None if held else day_watchlist))
    coming = _week(latest) + _earnings(latest, nums, sources, earnings or {}) + _further(nums)
    chart = _breadth(nums)
    if today and coming:
        middle = (f'<div class="bf-cols"><div class="bf-col bf-col-today">{today}</div>{chart}'
                  f'<div class="bf-col bf-col-coming">{coming}</div></div>')
    else:
        middle = today + coming + chart
    body = (
        _masthead(latest, state, when)
        + _jump(middle)
        + middle
        + _health(latest, nums)
        + _sources(sources)
        + '<div class="bf-foot">Information, not advice: no directional call and no signal labels. Written by '
          'Claude in the terminal from the day’s data; every load-bearing fact carries a source. Published '
          'briefings are never edited — a correction is a new, revised entry.</div>'
    )
    return card_container(
        eyebrow="DAILY BRIEFING",
        headline="",
        body_html=f'<div class="bf"{stale_attr}>{body}</div>',
        lane="lede",
    )
