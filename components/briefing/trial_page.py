"""Briefing · the trial page: the day's briefing written a second time, in a new layout.

ON TRIAL beside the briefing card (MarketReport trial plan
``docs/superpowers/plans/2026-11-27-briefing-page-live-trial.md``). MarketReport's
``scripts/briefing_page.py`` writes ``data/briefing_page.json`` (``public_page``: every line,
fact and note carries ``sources``, a list of ``{outlet, link}``); this module only draws it.
The Briefing page shows it behind a two-option control above the card (``dashboard.py``).

The drawing is a port of ``briefing_page.render_new`` and its fixed wordings, word for word:
the dashboard cannot import that module, and a test in MarketReport compares the visible
text of the two drawings. Keep the words and their order as ``render_new`` has them. The one
addition is the source links under a line or a note, which ``render_new`` does not draw.

Departures from ``render_new`` that change no word: any run of spaces or line breaks
becomes one space (a blank line inside the HTML handed to ``st.markdown`` splits it), and
``$`` is written ``&#36;`` (Streamlit reads ``$`` as LaTeX). A Markets row's heading takes
no colour (``render_new`` colours it): only a Names block's signed percent takes the
Watchlist's up / down, as the card colours a mover's move.

It fails closed where a bad file could show what it should not (outside review of 30 Nov
2026, findings 2, 7 and 17): a tag that is not one of ``TAG_NAMES`` draws no badge, a fear
section with a ``withheld`` key of any value is withheld, one with no fact and no view's lead
is left out, a Markets section with no row and no "rest" text is left out, and a note the
checks emptied ("No checked explanation yet.", no inner note) is a plain block: its title,
then that sentence once (MarketReport's drawing is being changed the same way for that note).

To remove the trial: delete ``data/briefing_page.json`` if there is one, this file,
``load_briefing_page`` in ``lib/data_loader.py`` (with its helpers and ``import datetime``),
the control in ``dashboard.py``, the "Trial page" block at the end of ``assets/theme.css``,
``tests/test_trial_page.py``, and the split on that block's heading in
``tests/test_logos.py``, and its line in ``CLAUDE.md``. Its classes start ``tp-`` and nothing else uses them.
"""
from __future__ import annotations

import datetime as _dt
import re
import unicodedata
import urllib.parse

from components.briefing.daily_briefing_v2 import _outlet as _card_outlet
from lib.cards import card_container
from lib.formatters import _escape_dollars, _safe_href

# ── fixed wordings, copied from MarketReport scripts/briefing_page.py ─────────────────────
TAG_NAMES = {"count": "count", "reported": "reported", "checked_note": "checked note",
             "checked_today": "checked today", "running": "running", "due": "due", "view": "view"}
SECTIONS = (("big_picture", "The big picture"), ("fear", "The fear, and what is on record"),
            ("markets", "Markets: what it means"), ("names", "Names"),
            ("tonight", "Since the close, and tonight"), ("about", "About"))
FEAR_ROWS = (("fear", "The fear"), ("against", "On record against it"), ("for", "On record for it"),
             ("not_known", "Not known"))
HOPE_ROW, HOPE_HEAD = "The hope", "The hope, and what is on record"
VIEW_HEAD = "The model's reading · on trial · not advice"
VIEW_WEIGH = "Which side is bigger."
VIEW_KNOWN = "That will be known by"
VIEW_CLOSE = "It says nothing about the next few days and is not advice."
ABOUT_TITLE = "What the tags mean, and how the sources were read"
WITHHELD_LINE = "Not shown today. This part did not pass the day's checks."
NO_NOTE = "No checked explanation yet."

# ── the dashboard's own wordings around the page ──────────────────────────────────────────
TRIAL_LABEL = "New layout · trial"
TRIAL_ABOUT = ("A second writing of the day's briefing in a new layout, on trial. An AI model wrote it "
               "from the sources the briefing read, and other AI models checked each sentence against "
               "those sources. The Briefing tab is still the record.")
TRIAL_FOOT = ("Information, not advice. Written and checked by AI models, not by a person. "
              "The Briefing tab is the record.")
REVISED_LINE = ("The Briefing tab shows a later revision of today's briefing than the one this page "
                "was written from.")
FAILED_LINE = "The trial page could not be drawn."

_SIGNED = re.compile(r"(?<![\w.])([+−-]\d+(?:\.\d+)?%)")


# ── helpers, as in render_new ─────────────────────────────────────────────────────────────

def _t(text) -> str:
    """Text for the page: HTML-escaped, then ``$`` made safe, as the card does it. A run of
    spaces or line breaks becomes one space (the browser shows one space either way)."""
    return _escape_dollars(" ".join(str(text or "").split())) or ""


def _paras(text) -> list:
    """A note's paragraphs. A plain string is one paragraph, never a list of its letters."""
    if isinstance(text, str):
        return [text]
    return [str(p) for p in text] if isinstance(text, list) else []


def _dicts(items) -> list:
    return [x for x in items if isinstance(x, dict)] if isinstance(items, list) else []


def _part(page: dict, key: str) -> dict:
    return page.get(key) if isinstance(page.get(key), dict) else {}


def _has_text(value) -> bool:
    return bool(str(value or "").strip())


def _hope(page: dict) -> bool:
    return isinstance(page.get("fear"), dict) and page["fear"].get("about") == "hope"


def is_withheld(fear) -> bool:
    """Withheld whatever the value: a ``withheld`` key of ``"true"`` or ``1`` is not let through
    to the table and the view it may still carry."""
    return isinstance(fear, dict) and "withheld" in fear


def fear_rows(page: dict) -> tuple:
    return (("fear", HOPE_ROW), *FEAR_ROWS[1:]) if _hope(page) else FEAR_ROWS


def section_names(page: dict) -> dict:
    return {**dict(SECTIONS), **({"fear": HOPE_HEAD} if _hope(page) else {})}


def known_by_text(view: dict) -> str:
    when = str(view.get("known_by") or "").strip().rstrip(".")
    return f"{VIEW_KNOWN} {when}." if when else ""


def scope_text(block: dict) -> str:
    """The scope line of a name block in its fixed wording. The direction is read off the heading."""
    group = str(block.get("group") or "the group")
    head = str(block.get("head") or "")
    m = re.search(r"(?<![\w.])([+−-])\s?\d+(?:\.\d+)?%", head)
    fell = not (m and m.group(1) == "+")
    text = {
        "own_news_on_top": f"Its own news, on top of {group}'s {'fall' if fell else 'rise'}.",
        "own_news_less": f"Its own news, though it {'fell' if fell else 'rose'} less than {group}.",
        "own_news": "Its own news.",
        "with_group": f"Moved with {group}; no company news found.",
        "further_than_group": f"Moved further than {group}; no company news found.",
        "no_news": "No company news found.",
    }.get(str(block.get("scope")), "")
    extra = str(block.get("extra") or "").strip()
    return (text + " " + extra).strip()


def _moves(text) -> str:
    """A Names block's heading with each signed percent in the Watchlist's up / down by its
    sign. A move that prints as zero takes no colour (the card's rule for a mover's move).
    A sign inside a range or a label ("5-10%", "Q3-2%") is not a move."""
    def paint(m: re.Match) -> str:
        figure = m.group(1)
        if float(figure[1:-1]) == 0:
            return figure
        return f'<span class="tp-mv {"tp-up" if figure[0] == "+" else "tp-down"}">{figure}</span>'
    return _SIGNED.sub(paint, _t(text))


def _href(link) -> tuple:
    """``(href, host)`` for a link that may be drawn, else ``("", "")``. It must pass the card's
    ``_safe_href``, hold no whitespace or control character anywhere (a blank line ends the
    HTML block ``st.markdown`` was given), and have a host. ``$`` is written ``%24``: Streamlit
    reads two of them as LaTeX, even inside an attribute."""
    if not isinstance(link, str) or any(c.isspace() or unicodedata.category(c) == "Cc" for c in link):
        return "", ""
    safe = _safe_href(link)
    if not safe:
        return "", ""
    try:
        parts = urllib.parse.urlsplit(link)
        host = parts.hostname
    except ValueError:
        return "", ""
    if parts.scheme not in ("http", "https") or not parts.netloc or not host:
        return "", ""
    return safe.replace("$", "%24"), host


def _links(*source_lists) -> str:
    """The outlets of a line, a fact or a note as links, the way the card prints its source
    links: http / https only, a new tab, no opener, the name the card gives a link's site
    (``daily_briefing_v2._outlet``: no "www.", no "ca." / "uk." before the site). The same link
    once; a second link to a site already named carries a number ("yahoo 2")."""
    seen: set = set()
    names: dict = {}
    out = []
    for sources in source_lists:
        for src in sources if isinstance(sources, list) else []:
            if not isinstance(src, dict):
                continue
            href, host = _href(src.get("link"))
            if not href or href in seen:
                continue
            name = _card_outlet({"url": f"https://{host}/"}).strip()
            if not name:
                continue
            seen.add(href)
            names[name] = names.get(name, 0) + 1
            shown = name if names[name] == 1 else f"{name} {names[name]}"
            out.append(f'<a class="tp-src" href="{href}" target="_blank" rel="noopener noreferrer">{_t(shown)}</a>')
    return f' <span class="tp-srcs">{"".join(out)}</span>' if out else ""


def _tag(tag) -> str:
    """A line's or a note's tag badge; no badge for a tag that is not one of ``TAG_NAMES``."""
    name = TAG_NAMES.get(tag) if isinstance(tag, str) else None
    if not name:
        return ""
    cls = "tp-tag tp-today" if tag == "checked_today" else "tp-tag"
    return f'<span class="{cls}">{_t(name)}</span>'


def _lines(lines) -> str:
    items = "".join(f'<li class="tp-line">{_tag(ln.get("tag"))}'
                    f'<span class="tp-text">{_t(ln.get("text"))}{_links(ln.get("sources"))}</span></li>'
                    for ln in _dicts(lines) if _has_text(ln.get("text")))
    return f'<ul class="tp-lines">{items}</ul>' if items else ""


def _note(note: dict, inner: bool = False) -> str:
    """A closed note: its tag, title and gist in the summary. The note behind it opens on a
    second tap, and no note opens deeper than that. A note the checks emptied is no fold:
    its title, then the one sentence, with no tag and no gist."""
    if _paras(note.get("text")) == [NO_NOTE] and not isinstance(note.get("inner"), dict):
        return (f'<div class="tp-note tp-empty{" tp-inner" if inner else ""}"><span class="tp-sum">'
                f'<span class="tp-title">{_t(note.get("title"))}</span>'
                f'<span class="tp-empty-line">{_t(NO_NOTE)}</span></span></div>')
    gist = f'<span class="tp-gist">{_t(note.get("gist"))}</span>' if note.get("gist") else ""
    body = "".join(f"<p>{_t(p)}</p>" for p in _paras(note.get("text")))
    links = _links(note.get("sources"))
    if links:
        body += f'<p class="tp-note-src">{links.strip()}</p>'
    if isinstance(note.get("inner"), dict) and not inner:
        body += _note(note["inner"], inner=True)
    return (f'<details class="tp-note{" tp-inner" if inner else ""}"><summary>{_tag(note.get("tag"))}'
            f'<span class="tp-sum"><span class="tp-title">{_t(note.get("title"))}</span>{gist}</span></summary>'
            f'<div class="tp-body">{body}</div></details>')


def _sec(key: str, title: str, body: str) -> str:
    return f'<section class="tp-sec" data-sec="{key}"><h2 class="tp-h">{_t(title)}</h2>{body}</section>'


def _fear_shown(page: dict, fear: dict) -> bool:
    """A fear section that is not withheld is drawn only with something in it: a fact with
    text, or a view with a lead. ``{}`` alone drew an empty table and a hollow view box."""
    rows = fear.get("rows") if isinstance(fear.get("rows"), dict) else {}
    facts = [f for key, _ in fear_rows(page) for f in _dicts(rows.get(key))]
    v = fear.get("view") if isinstance(fear.get("view"), dict) else {}
    return any(_has_text(f.get("text")) for f in facts) or _has_text(v.get("lead"))


# ── the page ──────────────────────────────────────────────────────────────────────────────

def page_html(page: dict) -> str:
    """The page, section by section, in the order ``render_new`` draws it."""
    page = page if isinstance(page, dict) else {}
    out = []
    bp = _part(page, "big_picture")
    lines = _dicts(bp.get("lines"))
    head = f'<h3 class="tp-headline">{_t(bp.get("headline"))}</h3>' if _t(bp.get("headline")) else ""
    out.append(_sec("big_picture", "The big picture",
                    head
                    + _lines([ln for ln in lines if ln.get("tag") != "running"])
                    + "".join(_note(n) for n in _dicts(bp.get("notes")))
                    + _lines([ln for ln in lines if ln.get("tag") == "running"])))
    fear = page.get("fear")
    if is_withheld(fear):
        out.append(_sec("fear", section_names(page)["fear"], f'<p class="tp-withheld">{_t(WITHHELD_LINE)}</p>'))
    elif isinstance(fear, dict) and _fear_shown(page, fear):
        rows = fear.get("rows") if isinstance(fear.get("rows"), dict) else {}
        # Each fact's own links straight after its text: one list at the end of the row put a
        # source beside a fact it does not back.
        table = "".join(
            f'<tr><th>{_t(label)}</th><td>'
            + " ".join(f"{_t(f.get('text'))}{_links(f.get('sources'))}"
                       for f in _dicts(rows[key]) if _has_text(f.get("text")))
            + "</td></tr>"
            for key, label in fear_rows(page) if _dicts(rows.get(key)))
        v = fear.get("view") if isinstance(fear.get("view"), dict) else {}
        close = " ".join(t for t in (str(v.get("wrong_if") or ""), known_by_text(v), VIEW_CLOSE) if t)
        view_links = _links(v.get("sources"))
        view = (f'<div class="tp-view"><h3 class="tp-view-h">{_t(VIEW_HEAD)}</h3>'
                f'<p class="tp-lead">{_t(v.get("lead"))}</p>'
                f'<p class="tp-weigh"><strong>{_t(VIEW_WEIGH)}</strong> {_t(v.get("weigh"))}</p>'
                f'<p class="tp-conf">Confidence: {_t(v.get("confidence"))}. {_t(close)}</p>'
                + (f'<p class="tp-note-src">{view_links.strip()}</p>' if view_links else "")
                + "</div>")
        out.append(_sec("fear", section_names(page)["fear"], f'<table class="tp-fear">{table}</table>{view}'))
    mk = _part(page, "markets")
    mk_rest = mk.get("rest") if isinstance(mk.get("rest"), dict) and _has_text(mk["rest"].get("text")) else None
    if _dicts(mk.get("rows")) or mk_rest:
        # A Markets row's heading stays ink: the VIX, a yield or a spread is not a price to hold.
        items = "".join(f'<div class="tp-item"><p class="tp-num">{_t(r.get("head"))}</p>{_lines(r.get("lines"))}</div>'
                        for r in _dicts(mk.get("rows")))
        rest = _lines([mk_rest]) if mk_rest else ""
        out.append(_sec("markets", "Markets: what it means", f'<div class="tp-block">{items}{rest}</div>'))
    nm = _part(page, "names")
    if _dicts(nm.get("blocks")) or isinstance(nm.get("rest"), dict):
        items = "".join(f'<div class="tp-item"><p class="tp-num">{_moves(b.get("head"))}</p>'
                        f'<p class="tp-scope">{_t(scope_text(b))}</p>{_lines(b.get("lines"))}</div>'
                        for b in _dicts(nm.get("blocks")))
        rest = nm.get("rest")
        if isinstance(rest, dict):
            items += _note({"tag": "count", "title": rest.get("title"), "gist": rest.get("gist"),
                            "text": [str(rest.get("names") or "")], "sources": rest.get("sources")})
        out.append(f'<section class="tp-sec tp-names" data-sec="names"><h2 class="tp-h">Names</h2>'
                   f'<div class="tp-block">{items}</div></section>')
    tonight = _lines(_part(page, "tonight").get("lines"))
    if tonight:
        out.append(_sec("tonight", "Since the close, and tonight", tonight))
    about = "".join(f"<p>{_t(p)}</p>" for p in _paras(page.get("about")))
    if about:
        out.append('<div class="tp-foot"><details class="tp-note tp-about"><summary><span class="tp-tag">about</span>'
                   f'<span class="tp-sum"><span class="tp-title">{_t(ABOUT_TITLE)}</span></span></summary>'
                   f'<div class="tp-body">{about}</div></details></div>')
    return "".join(out)


# ── the view beside the card ──────────────────────────────────────────────────────────────

def _day(iso) -> str:
    """``Monday 30 November``: the card's masthead date (``daily_briefing_v2._date``). Plain
    text: the caller escapes it, once."""
    try:
        d = _dt.date.fromisoformat(str(iso)[:10])
    except ValueError:
        return str(iso or "")
    return f"{d:%A} {d.day} {d:%B}"


def _box(body_html: str) -> str:
    """The card box the view is drawn in, under the "New layout · trial" heading."""
    return card_container(eyebrow=_t(TRIAL_LABEL), headline="",
                          body_html=f'<div class="tp">{body_html}</div>', lane="lede")


def _notice(text: str) -> str:
    return _box(f'<p class="tp-notice">{_t(text)}</p>')


def failed_view_html() -> str:
    """What the view shows when drawing the page raised (``dashboard.py`` catches it): one
    notice in the same box, and the rest of the Briefing page draws as usual."""
    return _notice(FAILED_LINE)


def trial_view_html(payload: dict, latest: dict, report_date=None) -> str:
    """The trial view for the briefing card's day. ``payload`` is ``load_briefing_page()``'s,
    ``latest`` is ``briefings.json``'s ``latest`` record (the card on screen), ``report_date``
    the date of the report on screen. Never an older day's page: a file for another day than
    the card's gives one notice and nothing else. When the card itself is older than the
    report on screen (the card then shows its stale chip), the page says so above itself."""
    payload = payload if isinstance(payload, dict) else {}
    latest = latest if isinstance(latest, dict) else {}
    card_day = str(latest.get("data_date") or "")
    day = _day(card_day) if card_day else ""
    if not card_day or str(payload.get("report_date") or "") != card_day:
        return _notice(f"No trial page yet for {day}." if day else "No trial page yet.")
    if payload.get("status") != "page" or not isinstance(payload.get("page"), dict):
        return _notice(f"No trial page for {day}. The page written that day did not pass its checks.")
    built = str(payload.get("built_sgt") or "")
    hm = built[11:16] if re.fullmatch(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}.*", built) else ""
    meta = f"Written from the {day} briefing" + (f" · built {hm} SGT" if hm else "")
    head = (f'<div class="tp-top"><p class="tp-meta">{_t(meta)}</p>'
            f'<p class="tp-intro">{_t(TRIAL_ABOUT)}</p>')
    # The card's own test for its stale chip (daily_briefing_v2.briefing_v2_html).
    if report_date and card_day < str(report_date):
        head += f'<p class="tp-notice tp-stale">{_t(f"This page is for {day}, an earlier day than the report on screen.")}</p>'
    card_id = str(latest.get("id") or "").strip()
    page_id = str(payload.get("briefing_id") or "").strip()
    if card_id and page_id and card_id != page_id:
        head += f'<p class="tp-notice tp-revised">{_t(REVISED_LINE)}</p>'
    head += "</div>"
    return _box(f'{head}{page_html(payload["page"])}<p class="tp-endnote">{_t(TRIAL_FOOT)}</p>')
