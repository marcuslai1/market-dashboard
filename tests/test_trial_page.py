"""The trial page: the day's briefing written again in a new layout, beside the card (2026-11-30).

MarketReport ``scripts/briefing_page.py`` writes ``data/briefing_page.json``; the Briefing page
shows it behind a two-option control above the card, only when the loader accepts the file and
the card renders. The drawing is a port of ``briefing_page.render_new`` (its words and their
order), plus source links; ``components/briefing/trial_page.py`` says where it departs. The
fixtures are shortened from three published-shape files of 25 and 30 Nov 2026. The tests
marked "(review N)" pin the fixes after the outside review of 30 Nov 2026, finding N.
"""
import copy
import json
import re
from pathlib import Path

import pytest

import components.briefing.trial_page as tp
import lib.data_loader as dl
import live_prices
from components.briefing.trial_page import (
    ABOUT_TITLE,
    FAILED_LINE,
    HOPE_HEAD,
    HOPE_ROW,
    REVISED_LINE,
    TRIAL_ABOUT,
    TRIAL_FOOT,
    TRIAL_LABEL,
    VIEW_CLOSE,
    VIEW_HEAD,
    VIEW_WEIGH,
    WITHHELD_LINE,
    page_html,
    trial_view_html,
)

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "assets" / "theme.css").read_text(encoding="utf-8")


def _line(tag, text, *links):
    return {"tag": tag, "text": text, "sources": [{"outlet": o, "link": u} for o, u in links]}


YAHOO = ("finance.yahoo.com", "https://finance.yahoo.com/markets/a.html")
INVESTING = ("investing.com", "https://investing.com/news/b")

PAGE = {
    "layout": 1,
    "data_date": "2026-11-25",
    "big_picture": {
        "headline": "Chip and AI shares fell hard. The rest of the market did not.",
        "lines": [
            _line("count", "The chip fund fell 8.3%, twice its usual daily move."),
            _line("running", "Reports linked three earlier broad falls since 23 Oct to doubts about the AI boom."),
            _line("reported", "AI shares lost part of Monday's gains (Reuters).", YAHOO, INVESTING, YAHOO),
        ],
        "notes": [
            {"tag": "checked_note", "title": "What a rate rise does",
             "gist": "New and floating-rate borrowing costs more.",
             "text": ["When rates rise, new borrowing costs more.", "The Fed sets a short-term rate."],
             "sources": [], "inner": None},
            {"tag": "checked_today", "title": "What the tariffs could do",
             "gist": "The importer pays the tax first.",
             "text": ["The new tariffs would come on top of earlier ones (AP)."],
             "sources": [{"outlet": "apnews.com", "link": "https://apnews.com/article/x"}],
             "inner": {"tag": "checked_note", "title": "How a tariff works, and who pays",
                       "text": ["A tariff is a tax on goods brought into a country."], "sources": []}},
        ],
    },
    "fear": {
        "rows": {
            "for": [{"text": "The odds of a December rate rise were 97% (Reuters).", "sources": [
                {"outlet": YAHOO[0], "link": YAHOO[1]}]}],
            "fear": [{"text": "AI spending is about to slow.", "sources": []}],
            "against": [{"text": "None of the four big spenders cut its guide.", "sources": []},
                        {"text": "Dell reported record AI server orders (Reuters).", "sources": [
                            {"outlet": INVESTING[0], "link": INVESTING[1]}]}],
            "not_known": [{"text": "What the big spenders will spend in 2027.", "sources": []}],
        },
        "view": {"lead": "On record, AI spending has not slowed.",
                 "weigh": "For 2026, the facts against the fear are bigger.",
                 "confidence": "low",
                 "wrong_if": "This view is wrong if a big spender cuts its guide.",
                 "known_by": "early February 2027",
                 "sources": [{"outlet": INVESTING[0], "link": INVESTING[1]}]},
    },
    "markets": {
        "rows": [{"head": "VIX 26.4 · Dollar index −0.5% · Gold −2.5% · Oil +2.4%",
                  "lines": [_line("count", "The VIX fell 1% on the day.")]}],
        "rest": _line("count", "The yearly CPI figure is unavailable today."),
    },
    "names": {
        "blocks": [
            {"head": "Aixtron −16.3% · 3.3 × usual · Frankfurt", "keys": ["AIXA_DE"],
             "scope": "own_news_on_top", "group": "the AI power group", "extra": None,
             "lines": [_line("reported", "UBS cut it to 'sell' (Investing.com).", INVESTING)]},
            {"head": "Sandisk +10.4% · 2.1 × usual", "keys": ["SNDK"], "scope": "with_group",
             "group": "the chip group", "extra": "It came after a fall.", "lines": []},
        ],
        "rest": {"title": "13 more names fell 7.0% to 11.9%",
                 "gist": "No separate reason is given here for each one.",
                 "keys": ["CRWV"], "names": "CoreWeave, Navitas.", "sources": []},
    },
    "tonight": {"lines": [_line("due", "US growth and October PCE inflation at 21:30 SGT.")]},
    "about": ["Count: worked out from the stored prices.", "The tariff notes rest on US customs rules."],
}


def _payload(page=None, **over):
    out = {"format": 1, "layout": 1, "report_date": "2026-11-25", "briefing_id": "20261125T085820Z",
           "status": "page", "built_sgt": "2026-11-25 14:40", "page": copy.deepcopy(page or PAGE)}
    out.update(over)
    return out


def _paged(**page_over):
    """A payload whose inner page has these keys changed (the file's own keys as ``_payload``)."""
    out = _payload()
    out["page"].update(page_over)
    return out


LATEST = {"id": "20261125T085820Z", "data_date": "2026-11-25", "revises": None}


def _text(html: str) -> str:
    """The words a reader sees, in order (tags out, entities back, spaces collapsed)."""
    import html as _h
    return " ".join(_h.unescape(re.sub(r"<[^>]+>", " ", html)).split())


def _no_links(html: str) -> str:
    return re.sub(r'<span class="tp-srcs">.*?</span>|<p class="tp-note-src">.*?</p>', "", html)


def _sec(html: str, key: str) -> str:
    return html.split(f'data-sec="{key}">', 1)[1].split("</section>", 1)[0]


# ── the loader: it fails closed ──────────────────────────────────────────────────────────

def _load(tmp_path, monkeypatch, content):
    monkeypatch.setattr(dl, "DATA_DIR", tmp_path)
    f = tmp_path / "briefing_page.json"
    if isinstance(content, bytes):
        f.write_bytes(content)
    elif content is not None:
        f.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
    return dl.load_briefing_page()


def test_loader_accepts_both_states(tmp_path, monkeypatch):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    got = _load(tmp_path / "a", monkeypatch, _payload())
    assert got["status"] == "page" and got["page"]["data_date"] == "2026-11-25"
    none = {k: v for k, v in _payload(status="none").items() if k != "page"}
    assert _load(tmp_path / "b", monkeypatch, none)["status"] == "none"


_NO_PAGE = {k: v for k, v in _payload(status="none").items() if k != "page"}


@pytest.mark.parametrize("content", [
    None,                                               # no file
    "{not json",                                        # unreadable
    b"\xff\xfe\x00 not utf-8 {",                        # unreadable: not UTF-8
    [1, 2],                                             # not an object
    "null",
    _payload(format=2), _payload(format=True), _payload(format="1"), _payload(format=1.0),
    {k: v for k, v in _payload().items() if k != "format"},
    _payload(layout=2), _payload(layout=None),
    _payload(status="draft"), _payload(status=None),
    _payload(report_date="25 Nov 2026"), _payload(report_date="2026-13-01"), _payload(report_date=20261125),
    _payload(report_date="2026-11-25T00:00"),
    {k: v for k, v in _payload().items() if k != "report_date"},
    {k: v for k, v in _payload().items() if k != "page"},   # status page, no page
    _payload(page=None) | {"page": [1]},                    # status page, page not an object
    # (review 2) an older day's page under today's date, or a page in another layout
    _paged(data_date="2026-11-24"), _paged(data_date=None), _paged(layout=2), _paged(layout=True),
    _paged(layout="1"), {**_payload(), "page": {k: v for k, v in PAGE.items() if k != "layout"}},
    {**_payload(), "page": {k: v for k, v in PAGE.items() if k != "data_date"}},
    # (review 3) no briefing id: the revised notice would compare against nothing
    _payload(briefing_id=""), _payload(briefing_id="   "), _payload(briefing_id=None),
    _payload(briefing_id=20261125), {k: v for k, v in _payload().items() if k != "briefing_id"},
    _NO_PAGE | {"briefing_id": ""}, {k: v for k, v in _NO_PAGE.items() if k != "briefing_id"},
], ids=lambda c: "case")
def test_loader_refuses(tmp_path, monkeypatch, content):
    assert _load(tmp_path, monkeypatch, content) is None


# ── the three states of the view ─────────────────────────────────────────────────────────

def _boxed(out: str) -> bool:
    """Drawn in the card box under the trial's own heading."""
    return (out.startswith('<div class="card blueprint"')
            and f'<span class="eyebrow">{tp._t(TRIAL_LABEL)}</span>' in out)


def test_a_file_for_another_day_is_one_notice_and_never_that_page():
    latest = dict(LATEST, data_date="2026-11-26", id="20261126T060000Z")
    out = trial_view_html(_payload(), latest)
    assert _text(out) == "New layout · trial No trial page yet for Thursday 26 November."
    assert "Chip and AI shares" not in out and "tp-sec" not in out
    assert _boxed(out)                                                     # (review 4)


def test_status_none_is_one_notice():
    out = trial_view_html(_NO_PAGE, LATEST)
    assert _text(out) == ("New layout · trial No trial page for Wednesday 25 November. "
                          "The page written that day did not pass its checks.")
    assert _boxed(out) and TRIAL_FOOT not in _text(out)                    # (review 4)


def test_a_bad_day_is_escaped_once():
    """(review 4) ``_day`` gives plain text and the notice escapes it once."""
    out = trial_view_html(_payload(), dict(LATEST, data_date="a&b <i>"))
    assert "No trial page yet for a&amp;b &lt;i&gt;." in out
    assert "&amp;amp;" not in out and "&amp;lt;" not in out and "<i>" not in out


def test_a_page_has_its_header_then_the_page():
    out = trial_view_html(_payload(), LATEST)
    text = _text(out)
    assert text.startswith("New layout · trial Written from the Wednesday 25 November briefing · built 14:40 SGT "
                           + TRIAL_ABOUT + " The big picture")
    assert REVISED_LINE not in text
    assert page_html(PAGE) in out
    assert _boxed(out)


def test_what_the_view_says_about_itself():
    """(review 4) An AI model wrote it, others checked it, the Briefing tab is the record; and
    every drawn page ends, after the About fold, with "not advice"."""
    assert TRIAL_ABOUT == ("A second writing of the day's briefing in a new layout, on trial. An AI model wrote "
                           "it from the sources the briefing read, and other AI models checked each sentence "
                           "against those sources. The Briefing tab is still the record.")
    assert TRIAL_FOOT == ("Information, not advice. Written and checked by AI models, not by a person. "
                          "The Briefing tab is the record.")
    out = trial_view_html(_payload(), LATEST)
    assert _text(out).endswith(ABOUT_TITLE + " Count: worked out from the stored prices. "
                               "The tariff notes rest on US customs rules. " + TRIAL_FOOT)
    assert out.index("tp-about") < out.index("tp-endnote")
    assert _text(out).count(TRIAL_FOOT) == 1
    # A page with no fear section, no view and no About still ends with it.
    bare = copy.deepcopy(PAGE)
    bare["fear"], bare["about"] = None, []
    text = _text(trial_view_html(_payload(bare), LATEST))
    assert "not advice" not in _text(page_html(bare)) and text.endswith("21:30 SGT. " + TRIAL_FOOT)


def test_a_card_older_than_the_report_on_screen_is_said_above_the_page():
    """(review 4) The card shows its stale chip then; the trial page says the same of itself."""
    stale = "This page is for Wednesday 25 November, an earlier day than the report on screen."
    text = _text(trial_view_html(_payload(), LATEST, "2026-11-26"))
    assert text.count(stale) == 1
    assert text.index(TRIAL_ABOUT) < text.index(stale) < text.index("The big picture")
    for same in ("2026-11-25", None, ""):
        assert "an earlier day" not in _text(trial_view_html(_payload(), LATEST, same))


def test_a_revised_briefing_is_said_once_above_the_page():
    assert REVISED_LINE == ("The Briefing tab shows a later revision of today's briefing than the one this "
                            "page was written from.")                    # (review 3)
    latest = dict(LATEST, id="20261125T101500Z", revises="20261125T085820Z")
    text = _text(trial_view_html(_payload(), latest))
    assert text.count(REVISED_LINE) == 1
    assert text.index(TRIAL_ABOUT) < text.index(REVISED_LINE) < text.index("The big picture")


@pytest.mark.parametrize(("card_id", "page_id"), [("", "20261125T085820Z"), (None, "20261125T085820Z"),
                                                  ("20261125T101500Z", ""), ("20261125T101500Z", None),
                                                  ("20261125T085820Z", "20261125T085820Z")])
def test_no_revised_notice_without_two_ids_that_differ(card_id, page_id):
    """(review 3) An empty id on either side is not a revision."""
    out = trial_view_html(_payload(briefing_id=page_id), dict(LATEST, id=card_id))
    assert "tp-sec" in out and REVISED_LINE not in _text(out)


# ── the drawing: render_new's words in render_new's order ──────────────────────────────────

def test_sections_come_in_render_new_order():
    text = _text(page_html(PAGE))
    heads = ["The big picture", "The fear, and what is on record", "Markets: what it means", "Names",
             "Since the close, and tonight", ABOUT_TITLE]
    at = [text.index(h) for h in heads]
    assert at == sorted(at)
    # Inside the big picture: the headline, the lines that are not running, the notes, then running.
    assert (text.index("Chip and AI shares") < text.index("The chip fund fell") < text.index("AI shares lost")
            < text.index("What a rate rise does") < text.index("What the tariffs could do")
            < text.index("Reports linked three"))


def test_the_visible_words_match_render_new():
    """The order render_new draws (MarketReport scripts/briefing_page.py), written out by hand
    for this fixture, with the source links taken out."""
    html = _no_links(page_html(PAGE))
    want = " ".join([
        "The big picture", "Chip and AI shares fell hard. The rest of the market did not.",
        "count", "The chip fund fell 8.3%, twice its usual daily move.",
        "reported", "AI shares lost part of Monday's gains (Reuters).",
        "checked note", "What a rate rise does", "New and floating-rate borrowing costs more.",
        "When rates rise, new borrowing costs more.", "The Fed sets a short-term rate.",
        "checked today", "What the tariffs could do", "The importer pays the tax first.",
        "The new tariffs would come on top of earlier ones (AP).",
        "checked note", "How a tariff works, and who pays", "A tariff is a tax on goods brought into a country.",
        "running", "Reports linked three earlier broad falls since 23 Oct to doubts about the AI boom.",
        "The fear, and what is on record",
        "The fear", "AI spending is about to slow.",
        "On record against it", "None of the four big spenders cut its guide.",
        "Dell reported record AI server orders (Reuters).",
        "On record for it", "The odds of a December rate rise were 97% (Reuters).",
        "Not known", "What the big spenders will spend in 2027.",
        VIEW_HEAD, "On record, AI spending has not slowed.",
        VIEW_WEIGH, "For 2026, the facts against the fear are bigger.",
        "Confidence: low.", "This view is wrong if a big spender cuts its guide.",
        "That will be known by early February 2027.", VIEW_CLOSE,
        "Markets: what it means", "VIX 26.4 · Dollar index −0.5% · Gold −2.5% · Oil +2.4%",
        "count", "The VIX fell 1% on the day.", "count", "The yearly CPI figure is unavailable today.",
        "Names", "Aixtron −16.3% · 3.3 × usual · Frankfurt",
        "Its own news, on top of the AI power group's fall.",
        "reported", "UBS cut it to 'sell' (Investing.com).",
        "Sandisk +10.4% · 2.1 × usual", "Moved with the chip group; no company news found. It came after a fall.",
        "count", "13 more names fell 7.0% to 11.9%", "No separate reason is given here for each one.",
        "CoreWeave, Navitas.",
        "Since the close, and tonight", "due", "US growth and October PCE inflation at 21:30 SGT.",
        "about", ABOUT_TITLE, "Count: worked out from the stored prices.",
        "The tariff notes rest on US customs rules.",
    ])
    assert _text(html) == want


def test_a_withheld_fear_section_shows_its_heading_and_one_line():
    page = dict(PAGE, fear={"withheld": True})
    out = page_html(page)
    sec = out.split('data-sec="fear">', 1)[1].split("</section>", 1)[0]
    assert _text(sec) == "The fear, and what is on record " + WITHHELD_LINE
    assert "tp-view" not in out and "tp-fear" not in out
    hope = page_html(dict(PAGE, fear={"withheld": True, "about": "hope"}))
    assert HOPE_HEAD in _text(hope)


@pytest.mark.parametrize("value", ["true", 1, "no", False, None, 0, [], {}])
def test_a_withheld_key_of_any_value_withholds(value):
    """(review 2) A section marked withheld that still carries its table and view never shows them."""
    fear = copy.deepcopy(PAGE["fear"]) | {"withheld": value}
    out = page_html(dict(PAGE, fear=fear))
    assert _text(_sec(out, "fear")) == "The fear, and what is on record " + WITHHELD_LINE
    assert "tp-view" not in out and "tp-fear" not in out and "AI spending is about to slow" not in out


@pytest.mark.parametrize("fear", [
    {}, {"about": "hope"}, {"rows": {}, "view": {}},
    {"rows": {"fear": [{"text": "  ", "sources": []}], "for": [{"text": None}]},
     "view": {"lead": " ", "weigh": "x", "confidence": "low"}},
    {"rows": {"other": [{"text": "a row this page does not draw"}]}, "view": {"lead": ""}},
])
def test_an_empty_fear_section_is_left_out(fear):
    """(review 2) No fact with text and no view's lead: no section, no hollow view box."""
    out = page_html(dict(PAGE, fear=fear))
    assert 'data-sec="fear"' not in out and "tp-view" not in out and VIEW_HEAD not in _text(out)


def test_a_fear_section_with_one_fact_or_only_a_lead_is_drawn():
    """(review 2) The two ways a section has something in it."""
    one_fact = page_html(dict(PAGE, fear={"rows": {"fear": [{"text": "AI spending is about to slow."}]}}))
    assert "AI spending is about to slow." in _text(_sec(one_fact, "fear"))
    lead_only = page_html(dict(PAGE, fear={"view": {"lead": "On record, AI spending has not slowed."}}))
    assert "On record, AI spending has not slowed." in _text(_sec(lead_only, "fear"))


def test_the_hope_table_and_the_view_box():
    page = copy.deepcopy(PAGE)
    page["fear"]["about"] = "hope"
    out = page_html(page)
    sec = out.split('data-sec="fear">', 1)[1].split("</section>", 1)[0]
    text = _text(sec)
    assert text.startswith(HOPE_HEAD + " " + HOPE_ROW + " AI spending is about to slow.")
    assert "The fear" not in text
    view = sec.split('<div class="tp-view">', 1)[1]
    assert _text(view).startswith(VIEW_HEAD + " On record, AI spending has not slowed. " + VIEW_WEIGH)
    assert "Confidence: low. This view is wrong if a big spender cuts its guide. " \
           "That will be known by early February 2027. " + VIEW_CLOSE in _text(view)
    # No date: no "known by" words.
    page["fear"]["view"]["known_by"] = ""
    assert "known by" not in page_html(page)


@pytest.mark.parametrize("tag", [None, "None", "buy", "signal", "", 7, ["count"], {"a": 1}])
def test_an_unknown_tag_gets_no_badge(tag):
    """(review 2) Never the word "None" or an unknown word in a badge, and no crash on a list."""
    page = copy.deepcopy(PAGE)
    page["tonight"]["lines"] = [{"tag": tag, "text": "US growth at 21:30 SGT.", "sources": []}]
    page["big_picture"]["notes"] = [{"tag": tag, "title": "A note", "gist": "Its gist.", "text": ["Body."]},
                                    {"title": "B note", "text": ["Body."]}]          # no tag key at all
    out = page_html(page)
    assert _text(_sec(out, "tonight")) == "Since the close, and tonight US growth at 21:30 SGT."
    for title in ("A note", "B note"):
        assert f'<summary><span class="tp-sum"><span class="tp-title">{title}</span>' in out
    assert not re.search(r">\s*(None|buy|signal)\s*<", out)


def test_an_inner_note_opens_one_level_deep_and_no_deeper():
    page = copy.deepcopy(PAGE)
    inner = page["big_picture"]["notes"][1]["inner"]
    inner["inner"] = {"tag": "count", "title": "THIRD LEVEL", "text": ["never drawn"]}
    out = page_html(page)
    note = out.split("What the tariffs could do", 1)[1]
    assert note.count('<details class="tp-note tp-inner">') == 1
    assert "THIRD LEVEL" not in out and "never drawn" not in out
    # Every note starts closed: the title and gist sit in the summary.
    assert "<details open" not in out and ' open' not in out.replace("tp-note-src", "")
    assert re.search(r"<summary><span class=\"tp-tag tp-today\">checked today</span><span class=\"tp-sum\">"
                     r"<span class=\"tp-title\">What the tariffs could do</span>"
                     r"<span class=\"tp-gist\">The importer pays the tax first.</span></span></summary>", out)


# ── an emptied note (review 17) ─────────────────────────────────────────────────────────────

EMPTIED = {"tag": "checked_today", "title": "What the tariffs could do", "gist": "No checked explanation yet.",
           "text": ["No checked explanation yet."], "sources": [{"outlet": "apnews.com",
                                                                  "link": "https://apnews.com/article/x"}],
           "inner": None}


@pytest.mark.parametrize("text", [["No checked explanation yet."], "No checked explanation yet."])
def test_an_emptied_note_is_its_title_then_the_sentence_once(text):
    note = dict(EMPTIED, text=text)
    html = tp._note(note)
    assert _text(html) == "What the tariffs could do No checked explanation yet."
    assert "<details" not in html and "<summary" not in html and "tp-tag" not in html
    assert "tp-gist" not in html and "tp-src" not in html
    page = copy.deepcopy(PAGE)
    page["big_picture"]["notes"] = [note]
    big = _text(_sec(page_html(page), "big_picture"))
    assert big.count("No checked explanation yet.") == 1
    assert "checked today What the tariffs" not in big
    # As an inner note too.
    outer = dict(PAGE["big_picture"]["notes"][0], inner=dict(note, tag="checked_note"))
    inner = tp._note(outer).split("The Fed sets a short-term rate.", 1)[1]
    assert _text(inner) == "What the tariffs could do No checked explanation yet."
    assert "<details" not in inner


def test_a_note_with_that_text_and_an_inner_note_stays_a_fold():
    note = dict(EMPTIED, inner={"tag": "checked_note", "title": "How a tariff works", "text": ["A tax."]})
    assert tp._note(note).startswith('<details class="tp-note">')
    other = dict(EMPTIED, text=["No checked explanation yet.", "More."])
    assert tp._note(other).startswith('<details class="tp-note">')


# ── escaping and links ──────────────────────────────────────────────────────────────────

def test_script_quotes_and_dollars_are_escaped():
    page = copy.deepcopy(PAGE)
    page["big_picture"]["headline"] = "<script>alert(1)</script> \"quoted\" & 'single'"
    page["big_picture"]["lines"][0]["text"] = "Guides add up to about $730B, $5B of it trimmed."
    page["names"]["blocks"][0]["head"] = "<b>Aixtron</b> −16.3%"
    page["about"] = ["<img src=x onerror=alert(1)>"]
    out = page_html(page)
    assert "<script>" not in out and "<b>Aixtron" not in out and "<img" not in out
    assert "&lt;script&gt;" in out and "&amp;" in out
    assert "$" not in out and "about &#36;730B, &#36;5B" in out
    assert _text(page_html(page)).count('"quoted"') == 1


def test_a_quote_in_a_link_cannot_leave_the_attribute():
    page = copy.deepcopy(PAGE)
    page["tonight"]["lines"][0]["sources"] = [
        {"outlet": "evil\" onmouseover=\"x", "link": 'https://evil.example/"><script>alert(1)</script>'}]
    out = page_html(page)
    assert '"><script>' not in out and "<script>" not in out
    assert 'href="https://evil.example/&quot;&gt;&lt;script&gt;' in out
    assert not re.search(r"<[^>]*onmouseover", out)            # in a text node, never in a tag


def test_only_http_links_are_drawn_and_a_link_once_in_a_line():
    page = copy.deepcopy(PAGE)
    page["tonight"]["lines"][0]["sources"] = [
        {"outlet": "bad", "link": "javascript:alert(1)"},
        {"outlet": "bad2", "link": " JavaScript:alert(2)"},
        {"outlet": "data", "link": "data:text/html,<script>x</script>"},
        {"outlet": "ok", "link": "https://example.com/a"},
        {"outlet": "ok again", "link": "https://example.com/a"},
    ]
    out = page_html(page)
    assert "javascript:" not in out.lower() and "data:text" not in out
    tonight = out.split('data-sec="tonight"', 1)[1]
    assert tonight.count('href="https://example.com/a"') == 1
    assert ('<a class="tp-src" href="https://example.com/a" target="_blank" rel="noopener noreferrer">example</a>'
            in tonight)
    # The fixture's first reported line cites Yahoo twice: one link.
    first = page_html(PAGE).split("AI shares lost part", 1)[1].split("</li>", 1)[0]
    assert first.count(YAHOO[1]) == 1 and first.count(INVESTING[1]) == 1


def _tonight_links(*links) -> str:
    page = copy.deepcopy(PAGE)
    page["tonight"]["lines"][0]["sources"] = [{"outlet": "x.com", "link": u} for u in links]
    return _sec(page_html(page), "tonight")


@pytest.mark.parametrize("link", [
    "https://example.com/a\n\n![](https://evil.example/x.png)\n\n# Injected",   # a blank line
    "https://example.com/a\nb", "https://example.com/a b", "https://example.com/a\tb",
    "https://example.com/a\rb", " https://example.com/a", "https://example.com/a ",
    "https://example.com/a\x00", "https://example.com/a\x07", "https://example.com/a\x7f",
    "https://example.com/a\x85",
    "https://", "http://", "https:///path", "https://?q=1", "https://#x", "https://:80/",
    "https://[::1/", "https://./",                                          # a bad host, a host with no name
])
def test_a_link_with_a_space_a_control_character_or_no_host_is_not_drawn(link):
    """(review 1) A blank line ends the HTML block st.markdown was given and shows the rest as
    Markdown; a link with no host draws an empty badge."""
    sec = _tonight_links(link)
    assert "tp-src" not in sec and "<a " not in sec
    assert "evil.example" not in sec and "Injected" not in sec
    assert _text(sec) == "Since the close, and tonight due US growth and October PCE inflation at 21:30 SGT."


def test_a_dollar_in_a_link_is_written_percent_24():
    """(review 1) Two ``$`` in one block are read as LaTeX, even inside an attribute."""
    sec = _tonight_links("https://stocktwits.com/symbol/$NVDA", "https://barchart.com/q?s=$AMD&x=$y")
    assert "$" not in sec
    assert 'href="https://stocktwits.com/symbol/%24NVDA"' in sec
    assert 'href="https://barchart.com/q?s=%24AMD&amp;x=%24y"' in sec


@pytest.mark.parametrize(("link", "name"), [
    ("https://finance.yahoo.com/a", "yahoo"), ("https://uk.finance.yahoo.com/a", "yahoo"),
    ("https://ca.investing.com/a", "investing"), ("https://za.investing.com/a", "investing"),
    ("https://www.reuters.com/a", "reuters"), ("HTTPS://WWW.Reuters.com/a", "reuters"),
    ("https://user@apnews.com:443/a", "apnews"), ("https://localhost/a", "localhost"),
])
def test_a_link_is_named_as_the_card_names_it(link, name):
    """(review 18) The card's ``_outlet`` from the link's site: no "www.", no regional prefix,
    whatever the file's ``outlet`` says."""
    sec = _tonight_links(link)
    assert re.findall(r'<a class="tp-src"[^>]*>([^<]*)</a>', sec) == [name]


def test_a_second_link_to_a_site_already_named_carries_a_number():
    """(review 18) Three Yahoo links in one line were three identical badges."""
    sec = _tonight_links("https://finance.yahoo.com/a", "https://investing.com/b",
                         "https://uk.finance.yahoo.com/c", "https://finance.yahoo.com/d",
                         "https://finance.yahoo.com/a")
    assert re.findall(r'<a class="tp-src"[^>]*>([^<]*)</a>', sec) == ["yahoo", "investing", "yahoo 2", "yahoo 3"]
    # One count per line or fact: the next fact starts again.
    page = copy.deepcopy(PAGE)
    page["fear"]["rows"]["against"] = [
        {"text": "Fact one.", "sources": [{"outlet": "", "link": "https://finance.yahoo.com/1"},
                                          {"outlet": "", "link": "https://finance.yahoo.com/2"}]},
        {"text": "Fact two.", "sources": [{"outlet": "", "link": "https://finance.yahoo.com/3"}]}]
    row = page_html(page).split("On record against it", 1)[1].split("</tr>", 1)[0]
    assert re.findall(r'<a class="tp-src"[^>]*>([^<]*)</a>', row) == ["yahoo", "yahoo 2", "yahoo"]


def test_sources_sit_under_their_own_line_note_and_view():
    out = page_html(PAGE)
    note = out.split("What the tariffs could do", 1)[1].split("How a tariff works", 1)[0]
    assert "https://apnews.com/article/x" in note                  # the note's own, before its inner note
    view = out.split('<div class="tp-view">', 1)[1].split("</div>", 1)[0]
    assert INVESTING[1] in view
    row = out.split("On record against it", 1)[1].split("</tr>", 1)[0]
    assert row.count(INVESTING[1]) == 1


def test_a_facts_links_follow_that_fact():
    """(review 6) One list at the end of the row put Yahoo beside a memory-price forecast it
    did not back. The visible words and their order are unchanged."""
    page = copy.deepcopy(PAGE)
    page["fear"]["rows"]["for"] = [
        {"text": "The odds of a December rate rise were 97% (Reuters).", "sources": [
            {"outlet": YAHOO[0], "link": YAHOO[1]}]},
        {"text": "High-yield spreads are tight.", "sources": []},
        {"text": "DRAM contract prices are still rising.", "sources": [
            {"outlet": INVESTING[0], "link": INVESTING[1]}]}]
    row = page_html(page).split("On record for it", 1)[1].split("</tr>", 1)[0]
    assert row.index("97% (Reuters).") < row.index(YAHOO[1]) < row.index("High-yield spreads")
    assert row.index("DRAM contract prices") < row.index(INVESTING[1])
    assert _text(_no_links(row)) == ("The odds of a December rate rise were 97% (Reuters). "
                                      "High-yield spreads are tight. DRAM contract prices are still rising.")


# ── Names headings and Markets (review 7) ──────────────────────────────────────────────────

def test_a_range_or_a_label_in_a_names_heading_takes_no_colour():
    page = copy.deepcopy(PAGE)
    page["names"]["blocks"][0]["head"] = "Aixtron −16.3% · guide 5-10% · Q3-2% · v1.-4% · 3.3 × usual"
    names = _sec(page_html(page), "names")
    assert re.findall(r'<span class="tp-mv [^"]+">([^<]+)</span>', names) == ["−16.3%", "+10.4%"]
    assert "5-10%" in _text(names) and "Q3-2%" in _text(names)


@pytest.mark.parametrize("markets", [
    {"rows": [], "rest": {"tag": "count", "text": ""}}, {"rest": {"tag": "count", "text": "   "}},
    {"rows": [], "rest": {"tag": "count"}}, {"rows": "x", "rest": None}, {},
])
def test_a_markets_section_with_no_row_and_no_rest_text_is_left_out(markets):
    out = page_html(dict(PAGE, markets=markets))
    assert 'data-sec="markets"' not in out and "Markets: what it means" not in out


def test_a_markets_section_with_a_row_or_a_rest_line_is_drawn():
    rest = page_html(dict(PAGE, markets={"rows": [], "rest": _line("count", "CPI is unavailable today.")}))
    assert _text(_sec(rest, "markets")) == "Markets: what it means count CPI is unavailable today."
    row = page_html(dict(PAGE, markets={"rows": [{"head": "VIX 26.4", "lines": []}],
                                        "rest": {"tag": "count", "text": ""}}))
    assert _text(_sec(row, "markets")) == "Markets: what it means VIX 26.4"


# ── colour is a claim ───────────────────────────────────────────────────────────────────

def test_only_a_names_heading_move_takes_a_colour():
    out = page_html(PAGE)
    markets = out.split('data-sec="markets"', 1)[1].split("</section>", 1)[0]
    names = out.split('data-sec="names"', 1)[1].split("</section>", 1)[0]
    assert "tp-up" not in markets and "tp-down" not in markets and "tp-mv" not in markets
    assert '<span class="tp-mv tp-down">−16.3%</span>' in names
    assert '<span class="tp-mv tp-up">+10.4%</span>' in names
    assert "tp-mv" not in out.replace(markets, "").replace(names, "")
    zero = copy.deepcopy(PAGE)
    zero["names"]["blocks"][0]["head"] = "Aixtron +0.0% · flat"
    assert "tp-mv" not in page_html(zero).split('data-sec="names"', 1)[1].split("Its own news", 1)[0]


def _tp_rules():
    css = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    block = css.split(".tp {", 1)
    assert len(block) == 2, "the trial page's CSS block is missing"
    rules = re.findall(r"([^{}@]*\.tp\b[^{}]*)\{([^{}]*)\}", ".tp {" + block[1])
    rules += re.findall(r"([^{}@]*\.tp-[^{}]*)\{([^{}]*)\}", css)
    return [(" ".join(s.split()), b) for s, b in rules]


def test_the_trial_css_carries_no_verdict_or_tone_colour():
    allowed = {
        ".tp .tp-names .tp-mv.tp-up": "color: var(--up);",
        ".tp .tp-names .tp-mv.tp-down": "color: var(--down);",
    }
    banned = ("--tone-", "--stress", "--amber", "--warn", "--up", "--down", "--pos", "--neg",
              "--brass", "--calendar", "--metric-")
    seen = set()
    rules = _tp_rules()
    assert len(rules) > 30
    for selector, body in rules:
        if selector in allowed:
            assert body.strip() == allowed[selector], f"{selector} must set the move colour and nothing else"
            seen.add(selector)
            continue
        for token in banned:
            assert token not in body, f"{selector} uses {token}"
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b", body), f"{selector} names a hex colour"
        assert ".bf" not in selector, f"{selector} touches the card"
    assert seen == set(allowed)


def _trial_block() -> str:
    block = CSS.split("Trial page (new layout, on trial)", 1)[1].split("/* ── The one briefing", 1)[0]
    return re.sub(r"/\*.*?\*/", "", block.split("*/", 1)[1], flags=re.S)


def _pc_phone() -> tuple:
    return tuple(_trial_block().split("@media (max-width: 719px) {\n  @container", 1))


def _rules(part: str) -> list:
    """``(selectors, body)`` for each rule in ``part``, the selectors split on commas."""
    return [([s.strip() for s in " ".join(sels.split()).split(",")], body)
            for sels, body in re.findall(r"([^{}@]+)\{([^{}]*)\}", part)]


def _size(sel, part):
    found = None
    for sels, body in _rules(part):
        m = re.search(r"(?<![-\w])font-size:\s*([\d.]+)px", body)
        if m and sel in sels:
            found = float(m.group(1))
    return found


def _body(sel, part) -> str:
    """Every declaration ``part`` gives ``sel``, in order."""
    return " ".join(body.strip() for sels, body in _rules(part) if sel in sels)


def test_the_trial_css_follows_the_cards_order_of_sizes():
    block = _trial_block()
    pc, phone = _pc_phone()
    assert _size(".tp .tp-h", pc) == 21 and _size(".tp .tp-h", phone) == 20
    assert _size(".tp .tp-headline", pc) == 17.5 and _size(".tp .tp-headline", phone) == 17
    assert _size(".tp .tp-text", pc) == 15 and _size(".tp .tp-tag", pc) == 12.5 and _size(".tp .tp-tag", phone) == 13
    assert "line-height: 1.62; max-width: 60ch" in pc and "line-height: 1.58" in phone
    assert _size(".tp .tp-h", pc) > _size(".tp .tp-headline", pc) > _size(".tp .tp-num", pc) \
        > _size(".tp .tp-title", pc) > _size(".tp .tp-text", pc) > _size(".tp .tp-conf", pc) > _size(".tp .tp-tag", pc)
    assert "@container (min-width: 560px)" in pc            # the tag beside the text from 560px
    assert not re.search(r"column-count|(?<![-\w])columns:", block)      # one reading column


# ── the look (review 9 and 10) ──────────────────────────────────────────────────────────────

def test_the_views_heading_keeps_its_caps_and_spacing():
    """(review 9) The site's h1-h4 rule sets both with !important."""
    pc, _ = _pc_phone()
    body = _body(".tp .tp-view-h", pc)
    assert "text-transform: uppercase !important" in body and "letter-spacing: 0.1em !important" in body


def test_the_two_container_rules_meet_at_560_without_overlap():
    block = _trial_block()
    assert re.findall(r"@container \((?:min|max)-width: [\d.]+px\)", block) == [
        "@container (min-width: 560px)", "@container (max-width: 559.98px)"]


def test_a_notes_tap_target_holds_on_any_phone_window():
    """(review 10) Whatever the container's width when the window is at most 719px."""
    _, phone = _pc_phone()
    container, rest = phone.split("\n  }\n", 1)
    media_rest = rest.split("\n}\n", 1)[0]
    assert "min-height: 44px" not in container
    assert "min-height: 44px" in _body(".tp .tp-note > summary", media_rest)


def test_an_inner_notes_body_lines_up_with_its_title():
    """(review 10) From 560px the inner note keeps its tag above its title (one text column),
    so its body, with no indent of its own, starts where its title starts."""
    pc, _ = _pc_phone()
    wide = pc.split("@container (min-width: 560px)", 1)[1]
    assert "grid-template-columns: minmax(0, 1fr) auto" in _body(".tp .tp-inner > summary", wide)
    assert "grid-column: 1" in _body(".tp .tp-inner > summary > .tp-sum", wide)
    assert _body(".tp .tp-inner .tp-body", wide) == "padding-left: 0;"
    # A line or a note with no tag keeps its text in the text's column.
    assert "grid-column: 2" in _body(".tp .tp-line > .tp-text", wide)
    assert "grid-column: 2" in _body(".tp .tp-note > summary > .tp-sum", wide)


def test_an_opened_notes_body_is_set_apart_from_the_gist():
    pc, _ = _pc_phone()
    body = _body(".tp .tp-note[open] > .tp-body", pc)
    assert "padding-top: 10px" in body and "border-top: 1px solid var(--rule)" in body


def test_the_control_clips_its_corners_and_stays_on_one_line_on_a_phone():
    control = CSS.split("Trial page (new layout, on trial)", 1)[1].split("/* the page */", 1)[0]
    control = re.sub(r"/\*.*?\*/", "", control, flags=re.S)
    pc, phone = control.split("@media (max-width: 719px) {", 1)
    assert "overflow: hidden" in _body('.st-key-bf_view [role="radiogroup"]', pc)
    assert "flex-wrap: nowrap !important" in _body('.st-key-bf_view [role="radiogroup"]', phone)
    assert "padding: 8px 10px !important" in _body('.st-key-bf_view [role="radiogroup"] > label', phone)


def test_a_source_link_is_a_caption_size_and_wide_lines_lift_on_a_phone():
    pc, phone = _pc_phone()
    assert _size(".tp .tp-src", pc) == 12.5 and _size(".tp .tp-src", phone) == 13
    for sel in (".tp .tp-title", ".tp .tp-lead", ".tp .tp-conf", ".tp .tp-headline", ".tp .tp-text"):
        assert "max-width: none" in _body(sel, phone), sel


def test_the_removal_note_names_every_file():
    """(review 5)"""
    doc = tp.__doc__
    for path in ("lib/data_loader.py", "dashboard.py", "assets/theme.css", "tests/test_trial_page.py",
                 "tests/test_logos.py"):
        assert path in doc.split("To remove the trial", 1)[1], path


# ── the Briefing page (AppTest) ─────────────────────────────────────────────────────────────

@pytest.fixture
def _offline(monkeypatch):
    monkeypatch.setattr(live_prices, "fetch_live_quotes", lambda: {})


def test_an_older_loader_kept_in_memory_never_takes_the_pages_down(_offline, monkeypatch):
    """Streamlit Cloud can re-read dashboard.py on a push and keep the old modules (2026-12-14). With a
    lib.data_loader from before the trial page there is no second view, and the site still draws."""
    from streamlit.testing.v1 import AppTest

    import lib.data_loader as dl

    monkeypatch.delattr(dl, "load_briefing_page")
    at = AppTest.from_file(str(ROOT / "dashboard.py"), default_timeout=30)
    at.run()
    assert not at.exception
    assert not [r for r in at.radio if r.key == "bf_view_choice"]
    assert any('class="bf' in m.value for m in at.markdown)


def _card_latest() -> dict:
    path = ROOT / "data" / "briefings.json"
    if not path.exists():
        pytest.skip("no briefing published in data/")
    return json.loads(path.read_text(encoding="utf-8")).get("latest") or {}


def _boot(monkeypatch, tmp_path, payload):
    """The real dashboard, with the trial file read from ``tmp_path`` (or absent)."""
    from streamlit.testing.v1 import AppTest

    if not list((ROOT / "data").glob("morning_report_*.json")):
        pytest.skip("no report data checked out")
    monkeypatch.setattr(dl, "BRIEFING_PAGE_FILE", str(tmp_path / "briefing_page.json"))
    if payload is not None:
        (tmp_path / "briefing_page.json").write_text(json.dumps(payload), encoding="utf-8")
    at = AppTest.from_file(str(ROOT / "dashboard.py"), default_timeout=30)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _md(at) -> list:
    return [str(m.value) for m in at.markdown]


def _for_the_card(latest: dict) -> dict:
    payload = _payload(report_date=latest.get("data_date"), briefing_id=latest.get("id"))
    payload["page"]["data_date"] = latest.get("data_date")
    return payload


def _trial_shown(md):
    """The trial view closes with its own line. Its ``tp-`` classes are no sign of it: the one-text briefing
    (``one_briefing.py``) draws with them too."""
    return any(tp._t(TRIAL_FOOT) in m for m in md)


def test_with_no_file_the_briefing_page_is_as_before(monkeypatch, tmp_path, _offline):
    at = _boot(monkeypatch, tmp_path, None)
    assert [r.key for r in at.radio] == ["page_nav"]
    md = _md(at)
    card = next(i for i, m in enumerate(md) if "DAILY BRIEFING" in m)
    foot = next(i for i, m in enumerate(md) if "How every figure is worked out" in m)
    strips = [i for i, m in enumerate(md) if 'class="pulse-grid"' in m]
    # The one briefing carries the live prices in its own Markets block; an older card stands under the strip.
    assert strips == ([] if 'class="ob-mk"' in md[card] else [card - 1]) and card < foot
    between = md[card + 1:foot]
    assert all('class="bh"' in m for m in between)                 # only the Earlier briefings list
    assert foot == len(md) - 1
    assert not _trial_shown(md)
    assert len(at.sidebar.children) == 0


def test_with_a_file_the_control_defaults_to_the_card_and_switches(monkeypatch, tmp_path, _offline):
    latest = _card_latest()
    at = _boot(monkeypatch, tmp_path, _for_the_card(latest))
    view = at.radio(key="bf_view_choice")
    assert list(view.options) == ["Briefing", "New layout · trial"]
    assert view.value == "Briefing"
    md = _md(at)
    assert any("DAILY BRIEFING" in m for m in md) and not _trial_shown(md)
    pulse = next(i for i, m in enumerate(md) if 'class="pulse-grid"' in m)
    assert "DAILY BRIEFING" in md[pulse + 1]                       # the control is a widget, not markdown
    view.set_value("New layout · trial").run()
    assert not at.exception, [e.value for e in at.exception]
    md = _md(at)
    assert any("Chip and AI shares fell hard" in m for m in md)
    assert any(tp._t(TRIAL_FOOT) in m for m in md)
    assert not any("DAILY BRIEFING" in m for m in md) and not any('class="bh"' in m for m in md)
    assert "How every figure is worked out" in md[-1]
    assert len(at.sidebar.children) == 0


def test_a_view_that_cannot_be_drawn_is_one_notice_and_the_page_still_renders(monkeypatch, tmp_path, _offline):
    """(review 1) A bug in the drawing never takes the Briefing page down."""
    latest = _card_latest()

    def broken(*_a, **_k):
        raise RecursionError("a file the drawing cannot handle")

    monkeypatch.setattr(tp, "trial_view_html", broken)
    at = _boot(monkeypatch, tmp_path, _for_the_card(latest))
    at.radio(key="bf_view_choice").set_value("New layout · trial").run()
    assert not at.exception, [e.value for e in at.exception]
    md = _md(at)
    notice = [m for m in md if FAILED_LINE in m]
    assert len(notice) == 1 and _boxed(notice[0])
    assert _text(notice[0]) == "New layout · trial " + FAILED_LINE
    assert "How every figure is worked out" in md[-1]


def test_a_file_for_another_day_shows_the_notice_not_its_page(monkeypatch, tmp_path, _offline):
    latest = _card_latest()
    payload = _payload(report_date="2020-01-02")
    payload["page"]["data_date"] = "2020-01-02"
    at = _boot(monkeypatch, tmp_path, payload)
    at.radio(key="bf_view_choice").set_value("New layout · trial").run()
    md = " ".join(_md(at))
    assert "No trial page yet for" in md and "Chip and AI shares" not in md
    assert latest.get("data_date") != "2020-01-02"


def test_a_refused_file_gives_no_control(monkeypatch, tmp_path, _offline):
    at = _boot(monkeypatch, tmp_path, _payload(format=2))
    assert [r.key for r in at.radio] == ["page_nav"]
