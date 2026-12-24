"""Small caption helpers for the editorial Briefing / Watchlist surfaces.

The signal pill and its text colours left on 2026-10-01 with the labels
(MarketReport spec 2026-10-01-info-only-watchlist; tag ``pre-label-removal``).
"""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import streamlit as st

from lib.catalog import TONE_COLORS


def _render_live_caption(live: dict, enabled: bool) -> None:
    """Tiny one-line caption above the pulse strip showing live-quote status."""
    st.markdown(live_caption_html(live, enabled), unsafe_allow_html=True)


def live_caption_html(live: dict, enabled: bool) -> str:
    """The caption's markup: the one briefing sets it inside its own Markets block."""
    if not enabled:
        return ('<div style="font-family:var(--mono);font-size:10.5px;'
                'letter-spacing:0.08em;color:var(--ink-4);text-transform:uppercase;'
                'margin:6px 0 8px;">Snapshot · report-date values</div>')
    meta = (live or {}).get("__meta__", {})
    # meta["n_ok"] is already the successful-quote count (computed before the
    # __meta__ key was added), so use it directly — the old `- 1` under-counted
    # by one and flipped the caption to "FETCH FAILED" when exactly one quote
    # succeeded.
    n_ok = max(0, meta.get("n_ok", 0))
    n_total = meta.get("n_total", 0)
    fetched = meta.get("fetched_at", "")
    try:
        ts = datetime.fromisoformat(fetched.replace("Z", "+00:00"))
        # Singapore time, named: the reader is there and the host's own clock is not (Streamlit Cloud runs on
        # UTC, so the page said "22:13" at 06:13 in Singapore, with no zone; found 2026-12-25).
        when = ts.astimezone(ZoneInfo("Asia/Singapore")).strftime("%H:%M SGT")
    except (ValueError, AttributeError):
        when = "—"
    # A status light for the quote fetch (worked / failed), not a market reading.
    dot = TONE_COLORS["pos"] if n_ok else TONE_COLORS["neg"]
    # Name the US session behind the tagged rows so a reader in Singapore knows
    # they are pre-market, after-hours or overnight prices, not the regular
    # session (overnight trading falls in the Singapore working day). "Overnight",
    # not "night session": the tag shows from 20:05 New York and the exchanges'
    # own night session opens at 21:00. The
    # session is named only when a quote carries its tag (live_prices). A night
    # price has no time stamp, and the page says so here, where it is shown.
    session = meta.get("session")
    session_label = {"PRE": " · PRE-MARKET", "POST": " · AFTER-HOURS",
                     "NIGHT": " · US OVERNIGHT"}.get(session, "")
    # One unbreakable piece, so a narrow screen wraps before it, not inside it.
    age_note = (' <span style="white-space:nowrap;">· age of overnight prices not known</span>'
                if session == "NIGHT" else "")
    label = (
        f"LIVE{session_label} · {when} · {n_ok}/{n_total} quotes{age_note}"
        if n_ok else "LIVE · FETCH FAILED — showing snapshot"
    )
    # Not shown: while the clock says the US night session is open, what the
    # batch found (live_prices._merge_night's counts), readable in the page
    # source. It tells a night with no tag apart: no figure from Yahoo, none
    # away from its close, or no bars.
    night_note = ""
    if "night" in meta:
        counts = meta["night"]
        note = ("failed" if not isinstance(counts, dict) else
                " ".join(f"{k}={int(counts.get(k, 0))}" for k in ("field", "moved", "bars", "shown")))
        night_note = f' data-night="{note}"'
    return (f'<div{night_note} style="font-family:var(--mono);font-size:10.5px;'
            f'letter-spacing:0.08em;color:var(--ink-3);text-transform:uppercase;'
            f'margin:6px 0 8px;">'
            f'<span style="color:{dot};">●</span> {label}</div>')
