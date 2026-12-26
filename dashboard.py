"""MarketReport Analytics Dashboard.

Run with: streamlit run dashboard.py

Slim orchestrator — page-level UI lives in ``components/``. This module owns:
- ``st.set_page_config`` + theme CSS injection
- the page functions + ``st.navigation`` registry (real URL per page)
- the masthead/nav call (returns the selected page title)
- ``_pg.run()`` dispatch at the bottom

No sidebar since 2026-10-06 (owner: "no longer useful"): its status block repeated
the masthead's date, density stayed on Relaxed, live prices stayed on and the
data cache is mtime-keyed, so the refresh button had nothing left to do.

Information only since 2026-10-01 (MarketReport spec
2026-10-01-info-only-watchlist, O6 / O7; tag ``pre-label-removal``): no page
renders a signal label for any report date. The Tracker and Review pages, the
sidebar's signal dots, legend and date-range filter went with the labels.
"""
from __future__ import annotations

import inspect
from pathlib import Path

import streamlit as st

import fresh_code

# Before any import of the site's own code: after a push the host can still hold the old modules.
fresh_code.drop_old_modules()

# The Briefing page is the pulse strip, the daily briefing card and the market
# read (2026-09-29). The signal blocks (stance band, changes ribbon, clusters,
# action card) and the model-written ones (active risks, macro note) were
# removed once the report LLM went off on 09-28; the calendar folded into the
# briefing card's Week ahead + Upcoming events.
from components.briefing import render_pulse
from components.briefing.daily_briefing import briefing_card_html, briefing_history_html
from components.briefing.trial_page import TRIAL_LABEL, failed_view_html, trial_view_html
from components.masthead import render_masthead_and_nav
from components.watchlist import render_watchlist, render_watchlist_toolbar
from components.watchlist.grid import past_report_notice_html
from lib import data_loader as _data_loader
from lib import pills as _pills
from lib.cards import data_health_banners_html
from lib.data_loader import (
    list_report_dates,
    load_briefings,
    load_earnings_map,
    load_price_history,
    load_report,
    load_text_asset,
)
from lib.logos import logos_css
from lib.pills import _render_live_caption
from live_prices import fetch_live_quotes, overlay_live

# ── Config ──
DATA_DIR = Path(__file__).parent / "data"
ASSETS_DIR = Path(__file__).parent / "assets"

st.set_page_config(page_title="MarketReport Dashboard", layout="wide")

# ── Theme CSS: dark editorial (Newsreader serif + JetBrains Mono + Inter Tight) ──
# Stylesheet lives at assets/theme.css. The <style> block must be re-emitted on
# every rerun (Streamlit removes elements not produced this run), but the ~49KB
# file read is cached by mtime via load_text_asset — so reruns pay a cheap stat()
# instead of decoding the whole file each time, while edits still hot-reload.
_THEME_CSS = load_text_asset(Path(__file__).parent / "assets" / "theme.css")
st.markdown(f"<style>{_THEME_CSS}</style>", unsafe_allow_html=True)
# Company marks (lib/logos.py): one rule a company, each file inlined, in a block of its own so
# it is identical on every rerun whatever the stylesheet does.
st.markdown(f"<style>{logos_css()}</style>", unsafe_allow_html=True)

# Live Yahoo quotes on the latest report (benchmarks and the watchlist's Last / Δ;
# RSI, 1-month and the averages stay at the report date; past reports are never
# overlaid). Always on since the sidebar toggle went (2026-10-06) — it defaulted
# to on, and a failed fetch already falls back to the snapshot with a caption.
LIVE_PRICES = True

# The trial page's loader, read off the module and not imported by name: Streamlit Cloud can keep
# an older lib.data_loader in memory after a push (see the card's arguments below), and a name it
# does not have would take every page down. Without it there is no second view until the reboot.
load_briefing_page = getattr(_data_loader, "load_briefing_page", lambda: None)
# The same for the caption's markup, which the one briefing sets inside its Markets block.
live_caption_html = getattr(_pills, "live_caption_html", lambda live, enabled: "")

# The Briefing page's two views when a trial page is on file: the card (the default)
# and the day's briefing in a new layout, on trial (components/briefing/trial_page.py).
_BRIEFING_VIEWS = ("Briefing", TRIAL_LABEL)


# ════════════════════════════════════════════
# Page bodies. Each runs via st.navigation → _pg.run() at the bottom of this
# script; they read the LIVE_PRICES module global at call time.
# ════════════════════════════════════════════
def _page_briefing() -> None:
    _dates = list_report_dates()
    if not _dates:
        st.error("No report files found in market_data/.")
        st.stop()

    # Lazily load only the latest + prior report (not all ~80). Fall back one day
    # if the newest file is unreadable, so a truncated report degrades to the last
    # good briefing rather than an empty page.
    latest_date = _dates[-1]
    _base_report = load_report(latest_date)
    _prev_date = _dates[-2] if len(_dates) >= 2 else None
    if not _base_report and _prev_date:
        latest_date, _base_report = _prev_date, load_report(_prev_date)
    if not _base_report:
        st.error("No readable report files found in data/.")
        st.stop()

    _payload = load_briefings()
    _report_date = (_base_report.get("meta") or {}).get("report_date")
    # The strip of every name's day move reads the morning report the card was written
    # from, as stored (never with live prices laid over it), so the dots agree with the
    # card's own figures; a card for an older day reads that day's report.
    _bday = str(((_payload or {}).get("latest") or {}).get("data_date") or "")[:10]
    _day = _base_report if _bday == latest_date else (load_report(_bday) if _bday in _dates else {})
    _extra = {"day_watchlist": (_day or {}).get("watchlist"), "history": load_price_history()}
    _takes = inspect.signature(briefing_card_html).parameters

    def _card(**more) -> str:
        # Streamlit Cloud re-reads this script on a push but can keep the modules it imported in
        # memory until the app is rebooted: on 2026-12-14 the card's module from before the strip,
        # which takes neither argument, broke the Briefing. Pass only what the loaded card takes.
        return briefing_card_html(_payload, _report_date, load_earnings_map(),
                                  **{k: v for k, v in {**_extra, **more}.items() if k in _takes})

    # The day's briefing written again in a new layout, ON TRIAL (MarketReport
    # scripts/briefing_page.py). No file, no control: the page is as before.
    _trial = load_briefing_page()
    # The one briefing (schema 3) sets the live prices beside the closes in its own Markets
    # block, so it is drawn with them, inside the fragment, and the strip above it goes.
    _one = (((_payload or {}).get("latest") or {}).get("schema") == 3 and _trial is None and "live" in _takes)

    # Live prices are the only per-minute-changing input on the Briefing, and the
    # Yahoo fetch can stall for a few seconds. Rendering the live part inside a
    # fragment keeps that fetch off the main script run — masthead and nav paint
    # immediately — and lets it auto-refresh every 60s (when live prices are on)
    # without re-parsing reports or rebuilding the masthead. overlay_live only
    # touches price/chg_pct, so every component still reads the frozen snapshot for
    # RSI / SMA / valuation.
    @st.fragment(run_every=(60 if LIVE_PRICES else None))
    def _render_briefing_live() -> None:
        _live = fetch_live_quotes() if LIVE_PRICES else {}
        report = overlay_live(_base_report, _live) if _live else _base_report
        benchmarks = report.get("benchmarks") or {}

        # Data-health banners — degraded coverage, a zero-news run — so the page
        # carries a visible trust caveat. Silent on clean days.
        _banners = data_health_banners_html(report.get("meta"))
        if _banners:
            st.markdown(_banners, unsafe_allow_html=True)

        if _one:
            _now = {k: {"price": b.get("price"), "session": b.get("live_session")}
                    for k, b in benchmarks.items() if k in _live and b}
            st.markdown(_card(live=_now, live_note=live_caption_html(_live, LIVE_PRICES)), unsafe_allow_html=True)
            return
        _render_live_caption(_live, LIVE_PRICES)
        render_pulse(benchmarks)

    _render_briefing_live()

    # The older card and what follows it take no live figure (overlay_live leaves `meta`
    # alone), so they are drawn on the main run, after the fragment: the control
    # between the pulse strip and the card is a widget, and a widget's choice must
    # not be redrawn by the 60-second rerun. A card or a trial file published
    # while the page is open shows on the next rerun (a click or a reload), not
    # within the minute.
    _briefing = "" if _one else _card()
    if _one:
        _history = briefing_history_html(_payload)
        if _history:
            st.markdown(_history, unsafe_allow_html=True)
    if _briefing:
        _view = _BRIEFING_VIEWS[0]
        if _trial is not None:
            with st.container(key="bf_view"):
                _view = st.radio("Briefing view", _BRIEFING_VIEWS, horizontal=True,
                                 label_visibility="collapsed", key="bf_view_choice")
        if _view == _BRIEFING_VIEWS[1]:
            # A file the drawing cannot handle never takes the page down: one notice in
            # the view's box, and the footer below still draws.
            try:
                _trial_html = trial_view_html(_trial, _payload.get("latest") or {}, _report_date)
            except Exception:
                _trial_html = failed_view_html()
            st.markdown(_trial_html, unsafe_allow_html=True)
        else:
            # The daily briefing (Claude in the terminal, MarketReport /briefing skill):
            # moves and why, the week ahead, earnings, further-out dates, chart facts.
            st.markdown(_briefing, unsafe_allow_html=True)
            # The briefings before it, one line each, from the publish index.
            _history = briefing_history_html(_payload)
            if _history:
                st.markdown(_history, unsafe_allow_html=True)

    st.markdown(
        '<div style="margin-top:28px;padding:14px 16px;border-top:1px solid var(--rule);'
        'font-size:14px;color:var(--ink-3);">'
        'How every figure is worked out: the <b style="color:var(--ink);">Terminology</b> tab'
        '</div>',
        unsafe_allow_html=True,
    )


def _page_watchlist() -> None:
    _dates_desc = list_report_dates()[::-1]  # newest first for the selector
    if not _dates_desc:
        st.error("No report files found in market_data/.")
        st.stop()
    # The page's two controls, Report date and Order, share one row and the table
    # follows at once (layout review 2026-11-24, P1). The page used to open with
    # a full-width date bar, a "The Watchlist" heading that repeated the tab's
    # label and the Briefing's quote strip, which left no company on a phone's
    # first screen. An older report date keeps the strip (below): the Briefing only
    # ever shows the latest report's quotes, so without it the site would show that
    # day's index levels nowhere (outside review of the build, 2026-11-24).
    selected_date, order = render_watchlist_toolbar(_dates_desc)
    _is_latest = selected_date == _dates_desc[0]

    # Same treatment the Briefing body got in the perf pass: the Yahoo fetch
    # runs inside a fragment, so a live-quote cache miss can't block the
    # masthead/nav paint, and live prices auto-refresh every 60s in
    # isolation. The two selects stay on the main run so picking a date
    # redefines the fragment with the right run_every (historical dates never
    # fetch or auto-refresh).
    @st.fragment(run_every=(60 if (LIVE_PRICES and _is_latest) else None))
    def _render_watchlist_body() -> None:
        report = load_report(selected_date)
        _live = fetch_live_quotes() if (LIVE_PRICES and _is_latest) else {}
        if _live:
            report = overlay_live(report, _live)
        watchlist = report.get("watchlist", {})

        # An older date: say so in a strip that stays pinned while the rows scroll
        # (the masthead above always carries the latest report's date).
        _past = past_report_notice_html(selected_date, _dates_desc[0])
        if _past:
            st.markdown(_past, unsafe_allow_html=True)
        _banners = data_health_banners_html(report.get("meta"))
        if _banners:
            st.markdown(_banners, unsafe_allow_html=True)
        # The live / snapshot line belongs to the latest report; on an older date
        # the strip above already says the values are that report's.
        if _is_latest:
            _render_live_caption(_live, LIVE_PRICES)
            if (_live.get("__meta__") or {}).get("n_ok"):
                st.markdown('<div class="tk-sortline"><b>Price</b> and <b>Day</b> are live. The other figures are the '
                            "morning report’s.</div>", unsafe_allow_html=True)
        else:
            render_pulse(report.get("benchmarks", {}))
        # Every report date renders the same facts-only grid: a report that
        # still carries signal labels in its JSON (to the pipeline cutover)
        # shows exactly what a label-free one does (spec O6).
        render_watchlist(watchlist,
                         report_date=(report.get("meta") or {}).get("report_date"),
                         order=order)

    _render_watchlist_body()


# Tabs removed 2026-09-29: Scenario Log (model-written scenario odds, no new data
# since the report LLM went off on 09-28), Pipeline Stats (DeepSeek tokens and
# cost, all zero since 09-28 — restore from git if the LLM flag is turned back
# on) and Report Comparison (a signal-change view). The Clusters and
# Fundamentals tabs went on 2026-07-24; their Briefing cards on 2026-09-29.
# The Signal Tracker and Review pages went on 2026-10-01 with the labels
# (MarketReport spec 2026-10-01-info-only-watchlist, O7; tag pre-label-removal
# restores them).


def _page_terminology() -> None:
    from components.terminology import render_terminology_page
    render_terminology_page()


# ── Native navigation ──
# st.navigation gives each page a real URL (/briefing, /watchlist, …) so deep
# links, browser refresh, AND back/forward all work natively. position="hidden"
# suppresses Streamlit's own nav chrome — the masthead radio below is the
# visible navigation, mirroring into st.switch_page.
_PAGES = {
    "Briefing": st.Page(_page_briefing, title="Briefing", url_path="briefing", default=True),
    "Watchlist": st.Page(_page_watchlist, title="Watchlist", url_path="watchlist"),
    "Terminology": st.Page(_page_terminology, title="Terminology", url_path="terminology"),
}
_pg = st.navigation(list(_PAGES.values()), position="hidden")


# ── Masthead + top nav ──
page = render_masthead_and_nav(_pg.title)
if page != _pg.title:
    st.switch_page(_PAGES[page])


# ── Run the active page ──
_pg.run()
