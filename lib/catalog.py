"""Static catalog constants: tone palette, ticker metadata, lookup tables.

Loaded once at import time from ``assets/catalog.json``. Contains only data —
no Streamlit calls and no functions. Renderers import these names and read
from them; no module mutates them after load.

The signal palette, verbs and ranks left on 2026-10-01 with the labels
(MarketReport spec 2026-10-01-info-only-watchlist; tag ``pre-label-removal``).
The colours themselves stay, renamed to neutral roles (``TONE_COLORS``).
"""
from __future__ import annotations

import json
from pathlib import Path

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

_CATALOG = json.loads((ASSETS_DIR / "catalog.json").read_text(encoding="utf-8"))

# Tickers removed from the watchlist — filter from all dashboard views.
# Historical data is preserved in the raw JSONs/SQLite if needed.
RETIRED_TICKERS = set(_CATALOG["tickers"]["retired"])

# Neutral colour roles (pos / info / warn / muted / neg / neg_deep). The CSS
# tokens --tone-* in assets/theme.css hand-mirror these values.
TONE_COLORS = _CATALOG["tones"]["colors"]
TONE_TINTS = _CATALOG["tones"]["tints"]

# Reverse ticker_to_key: restore dots/hyphens/carets for display
TICKER_DISPLAY = _CATALOG["tickers"]["display"]

# Report key → cluster name. Mirrors MarketReport ``config.CLUSTER_MAP``; the
# Watchlist groups and orders by it until reports carry their own ``cluster``.
CLUSTER_MAP = _CATALOG["tickers"]["cluster"]

# Report key → the company's short everyday name ("SK Hynix" for 000660_KS), shown beside the
# ticker on a Watchlist row since 2026-12-04: a row of "000660.KS" told an outsider nothing,
# and the group's name under every ticker repeated the group's own heading. Hand-kept here
# (the company cards carry legal names, and four names have no card).
TICKER_NAMES = _CATALOG["tickers"].get("name", {})
#: Where a row or a picture has room for a short name only.
SHORT_NAMES = {"AMD": "AMD", "005930_KS": "Samsung", "TSEM": "Tower", "META": "Meta", "SKHY": "SK Hynix US",
          "SKHYV": "SK Hynix US", "ASML": "ASML"}

# Decision-relevant tape — 5 benchmarks (design-spec §7). WTI / Gold / DXY were
# dropped from the tape in the 2026-07 overhaul: they are macro context, carried
# narratively in the Macro note rather than as standing tiles (overhaul-plan §C6).
PULSE_ORDER = [
    ("SPY",   "S&P 500",     False),
    ("QQQ",   "Nasdaq 100",  False),
    # Neutral ink since 2026-12-04, like USD/SGD below: a gauge and a rate are not prices a
    # reader holds, and the briefing card's Markets tiles already leave both uncoloured. The
    # strip drew a rise in the VIX red (the flag was True: "a rise is bad") a few hundred
    # pixels above a tile that printed the same figure in ink (outside review).
    ("VIX",   "Volatility",  None),
    ("US10Y", "10-yr yield", None),
    ("SOXX",  "Semis ETF",   False),
    # USD/SGD (2026-09-29, owner: USD assets, lives in SGD). inverse=None = neutral
    # ink: a currency pair has no good direction for a reader (colour is a claim).
    ("USDSGD", "S$ per US$", None),
]
