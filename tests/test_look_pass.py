"""The look and reading pass of 2026-12-04.

Owner: "make the reading more efficient (by displaying content in an efficient manner for a
person to read), as well as make it look good ... everything should be intuitive." Measured that
day on a 390 x 844 phone: the Briefing was 17,117px, no headline on the first screen, 30 boxed
source chips, the coming dates starting almost ten screens down. The rules are one block at the
end of assets/theme.css ("Look and reading pass 2026-12-04"); the markup is in
components/briefing/daily_briefing_v2.py, components/watchlist/row.py and company_profile.py.
"""
import re
from pathlib import Path

from components.briefing.daily_briefing import briefing_card_html
from components.briefing.daily_briefing_v2 import _JUMP, _LEAD_MAX, _detail_charts, _event, _lead
from components.watchlist.company_profile import company_profile_html
from components.watchlist.row import render_ticker_details_html
from lib.catalog import CLUSTER_MAP, PULSE_ORDER, RETIRED_TICKERS, TICKER_NAMES
from tests.test_briefing_card import _v2

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "assets" / "theme.css").read_text(encoding="utf-8")
PASS = re.sub(r"/\*.*?\*/", "", CSS.split("/* ── Look and reading pass 2026-12-04", 1)[1], flags=re.S)


def _card() -> str:
    return briefing_card_html(_v2(), "2026-09-28")


# ── the pinned strip of section links ───────────────────────────────────────

def test_the_strip_links_only_to_sections_that_are_on_the_card():
    html = _card()
    strip = html.split('<nav class="bf-jump"', 1)[1].split("</nav>", 1)[0]
    targets = re.findall(r'href="#(sec-[a-z]+)"', strip)
    assert targets and targets[0] == "sec-today"
    for t in targets:
        assert html.count(f'id="{t}"') == 1, t
    # a label is a word of its section's own heading
    heads = {"today": "What matters", "markets": "Markets", "movers": "Names that moved", "week": "Week ahead",
             "earnings": "Earnings", "later": "Upcoming events"}
    for label, anchor in _JUMP:
        assert label.lower()[:3] in heads[anchor].lower(), (label, heads[anchor])      # "Movers": "moved"
    # plain links to anchors on the same page: no script, no new tab
    assert "target=" not in strip and "<script" not in html


def test_the_strip_is_pinned_only_where_the_card_is_one_column():
    assert ".bf-jump { display: none; }" in PASS
    # the first block of the pass that opens with this query, to its own closing brace
    before, rest = PASS.split("@media (max-width: 1219.98px) {", 1)
    one_col = rest.split("\n}\n", 1)[0]
    assert "sticky" not in before and ".bf .bf-jump {" not in rest.split("\n}\n", 1)[1]
    assert "position: sticky; top: 0;" in one_col.split(".bf .bf-jump {", 1)[1].split("}", 1)[0]
    assert "background: var(--paper)" in one_col.split(".bf .bf-jump {", 1)[1].split("}", 1)[0]   # opaque
    assert "min-height: 44px" in one_col.split(".bf .bf-jump a {", 1)[1].split("}", 1)[0]          # a tap target
    assert ".bf .bf-sec[id] { scroll-margin-top: 46px; }" in one_col
    assert ".bf a, .bf summary { scroll-margin-top: 56px; }" in one_col        # a focused link is not under the strip
    assert ".bf .bf-jump a:focus-visible { outline: 2px solid var(--ink);" in one_col


def test_a_section_id_cannot_be_taken_for_another_class():
    # "bf-markets" matched every test and rule that looks for "bf-mark" (the tile's marker).
    assert 'id="bf-' not in _card()


# ── sources: one quiet line ─────────────────────────────────────────────────

def test_an_items_sources_are_one_line_after_its_text():
    html = _card()
    assert html.count('<span class="bf-srcl"><span class="bf-srcl-l">Source') == html.count("</a></span>") > 0
    line = html.split('<span class="bf-srcl">', 1)[1].split("</a></span>", 1)[0]
    assert line.startswith('<span class="bf-srcl-l">Source') and 'class="bf-src" href="https://' in line
    assert 'rel="noopener noreferrer"' in line
    rule = CSS.split(".bf .bf-src {", 1)[1].split("}", 1)[0]
    assert "border" not in rule and "background" not in rule            # a link, not a boxed chip
    assert "text-decoration: underline !important" in rule              # and it looks like a link
    # two wrapped rows of links: the tap areas (4px above and below a link) stay inside the 10px row gap
    assert "gap: 10px 14px" in CSS.split(".bf .bf-srcl {", 1)[1].split("}", 1)[0]
    assert '.bf-src::after { content: ""; position: absolute; inset: -4px -6px; }' in CSS


# ── the lead sentence ───────────────────────────────────────────────────────

def test_a_lead_marks_the_first_sentence_and_changes_no_word():
    text = "The fund rose 4.4%. Reuters says stocks ended mixed. It gives no reason."
    out = _lead(text)
    assert out == '<span class="bf-lead">The fund rose 4.4%.</span> Reuters says stocks ended mixed. It gives no reason.'
    assert re.sub(r"<[^>]+>", "", out) == text


def test_the_lead_is_on_the_tonight_paragraph_and_not_under_a_what_matters_headline():
    """Tried under the headlines and taken out the same day: those paragraphs are not written
    lead-first (one opened with a note on how names are counted), and the headline is the lead."""
    html = briefing_card_html(_v2(
        what_matters=[{"kind": "move", "head": "All names fell.", "detail": "First sentence. Second sentence.", "src": []}],
        tonight="Payrolls are due at 21:30 SGT. Economists expect 90,000 jobs."), "2026-09-28")
    assert '<span class="bf-det">First sentence. Second sentence. </span>' in html
    assert '<div class="bf-quiet"><span class="bf-lead">Payrolls are due at 21:30 SGT.</span> Economists expect 90,000 jobs.</div>' in html
    assert html.count("bf-lead") == 1


def test_one_sentence_or_a_very_long_first_sentence_carries_no_lead():
    assert "bf-lead" not in _lead("One sentence only.")
    long_first = "A" + "b" * _LEAD_MAX + ". Then a short one."
    assert "bf-lead" not in _lead(long_first) and re.sub(r"<[^>]+>", "", _lead(long_first)) == long_first


# ── week ahead as an agenda ─────────────────────────────────────────────────

def test_a_row_with_no_announced_time_prints_a_dash_not_its_stand_in_clock():
    row = _event({"sgt": "2026-12-04T23:00:00", "kind": "event", "what": "TSMC: groundbreaking, time not announced"})
    assert "23:00" not in row and ">—</time>" in row and "bf-notime" in row
    assert 'datetime="2026-12-04"' in row
    timed = _event({"sgt": "2026-12-04T21:30:00", "kind": "macro", "what": "US non-farm payrolls (November)"})
    assert ">21:30</time>" in timed and "bf-notime" not in timed


def test_the_key_sits_above_the_rows_it_explains():
    week = _card().split("<h3>Week ahead</h3>", 1)[1].split("</section>", 1)[0]
    assert week.index('class="bf-key"') < week.index('class="bf-wk"')
    assert week.count('class="bf-key"') == 1


def test_week_ahead_days_are_plain_rows_not_boxes():
    ev = PASS.split(".bf .bf-ev {", 1)[1].split("}", 1)[0]
    assert "grid-template-columns: 40px minmax(0, 1fr)" in ev and "color-mix" not in ev      # no tinted box
    # the rail stops 5px short of the row at each end, so rows that follow each other do not fuse
    assert "/ 3px calc(100% - 10px) no-repeat" in ev
    # the key shows the same plain rail
    assert ".bf .bf-key span::before { width: 3px; height: 12px; border: 0; background: var(--bf-k);" in PASS
    # a row with no announced time keeps its kind's colour on the dash
    assert "bf-notime time" not in PASS
    # no rule in the stylesheet sets Week ahead as a grid or gives a day a box of its own
    rules = re.findall(r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", CSS, flags=re.S))
    week = [body for sel, body in rules if "bf-wk" in sel or "bf-day" in sel]
    assert len(week) == 3
    assert not any(word in body for body in week for word in ("grid", "background", "padding", "box-shadow"))


# ── folds ───────────────────────────────────────────────────────────────────

def test_the_second_month_is_open_in_two_columns_and_a_drawer_in_one():
    assert ".bf .bf-later-wide { display: none; }" in PASS
    wide = PASS.split(".bf .bf-later-wide { display: none; }", 1)[1].split("@media (min-width: 1220px) {", 1)[1].split("\n}", 1)[0]
    assert ".bf .bf-later-wide { display: block; }" in wide and ".bf .bf-later-fold { display: none; }" in wide
    far = _card().split("<h3>Upcoming events</h3>", 1)[1].split("</section>", 1)[0]
    open_form = far.split('<div class="bf-later bf-later-wide">', 1)[1].split("</div>", 1)[0]
    fold = far.split('<details class="bf-later bf-later-fold">', 1)[1].split("</details>", 1)[0]
    # the same rows in both forms, and the drawer's line says how many dates it holds
    assert re.findall(r"<li>.*?</li>", open_form) == re.findall(r"<li>.*?</li>", fold) != []
    assert re.search(r'</b> <span class="bf-nw">\d+ dates?, ', fold.split("</summary>", 1)[0])


def test_the_eps_chart_is_behind_a_tap_with_no_second_key():
    quarters = [{"quarter_end": f"2026-{m:02d}-28", "announce_date": f"2026-{m + 1:02d}-20", "eps_actual": 1.0 + m / 10,
                 "eps_estimate": 1.0, "revenue_actual": 10e9 + m * 1e9, "revenue_estimate": 10e9} for m in (1, 4, 7, 10)]
    html = _detail_charts("NVDA", {}, {}, {"NVDA": quarters})
    assert html.count("Revenue") >= 1 and html.count('class="ec-key"') == 1          # both charts drew, one key
    assert '<details class="bf-more"><summary>Earnings per share by quarter</summary><div class="ec-block">' in html
    assert html.index('class="ec-key"') < html.index('<details class="bf-more">')
    assert "Earnings per share" in html.split('<details class="bf-more">', 1)[1]


# ── the Watchlist ───────────────────────────────────────────────────────────

def test_every_listed_company_has_a_short_name():
    active = {t for t in CLUSTER_MAP if t not in RETIRED_TICKERS}
    assert not sorted(t for t in active if not TICKER_NAMES.get(t))


def test_a_row_names_its_company_then_the_ticker():
    row = render_ticker_details_html("000660_KS", {"price": 1253000, "currency": "KRW", "chg_pct": -5.65})
    tick = row.split('<div class="tk-tick">', 1)[1].split('<div class="tk-last">', 1)[0]
    assert '<span class="tk-co">SK Hynix</span></div><div class="tk-sym">000660.KS</div>' in tick
    assert tick.index("tk-co") < tick.index("tk-sym") < tick.index("tk-tick-cluster")
    assert "tk-sym" not in render_ticker_details_html("AMD", {"price": 1.0})        # one word is not printed twice
    unnamed = render_ticker_details_html("ZZZZ", {"price": 1.0})
    assert '<span class="tk-co">ZZZZ</span>' in unnamed and "tk-sym" not in unnamed


def test_the_quote_strip_colours_only_prices_a_reader_can_hold():
    flags = {key: inverse for key, _, inverse in PULSE_ORDER}
    assert flags["VIX"] is None and flags["US10Y"] is None and flags["USDSGD"] is None
    assert flags["SPY"] is False and flags["QQQ"] is False and flags["SOXX"] is False


def test_the_profiles_parts_are_drawers_and_the_revenue_mix_is_open():
    card = {"name": "Example Co", "what_they_do": "Makes things.",
            "revenue_mix": {"period": "FY2026", "segments": [{"name": "Chips", "pct": 80.0}]},
            "geography": None,
            "customers": {"summary": "Two customers.", "named": []},
            "changes": [], "last_checked": "2026-12-01", "sources": []}
    html = company_profile_html(card)
    assert '<details class="cp-fold" open><summary class="dd-section">Revenue mix — FY2026</summary>' in html
    # a part with nothing in it is not a drawer: its one line is in view
    assert '<div class="dd-section cp-plain-h">Revenue by region</div><div class="cp-caption">Not disclosed by the company.</div>' in html
    assert '<div class="dd-section cp-plain-h">Changes to the business — last 12 months</div>' in html
    assert '<details class="cp-fold"><summary class="dd-section">Customers</summary>' in html
    assert html.count('<details class="cp-fold" open>') == 1


# ── the palette ─────────────────────────────────────────────────────────────

def _hex(token):
    return re.search(rf"{token}:\s*(#[0-9a-f]{{6}})", CSS).group(1)


def _contrast(a, b):
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_what_is_read_is_bright_and_no_label_is_faint():
    """Owner 2026-12-25: "using grey text for content ... makes it hard to read through"; then, of the
    cool dark scheme: "B seems nice, but ... we should also be targeting the font colour being not
    suitable for reading". A sentence is 14:1 or more on the page, a label or a move 7:1 or more, and
    on a panel no more than a shade less."""
    page, panel = _hex("--bg-dark"), _hex("--surface-dark")
    for token in ("--text-dark", "--text-2-dark"):
        assert _contrast(_hex(token), page) >= 14 and _contrast(_hex(token), panel) >= 13, token
    for token in ("--text-3-dark", "--color-text-muted", "--accent-dark", "--eyebrow-dark", "--up-dark", "--down-dark"):
        assert _contrast(_hex(token), page) >= 7 and _contrast(_hex(token), panel) >= 6.8, token


def test_streamlits_own_widgets_take_the_pages_colours():
    conf = (Path(__file__).resolve().parent.parent / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    for key, token in (("primaryColor", "--accent-dark"), ("backgroundColor", "--bg-dark"),
                       ("secondaryBackgroundColor", "--surface-dark"), ("textColor", "--text-dark")):
        assert re.search(rf'(?m)^{key} = "{_hex(token)}"', conf), key


def test_price_data_and_after_the_data_do_not_share_a_colour_on_the_card():
    """A first build set both brass: "Biggest move" (in the day's prices) and "After the data"
    (not in them) had the same rail and label. --brass is the site's blue since 2026-12-25, a shade
    from the indigo of the prices, so "After the data" takes the gold."""
    kinds = dict(re.findall(r'\.bf \[data-kind="(\w+)"\][^{]*\{ --bf-k: var\((--[\w-]+)\); \}', CSS))
    move = re.search(r'\.bf \[data-kind="move"\], \.bf \[data-kind="price"\] \{ --bf-k: var\((--[\w-]+)\); \}', CSS).group(1)
    assert kinds["after"] == "--metric-cost" and move == "--metric-input"
    assert len({kinds["macro"], kinds["earnings"], kinds["after"], move}) == 4


def test_the_passs_text_sizes_stay_inside_the_cards_order():
    """tests/test_briefing_type.py reads the type block only, which ends where this block
    begins. Nothing this block sets on the card is larger than a sentence (15px), except the
    phone's date; a section heading (21px) and an item's headline (17.5px) stay above all of it."""
    own = CSS.split("/* ── Look and reading pass 2026-12-04", 1)[1].split("/* ── Trial page", 1)[0]
    own = re.sub(r"/\*.*?\*/", "", own, flags=re.S)
    card_rules = re.findall(r"(^[^{}\n]*\.bf[^{]*)\{([^}]*)\}", own, flags=re.M)
    sizes = {float(m) for _, body in card_rules for m in re.findall(r"font-size:\s*([\d.]+)px", body)}
    assert sizes and max(sizes - {24.0}) <= 15 and min(sizes) >= 12
    assert ".bf .bf-quiet { margin: 10px 0 6px; font-size: 14px;" in PASS            # a row's size, not a sentence's


def test_a_closed_row_names_its_group_where_no_heading_does():
    # Under group headings the group is not repeated beside a named company; the rule asks for a heading.
    assert ".tk-scroll:has(> .tk-group) .tk-tick-cluster { display: none; }" in PASS
    hides = re.findall(r"^[^{}\n]*tk-tick-cluster[^{]*\{[^}]*display: none[^}]*\}", PASS, flags=re.M)
    assert hides and all(":has(> .tk-group)" in h for h in hides)


def test_a_pc_rows_figures_keep_fixed_slots():
    pc = PASS.split("@media (min-width: 1160px) {", 1)[1].split("\n}\n", 1)[0]
    assert "details.tk-details > summary > .tk-earn { display: grid; grid-template-columns: minmax(0, 1fr) 84px;" in pc
    assert "details.tk-details > summary > .tk-last { display: grid; grid-template-columns: minmax(0, 1fr) 58px 84px;" in pc


# ── narrow phones (320 and 360px), found by measuring the build ─────────────

def test_a_phone_row_is_two_flex_lines_so_the_name_cannot_run_under_the_price():
    """As grid tracks the name and the price overlapped at 320 and 360px, and a track sized to
    the price pushed the page sideways there. Line 1 is flex: the name takes what the price
    leaves. The zero-height ::after ends the line."""
    phone = PASS.split("@media (max-width: 719px) {")[2]
    assert "details.tk-details > summary { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0 8px; }" in phone
    assert 'details.tk-details > summary::after { content: ""; order: 3; flex: 0 0 100%; height: 0; }' in phone
    assert "details.tk-details > summary > div:nth-child(1) { order: 1; flex: 1 1 0; min-width: 0; }" in phone
    assert "details.tk-details > summary > div:nth-child(2) { order: 2; flex: none; }" in phone
    # the three figures of line 2 keep fixed widths, so they line up down the page
    for n, order, px in ((3, 4, 66), (4, 5, 72), (6, 6, 44)):
        assert f"details.tk-details > summary > div:nth-child({n}) {{ order: {order}; flex: 0 0 {px}px; }}" in phone


def test_the_cards_date_line_may_wrap_on_a_narrow_phone():
    # Held on one line, the date and its chips pushed the page 51px sideways at 320px.
    top = PASS.split(".bf .bf-mast-top:not(:has([data-stale])) {", 1)[1].split("}", 1)[0]
    assert "nowrap" not in top
