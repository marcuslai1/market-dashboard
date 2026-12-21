"""Company marks (lib/logos.py, 2026-12-07).

Owner: "add logos/whatever is necessary in helping identify the companies under
watchlist/briefing", then "just a logo to look nice will do". A small square of each company's
own icon or logo sits beside its name on a Watchlist row and on the briefing card.

Pinned here: every file is a real picture with its source on record and that source is not an
icon service; a mark is a CSS class and never a picture or a letter inside a row; a company
with no file gets a letter drawn by the stylesheet; one broken file costs one mark; a mark is
hidden from screen readers; each place that prints a name beside a key carries one.
A file is NOT compulsory: a company the site names with no file on record draws its letter.
"""
import base64
import io
import json
import re
from pathlib import Path

import pytest
from PIL import Image

from components.briefing.daily_briefing import briefing_card_html
from components.watchlist.row import render_ticker_details_html
from lib import logos
from lib.catalog import TICKER_NAMES
from tests.test_briefing_card import _earnings_map, _v2
from tools.fetch_logos import own_host

ROOT = Path(__file__).resolve().parent.parent
CATALOG = json.loads((ROOT / "assets" / "catalog.json").read_text(encoding="utf-8"))["tickers"]
FILES = {p.stem: p for p in (ROOT / "assets" / "logos").glob("*.png")}
SOURCES = json.loads((ROOT / "assets" / "logos" / "sources.json").read_text(encoding="utf-8"))
CSS = (ROOT / "assets" / "theme.css").read_text(encoding="utf-8")
# It ends where the trial page's block begins (tests/test_trial_page.py reads that one).
MARKS_CSS = CSS.split("/* Company marks (lib/logos.py)", 1)[1].split("/* ── Trial page (new layout, on trial)", 1)[0]
PICTURE = '<span class="lg lg-{}" aria-hidden="true"></span>'
LETTER = '<span class="lg lg-none" data-l="{}" aria-hidden="true"></span>'


@pytest.fixture
def fresh_marks():
    """A test that points the module at another folder leaves the real marks cached again."""
    logos.clear_cache()
    yield
    logos.clear_cache()


# ── the files ──────────────────────────────────────────────────────────────────────────────
def test_every_file_is_a_company_in_the_catalog_with_its_source_on_record():
    assert FILES and set(FILES) <= set(CATALOG["domain"])        # no stray picture
    assert set(SOURCES) == set(FILES)                            # each says where it came from
    for key, src in SOURCES.items():
        assert set(src) == {"url", "named_by", "by_hand"}, key
        assert src["url"].startswith("https://") and "." in src["url"].split("/")[2], key
        assert src["named_by"] is None or src["named_by"].startswith("https://"), key
        assert src["named_by"] is None or own_host(src["named_by"], CATALOG["domain"][key]), key
        # the picture is on the company's own domain, or on a host a page of the company's names
        domain = CATALOG["domain"][key]
        assert own_host(src["url"], domain) or own_host(src["named_by"] or "", domain), (key, src)


@pytest.mark.parametrize("key", sorted(FILES))
def test_a_mark_is_a_small_square_picture_with_something_drawn_on_it(key):
    data = FILES[key].read_bytes()
    assert len(data) < 4096                                      # every one is inlined in the page's style block
    im = Image.open(io.BytesIO(data))
    im.load()
    assert im.format == "PNG" and im.size == (48, 48)
    assert len(im.convert("RGB").getcolors(maxcolors=48 * 48)) > 1     # not a blank square


def test_the_style_block_has_one_rule_a_picture():
    css = logos.logos_css()
    rules = re.findall(r"((?:\.lg-[A-Za-z0-9_-]+,?)+)\{background-image:url\(data:image/png;base64,([A-Za-z0-9+/=]+)\)\}", css)
    assert "".join(f"{sel}{{background-image:url(data:image/png;base64,{d})}}" for sel, d in rules) == css
    named = [s for sel, _ in rules for s in sel.split(",")]
    assert sorted(named) == sorted(f".lg-{key}" for key in FILES)            # every file, once
    assert len({d for _, d in rules}) == len(rules)                           # no picture inlined twice
    by_sel = {s: d for sel, d in rules for s in sel.split(",")}
    assert base64.b64decode(by_sel[".lg-NVDA"]) == FILES["NVDA"].read_bytes()
    assert by_sel[".lg-000660_KS"] == by_sel[".lg-SKHY"]                      # SK Hynix's two listings, one picture
    assert len(css) < 80_000
    assert logos.logos_css() is css                                           # built once a process


def test_the_page_emits_the_marks_once():
    import glob

    from streamlit.testing.v1 import AppTest

    import live_prices
    if not glob.glob("data/morning_report_*.json"):
        pytest.skip("no report data checked out")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(live_prices, "fetch_live_quotes", lambda: {})
        at = AppTest.from_file("dashboard.py", default_timeout=30)
        at.run()
    assert not at.exception
    blocks = [str(m.value) for m in at.markdown if str(m.value).startswith("<style>.lg-")]
    assert blocks == [f"<style>{logos.logos_css()}</style>"]


# ── one mark ───────────────────────────────────────────────────────────────────────────────
def test_a_mark_is_a_class_on_an_empty_hidden_span():
    assert logos.logo_html("NVDA") == PICTURE.format("NVDA")
    assert logos.logo_html("000660_KS") == PICTURE.format("000660_KS")
    assert logos.logo_html("000660.KS") == logos.logo_html("000660_KS")       # the dotted form too
    assert "base64" not in logos.logo_html("NVDA") and "<img" not in logos.logo_html("NVDA")


def test_a_company_with_no_file_gets_its_first_letter_from_the_stylesheet():
    assert logos.logo_html("ZZZZ", "Zeta Corp") == LETTER.format("Z")
    assert logos.logo_html("qq") == LETTER.format("Q")
    assert logos.logo_html("ZZZZ", "3M") == LETTER.format("M")               # a letter before a digit
    assert logos.logo_html("2308_TW") == LETTER.format("T")                  # a retired ticker with no name
    assert logos.logo_html("ZZZZ", "\u2014") == LETTER.format("Z")           # a name with nothing to print: the key's
    assert logos.logo_html("1234") == LETTER.format("1")
    assert logos.logo_html("") == "" and logos.logo_html(None) == ""
    # nothing a key or a name could carry reaches the markup as anything but one character
    assert logos.logo_html('"><script>', "<b>") == LETTER.format("B")
    # the letter is never text on the page: nothing to copy with the name, nothing for a search to find
    for html in (logos.logo_html("ZZZZ", "Zeta Corp"), logos.logo_html("NVDA")):
        assert re.fullmatch(r'<span [^<>]*></span>', html)
    assert "content: attr(data-l)" in MARKS_CSS.split(".lg-none::before {", 1)[1].split("}", 1)[0]


def test_a_file_that_is_not_a_picture_gives_a_letter_not_a_blank_square(monkeypatch, tmp_path, fresh_marks):
    (tmp_path / "NVDA.png").write_bytes(FILES["NVDA"].read_bytes())
    (tmp_path / "AMD.png").write_bytes(b"")                                     # empty
    (tmp_path / "MU.png").write_bytes(b"<html>not found</html>")                # an error page saved as a picture
    monkeypatch.setattr(logos, "LOGO_DIR", tmp_path)
    assert logos.logo_html("NVDA") == PICTURE.format("NVDA")
    assert logos.logo_html("AMD", "Advanced Micro Devices") == LETTER.format("A")
    assert logos.logo_html("MU", "Micron") == LETTER.format("M")
    assert logos.logos_css().count("{") == 1


def test_no_marks_folder_means_letters_not_an_error(monkeypatch, tmp_path, fresh_marks):
    monkeypatch.setattr(logos, "LOGO_DIR", tmp_path / "gone")
    assert logos.logos_css() == ""
    assert logos.logo_html("NVDA", "Nvidia") == LETTER.format("N")


def test_one_file_that_cannot_be_read_costs_one_mark(monkeypatch, tmp_path, fresh_marks):
    for key in ("NVDA", "AMD", "MU"):
        (tmp_path / f"{key}.png").write_bytes(FILES[key].read_bytes())
    real = Path.read_bytes

    def read(self):
        if self.name == "AMD.png":
            raise PermissionError("locked")
        return real(self)

    monkeypatch.setattr(logos, "LOGO_DIR", tmp_path)
    monkeypatch.setattr(Path, "read_bytes", read)
    assert logos.logo_html("NVDA") == PICTURE.format("NVDA") and logos.logo_html("MU") == PICTURE.format("MU")
    assert logos.logo_html("AMD", "Advanced Micro Devices") == LETTER.format("A")
    assert ".lg-NVDA{" in logos.logos_css() and ".lg-AMD" not in logos.logos_css()


# ── where it shows ─────────────────────────────────────────────────────────────────────────
ROW = {"price": 100.0, "chg_pct": 1.0, "currency": "USD"}


def test_a_watchlist_row_carries_its_mark_before_the_ticker():
    html = render_ticker_details_html("NVDA", ROW)
    assert f'<div class="tk-tick-id">{PICTURE.format("NVDA")}<span class="tk-tick-tk">NVDA</span></div>' in html
    assert html.count('class="lg ') == 1
    korea = render_ticker_details_html("000660_KS", dict(ROW, currency="KRW"))
    assert f'<div class="tk-tick-id">{PICTURE.format("000660_KS")}<span class="tk-tick-tk">000660.KS</span>' in korea
    for key, letter in (("ZZZZ", "Z"), ("C6L_SI", "C")):                     # no file; a retired ticker
        other = render_ticker_details_html(key, ROW)
        assert f'<div class="tk-tick-id">{LETTER.format(letter)}<span class="tk-tick-tk">' in other
        assert other.count('class="lg ') == 1


def test_the_briefing_card_marks_each_name_it_prints_beside_a_key():
    payload = _v2(data_date="2026-09-28",
                  movers=[{"key": "NVDA", "why": "Its own news.", "why_state": "found", "src": [0]},
                          {"key": "ZZZZ", "why": "Its own news too.", "why_state": "found", "src": [0]}])
    latest = payload["latest"]
    latest["numbers"]["movers"] = {"NVDA": {"name": "Nvidia", "market": "US", "chg_pct": 5.0, "x_usual": 2.0},
                                   "ZZZZ": {"name": "Zeta Corp", "market": "US", "chg_pct": 4.0, "x_usual": 2.0}}
    latest["numbers"]["also_moved"] = [{"key": "TSM", "name": "TSMC", "chg_pct": -9.48, "x_usual": 3.4}]
    latest["numbers"]["names"] = dict(latest["numbers"].get("names") or {}, AVGO="Broadcom", MU="Micron", GOOG="Alphabet")
    latest["earnings"] = {"coming": [{"key": "AVGO", "period": "Q4 FY2026", "when_sgt": "2026-12-10T05:05"}],
                          "out": [{"key": "MU", "text": "Reported.", "src": [0]}]}
    html = briefing_card_html(payload, "2026-09-28", _earnings_map())
    assert f'<td class="bf-nm"><b>{PICTURE.format("NVDA")}Nvidia</b>' in html            # names that moved
    assert f'<td class="bf-nm"><b>{LETTER.format("Z")}Zeta Corp</b>' in html             # ... and one with no file
    assert f'<span class="bf-also-n">{PICTURE.format("TSM")}TSMC</span>' in html         # also moved
    assert f'<div class="bf-ec-name">{PICTURE.format("AVGO")}Broadcom<span>' in html     # an earnings card
    assert f'<li><b>{PICTURE.format("MU")}Micron</b> Reported. ' in html                 # results out
    assert f'<div class="bf-eg-h"><b>{PICTURE.format("GOOG")}Alphabet</b>' in html       # the 7-day grid
    assert f'<div class="bf-eg-h"><b>{PICTURE.format("MU")}Micron</b>' in html         # (Micron reports that week too)
    assert html.count('class="lg ') == 7


def test_a_letter_is_the_names_not_the_tickers_in_every_place(monkeypatch, tmp_path, fresh_marks):
    """With no file on record every place draws a letter, and it must be the printed name's:
    Samsung's is S (its key starts with a digit, then K), Alphabet's is A (its key is GOOG)."""
    monkeypatch.setattr(logos, "LOGO_DIR", tmp_path)                       # an empty folder: no marks at all
    assert TICKER_NAMES["005930_KS"].startswith("Samsung")
    row = render_ticker_details_html("005930_KS", dict(ROW, currency="KRW"))
    assert f'<div class="tk-tick-id">{LETTER.format("S")}<span class="tk-tick-tk">' in row
    same = "One report moved both."
    payload = _v2(data_date="2026-09-28",
                  movers=[{"key": "GOOG", "why": same, "why_state": "found", "src": [0]},
                          {"key": "MU", "why": same, "why_state": "found", "src": [0]}])
    latest = payload["latest"]
    latest["numbers"]["movers"] = {"GOOG": {"name": "Alphabet", "market": "US", "chg_pct": 5.0, "x_usual": 2.0},
                                   "MU": {"name": "Xicron", "market": "US", "chg_pct": 4.0, "x_usual": 2.0}}
    latest["numbers"]["also_moved"] = [{"key": "GOOG", "name": "Alphabet", "chg_pct": -9.48, "x_usual": 3.4}]
    latest["numbers"]["names"] = dict(latest["numbers"].get("names") or {}, GOOG="Alphabet", MU="Xicron")
    latest["earnings"] = {"coming": [{"key": "GOOG", "period": "Q3 FY2026", "when_sgt": "2026-10-02T05:05"}],
                          "out": [{"key": "GOOG", "text": "Reported.", "src": [0]}]}
    html = briefing_card_html(payload, "2026-09-28", _earnings_map())
    # names that moved: two names set together under one reason, each with its own letter
    assert f'<td class="bf-nm"><b>{LETTER.format("A")}Alphabet</b>' in html
    assert f'<td class="bf-nm"><b>{LETTER.format("X")}Xicron</b>' in html
    assert html.count("bf-sh-row") >= 2
    assert f'<span class="bf-also-n">{LETTER.format("A")}Alphabet' in html              # also moved
    assert f'<div class="bf-ec-name">{LETTER.format("A")}Alphabet<span>' in html        # an earnings card
    assert f'<li><b>{LETTER.format("A")}Alphabet</b> Reported. ' in html                # results out
    assert f'<div class="bf-eg-h"><b>{LETTER.format("X")}Xicron</b>' in html            # the 7-day grid (key MU)
    assert 'class="lg lg-GOOG"' not in html and LETTER.format("G") not in html and LETTER.format("M") not in html


# ── the styles ─────────────────────────────────────────────────────────────────────────────
def test_the_tile_is_one_size_variable_and_never_wipes_its_picture():
    rule = MARKS_CSS.split("\n.lg {", 1)[1].split("}", 1)[0]
    assert "--lg: 18px" in rule and "width: var(--lg); height: var(--lg)" in rule and "flex: none" in rule
    assert "overflow: hidden" in rule                 # the same baseline for a picture and a letter
    assert "border: 1px solid" in rule and "box-shadow" not in MARKS_CSS      # the hairline survives forced colours
    # The pictures come from a second style block. The shorthand would reset background-image and
    # make every mark depend on which block the browser reads last.
    assert not re.search(r"background\s*:", re.sub(r"/\*.*?\*/", "", MARKS_CSS, flags=re.S))
    assert "background-size: cover" in rule and "background-repeat: no-repeat" in rule
    # every other size is the variable, never a second width
    assert len(re.findall(r"(?<![-\w])width:", MARKS_CSS)) == 1 and MARKS_CSS.count("--lg: ") == 4
    phone = MARKS_CSS.split("@media (max-width: 719px) {", 1)[1]
    assert ".tk-tick-id > .lg { --lg: 16px;" in phone                         # the phone row, inside the phone rule


def test_the_briefing_name_cell_keeps_the_mark_out_of_the_text():
    """A long name wraps beside its mark, and the ticker under the name starts under the name.
    The mark is placed against the name, not the cell: a row in a shared-reason group has less
    padding than a row on its own, and a mark placed against the cell sat 5px high on one and
    5px low on the other (second outside review, 2026-12-07)."""
    assert ".bf .bf-movers td.bf-nm { padding-left: 26px; }" in MARKS_CSS
    assert ".bf-nm b { position: relative; }" in MARKS_CSS
    # font-size: 1em, or the cell's rule for a span makes the em the ticker's and the mark sits 2px high
    assert (".bf-nm b > .lg { position: absolute; left: -26px; top: calc(0.75em - var(--lg) / 2); margin: 0; "
            "font-size: 1em; }") in MARKS_CSS
    rules = re.sub(r"/\*.*?\*/", "", MARKS_CSS, flags=re.S)
    assert "td.bf-nm { position" not in rules and "position: relative" not in rules.split(".bf-nm b {")[0]
    assert ":has(" not in rules                       # an older browser would skip the rule
    assert "top: 13px" not in rules and "@container" not in rules


def test_the_earnings_card_mark_does_not_take_the_period_spans_margin():
    """The card's rule for a span in the name (the period beside it) reaches the mark too, which is
    a span: its left margin pushed the mark 8px off the card's left edge (third outside review)."""
    assert ".bf-ec-name span { margin-left: 8px;" in CSS                       # the rule that reaches it
    assert ".bf-ec-name > .lg { --lg: 22px; margin: 0 9px 0 0; vertical-align: -4px; }" in MARKS_CSS
    assert ".bf-nm b { display: block;" in CSS                                  # the name the mark is placed against


def test_the_letter_follows_the_tiles_size_and_a_mark_survives_print_and_forced_colours():
    letter = MARKS_CSS.split(".lg-none::before {", 1)[1].split("}", 1)[0]
    assert "font-size: calc(var(--lg) * 0.62)" in letter and "line-height: calc(var(--lg) - 2px)" in letter
    rule = MARKS_CSS.split("\n.lg {", 1)[1].split("}", 1)[0]
    assert "print-color-adjust: exact" in rule and "-webkit-print-color-adjust: exact" in rule
    assert "@media (forced-colors: active) { .lg:not(.lg-none) { forced-color-adjust: none; } }" in MARKS_CSS


def test_terminology_says_what_a_mark_is():
    from components.terminology_content import SECTIONS
    order = next(s for s in SECTIONS if s["id"] == "order")
    assert "Company marks" in order["body"] and "says nothing about the share" in order["body"]
    assert "taken from its website" in order["body"] and "logo" in order["kw"]
