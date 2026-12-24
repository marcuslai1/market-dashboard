"""Extended-hours (PRE/POST) tags across the display surfaces.

Captures st.markdown output rather than driving AppTest: these components are
pure emitters and the tag is a string-presence check.
"""
import pytest
import streamlit as st


@pytest.fixture
def markdown_capture(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(
        st, "markdown", lambda body, **kw: calls.append(str(body))
    )
    return calls


def test_pulse_cell_tags_extended_session(markdown_capture):
    from components.briefing.pulse import render_pulse
    render_pulse({
        "SPY": {"price": 752.1, "chg_pct": -0.4, "live_session": "PRE"},
        "VIX": {"price": 16.27, "chg_pct": 8.25},
    })
    html = "".join(markdown_capture)
    assert 'class="ext-tag"' in html
    assert ">pre-market</span>" in html
    assert html.count("ext-tag") == 1      # only the tagged benchmark


def test_pulse_no_session_no_tag(markdown_capture):
    from components.briefing.pulse import render_pulse
    render_pulse({"SPY": {"price": 754.95, "chg_pct": 0.01}})
    assert "ext-tag" not in "".join(markdown_capture)


def test_live_caption_names_the_session(markdown_capture):
    from lib.pills import _render_live_caption
    live = {"__meta__": {"fetched_at": "2026-07-13T09:30:00+00:00",
                         "n_ok": 38, "n_total": 39, "session": "PRE"}}
    _render_live_caption(live, enabled=True)
    html = "".join(markdown_capture)
    assert "pre-market" in html


def test_live_caption_regular_session_unchanged(markdown_capture):
    from lib.pills import _render_live_caption
    live = {"__meta__": {"fetched_at": "2026-07-13T09:30:00+00:00",
                         "n_ok": 38, "n_total": 39, "session": None}}
    _render_live_caption(live, enabled=True)
    html = "".join(markdown_capture)
    assert "38 of 39 fetched" in html
    # Singapore time, whatever clock the host runs on (Streamlit Cloud: UTC), and it says so.
    assert "Live prices · 17:30 SGT, Mon 13 Jul · " in html
    assert "pre-market" not in html and "after hours" not in html
    assert "night" not in html


def test_live_caption_dates_the_session_a_us_days_move_is_of():
    """The briefing is written from one US close and the live figures can be of the next: the line says which day."""
    from lib.pills import live_caption_html
    meta = {"fetched_at": "2026-12-24T22:57:00+00:00", "n_ok": 44, "n_total": 44, "session": "POST", "us_day": "2026-12-24"}
    html = live_caption_html({"__meta__": meta}, True)
    assert "Live prices · after hours · 06:57 SGT, Fri 25 Dec · US shares: the session of Thu 24 Dec" in html
    assert "44" not in html                                                   # all fetched: nothing to say
    assert "US shares" not in live_caption_html({"__meta__": {**meta, "us_day": None}}, True)
