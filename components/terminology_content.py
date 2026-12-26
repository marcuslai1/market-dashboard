"""Terminology page content: the sections, as data, plus the era line.

Copy lives here; layout lives in ``components/terminology.py``. The split exists
because a module that is 95% prose is one where the layout is unreadable — and
because ``SECTIONS`` has to be a single array that drives *both* the index rail
and the body, so a section can never exist without a nav entry or vice versa.

Every entry carries three layers, and they must look different:

  answer   plain language, one or two sentences, no formula. The thing the
           reader came for; ninety percent of them can stop here.
  body     the precise rule — plates, grids, bands. Structured, never a wall
           of paragraphs.
  drawers  the audit trail. Caveats and edge cases, behind a door.
  history  dated method changes, behind a door labelled as history. They answer
           "what changed?", not "what does this mean?" — same content, correct
           shelf.

**Facts only since 2026-10-01** (MarketReport spec 2026-10-01-info-only-watchlist,
O7; tag ``pre-label-removal``). The sections that defined the signal labels and
the machinery around them — the six signals, R:R, episodes and verdicts,
calibration, macro scenarios, the entry block and the catalyst entry path — were
removed with the labels; the era line says when the labels ran. Every definition
below was checked against the pipeline code on 2026-10-01.

Dollar signs are written as ``&#36;`` throughout: two bare ``$`` in one markdown
block make Streamlit parse everything between them as LaTeX.
"""
from __future__ import annotations

#: The day this site stopped rendering signal labels, for every report date.
SITE_FACTS_ONLY_SINCE = "2026-10-01"
#: First report with the 2026-10-10 information fixes (MarketReport PIPELINE_FEATURES
#: §127): Yahoo's estimated earnings dates marked, the company's confirmed dates,
#: open-market volume against the same time of day, the new headline choice. The
#: first run after the merge — move it if the merge lands later.
INFO_FIXES_SINCE = "2026-10-12"
#: First report that carries each name's usual day and its distance from the 50-day
#: average in usual days (MarketReport spec 2026-12-09-vs-50-day-in-usual-days). The
#: first run after the merge — move it if the merge lands later.
USUAL_DAY_SINCE = "2026-12-10"
#: The day the pipeline's evaluation log started taking rows (its scoring record).
EVAL_LOG_FROM = "2026-04-01"

# ── HTML helpers ──────────────────────────────────────────────────────────
# Pure string builders. No Streamlit import: this module is copy, and copy
# should be testable without booting an app.


def _plate(code: str) -> str:
    """A formula plate. Wrap variable names in <var> — they render brass,
    because a variable is a data reference and brass is the data axis.

    A <div>, NOT a <pre>, even though <pre> is the semantically obvious tag.
    Streamlit's markdown renderer overrides the `pre` component for its own
    syntax highlighting, so a raw <pre> arrives stripped of its class with the
    newlines collapsed — the formula renders as a run-on italic sentence.
    Verified in the live DOM, which is why test_formula_plates_render_as_blocks
    exists.

    Blank lines are emitted as ``&nbsp;`` lines rather than truly empty ones:
    the page is ONE CommonMark HTML block and a blank line is what closes such a
    block.
    """
    body = code.replace(chr(10) + chr(10), chr(10) + "&nbsp;" + chr(10))
    return f'<div class="term-plate">{body}</div>'


def _grid(pairs, label_w: str = "132px") -> str:
    """Fixed label column, 1fr content column, rows on hairlines.

    The 1fr is load-bearing: a content column with no flexible track collapses
    to its minimum. Every definition starting at the same x is what gives the
    page a vertical edge you can scan by label alone.
    """
    rows = "".join(
        f'<div class="term-row"><div class="term-label">{label}</div>'
        f'<div class="term-def">{body}</div></div>'
        for label, body in pairs
    )
    return f'<div class="term-grid" style="--label-w:{label_w};">{rows}</div>'


def _note(html: str) -> str:
    """A short prose paragraph inside layer 2, for the one or two places where
    the rule genuinely is a sentence."""
    return f'<p class="term-note">{html}</p>'


def _limits(items) -> str:
    """Terracotta-railed list — the site's one colour for a trust limitation."""
    rows = "".join(
        f'<div class="term-limit"><b>{head}</b> {body}</div>' for head, body in items
    )
    return f'<div class="term-limits">{rows}</div>'


def era_line_html(first_labelled: str | None, last_labelled: str | None,
                  cutover: str | None) -> str:
    """The one dated line about the signal labels (spec §9, O7).

    ``first_labelled`` / ``last_labelled`` are the first and last report dates on
    file that carry a label; ``cutover`` is the first report after them that
    carries none (``None`` until the pipeline stops producing labels). The line
    makes no claim about how the labels performed — the change is a choice about
    what this site shows, not a verdict on them.
    """
    start = first_labelled or "the first report"
    if cutover:
        ran = (f"Signal labels (BUY, ACCUMULATE, WATCH, HOLD, CAUTION, AVOID) shipped in the "
               f"reports from {start} to {last_labelled}; the pipeline stopped producing them "
               f"from {cutover}.")
    else:
        ran = (f"Signal labels (BUY, ACCUMULATE, WATCH, HOLD, CAUTION, AVOID) have shipped in "
               f"the reports since {start}; the pipeline stops producing them at a planned "
               "cutover.")
    return (
        '<div class="term-era">'
        f"{ran} They were logged for scoring from {EVAL_LOG_FROM}. Since "
        f"{SITE_FACTS_ONLY_SINCE} this site shows facts only, for every report date — a "
        "choice about what the site presents, not a finding about the labels. The label "
        "history stays in the project repository and its frozen database."
        "</div>"
    )


# ── Sections ──────────────────────────────────────────────────────────────
# Order is the reader's: how the Watchlist is laid out, then the drill-down's
# blocks in the order they appear, then the Briefing's pulse strip, then the
# caveats that qualify all of it.

SECTIONS = [
    # 1 ─────────────────────────────────────────────────────────────────────
    {
        "id": "order",
        "title": "Watchlist Order",
        "descriptor": "The same order every day, unless you sort by growth",
        "kw": ("order watchlist grouped group cluster clusters sort sorting alphabetical "
               "a-z rows layout fixed semis bigtech neocloud header median move "
               "experimental sales growth two-year average latest quarter operating margin "
               "logo logos icon mark marks"),
        "answer": (
            "Companies are grouped by business, each group under its own heading, and "
            "listed in one fixed order. A control above the table can sort them by sales "
            "growth instead. Nothing on the page rates a company."
        ),
        "body": (
            _grid([
                ("Groups",
                 "The largest group first; groups of equal size by name. A company with no "
                 "group goes in “Other” at the end."),
                ("Day, and the price beside it",
                 "<b>Price</b> and <b>Day</b> are the regular session's: during US trading hours "
                 "they move, after the close they stand. A price from outside those hours is set "
                 "beside them and named: <b>pre-market</b> before the open, <b>after hours</b> "
                 "once it has closed, <b>overnight</b> in the night. Its move is counted from "
                 "that close."),
                ("Opening a company",
                 "First what it does and up to five figures, then its price chart with its news and "
                 "price levels beside it. “All the figures”, the company's profile and its "
                 "earnings are behind their headings."),
                ("Names",
                 "Alphabetical by ticker inside each group."),
                ("Company marks",
                 "The small square beside a company's name, here and on the Briefing, is the "
                 "company's own icon or logo, taken from its website. It is there only to tell "
                 "the rows apart and says nothing about the share. Each mark belongs to its "
                 "company. A company with no picture on file gets its first letter."),
                ("Stability",
                 "The order is a rule, not a list, so it never moves with the day's prices and "
                 "a newly added ticker slots itself in. Retired tickers are left out."),
                ("Group header",
                 "The group's name, how many companies it has, and the day, 5-day and 1-month change "
                 "of its <b>middle company</b> (the median): half did better, half worse. The “vs "
                 "cluster” figures of an opened company are measured against it. A group of one "
                 "has none."),
                ("Sales growth sort (experimental)",
                 "<b>Order</b> above the table. “By group” is the default. “Sales growth · "
                 "2-year” sorts by the <b>two-year average sales growth</b>: last full year's "
                 "sales to analysts' forecast for next year, as a yearly rate. “Sales growth · "
                 "latest quarter” sorts by the latest reported quarter's sales against the same "
                 "quarter a year earlier. Fastest first; names without a figure last."),
                ("Growth line",
                 "In a sorted view each row adds one line: both growth figures, the month the "
                 "latest quarter ended, and the <b>operating margin</b> (operating profit as a "
                 "share of sales) a year earlier → in the latest quarter. The figure the rows "
                 "are sorted by is in bold."),
            ], label_w="124px")
            + _note("Every report date — including reports from before "
                    f"{SITE_FACTS_ONLY_SINCE} — renders in this order by default, with the same "
                    "columns.")
        ),
        "drawers": [
            ("About the growth figures",
             "<p>They measure a company's <b>sales</b>, not its share price, and the sort is a "
             "way to read the list, not a pick list: nothing has tested whether faster growth "
             "picks better stocks. The figures come from Yahoo Finance (reported results and "
             "analysts' average forecasts) and are refreshed weekly, so they carry their own "
             "date and are the same for every report date. Yahoo can lag a company's newest "
             "quarter by one report, and a single quarter's margin can include one-off costs. "
             "Fiscal years end in different months, so “next year” is not the same twelve "
             "months for every company.</p>"),
        ],
        "history": [
            ("2026-10-06", "experimental sales growth sort",
             "<p>An order control was added above the table: the fixed cluster order stays the "
             "default, and a reader can sort by two-year or latest-quarter sales growth, with "
             "each row's growth figures and operating margin shown. Numbers only, no growth "
             "labels and no colour.</p>"),
            (SITE_FACTS_ONLY_SINCE, "fixed order replaces signal groups",
             "<p>The Watchlist used to group rows by signal label and sort each group by "
             "one-month return, so a name's position changed from day to day. Labels left the "
             "site on this date; the cluster order replaced them.</p>"),
        ],
    },
    # 2 ─────────────────────────────────────────────────────────────────────
    {
        "id": "price-chart",
        "title": "Price Chart",
        "descriptor": "The line at the top of every drill-down",
        "kw": ("price chart line history close closes averages 50-day 200-day sma trend "
               "high low first last since march intraday singapore korea "
               "fund benchmark against compare relative soxx qqq spy split splits"),
        "answer": (
            "The name's price at each morning report since its first one, with its 50- and "
            "200-day averages. Numbers only: no zones, targets or marks of any kind."
        ),
        "body": _grid([
            ("Price",
             "The price each morning report recorded. For US listings that is the last "
             "close. Singapore and Korea markets are usually open when the report runs, so "
             "their points are prices from inside that day's session, not closes — the "
             "chart says so under those names. After a share split the earlier prices are put in "
             "after-split prices: an 8-for-1 split divides every earlier price by 8, so the line "
             "shows no false drop. The note under the chart names the split. A past report from "
             "before a split shows the prices it recorded."),
            ("50- / 200-day avg",
             "The same averages as in Price Levels, drawn dashed and dotted; across a split they "
             "are scaled like the price."),
            ("Window",
             "From the name's first report to the report on screen: a past report shows the "
             "chart as it stood that day. Names joined the watchlist between March and "
             "August 2026, so their charts start at different dates."),
            ("Figures above",
             "First and last price with the change between them, and the highest and lowest "
             "price on the chart with their dates. Gridlines carry round price values."),
            ("Spacing",
             "One step per report, not per calendar day: weekends, holidays and days with "
             "no report take no width."),
            ("Against its fund",
             "Under the price, a second chart sets the share's percent change beside a market "
             "fund's, both from 0% on the first report that has both prices, on the same steps "
             "as the chart above. The fund is <b>SOXX</b> (a fund of chip companies) for the chip "
             "makers and for the AI hardware, power and data-centre names the project measures "
             "against it; <b>QQQ</b> (the Nasdaq 100 fund) for Amazon, Alphabet, Meta, Microsoft, "
             "Palantir and Anthropic; <b>SPY</b> (the S&amp;P 500 fund) for any other name. The "
             "fund is an index fund, not one of the Watchlist's groups. The chart shows whether a "
             "move belongs to the share or to the market its fund follows; it does not say which "
             "is better. A share listed outside the US moves in its own currency, the fund in US "
             "dollars. A share split is taken out of both lines, so they show the change in value: "
             "it is found where the price and its 50-day average step by the same split ratio from "
             "one report to the next. The chart above takes a split out the same way."),
        ], label_w="150px"),
        "drawers": [
            ("Why the last point can differ from the price in the row",
             "<p>The chart is drawn from the reports' own prices. On the latest report the "
             "row and the drill-down header show the live quote when Yahoo returns one, while "
             "the chart's last point stays at the report's price.</p>"),
        ],
        "history": [],
    },
    # 3 ─────────────────────────────────────────────────────────────────────
    {
        "id": "levels",
        "title": "Price Levels",
        "descriptor": "The ladder at the top of every drill-down",
        "kw": ("levels level support resistance swing high low zone ladder sma50 sma200 "
               "moving average distance move last price live quote tag pre post night overnight "
               "pre-market after-hours session"),
        "answer": (
            "Prices the chart has turned at — up to two below the last price (support) and "
            "two above it (resistance) — with the 50- and 200-day averages, sorted high to "
            "low. Each shows the move from the last price needed to reach it."
        ),
        "body": (
            _plate(
                "move to level = (<var>level</var> − <var>last</var>) / <var>last</var>"
            )
            + _grid([
                ("Support / resistance",
                 "Swing lows and highs (a bar's low or high that is the extreme of the five "
                 "sessions either side), merged when within 1.5% of each other. The nearest "
                 "two below the price are supports, the nearest two above are resistances. "
                 "The look-back starts at a year and shortens to six, three or one month until "
                 "the nearest support is within 30% of the price."),
                ("50- / 200-day avg",
                 "The simple average of the last 50 or 200 daily closes."),
                ("Last",
                 "The last price — the report's, or the live quote on the latest report when "
                 "Yahoo returns one. A US share or fund quoted outside regular hours "
                 "says so: <b>pre-market</b> (04:00 to 09:30 New York), "
                 "<b>after hours</b> (16:00 to 20:00) or <b>overnight</b> (overnight "
                 "trading, shown 20:05 to 04:00, Sunday evening to Friday morning). Its move "
                 "is from the last regular close. The Watchlist sets it beside the regular "
                 "session's own price and move; the quote strip above an older briefing "
                 "shows it in their place. Yahoo gives an overnight price no time, so its "
                 "age is not known."),
            ], label_w="150px")
        ),
        "drawers": [
            ("Why some names show fewer levels",
             "<p>When the pipeline finds no swing level on one side of the price it fills the "
             "gap with a moving average or a fixed percentage of the price, so that its old "
             "risk-reward ratio had something to divide by. Those fill-ins are not prices the "
             "chart turned at, so the ladder leaves them out: a name trading above every swing "
             "high it has shows no resistance at all.</p>"),
        ],
        "history": [],
    },
    # 4 ─────────────────────────────────────────────────────────────────────
    {
        "id": "technicals",
        "title": "Technical Indicators",
        "descriptor": "Price-and-volume readings, as numbers",
        "kw": ("technical technicals rsi sma50 sma 50 sma200 moving average volume trend "
               "days above rising returns 5-day five day 1-month month cluster relative "
               "usual day typical move stretched volatility"),
        "answer": (
            "Price-and-volume readings computed from daily bars. The site prints each one as "
            "a number, with no zone word and no colour band."
        ),
        "body": _grid([
            ("RSI (14-session)",
             "Relative Strength Index with Wilder smoothing over 14 sessions, 0–100: the "
             "balance of average gains against average losses. Readings above 70 and below "
             "30 are conventionally called overbought and oversold; the site does not label "
             "them."),
            ("vs 50-day",
             "Percent distance of the last price from its 50-day average: (last − average) / "
             "average. The Watchlist gauge draws it centred on zero, clamped at ±20%: a bar cut "
             "off there ends in a bright cap, and its printed figure is the full distance."),
            ("vs 50-day, in usual days",
             "The same distance divided by the share's <b>usual day</b> (the next entry), "
             "keeping its sign: −3.8 means the price is 3.8 usual days below its 50-day "
             "average. It puts a calm share and a volatile one on one scale: 7% below the "
             "average is nearly four usual days for a share with a 1.9% usual day and one "
             "for a share with a 7% usual day. The distance builds up over weeks, so this "
             "figure runs larger than a one-day move does: for a price that moves at random "
             "it is beyond 3, up or down, nearly half the time. It is not the briefing's "
             "one-day “× usual”, where 2 is a large day. It describes where the price is. It "
             "is not a forecast, and nothing on the site is sorted, coloured or marked by "
             "it."),
            ("Usual day",
             "The standard deviation of the share's last 60 daily percent changes, close to "
             "close: a measure of how much it moves. On most days it moves less than this, "
             "and one large day, such as a results day, lifts the figure for 60 sessions. "
             "It is computed from completed sessions on the same adjusted daily "
             "bars as the averages, so a share split or a dividend is not counted as a "
             "move. A share with fewer than 61 completed sessions of price history shows "
             "neither figure. The briefing's “× usual” uses the day's change saved in up to "
             "60 earlier morning reports, which are never edited, so the two can differ, and "
             "sharply after a share split."),
            ("50-day average",
             "<b>Rising</b> when the average is higher than it was ten sessions ago, otherwise "
             "<b>not rising</b>. There is no separate flat state."),
            ("Sessions above",
             "Consecutive sessions, counting back from the latest, that closed above that "
             "session's own 50-day average."),
            ("Volume",
             "The latest session's volume divided by the average of the last ten sessions "
             "(the latest included). 1.40× means 40% above that average. A Singapore or "
             "Korea listing is still trading when the morning report runs, so its volume so "
             "far is compared with its usual volume at the same time of day: the middle "
             "(median) of the report's own reading over its last ten runs, shown as "
             "“usual by this time of day”. With fewer than five such readings no ratio is "
             "shown."),
            ("5-day · 1-month",
             "Price change against the close 5 and 21 sessions earlier."),
            ("vs cluster",
             "The name's day, 5-day and 1-month change minus the median of its cluster, in "
             "percentage points. Only clusters with two or more names have one."),
        ], label_w="150px"),
        "drawers": [
            ("When the price is newer than the bars",
             "<p>Some exchanges' daily bars arrive a session late. The price is then the "
             "latest quote, the 5-day and 1-month windows count back from the quote's own "
             "session, and the averages, RSI, usual day and volume ratio are a session behind. The "
             "drill-down says so in a Data freshness chip.</p>"),
        ],
        "history": [
            (USUAL_DAY_SINCE, "the distance from the 50-day in usual days",
             "<p>Reports before this date carry no usual day, so an opened row for an older "
             "date shows the percent distance alone.</p>"),
            (INFO_FIXES_SINCE, "volume on a market still open",
             "<p>Until this date a Singapore or Korea listing's volume so far was divided by "
             "the average of whole sessions, so an ordinary morning read about half of "
             "normal: UOB showed 0.33× on 7 Oct, a normal day once the session closed.</p>"),
            (SITE_FACTS_ONLY_SINCE, "definitions corrected",
             "<p>This page said the volume ratio used a 20-day average and that “rising” "
             "compared the 50-day average with five sessions earlier at a 0.3% margin. The "
             "pipeline uses a ten-session average and a plain ten-session comparison; the "
             "definitions above are the pipeline's.</p>"),
        ],
    },
    # 5 ─────────────────────────────────────────────────────────────────────
    {
        "id": "valuation",
        "title": "Valuation Metrics",
        "descriptor": "Multiples and estimates, as reported",
        "kw": ("valuation forward pe p/e peg fcf free cash flow yield p/b book "
               "revenue growth eps estimate dividend yield cluster median premium "
               "consensus analyst sell-side yahoo"),
        "answer": (
            "Fundamental readings from Yahoo Finance. The forward P/E is also shown against "
            "the median of the name's cluster."
        ),
        "body": _grid([
            ("Forward P/E",
             "Price divided by analysts' consensus earnings per share for the company's next "
             "full fiscal year (Yahoo Finance's convention, not a twelve-month blend). Fiscal "
             "years end in different months — NVIDIA's in January, Microsoft's in June, "
             "Micron's in August — so two names' figures can cover windows months apart; from "
             "2 October 2026 the drill-down names the year (“FY to Jan 2028”) when Yahoo's "
             "figures confirm it, and leaves it off when they do not."),
            ("Cluster median",
             "Median forward P/E across the cluster's names that have one, with this name's "
             "percent premium or discount. Clusters with fewer than two priced names have no "
             "median."),
            ("PEG",
             "Forward P/E divided by expected earnings growth, in percent."),
            ("FCF yield",
             "Trailing free cash flow divided by market capitalisation."),
            ("P/B",
             "Price divided by book value per share."),
            ("Foreign reporters",
             "ASML, TSMC, SK hynix, Nokia and WeRide trade in US dollars but report in euros, "
             "Taiwan dollars, won and renminbi. Yahoo can divide the dollar price by "
             "home-currency book value and cash flow without saying so (ASML's P/B read 1,558x "
             "on 1 October 2026; 28x on its Amsterdam listing), so P/B and FCF yield are not "
             "shown for any of the five on any date. Their P/E figures are on one currency and "
             "stay."),
            ("Revenue growth, last quarter y/y",
             "The latest reported quarter's revenue against the same quarter a year earlier."),
            ("Est. revenue growth, this FY / next FY",
             "Analysts' consensus revenue for the company's current fiscal year against the last "
             "reported one, and for the next fiscal year against the current one (from 7 October "
             "2026). “This FY” is the year the company is in, or has just ended and not yet "
             "reported. Read beside the last quarter's figure, they show whether growth is "
             "expected to speed up or fade (Micron's sales forecast: about +106% this year, +14% "
             "the next). Not shown when Yahoo has no base year."),
            ("Est. EPS growth, next FY",
             "Analysts' consensus EPS for the next fiscal year against the current one (from "
             "2 October 2026; not shown when the current year is a loss)."),
            ("EPS growth, last quarter y/y",
             "The last reported quarter's EPS against the same quarter a year earlier — a "
             "result, not an estimate. One-off gains swing it (it was labelled an estimate "
             "here until 2 October 2026)."),
            ("Dividend yield",
             "Trailing twelve-month dividends divided by the current price."),
            ("Sell-side consensus",
             "Yahoo's summary of the analysts covering the name (for example “Strong buy · "
             "59 analysts”). A third-party figure, quoted with its source; this site makes no "
             "rating of its own."),
        ], label_w="150px"),
        "drawers": [],
        "history": [],
    },
    # 5b ────────────────────────────────────────────────────────────────────
    {
        "id": "profile",
        "title": "Company Profile",
        "descriptor": "What the company does, from its own filings",
        "kw": ("company profile business what they do revenue mix segment segments region "
               "geography customers customer competitors competition changes acquisition "
               "sources disclosed reported checked filing annual report"),
        "answer": (
            "A short card in each drill-down: what the company does, how its revenue splits, "
            "who buys from it, who it competes with and what has changed in its business in "
            "the last year, each fact linked to its source. Facts only: no opinion, no outlook."
        ),
        "body": (
            _grid([
                ("Revenue mix",
                 "Each segment's share of revenue in the latest full fiscal year the annual "
                 "report covers, as the company reports its segments; the heading names the "
                 "period. A bank's revenue is its total income."),
                ("By region",
                 "The same year by region, on the basis the company states (where the "
                 "customer is, or where the goods ship). “Not disclosed” when it gives none."),
                ("Customers",
                 "How concentrated sales are, in the company's own numbers, then up to five "
                 "named customers. <b>Disclosed</b>: the company names the customer or states "
                 "its share. <b>Reported</b>: only a secondary source names it."),
                ("Competitors",
                 "As named in the company's annual report; when it names none, one secondary "
                 "source, and the line says so."),
                ("Changes",
                 "Material changes to the business in the past 12 months, dated by "
                 "announcement: acquisitions, sales of a business, new named customers, new "
                 "ventures, new segments, a first move to a new contract model. Not price "
                 "moves, results or guidance."),
                ("Sources",
                 "The s1, s2 … beside a fact link to the document it rests on; the list at the "
                 "foot dates each document and says whether it is the company's own (primary) "
                 "or a secondary source."),
                ("Checked",
                 "One research agent wrote each card and a second checked it against its "
                 "sources. “Checked” is the last time the card was verified: cards are "
                 "re-checked in rotation and updated when the business changes, so the date "
                 "can be weeks old."),
            ], label_w="124px")
            + _note("The same card shows on every report date: it describes the company, "
                    "not the day.")
        ),
        "drawers": [],
        "history": [],
    },
    # 6 ─────────────────────────────────────────────────────────────────────
    {
        "id": "earnings",
        "title": "Earnings",
        "descriptor": "The next report date and past reactions",
        "kw": ("earnings print report date days until next reported band reaction "
               "implied move history beat miss calendar"),
        "answer": (
            "The Watchlist's Earnings column is the next report date and the calendar days "
            "to it. Within two weeks of a print, the drill-down adds the name's own past "
            "earnings-day moves, projected onto today's price."
        ),
        "body": (
            _grid([
                ("Next report",
                 "From the Yahoo earnings calendar. “est.” means Yahoo itself marks the date as "
                 "an estimate: it has not seen the company announce one. For a report in the next "
                 "60 days, when the project has recorded the date from the company's own "
                 "announcement, that date is shown instead of Yahoo's and the drawer says “date "
                 "confirmed by the company”. "
                 "“reported” means the result came out after the last US close; “no calendar” "
                 "means the calendar could not be read, which is not the same as no date."),
                ("Days",
                 "Calendar days from the report date to the earnings date."),
            ], label_w="150px")
            + '<div class="term-subhead">Past earnings reactions</div>'
            + _plate(
                "For each of the last N earnings dates:\n"
                "  <var>next_day_return</var> = (close_t+1 − close_t) / close_t\n"
                "\n"
                "<var>avg_up_pct</var>   = mean of positive next_day_returns\n"
                "<var>avg_down_pct</var> = mean of negative next_day_returns\n"
                "<var>max_up_pct</var>   = largest positive return\n"
                "<var>max_down_pct</var> = largest negative return\n"
                "\n"
                "average up move   = current_price × (1 + <var>avg_up_pct</var>)\n"
                "average down move = current_price × (1 + <var>avg_down_pct</var>)"
            )
            + _grid([
                ("N priors",
                 "How many past prints were used, shown in the drill-down so the sample size "
                 "is visible."),
                ("One-sided",
                 "If every past reaction went one way, the other side has no average and only "
                 "the populated side is shown."),
            ], label_w="150px")
        ),
        "drawers": [
            ("What the reactions are not",
             "<p>Not an options-implied move and not a forecast: the distribution of this "
             "name's own past earnings-day moves, projected onto today's price.</p>"),
        ],
        "history": [
            (INFO_FIXES_SINCE, "estimated and confirmed dates",
             "<p>Until this date Yahoo's estimated dates looked like announced ones, and a "
             "date Yahoo had wrong stayed wrong: Samsung's third-quarter results showed 28 Oct "
             "against the company's 29 Oct.</p>"),
            (SITE_FACTS_ONLY_SINCE, "setup archetypes removed",
             "<p>The band used to carry a setup tag — “priced for perfection”, “low bar” or "
             "“neutral” — read off the 50-day distance and RSI. It was an interpretation, not "
             "a measurement, and left the site with the labels.</p>"),
        ],
    },
    # 7 ─────────────────────────────────────────────────────────────────────
    {
        "id": "news",
        "title": "News & Context",
        "descriptor": "Headlines, thesis highlights and catalysts",
        "kw": ("news context thesis highlights guardrail catalyst headline headlines source "
               "contract earnings result recent yahoo publisher link"),
        "answer": (
            "Headlines tied to a name, each with its source: the name's recent headlines, "
            "thesis highlights and a catalyst line. They inform; nothing on the site changes "
            "because of them."
        ),
        "body": _grid([
            ("Recent news",
             "Up to three recent headlines Yahoo Finance links to the name, shown newest first, "
             "each with its publisher, date and a link when one was carried. When more than "
             "three qualify, headlines that lead with the company are picked first and market "
             "roundups last, so a roundup appears only when nothing else is left. Common "
             "template pieces are dropped when the title follows a known pattern: "
             "stock-versus-stock comparisons, daily price recaps and market-research releases. "
             "A piece worded differently can still appear. In reports from 2026-10-02 on. A name "
             "with no headline that day — most often a Singapore, Korea or European listing — "
             "shows none, and the list is left out."),
            ("Thesis highlights",
             "Notes from the project's tracked thesis for the name that matched that "
             "day's news."),
            ("Catalyst",
             "A dated, sourced event tied to the name — a contract, a launch, a guidance "
             "change — with the publication and a link when one was captured."),
            ("Earnings result",
             "The headline that reported a print, when the day's news carried one (in the "
             "Earnings drawer)."),
        ], label_w="150px"),
        "drawers": [],
        "history": [
            (INFO_FIXES_SINCE, "how the three are chosen",
             "<p>Until this date the three were the newest that passed the filters, so a "
             "market roundup could take a company's slot: on 9 Oct, the day after Samsung's "
             "record third-quarter profit, its three were a tablet launch, an analyst's "
             "comment on a possible Elon Musk phone and a “Stocks to Watch” list.</p>"),
        ],
    },
    # 8 ─────────────────────────────────────────────────────────────────────
    {
        "id": "data-health",
        "title": "Data-Health Flags",
        "descriptor": "When to read a number with care",
        "kw": ("data health flag flags anomaly stale session freshness quote bar conflict "
               "price sources holiday gap warning banner coverage degraded missing no news "
               "zero"),
        "answer": (
            "Terracotta chips at the top of a drill-down, and banners at the top of a page "
            "for the whole run. They describe the data, never the stock: read the numbers "
            "below them with care."
        ),
        "body": _grid([
            ("Data anomaly",
             "Two of the provider's figures disagree — two price sources more than 5% apart, "
             "or a day's change that does not fit the multi-day change — or the name has "
             "fewer than 50 daily bars, too few for a 50-day average."),
            ("No new session",
             "The market was closed: the bar and price are the previous report's."),
            ("Data freshness",
             "The price is newer than the latest daily bar, so averages and RSI are a session "
             "behind."),
            ("50-day average",
             "The price is far from its 50-day average, so the average is a distant "
             "reference."),
        ], label_w="150px")
        + '<div class="term-subhead">Page banners — the whole run</div>'
        + _grid([
            ("Coverage degraded",
             "The pipeline could not fetch data for more than a fifth of the watchlist that "
             "day; the banner names up to eight of the missing tickers."),
            ("No news this run",
             "The news feed returned no headline for any name, so no drill-down carries "
             "recent news for that report."),
        ], label_w="150px"),
        "drawers": [],
        "history": [],
    },
    # 9 ─────────────────────────────────────────────────────────────────────
    {
        "id": "pulse",
        "title": "Market Figures",
        "descriptor": "How the benchmarks are formatted",
        "kw": ("pulse strip benchmark benchmarks spy qqq vix us10y soxx usdsgd usd/sgd "
               "sgd singapore dollar currency decimals inverted volatility "
               "tag pre post night overnight session"),
        "answer": (
            "Six benchmarks — SPY · QQQ · VIX · US10Y · SOXX · USD/SGD "
            "— each showing the latest level and the day's percent change. Colour "
            "follows the sign, except <b>VIX</b>, which is inverted (rising "
            "volatility is the risk-off direction), and <b>USD/SGD</b>, which stays "
            "neutral: a currency move is good for some readers and bad for others. "
            "On the latest report SPY, QQQ and SOXX say <b>pre-market</b>, <b>after hours</b> or "
            "<b>overnight</b> when their live quote is from one of those US sessions, "
            "and their move is then from the last regular close (see Last under Price "
            "Levels)."
        ),
        "body": _grid([
            ("SPY · QQQ", "The S&amp;P 500 and Nasdaq-100 exchange-traded funds."),
            # The plain sentence stood at the top of the briefing card's VIX note on each day
            # the note ran; since 2026-11-25 the note holds only what a report says about the
            # VIX itself, and this is where a reader finds what it is.
            ("VIX", "The CBOE Volatility Index. It measures how big a swing in the S&amp;P 500 "
                    "traders are paying to protect against over the next 30 days, worked out "
                    "from options prices; it rises when stocks fall fast and more protection "
                    "is bought."),
            ("US10Y", "The 10-year U.S. Treasury yield, in percent."),
            ("SOXX", "The iShares Semiconductor exchange-traded fund."),
            ("USD/SGD", "Singapore dollars per US dollar at the US close (4 pm New York). A rise "
                        "means the US dollar strengthened, so a US-dollar holding is worth more "
                        "in SGD. The day's move runs US close to US close, the same window as the "
                        "stock figures."),
            ("Decimals",
             "Four-digit prices (SPY at 5,800) show 0 decimals for readability; sub-1000 "
             "prices show 2; USD/SGD shows 4."),
        ], label_w="124px"),
        "drawers": [],
        "history": [],
    },
    # 9b ────────────────────────────────────────────────────────────────────
    {
        "id": "briefing-charts",
        "title": "The Briefing's Pictures",
        "descriptor": "How to read the drawings on the day's page",
        "kw": ("briefing picture pictures day logos companies line above below arrow scale move "
               "drawing drawings story stories expected reported happened stripes striped solid "
               "outline before dates timeline time now verdict tell yet driver markets close"),
        "answer": (
            "Three kinds of picture, all drawn from figures the page also prints: the day's "
            "companies above and below one line, a drawing beside a story when the story has "
            "figures to draw, and the dates on one line of time. None of them rates anything."
        ),
        "body": _grid([
            ("The day's companies",
             "One logo a company, at the height of its day's move in the morning report: above "
             "the line it rose, below it fell, and twice as far is twice the move. Left and right "
             "mean nothing; a logo moves sideways only to make room. The largest moves are named, "
             "and a tap or a click names any other. An arrow marks a move so much larger than the "
             "rest that it stands at the picture's edge; its printed figure is the true one. "
             "Prices are the report's, not live ones."),
            ("A story's drawing",
             "An <b>outline</b> is what was expected, a <b>solid</b> shape is what happened, "
             "<b>stripes</b> are what is reported and not confirmed, <b>grey</b> is how it "
             "was before, and <b>blue</b> is time added to a date or cut from it. Lengths are to scale within one drawing. A story without figures "
             "that can be set side by side has no drawing."),
            ("The answer beside a headline",
             "<b>The business</b>: the news touches what a company earns its money with. <b>Only the "
             "mood</b>: it moved buyers and sellers, not the business. <b>Can't tell yet</b>: the "
             "pages read do not settle it. The reasons are in the story under it."),
            ("The line of time",
             "What has happened, now, and what is dated ahead, in Singapore time. An estimate or "
             "a report that is not confirmed says so in its line."),
            ("All names (older briefings)",
             "The strip of dots at the top of Names that moved is the same picture in small: one "
             "dot a company at its day's move, 0% in the middle, in rows by group. A hollow dot is "
             "a market still open when the report ran."),
            ("Markets",
             "<b>At the close</b> is the figure the briefing was written from; <b>Now</b> is the "
             "move since that close. A line shows the last 60 morning reports and ends on the "
             "briefing's day. Oil, gold and the dollar have no line because the site stores "
             "their price at the moment the report ran, not the settled one."),
        ], label_w="150px"),
        "drawers": [],
        "history": [],
    },
    # 10 ─────────────────────────────────────────────────────────────────────
    {
        "id": "limitations",
        "title": "Limitations",
        "descriptor": "What this site does not do",
        "kw": ("limitations limits caveat disclaimer not advice rating ratings "
               "personalized high frequency delay"),
        "answer": (
            "Four constraints that qualify every number above. They are not "
            "boilerplate — each one names something the site genuinely does not do."
        ),
        "body": _limits([
            ("Not advice, and no ratings.",
             "The site shows prices, technicals, levels, valuation, earnings dates and "
             "headlines for a fixed watchlist. It does not rate, rank or recommend a name, "
             "and it knows nothing of the reader's positions, risk tolerance or taxes."),
            ("Once a day.",
             "Reports are produced once per weekday, around midday Singapore time, after the "
             "US close. Live prices on the latest report are the only figures that move in "
             "between."),
            ("Provider data.",
             "Prices, calendars and fundamentals come from Yahoo Finance and can be late, "
             "revised or missing; the data-health chips flag the cases the pipeline can "
             "detect."),
            ("Levels are history.",
             "A support or resistance is a price the chart turned at before. It says nothing "
             "about whether the price will turn there again."),
        ]),
        "drawers": [],
        "history": [],
    },
]
