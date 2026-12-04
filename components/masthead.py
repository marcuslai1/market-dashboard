"""Masthead and top navigation.

`render_masthead_and_nav` draws the editorial brand band at the top of the
page and the top-of-main-area radio that selects the active page. It returns
the selected page name so callers can drive their page-routing chain.
"""
from __future__ import annotations

from datetime import date, datetime

import streamlit as st

from lib.data_loader import list_report_dates, load_report
from lib.formatters import _escape_dollars

_NAV_PAGES = [
    "Briefing",
    "Watchlist",
    "Terminology",
]

# Shorter labels shown in the top-nav strip. The st.radio *options* stay the full
# page titles (routing + st.switch_page key on those); format_func only changes
# the displayed text node. Empty since 2026-10-01: the two abbreviated pages
# (Signal Tracker → "Tracker", Retrospective → "Review") went with the labels.
# "Terminology" is left in full because the Briefing footer cross-references it
# by name ("see the Terminology tab").
_NAV_LABELS: dict[str, str] = {}

#: The pipeline's scheduled weekday run (MarketReport task scheduler), used only
#: when a report carries no ``meta.generated_at``.
SCHEDULED_RUN_SGT = "12:05"


def run_time_sgt(meta: dict | None) -> str:
    """``HH:MM`` the report was generated (``meta.generated_at``, local SGT), else
    the scheduled run time. Was a hard-coded "11:30" until 2026-10-01 — the run
    moved to 12:05 and the masthead kept the old slot."""
    raw = str((meta or {}).get("generated_at") or "")
    try:
        return datetime.fromisoformat(raw).strftime("%H:%M")
    except ValueError:
        return SCHEDULED_RUN_SGT


def render_masthead_and_nav(current: str) -> str:
    """Render the masthead + top-nav radio. Returns the selected page title.

    ``current`` is the active ``st.navigation`` page title. The caller compares
    the returned selection against it and issues ``st.switch_page`` — the radio
    is a mirror of the navigation state, not the state itself.
    """
    # The masthead renders on every page/rerun but only needs the date list
    # (from filenames) and the latest report's market_date — so it reads dates
    # cheaply and loads just the one report, never the whole corpus.
    dates = list_report_dates()
    latest = dates[-1] if dates else "—"
    _meta = load_report(latest).get("meta") or {}
    _market_raw = _meta.get("market_date", "")

    # Compact date grammar (header spec): "Fri 24 Jul 2026" over
    # "LAST CLOSE · THU 23 JUL · 12:05 SGT" — actionable date big, provenance small.
    try:
        long_date = date.fromisoformat(latest).strftime("%a %d %b %Y")
    except ValueError:
        long_date = latest
    try:
        close_str = date.fromisoformat(str(_market_raw)).strftime("%a %d %b")
    except (ValueError, TypeError):
        close_str = _escape_dollars(str(_market_raw) or "—")

    st.markdown(
        f'<div class="masthead">'
        # Wordmark and tagline share one baseline row so the brand is a single
        # line; the wordmark is a <span>, not an <h1>, so it neither fights the
        # global `h1 !important` sizing nor competes with the posture headline
        # for the page's one <h1>.
        f'<div class="masthead-brand">'
        f'<span class="title">The Market Report</span>'
        f'<span class="kicker">Morning Briefing · Market Data Daily</span>'
        f'</div>'
        f'<div class="right">'
        f'<div class="date">{long_date}</div>'
        f'<div class="date-sub">Last close · {close_str} · {run_time_sgt(_meta)} SGT</div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # The radio mirrors st.navigation. When navigation changed OUTSIDE the
    # radio (deep link, browser back/forward, first load of a pathed URL),
    # resync the widget to the real page. When the change came FROM the radio
    # (user click), leave the widget value alone so the click isn't clobbered —
    # the caller sees selection != current and switches page.
    if st.session_state.get("_nav_last") != current:
        st.session_state.page_nav = current
        st.session_state._nav_last = current

    # No marker blocks around the radio: each was an empty element, and an empty element still
    # earns the page's 16px row gap (32px of empty band around the tabs until 2026-12-04).
    page = st.radio(
        "Navigate",
        _NAV_PAGES,
        format_func=lambda p: _NAV_LABELS.get(p, p),
        horizontal=True,
        label_visibility="collapsed",
        key="page_nav",
    )
    return page
