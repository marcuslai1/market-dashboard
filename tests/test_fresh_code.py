"""fresh_code: after a push the page runs the new code, not the modules the host still holds."""
import os
import sys

import fresh_code


def test_nothing_is_dropped_while_no_source_file_changes():
    import lib.formatters  # noqa: F401
    assert fresh_code.drop_old_modules() == 0
    assert "lib.formatters" in sys.modules


def test_a_changed_source_file_lets_every_module_of_the_site_go(monkeypatch, tmp_path):
    for d in ("components", "lib"):
        (tmp_path / d).mkdir()
    changed = tmp_path / "lib" / "a.py"
    changed.write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "live_prices.py").write_text("", encoding="utf-8")
    monkeypatch.setattr(fresh_code, "ROOT", tmp_path)
    held = {"lib": object(), "lib.a": object(), "components.b": object(), "live_prices": object(),
            "library": object(), "json": object()}
    monkeypatch.setattr(fresh_code, "sys", type("S", (), {"modules": held}))
    fresh_code._seen = None
    assert fresh_code.drop_old_modules() == 4                 # the first run: the host may hold older ones
    assert set(held) == {"library", "json"}
    held["lib.a"] = object()
    assert fresh_code.drop_old_modules() == 0
    (tmp_path / "data.json").write_text("{}", encoding="utf-8")   # the daily push: data only
    assert fresh_code.drop_old_modules() == 0
    os.utime(changed, ns=(1, 1))
    assert fresh_code.drop_old_modules() == 1
    assert "lib.a" not in held


def test_the_page_asks_before_it_imports_anything_of_the_site():
    src = (fresh_code.ROOT / "dashboard.py").read_text(encoding="utf-8")
    call = src.index("fresh_code.drop_old_modules()")
    first = min(src.index(f"\nfrom {name}") for name in ("components", "lib", "live_prices"))
    assert call < first
