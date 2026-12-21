## Dev commands (read before running anything)

- Interpreter: `.venv\Scripts\python.exe` (this repo's venv; it is also what a
  bare `python` resolves to on this machine — the MarketReport pipeline uses
  anaconda3 instead, never mix them).
- Tests: `.venv\Scripts\python.exe -m pytest tests` — module form is required
  (puts the repo root on `sys.path`). Baseline 2026-12-21: 896 passed, after the trial view was merged ("New layout · trial" beside the briefing card, shown only when `data/briefing_page.json` is there; MarketReport `scripts/briefing_test.py publish-page` writes that file; `components/briefing/trial_page.py`, `tests/test_trial_page.py`; to remove the trial, follow that module's docstring); 760 on 2026-12-17, after the markets note's reason lines (the lines of the briefing's markets note that open with a Markets row's name sit in a box headed "Reported reasons" under the tiles; `tests/test_market_reasons.py`; 742 before it); 736 on 2026-12-14, after the inspiration batch (a strip of every name's day move on the Briefing, 60-report lines in five Markets tiles, the share against its fund and the price chart in after-split prices in an opened Watchlist row, a cap on cut-off vs 50-day bars; `tests/test_inspiration_batch.py`); 675 on 2026-12-09, after the usual day (two rows in an opened Watchlist row's Technicals: the distance from the 50-day average in the share's usual days and the usual day itself, from the report's `vs_sma50_x_usual` and `usual_move_pct`; plain ink, no colour, no mark, nothing sorted; `tests/test_usual_day.py`); 666 on 2026-12-08, after the company marks (a small square of each company's own icon or logo beside its name on the Watchlist and the briefing card; `lib/logos.py`, `tests/test_logos.py`, `tests/test_fetch_logos.py`; a new company's mark is one run of `python tools/fetch_logos.py` after its website is added to `assets/catalog.json` `tickers.domain`; the tool reads the company's own site only, never an icon service, and a site that refuses it is done by hand with `--file --source`; a company with no file draws its first letter); 558 the same day, after the night-session price on the live quotes (a `NIGHT` tag for US names from 21:00 to 04:00 New York, read from Yahoo's `fulldayPrice`; the caption names a session only when a quote carries its tag; `tests/test_night_session.py`); 462 on 2026-12-04, after the look and reading pass (section links pinned on a one-column Briefing, Week ahead as rows, sources as one line of links, company names and a one-line PC row (in the group order) on the Watchlist, warm surfaces with a brass accent; `tests/test_look_pass.py`); 439 on 2026-12-03, after the Briefing's wider page on a wide desktop window (up to 1,480px when the card is in two columns, the extra width to the right-hand column; `tests/test_wide_briefing.py`); 436 on 2026-11-25, after three follow-ups on the briefing card and the fixes from the outside review of them (below 1220px the chart follows names that moved; the source note under Upcoming events and an "Also moved" list past six names are closed drawers; `tests/test_card_followup.py`; 434 before the review); 428 before the follow-ups, after the briefing card's chart was replaced and its notes cut (the watchlist through time, a shared reason for names that moved together, levels on three Markets tiles); 406 before it, after the review of the published briefing card (`a5b1d31`); 404 before that, after the briefing card's text sizes, spacing, move colour and warmer text greys (`1ae6c6d`, `c158b86`; `tests/test_briefing_type.py`) (385 earlier that day, after the layout review, `ccd8876`: the Watchlist toolbar and two-line phone rows, the pinned opened row, the briefing card's two columns, long notes as lists; `tests/test_layout_batch1.py`, `test_layout_batch2.py`, `test_readable_text.py`) (331 earlier that day, after the look review's second batch: tablet columns, 44px tap targets, the past-report strip; `tests/test_look_batch2.py`) (318 on 2026-11-23 after the stale chip's colour test; 316 on 2026-11-20, after the briefing card's level tiles, VIX note and latched-day notice; 312 on 2026-10-10; 302 on 2026-10-06, after the experimental growth sort ; 287 before it; 283 before the revenue-estimate rows) (289 on 2026-10-02, before the market-read card went 2026-10-03).
  `tests/visual` is excluded by `pyproject.toml` and is ON-DEMAND only
  (`workflow_dispatch`; the weekly sweep was switched off 2026-10-01 — it renders
  the live `data/`, so it went stale daily); never regenerate pixel baselines for an
  ordinary UI change — eyeball locally, run the unit + AppTest suites, ship.
- Lint: `.venv\Scripts\python.exe -m ruff check .` — config in `pyproject.toml`,
  must stay clean (`tests/test_lint.py` enforces it).
- **Stay on `main`.** Streamlit Cloud deploys from `main` and the pipeline's
  `export_to_dashboard` pushes `origin main` every weekday ~12:12 SGT; a stray
  branch checkout strands the day's data (guarded, but the cure is: stay on
  main). Streamlit Cloud sometimes does not redeploy on push — the owner
  reboots from share.streamlit.io. It can also re-read `dashboard.py` and keep the old
  modules in memory: on 2026-12-14 a new argument to `briefing_card_html` broke the
  live Briefing for up to five minutes, until the next push loaded the new modules.
  After a push that changes a function's arguments, open the live page and look.
- `data/` is pipeline-written (CSV + JSON exports); the dashboard is READ-ONLY
  over it. Pipeline logic, signal rules and schema live in `../MarketReport`
  (see that repo's `CLAUDE.md` and the `market-report-bot` skill); UI/layout
  conventions live in the `streamlit-dashboard` skill there.

## Working style

Same as MarketReport: proceed on low-risk, reversible UI changes; discuss first
for anything that changes what a number MEANS, or that touches the data
contract with the pipeline export. Since 2026-10-01 the site is information
only (MarketReport spec 2026-10-01-info-only-watchlist): no pipeline signal
label, rating, ranking or bucket on any page (Yahoo's sell-side consensus is a
quoted third-party figure), and never a local hit-rate headline —
bringing any of them back is a discussion, not a UI change.
