"""Load the site's own code again after a push.

Streamlit Cloud reads ``dashboard.py`` and the stylesheet from disk on every run and can keep the
modules they use in memory from before the push. Seen on 25 Dec 2026: the live line still printed the
host's clock an hour after the fix was up, until the next restart. A larger change would show the new
colours around the old rows. So ``dashboard.py`` calls ``drop_old_modules()`` before it imports
anything of the site's: when a source file has changed since the last look, the site's modules leave
``sys.modules`` and the imports below that call read them from disk. Data files do not count.
"""
from __future__ import annotations

import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PACKAGES = ("components", "lib")
MODULES = ("live_prices",)

_lock = threading.Lock()
_seen: tuple | None = None      # the source files as they were when the modules were last let in


def source_stamp() -> tuple:
    files = [p for d in PACKAGES for p in (ROOT / d).rglob("*.py")] + [ROOT / f"{m}.py" for m in MODULES]
    return tuple(sorted((str(p), p.stat().st_mtime_ns) for p in files if p.exists()))


def drop_old_modules() -> int:
    """How many modules were let go. 0 on every run but the first after a change."""
    global _seen
    now = source_stamp()
    with _lock:
        if now == _seen:
            return 0
        old = [n for n in list(sys.modules) if n in MODULES or n.split(".", 1)[0] in PACKAGES]
        for name in old:
            sys.modules.pop(name, None)
        _seen = now
        return len(old)
