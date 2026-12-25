"""The case for a company in four lines, at the top of its opened row: the bet, the biggest worry, what the price takes
for granted, and the next date with the limit that would count against the good case.

Pure HTML-string generation, no Streamlit calls. The lines are short forms of MarketReport's company pages
(``docs/company-files``) and come in ``data/company_cases.json``; only companies with a page have them.

What the price takes for granted is one plain sum, worked out from the report's own price so that it never goes stale: the
price, less the cash and the profit analysts expect up to a date (``covered``), spread over the ten years after it. It is a
yardstick for comparing, not a fair value. The sentence beside it is worked out from the same figures. The drawing speaks the
language of the briefing's drawings: an outline is what is expected, solid is what is needed. No verdict colours here.
"""
from __future__ import annotations

import re
from datetime import date

from lib.formatters import _escape_dollars

YEARS = 10


def cases_by_key(data: dict, report_date: str | None) -> dict:
    """``{report watchlist key: case}`` with the day the lines were written. None of them on a report older than the lines:
    they would tell that day what came later."""
    meta = data.get("_meta") if isinstance(data, dict) else None
    as_of = str((meta or {}).get("as_of") or "")
    if not as_of or (report_date and str(report_date)[:10] < as_of):
        return {}
    return {re.sub(r"[^0-9A-Za-z]", "_", k): {**v, "as_of": as_of} for k, v in data.items()
            if not k.startswith("_") and isinstance(v, dict)}


def with_cases(profiles: dict, cases: dict) -> dict:
    """The company cards with each case under ``_case``; the cards themselves are left as they are."""
    return {**profiles, **{k: {**(profiles.get(k) or {}), "_case": c} for k, c in cases.items()}}


def _money(v: float) -> str:
    return f"${v:,.0f}" if v >= 100 else f"${v:,.2f}"


def _need(v: float) -> str:
    """A rough sum is shown roughly."""
    return f"about ${v:,.0f}" if v >= 10 else f"about ${v:,.1f}"


def _year(label: str) -> str:
    return f"the {label}" if label.startswith("year") else label


def _says(need: float, this: tuple, nxt: tuple, past: float | None) -> str:
    """What the figures say beside each other. The years go by name: "this year" would go stale when one ends."""
    if need <= 0:
        return "If analysts are right, the cash and the profit up to then already cover the price."
    if need > max(this[1], nxt[1]):
        return ("That is more than analysts expect in any year they forecast. To earn the price back in ten years from profit "
                "alone, profit would have to keep growing.")
    if need > this[1]:
        return f"That is more than the profit expected for {_year(this[0])}, but less than for {_year(nxt[0])}."
    far = "far less" if need < this[1] / 2 else "less"
    then = ", but far more than it would earn at its past average margin" if past and need > 2 * past else ""
    return f"That is {far} than the profit expected for {_year(this[0])}{then}."


def _bars(rows: list[tuple]) -> str:
    """``(label, value, text, kind)`` as thin bars on one scale. The text is the figure, so the bar is for the eye only."""
    top = max(v for _, v, _, _ in rows)
    return '<div class="cc-bars">' + "".join(
        f'<div class="cc-bar" data-kind="{kind}"><span class="cc-bar-l">{_escape_dollars(label)}</span>'
        f'<b>{_escape_dollars(text)}</b>'
        f'<span class="cc-bar-t" aria-hidden="true"><i style="width:{max(v / top * 100, 0.8):.1f}%"></i></span></div>' for label, v, text, kind in rows) + "</div>"


def _number(v) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f and f > 0 else None


def _price_html(case: dict, price, made: str) -> str:
    given, sums = case.get("bars"), case.get("price")
    if given:
        rows = [(a, float(v), t, k) for a, v, t, k in given["rows"]]
        title, says, note = given["title"], given["says"], given["note"]
    elif sums and _number(price):
        px, (this_l, this), (next_l, nxt), past = _number(price), sums["this"], sums["next"], sums.get("past")
        need = (px - sums["covered"]) / YEARS
        rows = [(f"Expected, {this_l}", this, _money(this), "expected"), (f"Expected, {next_l}", nxt, _money(nxt), "expected")]
        if need > 0:
            rows.append(("Needed in each of the ten years after", need, _need(need), "need"))
        if past:
            rows.append(("A year at its past average margin, on today's volume", past, _money(past) if past < 1 else f"${past:g}", "past"))
        title, says = "Profit for each share", _says(need, (this_l, this), (next_l, nxt), past)
        note = (f"Our own simple sum: the price of {_money(px) if px >= 1000 else f'${px:,.2f}'}, less ${sums['covered']:g} of cash and "
                f"profit expected to {sums['until']}, spread over ten years. It isn't a fair value: less is enough if the share can still "
                f"be sold, and more is needed for a return.")
    else:
        return ""
    return (f'<div class="cc-price"><div class="cc-h">What the price takes for granted</div><p class="cc-sub">{_escape_dollars(title)}</p>'
            f'{_bars(rows)}<p class="cc-says">{_escape_dollars(says)}</p><p class="cc-note">{_escape_dollars(note)}</p>{made}</div>')


def _next_html(steps, report_date: str | None) -> str:
    """The first dated step that has not passed on the report's day."""
    day = str(report_date or date.today().isoformat())[:10]
    step = next((s for s in steps or [] if str(s.get("until") or "") >= day), None)
    if step is None:
        return ""
    limits = "".join(f'<div><dt>{name}</dt><dd>{_escape_dollars(step[key])}</dd></div>'
                     for key, name in (("counts", "Counts against the good case"), ("look", "Worth a closer look")) if step.get(key))
    return (f'<div class="cc-next"><div class="cc-h">Next date to watch</div><p class="cc-when">{_escape_dollars(step["when"])}</p>'
            f'<p class="cc-what">{_escape_dollars(step["what"])}</p><dl>{limits}</dl></div>')


def company_case_html(case, price, report_date: str | None = None) -> str:
    """The block, or an empty string for a company without a page."""
    if not isinstance(case, dict) or not case.get("bet"):
        return ""
    lines = "".join(f'<div class="cc-line"><div class="cc-h">{name}</div><p>{_escape_dollars(case[key])}</p></div>'
                    for key, name in (("bet", "The bet"), ("worry", "The biggest worry")) if case.get(key))
    day = date.fromisoformat(case["as_of"])
    made = f'<p class="cc-note">Written {day.day} {day:%b} {day.year} from our own company page. Not advice.</p>'
    beside = _price_html(case, price, made)
    return (f'<section class="cc" aria-label="The case in short"><div class="cc-text">{lines}{_next_html(case.get("next"), report_date)}'
            f'{"" if beside else made}</div>{beside}</section>')
