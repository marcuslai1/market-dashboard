"""Watchlist drill-down · price chart — the name's price since the first report.

Owner plan 2026-10-01 (information-only site, MarketReport spec
2026-10-01-info-only-watchlist O2): **numbers only, no threshold marks** — no
support / resistance lines, no RSI bands, no stop, target or trigger. Three
series, all facts the pipeline already exports: the price each morning report
recorded, and its 50- and 200-day averages (the same averages the levels ladder
lists as rungs).

Data: ``data/market_data.csv`` (the pipeline's daily export, one row per name per
report date since 2026-03-12; ``lib.data_loader.load_price_history``). Its
``signal`` column is never read. For US listings the recorded price is the last
regular-session close; Singapore and Korea markets are usually open when the
report runs, so their points are prices from inside that day's session — the
chart says which.

Pure HTML + inline SVG, no script, like ``components.earnings_chart``: the plot
stretches to its box (``preserveAspectRatio="none"`` with non-scaling strokes),
and every label is HTML around it so text never scales with the width. No hover
layer: one per-point ``title`` per session across 33 drill-downs would roughly
double the watchlist's single markdown blob (re-sent on every live-price
refresh), so the readable numbers — first, last, high, low, with dates — are
printed above the plot and the gridlines carry their values.
"""
from __future__ import annotations

import itertools
import math
from datetime import date
from fractions import Fraction

from lib.formatters import _escape_attr, _fmt_num, _sign, display_ticker


def display_name(key: str) -> str:
    """The ticker as the row prints it (``000660_KS`` → ``000660.KS``), escaped for HTML."""
    return _escape_attr(display_ticker(key))

#: Plot coordinate box. The SVG is stretched to the CSS box, so only the ratio
#: of positions matters; integers keep the markup short.
_W, _H = 1000, 200
_PAD = 0.06          # vertical breathing room, as a share of the value range

#: Listings whose market is usually open when the morning report runs.
_INTRADAY_SUFFIXES = ("_SI", "_KS")

#: (row field, CSS class, legend label)
_SERIES = (
    ("price", "pc-price", "Price"),
    ("sma50", "pc-sma50", "50-day avg"),
    ("sma200", "pc-sma200", "200-day avg"),
)


def _num(v):
    """A finite float, or ``None``."""
    if isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _day(iso: str) -> str:
    when = date.fromisoformat(iso)
    return f"{when.day} {when:%b}"


def series_until(rows: list[dict] | None, report_date: str | None) -> list[dict]:
    """The rows on or before ``report_date`` (all of them when it is absent), in
    date order, keeping only rows with a price. A past report shows the chart as
    it stood that day."""
    out = []
    for r in rows or []:
        when = str(r.get("date") or "")[:10]
        if not when or (report_date and when > str(report_date)):
            continue
        if _num(r.get("price")) is None:
            continue
        out.append({"date": when, "price": _num(r.get("price")),
                    "sma50": _num(r.get("sma50")), "sma200": _num(r.get("sma200"))})
    out.sort(key=lambda r: r["date"])
    return out


def nice_ticks(lo: float, hi: float, target: int = 3) -> list[float]:
    """Round gridline values inside ``[lo, hi]`` — steps of 1, 2, 2.5 or 5 × 10ⁿ."""
    span = hi - lo
    if span <= 0:
        return [lo]
    raw = span / target
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    first = math.ceil(lo / step) * step
    ticks = []
    v = first
    while v <= hi + step * 1e-9:
        ticks.append(round(v, 10))
        v += step
    return ticks


def _tick_label(v: float, step: float) -> str:
    """A price gridline's value with as many decimals as the step needs (2.5 prints 27.5, not 28);
    a step under 1 keeps cents."""
    nd = 0
    while nd < 2 and abs(round(step, nd) - step) > 1e-9:
        nd += 1
    return _fmt_num(v, 2 if step < 1 else nd)


def _polylines(points: list[tuple[int, float | None]], y_of, cls: str) -> str:
    """One ``<polyline>`` per unbroken run (an average is missing before it has
    enough history); a run of one point draws nothing."""
    runs: list[list[str]] = [[]]
    for x, v in points:
        if v is None:
            if runs[-1]:
                runs.append([])
            continue
        runs[-1].append(f"{x},{y_of(v)}")
    return "".join(
        f'<polyline class="{cls}" points="{" ".join(run)}" '
        'vector-effect="non-scaling-stroke"/>'
        for run in runs if len(run) >= 2
    )


def basis_note(key: str) -> str:
    """What one point is, for this listing."""
    if key.endswith(_INTRADAY_SUFFIXES):
        return ("Each point is the price the morning report recorded: this market is "
                "usually open when the report runs, so it is a price from inside that "
                "day's session, not its close.")
    return ("Each point is the price a morning report recorded, dated by the report: the last close, usually of the "
            "day before.")


#: The fund each name is set against: MarketReport ``pipeline/calibration._BENCHMARK_MAP`` as of
#: 2026-12-14 (SOXX for the chip names and those the project groups with them, QQQ for big tech,
#: Palantir and Anthropic; SPY for a name the map does not list). Keep the two alike.
_QQQ_NAMES = frozenset({"AMZN", "GOOG", "MSFT", "META", "PLTR", "ANT"})
_SOXX_NAMES = frozenset({
    "NVDA", "AMD", "INTC", "ASML", "MU", "TSM", "TSEM", "AVGO", "LITE", "000660_KS", "CRWV", "CBRS",
    "NBIS", "MRVL", "BE", "NVTS", "NOK", "SITM", "AXTI", "SNDK", "SKHY", "005930_KS",
})
_FUND_NAME = {"SOXX": "the chip fund", "QQQ": "the Nasdaq 100 fund", "SPY": "the S&P 500 fund"}


def benchmark_for(key: str) -> str:
    """The fund a name's line is drawn against in its drill-down."""
    return "QQQ" if key in _QQQ_NAMES else "SOXX" if key in _SOXX_NAMES else "SPY"


def _pct(v: float) -> str:
    return f"{_sign(v)}{_fmt_num(v, 1)}%"


#: A jump between two reports is a share split only when the 50-day average steps by the same ratio:
#: the stored average comes from split-adjusted bars, so it steps by the split's ratio once the split
#: is in the history, and a real one-day crash moves it by well under 1%. Found on 2026-12-14 in the
#: stored history: SOXX 6 Nov (price ×0.293, average ×0.332), SanDisk 20 Nov (×0.122 and ×0.122),
#: SiTime 7 Dec (×0.299 and ×0.327, the split day's average blank); the VIX's +70% on 6 Nov moved its
#: average ×1.017, so it is left alone. The rule was rebuilt after two outside reviews of the build
#: (packs ~/agy-review/2026-12-14-inspiration-build and -r2): it starts from the average, not the price.
#: Each step between two neighbouring stored averages that matches a split ratio is one split, used
#: once, at the price jump inside that span that fits the ratio best (same direction, within ×2).
#: So a blank average on the split day, an average a report behind, a 3-for-2 split on an up day and
#: a real fall next to a split are all handled, and a jump the average does not confirm is left alone.
_SPLIT_TOL = 0.05         # |log(average step / split ratio)| allowed
_SPLIT_LOOK = 5           # most reports between two neighbouring stored averages for a step to count
_SPLIT_FIT = 0.25         # |log(jump / ratio)| close enough that the report before is not tried
#: Split ratios: the usual ones only, each more than twice _SPLIT_TOL (in log) from the next (9 and 10 are
#: the closest, 0.105), so an average's step can match one ratio at most; every whole number to 50 let a
#: 20-for-1 with a little drift read as 21-for-1 (fifth outside review).
_SPLIT_WHOLE = (2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 20, 25, 30, 40, 50)
_RATIOS = tuple(sorted({float(k) for k in _SPLIT_WHOLE} | {1 / k for k in _SPLIT_WHOLE}
                       | {1.5, 2.5, 2 / 3, 0.4}))


def _splits(pts: list[dict]) -> list[tuple[int, int, float]]:
    """``(i, q, ratio)`` for each share split in ``pts``: the price jumps between reports ``i - 1``
    and ``i``, the 50-day average is first stored at the new count on report ``q``, and every
    earlier price times ``ratio`` is on the count after the split."""
    prices = [r["price"] for r in pts]
    known = [j for j, r in enumerate(pts) if (r.get("sma50") or 0) > 0]
    splits: list[tuple[int, int, float]] = []
    used: set[int] = set()

    def nearest(span, factor: float):
        """The jump in ``span`` nearest the ratio: 0.5-2x its size, nearer the ratio than no move at
        all (else a -0.1% day passes for a 2-for-1; it also means the jump goes the ratio's way), and
        not already taken."""
        best = None
        for i in span:
            ratio = prices[i] / prices[i - 1] if prices[i - 1] else 0.0
            if i in used or ratio <= 0 or not 0.5 <= ratio / factor <= 2.0:
                continue
            fit = abs(math.log(ratio / factor))
            if fit >= abs(math.log(ratio)):
                continue
            if best is None or fit < best[0]:
                best = (fit, i)
        return best

    for p, q in itertools.pairwise(known):
        if q - p > _SPLIT_LOOK:
            continue
        step = pts[q]["sma50"] / pts[p]["sma50"]
        factor = min(_RATIOS, key=lambda f, s=step: abs(math.log(s / f)))
        if abs(math.log(step / factor)) > _SPLIT_TOL:
            continue
        # The jump is looked for after the last unchanged average first; the report of that average
        # itself (an average a report behind) only when nothing after it fits closely.
        best = nearest(range(p + 1, q + 1), factor)
        # "Fits closely" shrinks with a small ratio: for a 3-for-2 a real 20% fall the report after
        # fits within 0.25 and would hide an exact split on the report before (fourth outside review).
        # The report after the new average is tried the same way: an average a report ahead of the
        # price (fifth outside review).
        if best is None or best[0] > min(_SPLIT_FIT, abs(math.log(factor)) / 3):
            for span in ((p,) if p >= 1 else (), (q + 1,) if q + 1 < len(pts) else ()):
                alt = nearest(span, factor)
                if alt is not None and (best is None or alt[0] < best[0]):
                    best = alt
        if best is not None:
            used.add(best[1])
            splits.append((best[1], q, factor))
    return splits


def split_adjusted(pts: list[dict]) -> list[float]:
    """Each point's price with every later share split taken out (earlier points scaled by the
    split's ratio), so a percent change across the split is a change in value. ``pts`` are
    ``series_until`` rows in date order; pass the whole history (``report_date=None``) and cut it
    afterwards, so a report dated on a split day still sees the averages after it."""
    prices = [r["price"] for r in pts]
    for i, _q, factor in _splits(pts):
        for j in range(i):
            prices[j] *= factor
    return prices


def split_adjusted_rows(pts: list[dict], last: int | None = None) -> tuple[list[dict], list[tuple[str, float]]]:
    """Copies of ``pts`` in after-split prices (owner, 2026-12-14: "treat the all time prices with
    the after split prices"): for each split whose jump is on or before report ``last``, the prices
    before the jump and the averages stored before the first one at the new count are scaled by the
    split's ratio. A split after ``last`` is left alone, so a past report from before a split shows
    the prices it recorded. Returns the rows and ``[(date of the split's report, ratio)]``."""
    end = len(pts) - 1 if last is None else last
    out = [dict(r) for r in pts]
    done: list[tuple[str, float]] = []
    for i, q, factor in _splits(pts):
        if i > end:
            continue
        for j in range(i):
            out[j]["price"] *= factor
        for j in range(q):
            for field in ("sma50", "sma200"):
                if out[j].get(field) is not None:
                    out[j][field] *= factor
        done.append((pts[i]["date"], factor))
    return out, done


def _ratio_text(x: float) -> str:
    return f"{round(x, 2):g}"


def split_note(splits: list[tuple[str, float]]) -> str:
    """One sentence on the splits taken out of the price chart, or ``""``."""
    parts = []
    total = 1.0
    # Latest first: the points before an earlier split are scaled by every split after them too, so
    # each sentence gives the total (fifth outside review).
    for when, factor in sorted(splits, reverse=True):
        total *= factor
        if factor < 1:
            r = Fraction(1 / factor).limit_denominator(10)
            kind = f"{r.numerator}-for-{r.denominator} split"
        else:
            r = Fraction(factor).limit_denominator(10)
            kind = f"{r.denominator}-for-{r.numerator} reverse split"
        if abs(math.log(total)) < 1e-9:
            how = "as recorded"
        elif total < 1:
            how = f"divided by {_ratio_text(1 / total)}"
        else:
            how = f"multiplied by {_ratio_text(total)}"
        if parts and how != "as recorded":
            how += " in all"
        parts.append(f"Before the {kind} on {_day(when)}, prices and averages are {how}")
    if len(parts) == 1:
        return parts[0] + ", so the line is in after-split prices throughout."
    return "".join(p + ". " for p in parts) + "The line is in after-split prices throughout." if parts else ""


def adjusted_by_date(rows: list[dict] | None) -> dict:
    """``{date: split-adjusted price}`` over the whole stored history."""
    full = series_until(rows, None)
    return dict(zip((r["date"] for r in full), split_adjusted(full), strict=True))


def _tick_pct(t: float, step: float) -> str:
    """A gridline's percent with as many decimals as the step needs: 2.5 prints "+2.5%", not "+2%"."""
    nd = 0
    while nd < 3 and abs(round(step, nd) - step) > 1e-9:
        nd += 1
    return f"{_sign(round(t, nd))}{_fmt_num(t, nd)}%"


#: Least gap between two month labels, as a share of the width: a history that starts in a month's
#: last days put "Jun" and "Jul" on top of each other on a phone (outside review, SanDisk from 27 Jun).
_MONTH_GAP = 9.0


def _month_labels(pts: list[dict], x_of) -> str:
    """Month starts along the bottom (one step per report). A label too close to the next one is
    left out (an opening part-month first), and one too near the right edge is too."""
    starts, prev = [], None
    for i, r in enumerate(pts):
        month = r["date"][:7]
        if month != prev:
            prev = month
            starts.append((x_of(i) / _W * 100, date.fromisoformat(r["date"]).strftime("%b")))
    if len(starts) > 1 and starts[1][0] - starts[0][0] < _MONTH_GAP:
        starts = starts[1:]
    out, last = [], None
    for left, label in starts:
        if left > 94 or (last is not None and left - last < _MONTH_GAP):
            continue
        out.append(f'<span class="pc-xlab" style="left:{left:.1f}%">{label}</span>')
        last = left
    return "".join(out)


def relative_chart_html(key: str, rows: list[dict] | None, bench_rows: list[dict] | None,
                        report_date: str | None, currency: str = "USD") -> str:
    """The name's percent change beside its fund's, both from 0% on the first report that has
    both prices and both ending on the last such report, on the price chart's own x-steps. ``""``
    when the two share fewer than ten reports.

    Owner 2026-12-14 ("go ahead with your recommendations", the inspiration research): the panel
    gave "is it the company or the whole sector?" only as three "vs cluster" figures. Google
    Finance's compare and Koyfin draw it; Glaser, Iliewa & Weber (J. Finance 2019) found price
    charts and return charts lead readers to different expectations. Two lines on one percent
    scale, never two y-axes; no shading of the gap and no colour for who is ahead. The fund's line
    is dashed, so identity does not rest on colour alone. No labels at the lines' ends: the facts
    line above gives both figures, and labels on the plot hid its last weeks (outside review).
    """
    pts = series_until(rows, report_date)
    own_adj = adjusted_by_date(rows)
    bench = adjusted_by_date(bench_rows)
    shared = [i for i, r in enumerate(pts) if r["date"] in bench and r["date"] in own_adj]
    if len(shared) < 10:
        return ""
    start, last = shared[0], shared[-1]
    fund = benchmark_for(key)
    base_n, base_b = own_adj[pts[start]["date"]], bench[pts[start]["date"]]
    if not base_n or not base_b:
        return ""
    own = [(i, (own_adj[pts[i]["date"]] / base_n - 1) * 100) for i in range(start, last + 1)]
    ref = [(i, (bench[pts[i]["date"]] / base_b - 1) * 100) for i in shared]
    values = [v for _, v in own + ref] + [0.0]
    lo, hi = min(values), max(values)
    pad = (hi - lo) * _PAD or 1.0
    lo, hi = lo - pad, hi + pad
    n = len(pts)

    def x_of(i: int) -> int:
        return round(i / (n - 1) * _W)

    def y_of(v: float) -> int:
        return round((hi - v) / (hi - lo) * _H)

    all_ticks = nice_ticks(lo, hi)
    step = all_ticks[1] - all_ticks[0] if len(all_ticks) > 1 else 1.0
    # 16%: a label sits above its line, and nearer the top it would stand out of a 100px phone plot
    ticks = [t for t in all_ticks if y_of(t) >= _H * 0.16 and abs(t) > step * 1e-6]
    # With no other gridline left, the one the 16% rule cut stays, its label under its line, so the
    # chart keeps a scale beside 0% (fourth outside review).
    lifted = [] if ticks else [t for t in all_ticks if abs(t) > step * 1e-6 and 0 <= y_of(t) < _H * 0.16][:1]
    grid = "".join(f'<line class="pc-grid" x1="0" x2="{_W}" y1="{y_of(t)}" y2="{y_of(t)}" '
                   'vector-effect="non-scaling-stroke"/>' for t in ticks + lifted)
    grid += (f'<line class="rc-zero" x1="0" x2="{_W}" y1="{y_of(0)}" y2="{y_of(0)}" '
             'vector-effect="non-scaling-stroke"/>')
    labels = "".join(f'<span class="pc-ylab" style="top:{y_of(t) / _H * 100:.1f}%">{_tick_pct(t, step)}</span>'
                     for t in ticks)
    labels += "".join(f'<span class="pc-ylab rc-below" style="top:{y_of(t) / _H * 100:.1f}%">'
                      f'{_tick_pct(t, step)}</span>' for t in lifted)
    # The zero line's label sits above its line, like the others, unless the line is near the top
    # of the plot, where it would ride up into the facts line: then it sits below.
    below = " rc-below" if y_of(0) < _H * 0.18 else ""
    labels += f'<span class="pc-ylab{below}" style="top:{y_of(0) / _H * 100:.1f}%">0%</span>'
    lines = (_polylines([(x_of(i), v) for i, v in ref], y_of, "rc-fund")
             + _polylines([(x_of(i), v) for i, v in own], y_of, "rc-own"))

    tick = display_name(key)
    last_own, last_ref = own[-1][1], ref[-1][1]
    since, until = _day(pts[start]["date"]), _day(pts[last]["date"])
    span = f"Since {since}" if last == n - 1 else f"{since} → {until}"
    facts = (f'<div class="pc-facts"><span>{span}: {tick} {_pct(last_own)} · '
             f'{fund} ({_FUND_NAME[fund]}) {_pct(last_ref)}</span></div>')
    legend = ('<div class="pc-key">'
              f'<span class="pc-key-item"><i class="pc-swatch rc-own"></i>{tick}</span>'
              f'<span class="pc-key-item"><i class="pc-swatch rc-fund"></i>{fund}</span></div>')
    in_view = [r for r in series_until(bench_rows, None) if pts[start]["date"] <= r["date"] <= pts[last]["date"]]
    split = (" and a share split is taken out, here from both lines" if _splits(pts[start:last + 1])
             else " and the fund's own share split is taken out" if _splits(in_view) else "")
    note = (f"Both start at 0% on {since}, the first report with both prices. As in the chart above, "
            f"each point is one morning report{split}.")
    if last != n - 1:
        note += f" The last report with both prices is {until}, so both lines stop there."
    if currency and currency.upper() != "USD":
        note += f" The share's change is in its own currency ({_escape_attr(currency.upper())}), the fund's in US dollars."
    aria = _escape_attr(f"Percent change, {span}: {tick} {_pct(last_own)}, {fund} {_pct(last_ref)}.")
    return (
        '<div class="rc">'
        f'<div class="dd-eyebrow">Against {_FUND_NAME[fund]} ({fund})</div>'
        f'{facts}'
        '<div class="pc-plot rc-plot">'
        f'<svg class="pc-svg" viewBox="0 0 {_W} {_H}" preserveAspectRatio="none" '
        f'role="img" aria-label="{aria}">{grid}{lines}</svg>'
        f'{labels}'
        '</div>'
        f'<div class="pc-xaxis">{_month_labels(pts, x_of)}</div>'
        f'{legend}'
        f'<div class="pc-note">{note}</div>'
        '</div>'
    )


def price_chart_html(key: str, rows: list[dict] | None, report_date: str | None,
                     price_fn, bench_rows: list[dict] | None = None, currency: str = "USD") -> str:
    """The chart block for one name, or ``""`` with fewer than two points.

    ``rows`` are ``{date, price, sma50, sma200}`` dicts (any order); ``price_fn``
    is the drill-down's currency-aware formatter, so the stated numbers read like
    the rest of the card. A share split on or before the report on screen is taken out
    (``split_adjusted_rows``): earlier prices and averages are in after-split prices. ``bench_rows`` are the same rows for the name's fund
    (``benchmark_for``): when given, the block ends with ``relative_chart_html``.
    """
    cut = len(series_until(rows, report_date))
    if cut < 2:
        return ""
    # Splits are found over the whole history (a report on a split day needs the averages after it),
    # and only those up to the report on screen are taken out.
    pts, splits = split_adjusted_rows(series_until(rows, None), cut - 1)
    pts = pts[:cut]

    values = [r[f] for r in pts for f, _, _ in _SERIES if r[f] is not None]
    lo, hi = min(values), max(values)
    pad = (hi - lo) * _PAD or abs(hi) * _PAD or 1.0
    lo, hi = lo - pad, hi + pad

    def y_of(v: float) -> int:
        return round((hi - v) / (hi - lo) * _H)

    n = len(pts)

    def x_of(i: int) -> int:
        return round(i / (n - 1) * _W)

    # Gridlines with their values (HTML labels, positioned in % of the box).
    ticks = nice_ticks(lo, hi)
    step = ticks[1] - ticks[0] if len(ticks) > 1 else 1.0
    # A label sits just above its gridline; one in the top strip would ride up
    # into the facts line, so that gridline is left out.
    ticks = [t for t in ticks if y_of(t) >= _H * 0.1]
    grid = "".join(
        f'<line class="pc-grid" x1="0" x2="{_W}" y1="{y_of(t)}" y2="{y_of(t)}" '
        'vector-effect="non-scaling-stroke"/>'
        for t in ticks
    )
    y_labels = "".join(
        f'<span class="pc-ylab" style="top:{y_of(t) / _H * 100:.1f}%">'
        f'{_tick_label(t, step)}</span>'
        for t in ticks
    )

    lines = "".join(
        _polylines([(x_of(i), r[field]) for i, r in enumerate(pts)], y_of, cls)
        for field, cls, _ in reversed(_SERIES)          # price drawn last, on top
    )

    # Month starts along the bottom (session scale, so weekends take no width); one too close to the
    # right edge or to its neighbour is left out (_month_labels, shared with the fund chart).
    x_labels = [_month_labels(pts, x_of)]

    first, last = pts[0], pts[-1]
    hi_row = max(pts, key=lambda r: r["price"])
    lo_row = min(pts, key=lambda r: r["price"])
    change = (last["price"] / first["price"] - 1) * 100 if first["price"] else None
    change_str = f" ({_sign(change)}{_fmt_num(change, 1)}%)" if change is not None else ""
    facts = (
        '<div class="pc-facts">'
        f'<span>{_day(first["date"])} → {_day(last["date"])}: '
        f'{price_fn(first["price"])} → {price_fn(last["price"])}{change_str}</span>'
        f'<span>high {price_fn(hi_row["price"])} · {_day(hi_row["date"])}</span>'
        f'<span>low {price_fn(lo_row["price"])} · {_day(lo_row["date"])}</span>'
        '</div>'
    )
    legend = (
        '<div class="pc-key">'
        + "".join(
            f'<span class="pc-key-item"><i class="pc-swatch {cls}"></i>{label}</span>'
            for field, cls, label in _SERIES
            if any(r[field] is not None for r in pts)
        )
        + '</div>'
    )
    nd = 0 if hi_row["price"] >= 10_000 else 2          # KRW prices carry no cents

    def _plain(v: float) -> str:
        return _fmt_num(v, nd)

    aria = _escape_attr(
        f"Price from {_day(first['date'])} to {_day(last['date'])}: "
        f"{_plain(first['price'])} to {_plain(last['price'])}; "
        f"high {_plain(hi_row['price'])} on {_day(hi_row['date'])}, "
        f"low {_plain(lo_row['price'])} on {_day(lo_row['date'])}."
    )
    return (
        '<div class="pc">'
        '<div class="dd-eyebrow">Price</div>'
        f'{facts}'
        '<div class="pc-plot">'
        f'<svg class="pc-svg" viewBox="0 0 {_W} {_H}" preserveAspectRatio="none" '
        f'role="img" aria-label="{aria}">{grid}{lines}</svg>'
        f'{y_labels}'
        '</div>'
        f'<div class="pc-xaxis">{"".join(x_labels)}</div>'
        f'{legend}'
        f'<div class="pc-note">{" ".join(filter(None, (basis_note(key), split_note(splits))))}</div>'
        f'{relative_chart_html(key, rows, bench_rows, report_date, currency) if bench_rows else ""}'
        '</div>'
    )
