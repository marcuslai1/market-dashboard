"""Company marks: a small square of each followed company's own icon or logo.

Shown beside a company's name on the Watchlist and on the briefing card (owner, 2026-12-07:
"add logos/whatever is necessary in helping identify the companies", then "just a logo to look
nice will do").

The files are ``assets/logos/<report key>.png``, 48 x 48 on a white ground, made by
``tools/fetch_logos.py`` from pictures on each company's own website (``sources.json`` beside
them says which). The app only reads them: no request leaves the page for a mark.

A mark is a CSS class, not an ``<img>``: ``logos_css()`` is one block of rules with each file
inlined, emitted once beside the stylesheet, and a row carries only
``<span class="lg lg-NVDA">``. The Watchlist's rows are redrawn every minute by the live
quotes, so inlining a file in each row would resend every mark every minute.

A company with no file gets a plain tile with its first letter, so the names still line up.
The letter is drawn by the stylesheet from ``data-l``: it is not text on the page, so it is
not copied with the name or found by a search. A mark is decoration beside a name that is
always printed: it is hidden from screen readers.
"""
from __future__ import annotations

import base64
import functools
import html
import re
from pathlib import Path

LOGO_DIR = Path(__file__).resolve().parent.parent / "assets" / "logos"
_PNG = b"\x89PNG\r\n\x1a\n"


def _class(key: str) -> str:
    return "lg-" + re.sub(r"[^A-Za-z0-9_-]", "_", str(key))


@functools.lru_cache(maxsize=1)
def _marks() -> dict[str, str]:
    """{report key: the file as base64}, read once for the life of the process (as the
    stylesheet is: the site restarts when a file is added). A file that cannot be read, or is
    not a PNG, costs that one mark; a folder that cannot be listed gives none, and every
    company then gets its letter."""
    out: dict[str, str] = {}
    try:
        files = sorted(LOGO_DIR.glob("*.png"))
    except OSError:
        return out
    for p in files:
        try:
            data = p.read_bytes()
        except OSError:
            continue
        if data.startswith(_PNG):                # an empty file or a saved error page would draw a blank square
            out[p.stem] = base64.b64encode(data).decode("ascii")
    return out


@functools.lru_cache(maxsize=1)
def logos_css() -> str:
    """One rule a picture: keys that share a picture (a company's two listings) share a rule."""
    by_picture: dict[str, list[str]] = {}
    for key, data in _marks().items():
        by_picture.setdefault(data, []).append("." + _class(key))
    return "".join(f"{','.join(sel)}{{background-image:url(data:image/png;base64,{data})}}"
                   for data, sel in by_picture.items())


def clear_cache() -> None:
    _marks.cache_clear()
    logos_css.cache_clear()


def logo_html(key, name: str | None = None) -> str:
    """The mark for a report key ("NVDA", "000660_KS"; the dotted form is accepted too).
    ``name`` (the company's printed name) gives the letter of a company with no file: its
    first letter, else the key's, else a first digit."""
    key = str(key or "").replace(".", "_")
    if not key:
        return ""
    if key in _marks():
        return f'<span class="lg {_class(key)}" aria-hidden="true"></span>'
    text = f"{name or ''} {key}"
    letter = next((c for c in text if c.isalpha()), None) or next((c for c in text if c.isalnum()), "")
    return f'<span class="lg lg-none" data-l="{html.escape(letter.upper(), quote=True)}" aria-hidden="true"></span>'
