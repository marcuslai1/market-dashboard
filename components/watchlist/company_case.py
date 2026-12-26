"""The case for a company in four lines, at the top of its opened row: the bet, the biggest worry, what the price takes
for granted, and the next date with the limit that would count against the good case.

Pure HTML-string generation, no Streamlit calls. The lines are short forms of MarketReport's company pages
(``docs/company-files``) and come in ``data/company_cases.json``; only companies with a page have them.

What the price takes for granted is one plain sum, worked out from the report's own price so that it never goes stale: the
price, less the cash and the profit analysts expect up to a date (``covered``), spread over the ten years after it. It is a
yardstick for comparing, not a fair value. One line from zero draws it, the same for every company: an outlined block for the
profit analysts expect this year and next (an outline is what is expected, as in the briefing's drawings), a solid mark for
the profit needed. Four bars stood here for an evening: they said the figures and the sentence over again. A company without
a profit to set the price against has words only. No verdict colours: a mark far to the left is not a bargain.
"""
from __future__ import annotations

import re
from datetime import date

from lib.formatters import _escape_attr, _escape_dollars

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
    return f"${v:,.0f}" if v >= 10 else f"${v:,.1f}0"


def _year(label: str) -> str:
    return f"the {label}" if label.startswith("year") else label


def _when(label: str) -> str:
    """The year a figure is for, short enough to stand beside it: "to Jun 2027", "in 2026"."""
    return re.sub(r"^year (to [A-Z][a-z]{2})[a-z]*", r"\1", label) if label.startswith("year to ") else f"in {label}"


def _says(need: float, this: tuple, nxt: tuple, past: float | None) -> str:
    """What the figures say beside each other. The years go by name: "this year" would go stale when one ends."""
    if need > max(this[1], nxt[1]):
        return (f"That is more than analysts expect for {_year(this[0])} or the year after. To earn the price back in ten years "
                "from profit alone, profit would have to keep growing.")
    if need > min(this[1], nxt[1]):
        more, less = (this, nxt) if this[1] < nxt[1] else (nxt, this)
        return f"That is more than analysts expect for {_year(more[0])}, but less than for {_year(less[0])}."
    text = f"That is about {need / this[1] * 100:.0f}% of the profit analysts expect for {_year(this[0])}."
    if past and need > 2 * past:
        text += f" But at its past average margin, on today's volume, it would earn only about {_money(past) if past < 1 else f'${past:g}'}."
    return text


def _at(x: float) -> str:
    """Where a label hangs from its point, so that it stays inside the line at every width."""
    return "start" if x < 28 else "end" if x > 72 else "mid"


def _scale(need: float, first: tuple, then: tuple, words: str) -> str:
    """The line from zero to the largest of the three. One label above it and one below, so they can never meet."""
    (when, this), (after, nxt) = first, then
    top = max(need, this, nxt)
    left, right, pin = (v / top * 100 for v in (min(this, nxt), max(this, nxt), need))
    side = _at((left + right) / 2)
    hang = {"start": left, "mid": (left + right) / 2, "end": right}[side]
    return (f'<div class="cc-scale" role="img" aria-label="{_escape_attr(words).replace("$", "&#36;")}">'
            f'<span class="cc-tag cc-tag-need" data-at="{_at(pin)}" style="--x:{pin:.1f}%">needed <b>{_escape_dollars(_need(need))}</b></span>'
            f'<span class="cc-track"><i class="cc-band" style="left:{left:.1f}%;width:{right - left:.1f}%"></i>'
            f'<i class="cc-pin" style="--x:{pin:.1f}%"></i></span>'
            f'<span class="cc-zero">0</span>'
            f'<span class="cc-tag cc-tag-exp" data-at="{side}" style="--x:{hang:.1f}%">expected <b>{_escape_dollars(_money(this))}</b> {_when(when)}, '
            f'<b>{_escape_dollars(_money(nxt))}</b> {_when(after)}</span></div>')


def _number(v) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f and f > 0 else None


def _price_html(case: dict, price, made: str) -> str:
    words, sums, drawing, how = case.get("words"), case.get("price"), "", ""
    if words:
        title, says, note = words["title"], words["says"], words["note"]
    elif sums and _number(price):
        px, this, nxt, until = _number(price), tuple(sums["this"]), tuple(sums["next"]), sums["until"]
        need = (px - sums["covered"]) / YEARS
        if need > 0:
            title = f"About {_need(need)} of profit a share in each of the ten years after {until}"
            says = (f"Cash and the profit expected up to {until} cover ${sums['covered']:g} of the ${px:,.2f}; this is for the rest. "
                    + _says(need, this, nxt, sums.get("past")))
            drawing = _scale(need, this, nxt, f"Needed each year: about {_need(need)}. Expected by analysts: {_money(this[1])} "
                                                    f"for {_year(this[0])}, {_money(nxt[1])} for {_year(nxt[0])}.")
        else:
            title = f"No more than analysts already expect up to {until}"
            says = "If they are right, the cash and the profit up to then already cover the price."
        note = "A yardstick of ours, not a fair value and not advice."
        if 0 < need < min(this[1], nxt[1]):
            note += " A low figure doesn't mean cheap: buyers may doubt that the profit lasts."
        how = (f"The price of ${px:,.2f}, less ${sums['covered']:g} of cash and expected profit up to {until}, spread over the ten years after. "
               "Less is enough if the share can still be sold; more is needed for a return.")
    else:
        return ""
    return (f'<div class="cc-price"><div class="cc-h">What the price takes for granted</div><p class="cc-sub">{_escape_dollars(title)}</p>'
            f'{drawing}<p class="cc-says">{_escape_dollars(says)}</p><p class="cc-note">{_escape_dollars(note)} {made}</p>'
            + (f'<details class="cc-how"><summary>How it is worked out</summary><p>{_escape_dollars(how)}</p></details>' if how else "") + "</div>")


def _next_html(steps, report_date: str | None) -> str:
    """The first dated step that has not passed on the report's day."""
    day = str(report_date or date.today().isoformat())[:10]
    step = next((s for s in steps or [] if str(s.get("until") or "") >= day), None)
    if step is None:
        return ""
    limits = "".join(f'<div><dt>{name}</dt><dd>{_escape_dollars(step[key])}</dd></div>'
                     for key, name in (("counts", "Counts against the good case"), ("look", "Raises a question")) if step.get(key))
    return (f'<div class="cc-next"><div class="cc-h">Next date to watch</div><p class="cc-when">{_escape_dollars(step["when"])}</p>'
            f'<p class="cc-what">{_escape_dollars(step["what"])}</p><dl>{limits}</dl></div>')


def company_case_html(case, price, report_date: str | None = None) -> str:
    """The block, or an empty string for a company without a page."""
    if not isinstance(case, dict) or not case.get("bet"):
        return ""
    lines = "".join(f'<div class="cc-line"><div class="cc-h">{name}</div><p>{_escape_dollars(case[key])}</p></div>'
                    for key, name in (("bet", "The bet"), ("worry", "The biggest worry")) if case.get(key))
    day = date.fromisoformat(case["as_of"])
    made = f"Written {day.day} {day:%b} {day.year}."
    beside = _price_html(case, price, made)
    return (f'<section class="cc" aria-label="The case in short"><div class="cc-text">{lines}{_next_html(case.get("next"), report_date)}'
            f'{"" if beside else f"""<p class="cc-note">Not advice. {made}</p>"""}</div>{beside}</section>')
