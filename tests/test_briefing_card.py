"""Briefing · Daily briefing card + the null-safety a data-only report needs.

The card renders MarketReport's hand-written daily briefing (``data/briefings.json``,
``scripts/briefing.py publish``). Pins: silent when absent, sections in reading order,
sources linked, staleness stated, escaping.
"""
from __future__ import annotations

from components.briefing.daily_briefing import briefing_card_html, briefing_history_html


def _payload(**over):
    latest = {
        "id": "20260925T010000Z", "ts_sgt": "2026-09-25T13:10:00+08:00", "data_date": "2026-09-25",
        "what_matters": ["10-year yield 5.16% (+5bp).", "Micron reports Wed 30 Sep after the close."],
        "sections": {"data_notes": "Coverage 33/33.", "overnight": "META +4.5% (1.7 sigma).",
                     "earnings": "None out.", "extra_bit": "An unlisted section."},
        "sources": [{"title": "Yahoo Finance live", "url": "https://finance.yahoo.com/x", "date": "2026-09-24"},
                    {"title": "Shipped report", "url": "file:market_data/morning_report_2026-09-25.json"}],
    }
    latest.update(over)
    return {"schema": 1, "latest": latest, "recent": []}


def test_silent_when_nothing_published():
    assert briefing_card_html({}) == ""
    assert briefing_card_html({"latest": {"what_matters": [], "sections": {}}}) == ""


def test_sections_render_in_reading_order_with_sources():
    html = briefing_card_html(_payload(), "2026-09-25")
    assert "DAILY BRIEFING · 2026-09-25" in html and "TODAY" in html and "STALE" not in html
    order = [html.index(s) for s in ("What matters", "Overnight", "Earnings", "Data notes", "Extra bit")]
    assert order == sorted(order)
    assert 'href="https://finance.yahoo.com/x"' in html
    assert "Shipped report" in html and 'href="file:' not in html        # repo paths are not links
    assert "Information, not advice" in html


def test_staleness_is_stated_not_implied():
    html = briefing_card_html(_payload(), "2026-09-28")
    assert "STALE" in html and "older than the report on screen (2026-09-28)" in html
    assert 'data-stale="1"' in html


def test_revision_is_marked():
    assert "revised" in briefing_card_html(_payload(revises="20260925T000000Z"), "2026-09-25")


def test_text_is_escaped():
    html = briefing_card_html(_payload(what_matters=["<script>alert(1)</script>"]), "2026-09-25")
    assert "<script>" not in html


def test_terminology_model_off_notice_gave_way_to_the_era_line():
    # The 09-28 "Report model switched off" section explained which labels and
    # writeups were mechanical; neither renders since 2026-10-01, so the dated
    # era line (components.terminology_content.era_line_html) replaced it.
    from components.terminology import SECTIONS
    assert "report-model-off" not in {s["id"] for s in SECTIONS}


# ── record v2 (MarketReport spec 2026-09-28-briefing-card-v2.md) ─────────────

def _series(above: list, n: int = 20, mid=None, end: str = "2026-09-28") -> list:
    """A ``numbers.breadth`` series: one report a weekday, ending on ``end``, with ``above`` of ``n``
    names above their 50-day average in each. ``mid`` is the middle name's distance from its
    50-day average in each report (a list), or one figure for all of them; -5.0 when not given."""
    import datetime as dt
    day, days = dt.date.fromisoformat(end), []
    while len(days) < len(above):
        if day.weekday() < 5:
            days.append(day.isoformat())
        day -= dt.timedelta(days=1)
    mids = mid if isinstance(mid, list) else [-5.0 if mid is None else mid] * len(above)
    return [{"date": d, "n": n, "above": a, "mid": m} for d, a, m in zip(reversed(days), above, mids, strict=True)]


def _v2(**over):
    latest = {
        "schema": 2, "id": "20260928T044233Z", "ts_sgt": "2026-09-28T12:42:33+08:00", "data_date": "2026-09-28",
        "as_of": [{"label": "US prices", "when": "Fri 25 Sep close", "note": "Every US move"}],
        "what_matters": [{"kind": "earnings", "tag_note": "in 2 days", "head": "Micron reports Thu 1 Oct.",
                          "detail": "Consensus under Earnings."},
                         {"kind": "after", "head": "Hormuz headline.", "detail": "Not in Friday's prices.", "src": [1]}],
        "after_data": [{"lead": "Oil Monday:", "text": "Brent +1.8%.", "src": [1]}],
        "tape_note": "Quiet tape.",
        "movers": [{"key": "MSFT", "why": "Copilot overhaul.", "why_state": "found", "src": [1]},
                   {"key": "U11_SI", "why": "No reported cause found.", "why_state": "none_found"},
                   {"key": "000660_KS", "why": "Holiday catch-up.", "why_state": "found", "size_note": "size not comparable"}],
        "group_notes": {"KRX": "vs the 23 Sep close"},
        "tonight": "No scheduled US release.",
        "calendar": [{"sgt": "2026-09-29T22:00", "kind": "macro", "what": "JOLTS (Aug)", "impact": "medium"},
                     {"sgt": "2026-10-01T04:05", "kind": "earnings", "what": "Micron FQ4", "impact": "high"}],
        "rechecks": [{"date": "2026-10-01", "items": [{"name": "Palantir", "q": "Maven by 30 Sep?"}]}],
        "earnings": {"coming": [{"key": "MU", "period": "fiscal Q4", "when_sgt": "2026-10-01T04:05",
                                 "revenue": {"consensus": 51.2, "guide_low": 49.0, "guide_high": 51.0,
                                             "range_low": 46.9, "range_high": 59.8, "analysts": 35}}]},
        "data_notes": "Clean day.",
        "sources": [{"title": "Report", "url": "file:market_data/morning_report_2026-09-28.json"},
                    {"title": "Oil story (CNBC)", "url": "https://www.cnbc.com/x", "date": "2026-09-28"}],
        "numbers": {
            "tape": [{"name": "SPY", "chg_pct": 0.54, "5d_pct": 1.3, "x_usual": 0.8, "level": None, "bp": None},
                     {"name": "US10Y", "chg_pct": 0.43, "5d_pct": 3.7, "x_usual": 0.5, "level": 5.18, "bp": 2}],
            "movers": {"MSFT": {"name": "Microsoft", "market": "US", "chg_pct": 3.66, "x_usual": 2.1, "vol_ratio": 1.6},
                       "U11_SI": {"name": "UOB", "market": "SGX", "chg_pct": 2.14, "x_usual": 2.0, "vol_ratio": 0.72},
                       "000660_KS": {"name": "SK Hynix", "market": "KRX", "chg_pct": -4.1, "x_usual": 0.5,
                                     "vol_ratio": 0.67}},
            "also_moved": [{"key": "WRD", "name": "WeRide", "chg_pct": -4.49, "x_usual": 1.4, "vol_ratio": 1.27}],
            "breadth": _series([15, 14, 12, 9, 6, 4]),
            "names": {"MU": "Micron"},
            "further_out": [{"date": "2026-10-14", "kind": "macro", "what": "CPI Report (September)", "later": False},
                            {"date": "2026-10-14", "kind": "earnings", "key": "ASML", "what": "ASML", "later": False},
                            {"date": "2026-10-28", "kind": "macro", "what": "FOMC Rate Decision", "later": False},
                            {"date": "2026-10-12", "kind": "event", "what": "OCP Global Summit 2026",
                             "end_date": "2026-10-15", "later": False},
                            {"date": "2026-10-20", "kind": "earnings", "what": "Oracle", "later": False,
                             "read_across": ["Nvidia", "CoreWeave"]},
                            {"date": "2026-11-03", "kind": "earnings", "key": "AMD", "what": "AMD", "later": True},
                            {"date": "2026-11-17", "kind": "earnings", "key": "NVDA", "what": "Nvidia", "later": True}],
            "health": {"fetched": 33, "expected": 33, "stale_tickers": [], "latch_active": False,
                       "last_us_session": "2026-09-25", "holes": []},
        },
    }
    latest.update(over)
    return {"schema": 1, "latest": latest, "recent": []}


def test_v2_renders_in_reading_order():
    html = briefing_card_html(_v2(), "2026-09-28")
    # The chart follows names that moved in the markup since 2026-11-24 (a phone and a tablet read
    # it there; a PC places it under both columns by grid).
    heads = [f"<h3>{s}</h3>" for s in ("What matters", "After the data", "Markets", "Names that moved",
                                        "The watchlist through time", "Week ahead", "Earnings", "Upcoming events",
                                        "Data notes",
                                        "All sources")]
    order = [html.index(s) for s in ["Monday 28 September", *heads, "Information, not advice"]]
    assert order == sorted(order)
    assert "Overnight" not in html                                     # not the v1 renderer
    assert "The tape" not in html and "stocks, rates, dollar, oil, gold" in html   # plain name (owner 09-29)


def test_v2_movers_group_by_market_and_keep_searched_apart_from_not_looked_up():
    html = briefing_card_html(_v2(), "2026-09-28")
    assert html.index("US · Fri 25 Sep close") < html.index("Singapore") < html.index("Korea")
    assert "vs the 23 Sep close" in html and "size not comparable" in html and "2.1× usual" in html
    assert 'class="bf-why bf-none"' in html                           # searched, nothing found
    assert "Also moved, not looked up:" in html and "WeRide" in html  # never searched
    assert "−4.10%" in html                                           # true minus, no hue


def test_v2_sources_are_chips_where_used_and_repo_paths_are_not_links():
    html = briefing_card_html(_v2(), "2026-09-28")
    assert html.count('class="bf-src" href="https://www.cnbc.com/x"') >= 2
    assert ">CNBC <sup>28 Sep</sup>" in html
    assert 'href="file:' not in html


def test_v2_week_and_earnings_and_chart():
    html = briefing_card_html(_v2(), "2026-09-28")
    assert "Tonight" in html and "No scheduled US release." in html and "JOLTS (Aug)" in html
    # The key says what each kind holds: "event" is any company, court, conference or market date,
    # "macro" a data release or a policy date (the key said "Conference" and "Macro release" until 2026-12-03).
    assert '<span data-kind="event">Company &amp; other dates</span>' in html
    assert '<span data-kind="macro">Economy &amp; policy</span>' in html
    assert '<span data-kind="earnings">Earnings</span>' in html
    assert ">Conference<" not in html and ">Macro release<" not in html
    assert "Catalyst rechecks due:</b> 1 item across 1 date" in html
    assert "~$51.2B" in html and "$50.0B ± 1.0" in html and "analysts 51.2" in html
    assert "Analysts expect" in html and "Company forecast" in html and "Analyst estimates" in html
    for jargon in ("Consensus revenue", "Company guide", "consensus 51.2", "expected 51.2", ">EPS<"):
        assert jargon not in html, jargon                                   # plain labels (owner 09-29)
    assert "Above their 50-day average" in html and "4 of 20" in html
    assert "Middle name, from its 50-day average" in html and "RSI under 30" not in html
    assert "all clear" in html and "bf-fault" not in html


def test_calendar_sections_share_the_rose_marker():
    """Owner 2026-09-30: 'a nicer colour instead of grey' for Upcoming events; Week ahead holds the
    same kind of thing, so both carry it — on the heading marker only, never through --bf-k."""
    import pathlib
    import re
    html = briefing_card_html(_v2(data_date="2026-09-28"), "2026-09-28", _earnings_map())
    cal = re.findall(r'<section class="bf-sec bf-cal"[^>]*><div class="bf-sh"><h3>(.*?)</h3>', html)
    assert cal == ["Week ahead", "Upcoming events"]
    css = (pathlib.Path(__file__).resolve().parents[1] / "assets" / "theme.css").read_text(encoding="utf-8")
    assert ".bf .bf-cal > .bf-sh h3::before { background: var(--calendar); }" in css
    assert "--calendar:var(--calendar-dark);" in css
    assert not re.search(r"--bf-k:\s*var\(--calendar\)", css)


def test_v2_further_out_groups_by_date_and_names_the_estimate_caveat():
    html = briefing_card_html(_v2(), "2026-09-28")
    far = html[html.index("<h3>Upcoming events</h3>"):html.index("<h3>Data notes</h3>")]
    # The second month is on the card twice, and the stylesheet shows one: open in the two-column
    # card, a closed drawer where the card is one column (look pass 2026-12-04).
    soon, later = far.split('<div class="bf-later bf-later-wide">')
    assert '<details class="bf-later bf-later-fold"><summary><b>Later · 31–60 days · less certain</b> ' in later
    assert soon.count("<li>") == 4 and "Wed 14 Oct" in soon and "Wed 28 Oct" in soon
    assert '<b data-kind="event">OCP Global Summit 2026<small>to Thu 15 Oct</small></b>' in soon
    assert "Oracle earnings<small>not held · moves Nvidia, CoreWeave</small>" in soon
    assert "Later · 31–60 days · less certain" in later and "often estimates" in later
    assert "Nvidia earnings" in later and "AMD" not in soon
    # The first month's dates are static, visible without a click. Two drawers follow: the second
    # month's form for a one-column card (2026-12-04) and the source note (2026-11-24).
    assert "<details" not in soon and far.count("<details") == 2
    assert '<b data-kind="earnings">ASML earnings</b>' in far and '<b data-kind="macro">FOMC Rate Decision</b>' in far
    assert "Yahoo itself calls an estimate" in far and "an unmarked one can still move" in far
    none = _v2()
    none["latest"]["numbers"].pop("further_out")
    assert "Upcoming events" not in briefing_card_html(none, "2026-09-28")   # older records: section absent


def test_v2_flags_a_real_data_fault_only():
    bad = _v2()
    bad["latest"]["numbers"]["health"].update(stale_tickers=["D05_SI"], latch_active=True)
    html = briefing_card_html(bad, "2026-09-28")
    assert html.count("bf-ok bf-fault") == 2 and "2 to check" in html


def test_v2_staleness_and_escaping():
    html = briefing_card_html(_v2(what_matters=[{"kind": "move", "head": "<script>x</script>"}]), "2026-09-30")
    assert "<script>" not in html
    assert 'data-stale="1"' in html and "older than the report on screen (2026-09-30)" in html


def test_v2_card_css_never_puts_a_verdict_colour_on_this_surface():
    # Colour is a claim: no .bf- rule may reference a good/bad token; --stress (the data-condition
    # colour) is for two chips only: the data-fault chip, and since 2026-11-23 (owner) the chip of a
    # briefing that is older than the report on screen. Since 2026-11-24 (owner) the price-move pair
    # --up / --down is allowed in exactly two rules, and each names the three elements that may carry
    # a direction (a Markets tile's figure, a mover's move, an also-moved row's move), so no class
    # on any other element can pick the colour up (tests/test_briefing_type.py says which figures
    # get the class). The hex values stay banned everywhere.
    import pathlib
    import re

    css = (pathlib.Path(__file__).resolve().parents[1] / "assets" / "theme.css").read_text(encoding="utf-8")
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)                  # a comment cannot hide or split a selector
    rules = re.findall(r"([^{}]*\.bf\b[^{}]*)\{([^}]*)\}", css)     # .bf-x and the .bf-scoped kind hues
    assert rules, "briefing v2 CSS not found"
    banned = ("--up", "--down", "--buy", "--accumulate", "--watch", "--caution", "--avoid",
              "#22c55e", "#ef4444", "#4ade80", "#f87171")
    direction = {
        ".bf .bf-v.bf-up, .bf .bf-mv.bf-up, .bf .bf-also-m.bf-up": "color: var(--up);",
        ".bf .bf-v.bf-down, .bf .bf-mv.bf-down, .bf .bf-also-m.bf-down": "color: var(--down);",
        # Since 2026-12-14 (owner, "go ahead with your recommendations"): the dots of the strip of
        # every name's day move (components/briefing/day_strip.py), the direction of a price move too.
        ".bf .ds-dot.ds-up": "color: var(--up);",
        ".bf .ds-dot.ds-down": "color: var(--down);",
        # Since 2026-12-25: a company's day move beside its name in the day's page (components/briefing/day_page.py).
        ".dp-nm .bf-up": "color: var(--up);",
        ".dp-nm .bf-down": "color: var(--down);",
    }
    seen = set()
    for selector, body in rules:
        name = " ".join(selector.split())
        if name in direction:
            assert body.strip() == direction[name], f"{name} must set the move colour and nothing else"
            seen.add(name)
            continue
        for token in banned:
            assert token not in body, f"{selector.strip()} uses {token}"
        if "--stress" in body:
            allowed = "bf-fault" in selector or 'bf-state[data-stale="1"]' in selector
            assert allowed, f"{selector.strip()} uses --stress outside the fault chip and the stale chip"
    assert seen == set(direction), "the two move-colour rules are missing"


def test_v2_stale_chip_takes_the_data_condition_colour():
    # A briefing older than the report on screen sits under newer prices; its chip must not look
    # like the neutral "Revised" / "Written" chips beside it.
    import pathlib
    import re

    css = (pathlib.Path(__file__).resolve().parents[1] / "assets" / "theme.css").read_text(encoding="utf-8")
    rule = re.search(r'\.bf-chip\.bf-state\[data-stale="1"\]\s*\{([^}]*)\}', css)
    assert rule, "no rule for the stale chip"
    assert "color: var(--stress)" in rule.group(1)


def _earnings_map():
    def r(qe, rev=None, rev_est=None, eps=None, eps_est=None, ann=None):
        return {"ticker": "", "quarter_end": qe, "revenue_actual": rev, "revenue_estimate": rev_est,
                "eps_actual": eps, "eps_estimate": eps_est, "announce_date": ann}
    mu = [r("2026-08-31", rev_est=51.35e9, eps_est=31.71, ann="2026-09-30"), r("2026-05-31", 41.456e9, eps=25.11, eps_est=20.69),
          r("2026-02-28", 23.86e9, eps=12.2, eps_est=9.16), r("2025-11-30", 13.643e9, eps=4.78, eps_est=3.96)]
    goog = [r("2026-09-30", rev_est=123.9e9, eps_est=2.9, ann="2026-10-02"), r("2026-06-30", 110.0e9, eps=2.7),
            r("2026-03-31", 100.0e9, eps=2.5), r("2025-12-31", 96.0e9, eps=2.4)]
    far = [r("2026-09-30", rev_est=10e9, eps_est=1.0, ann="2026-10-20"), r("2026-06-30", 9e9, eps=0.9), r("2026-03-31", 8e9, eps=0.8)]
    return {"MU": mu, "GOOG": goog, "AMZN": far}


def test_v2_earnings_detail_draws_charts_and_the_week_grid_lists_the_rest():
    html = briefing_card_html(_v2(data_date="2026-09-28"), "2026-09-28", _earnings_map())
    earn = html[html.index("<h3>Earnings</h3>"):html.index("<h3>Upcoming events</h3>")]
    assert earn.count('class="ec"') == 2 and "bf-rbar" not in earn          # revenue + EPS charts, no flat range bars
    assert "~51.2" in earn                                                  # the coming bar uses the briefing's own consensus
    assert "company forecast ~+20.6%" in earn and "company's own forecast" in earn
    assert "Reporting in the next 7 days" in earn and "GOOG" in earn         # within 7 days, not written up
    assert earn.count('class="bf-eg"') == 1 and "AMZN" not in earn          # MU is written up; AMZN is 22 days out


def test_v2_week_grid_reads_a_nan_actual_as_not_yet_reported():
    """The loaded earnings file marks a quarter that has not reported with NaN, not None
    (`load_earnings_map` hands on the CSV's empty cells as they are). The grid must count it
    as coming: until 2026-11-24 it did not, so on the live site the grid never drew, and an
    outside review then proposed testing for None alone, which would have hidden it again."""
    emap = _earnings_map()
    for recs in emap.values():
        for rec in recs:
            for k, v in rec.items():
                if v is None and k != "announce_date":
                    rec[k] = float("nan")
    html = briefing_card_html(_v2(data_date="2026-09-28"), "2026-09-28", emap)
    earn = html[html.index("<h3>Earnings</h3>"):html.index("<h3>Upcoming events</h3>")]
    assert "Reporting in the next 7 days" in earn and "GOOG" in earn
    assert earn.count('class="bf-eg"') == 1 and "AMZN" not in earn and "nan" not in earn.lower()


def test_v2_earnings_falls_back_to_range_bars_without_history():
    html = briefing_card_html(_v2(), "2026-09-28")
    assert "bf-rbar" in html and "Reporting in the next 7 days" not in html


# ── Earlier briefings (the publish index, ``recent``) ──
_RECENT = [
    {"id": "20261001T041312Z", "data_date": "2026-10-01", "headline": "Micron beat."},
    {"id": "20260930T061732Z", "data_date": "2026-09-30", "headline": "Micron reports Thursday (rev)."},
    {"id": "20260930T061723Z", "data_date": "2026-09-30", "headline": "Micron reports Thursday."},
    {"id": "20260930T041332Z", "data_date": "2026-09-30", "headline": "Micron reports Thursday."},
    {"id": "20260929T043137Z", "data_date": "2026-09-29", "headline": "Micron reports Thu 1 Oct, $ < 5."},
]


def _hist_payload(recent=_RECENT, data_date="2026-10-01"):
    return {"schema": 1, "latest": {"data_date": data_date}, "recent": recent}


def test_history_is_one_line_per_earlier_date_newest_publish_standing():
    html = briefing_history_html(_hist_payload())
    assert html.count('class="bh-row"') == 2
    assert "Micron beat." not in html                 # the card above is that day
    assert "Micron reports Thursday (rev)." in html   # the newest 09-30 publish stands
    assert "Micron reports Thursday.<" not in html
    assert html.index("Wed 30 Sep") < html.index("Tue 29 Sep")


def test_history_shows_the_publish_time_in_sgt_and_escapes():
    html = briefing_history_html(_hist_payload())
    assert "Wed 30 Sep · 14:17 SGT" in html           # 06:17:32Z + 8h
    assert "Tue 29 Sep · 12:31 SGT" in html
    assert "&#36; &lt; 5" in html and "$ <" not in html


def test_history_silent_without_earlier_entries():
    assert briefing_history_html({}) == ""
    assert briefing_history_html(_hist_payload(recent=[])) == ""
    assert briefing_history_html(_hist_payload(recent=_RECENT[:1])) == ""
    assert briefing_history_html(_hist_payload(recent="x")) == ""
    assert briefing_history_html(_hist_payload(recent=[{"id": "x", "data_date": "2026-09-30"}])) == ""


def test_history_with_a_bad_id_drops_only_the_time():
    html = briefing_history_html(_hist_payload(
        recent=[{"id": "bad", "data_date": "2026-09-30", "headline": "H"}]))
    assert '<span class="bh-when">Wed 30 Sep</span>' in html


# ── 2026-11-20: levels on the Markets tiles, the VIX note, a latched day (MarketReport §131 (d)) ──

def _with_tape(tape, **over):
    payload = _v2(**over)
    payload["latest"]["numbers"]["tape"] = tape
    return payload


def test_vix_tile_leads_with_the_level_and_says_when_it_is_the_highest():
    """The VIX closed at 28.44 on 2026-11-19, 70% up in a month, and the tile read "+15.80%"."""
    tape = [{"name": "SPY", "chg_pct": -1.96, "5d_pct": -5.45, "x_usual": 2.0, "level": None, "bp": None,
             "price": 715.87, "mo_pct": -7.4, "mark": None},
            {"name": "VIX", "chg_pct": 15.8, "5d_pct": 52.09, "x_usual": 1.3, "level": None, "bp": None,
             "price": 28.44, "mo_pct": 70.5,
             "mark": {"word": "highest", "reports": 168, "since": "2026-03-31", "basis_from": None}},
            {"name": "USDSGD", "chg_pct": 0.18, "5d_pct": 0.38, "x_usual": 1.0, "level": None, "bp": None,
             "price": 1.2918, "mo_pct": 1.15,
             "mark": {"word": "highest", "reports": 37, "since": None, "basis_from": None}},
            {"name": "US10Y", "chg_pct": -0.28, "5d_pct": -1.0, "x_usual": 0.3, "level": 5.05, "bp": -1,
             "price": 5.05, "mo_pct": -1.83, "mark": None}]
    html = briefing_card_html(_with_tape(tape), "2026-09-28")
    assert '<span class="bf-v">28.44<small>+15.80%</small></span>' in html           # level first, change beside it
    assert ('<span class="bf-nw">1.3× usual</span> · <span class="bf-nw">5d +52.1%</span> · '
            '<span class="bf-nw">1mo +70.5%</span>') in html
    assert '<span class="bf-s bf-mark">Highest since the 31 Mar report</span>' in html
    assert '<span class="bf-v">1.2918<small>+0.18%</small></span>' in html
    assert '<span class="bf-s bf-mark">Highest in the 37 reports before it</span>' in html
    assert '<span class="bf-v bf-down">−1.96%</span>' in html                          # an ETF price is not a level to read
    assert '<span class="bf-v">5.05%<small>−1bp</small></span>' in html               # the yield keeps its own form
    assert html.count("bf-mark") == 2
    assert "this site’s own earlier daily reports, not with all history" in html        # what "highest" is measured against
    assert "March 2026" not in html                                                     # USD/SGD's series is shorter


def test_tiles_from_an_older_record_render_as_before():
    html = briefing_card_html(_v2(), "2026-09-28")                     # no price / mo_pct / mark keys
    assert ('<span class="bf-v bf-up">+0.54%</span><span class="bf-s"><span class="bf-nw">0.8× usual</span> · '
            '<span class="bf-nw">5d +1.3%</span></span></div>') in html
    assert "bf-mark" not in html and "bf-vix" not in html
    assert "Numbers: morning report</p>" in html and "earlier daily reports" not in html   # no marker, no note on it


def test_vix_note_sits_under_the_tiles_with_its_source():
    note = {"text": "The VIX closed at 28.4. Stocks fell after the Fed minutes.", "src": [1]}
    html = briefing_card_html(_v2(vix_note=note), "2026-09-28")
    block = html.split('<div class="bf-vix">')[1].split("</div>")[0]
    assert block.startswith("<b>The VIX</b><p>The VIX closed at 28.4.")
    assert 'href="https://www.cnbc.com/x"' in block                                    # the chip of source 1
    assert html.index("bf-tape") < html.index("bf-vix") < html.index("Names that moved")
    assert "bf-vix" not in briefing_card_html(_v2(vix_note={"text": "  "}), "2026-09-28")


def test_a_latched_day_renders_a_notice_with_no_price_sections():
    """Owner 2026-11-20: when the pipeline's own check fails, the card shows a notice and no numbers."""
    payload = _v2(what_matters=[{"kind": "data", "head": "Today's numbers are withheld.",
                                 "detail": "The data failed the pipeline's own check."}])
    latest = payload["latest"]
    for k in ("tape_note", "movers", "group_notes"):
        latest.pop(k)
    nums = latest["numbers"]
    nums.update(tape=[], movers={}, also_moved=[], breadth=[], hold=True)
    nums["health"]["latch_active"] = True
    html = briefing_card_html(payload, "2026-09-28")
    assert "Today's numbers are withheld." in html or "Today&#x27;s numbers are withheld." in html
    for gone in ("<h3>Markets</h3>", "<h3>Names that moved</h3>", "<h3>The watchlist through time</h3>"):
        assert gone not in html
    assert "<h3>Week ahead</h3>" in html and "<h3>Upcoming events</h3>" in html         # dates are not prices
    assert 'bf-fault">Price sanity check <b>TRIPPED</b>' in html



def test_v2_further_out_shows_a_hand_pinned_row_whole():
    """A pinned policy date or company release (MarketReport, 2026-11-23) carries its own text: the card adds
    no " earnings" to it, keeps the kind's hue, and the source line says where such a date comes from."""
    from components.briefing.daily_briefing_v2 import _further
    html = _further({"further_out": [
        {"date": "2026-12-04", "kind": "macro", "what": "US tariff on polysilicon takes effect", "later": False,
         "pinned": True},
        {"date": "2027-01-07", "kind": "earnings", "what": "Samsung preliminary results", "later": True,
         "pinned": True},
        {"date": "2026-12-17", "kind": "earnings", "key": "MU", "what": "Micron", "later": False}]})
    assert '<b data-kind="macro">US tariff on polysilicon takes effect</b>' in html
    assert '<b data-kind="earnings">Samsung preliminary results</b>' in html
    assert '<b data-kind="earnings">Micron earnings</b>' in html                 # an ordinary row is unchanged
    assert "entered by hand from the official notice" in html
    assert "A policy date can be moved or renewed." in html
