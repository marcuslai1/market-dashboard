"""tools/fetch_logos.py: the build-time tool that makes assets/logos/ (2026-12-07).

It reads a company's own website and nothing else, keeps a picture's shape, and writes down
where each picture came from. No test here touches the network.
"""
import io
import json

import pytest
from PIL import Image

from tools import fetch_logos as F

WHITE = (255, 255, 255)


def _png(im: Image.Image) -> bytes:
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _solid(size, colour) -> Image.Image:
    return Image.new("RGBA", size, colour)


# ── the tile ───────────────────────────────────────────────────────────────────────────────
def test_a_square_icon_that_fills_its_square_is_kept_edge_to_edge():
    out = F.tile(_solid((96, 96), (200, 0, 0, 255)))
    assert out.size == (48, 48) and out.mode == "RGB"
    assert out.getpixel((0, 0)) == (200, 0, 0) and out.getpixel((47, 47)) == (200, 0, 0)


def test_an_app_icon_with_rounded_corners_is_not_framed_a_second_time():
    im = _solid((100, 100), (255, 120, 0, 255))
    for x, y in ((0, 0), (99, 0), (0, 99), (99, 99)):                # four see-through corners
        for dx in range(6):
            for dy in range(6 - dx):
                im.putpixel((x + (dx if x == 0 else -dx), y + (dy if y == 0 else -dy)), (0, 0, 0, 0))
    out = F.tile(im)
    assert out.getpixel((24, 0)) == (255, 120, 0) and out.getpixel((0, 24)) == (255, 120, 0)      # edge to edge
    assert min(out.getpixel((0, 0))) >= 245                                                       # the corner is the white ground


def test_a_mark_on_a_see_through_ground_is_trimmed_by_what_is_drawn_and_set_in_a_margin():
    # see-through pixels that are white underneath (a common export): only the alpha says they are empty
    im = _solid((200, 200), (255, 255, 255, 0))
    for x in range(20, 60):
        for y in range(20, 60):
            im.putpixel((x, y), (0, 0, 200, 255))
    out = F.tile(im)
    inner = F.SIZE - 2 * F.MARGIN
    assert out.getpixel((F.MARGIN + 1, F.MARGIN + 1)) == (0, 0, 200)             # the drawn square fills the inner box
    assert out.getpixel((F.SIZE - F.MARGIN - 2, F.SIZE - F.MARGIN - 2)) == (0, 0, 200)
    assert out.getpixel((1, 1)) == WHITE and out.getpixel((F.MARGIN + inner + 1, 24)) == WHITE


def test_a_mark_on_a_see_through_ground_keeps_its_margin_however_far_it_reaches():
    im = _solid((100, 100), (0, 0, 0, 0))
    for x in range(100):
        for y in range(100):
            if (x - 49.5) ** 2 + (y - 49.5) ** 2 <= 50 ** 2:
                im.putpixel((x, y), (200, 0, 0, 255))              # a disc that touches all four edges
    out = F.tile(im)
    assert out.getpixel((24, 24)) == (200, 0, 0)
    assert out.getpixel((24, 1)) == WHITE and out.getpixel((1, 24)) == WHITE      # not blown up to the edges


def test_white_space_round_a_mark_is_cut_so_the_mark_is_not_shown_small():
    im = _solid((200, 200), (255, 255, 255, 255))                 # opaque white, a small mark in the middle
    for x in range(80, 120):
        for y in range(80, 120):
            im.putpixel((x, y), (0, 0, 200, 255))
    out = F.tile(im)
    assert out.getpixel((F.MARGIN + 1, F.MARGIN + 1)) == (0, 0, 200)             # the mark fills the inner box
    assert out.getpixel((1, 1)) == WHITE


def test_a_picture_a_pixel_off_square_is_kept_edge_to_edge_by_its_middle_square():
    im = _solid((196, 192), (0, 90, 200, 255))
    for x in (0, 1, 194, 195):
        for y in range(192):
            im.putpixel((x, y), (200, 0, 0, 255))                  # the 2px each side that the middle square leaves out
    for x in range(94, 102):
        for y in range(92, 100):
            im.putpixel((x, y), (0, 0, 0, 255))                    # an 8px square in the middle: 2px in the tile
    out = F.tile(im)
    assert out.getpixel((0, 24)) == (0, 90, 200) and out.getpixel((47, 24)) == (0, 90, 200)     # cut, not squeezed
    black = [(x, y) for x in range(48) for y in range(48) if max(out.getpixel((x, y))) < 60]
    assert black and max(p[0] for p in black) - min(p[0] for p in black) == max(p[1] for p in black) - min(p[1] for p in black)


def test_a_speck_is_not_a_mark_and_a_pale_colour_is():
    speck = _solid((512, 512), (255, 255, 255, 0))
    speck.putpixel((300, 200), (0, 0, 0, 255))
    assert F.tile(speck) is None                                   # one stray pixel is not blown up to a square
    pale = _solid((100, 100), (255, 255, 255, 255))
    for x in range(30, 70):
        for y in range(30, 70):
            pale.putpixel((x, y), (255, 255, 160, 255))            # light yellow: only the blue channel says it is drawn
    out = F.tile(pale)
    assert out is not None and out.getpixel((24, 24)) == (255, 255, 160) and out.getpixel((1, 1)) == WHITE


def test_a_picture_with_nothing_on_it_once_on_white_is_refused():
    assert F.tile(_solid((64, 64), (255, 255, 255, 0))) is None      # empty
    assert F.tile(_solid((64, 64), (255, 255, 255, 255))) is None    # white
    glyph = _solid((64, 64), (0, 0, 0, 0))
    for x in range(20, 40):
        glyph.putpixel((x, 30), (255, 255, 255, 255))                # a white glyph for a dark page
    assert F.tile(glyph) is None


def test_a_wide_picture_keeps_its_shape():
    out = F.tile(_solid((200, 100), (0, 150, 0, 255)))                 # opaque, twice as wide as tall
    inner = F.SIZE - 2 * F.MARGIN
    green = [(x, y) for x in range(48) for y in range(48) if out.getpixel((x, y)) == (0, 150, 0)]
    xs, ys = [p[0] for p in green], [p[1] for p in green]
    assert (max(xs) - min(xs) + 1, max(ys) - min(ys) + 1) == (inner, inner // 2)   # never stretched to a square
    assert out.getpixel((24, 2)) == WHITE and out.getpixel((24, 45)) == WHITE


# ── reading a picture ──────────────────────────────────────────────────────────────────────
def test_open_picture_reads_what_pillow_can_and_nothing_else():
    assert F.open_picture(None) is None and F.open_picture(b"") is None
    assert F.open_picture(b"<html>blocked</html>") is None
    assert F.open_picture(b"<svg xmlns='http://www.w3.org/2000/svg'/>") is None
    got = F.open_picture(_png(_solid((40, 30), (1, 2, 3, 255))))
    assert got.size == (40, 30) and got.mode == "RGBA"


def test_open_picture_gives_the_largest_picture_in_an_ico():
    buf = io.BytesIO()
    _solid((64, 64), (9, 9, 9, 255)).save(buf, format="ICO", sizes=[(16, 16), (32, 32), (48, 48)])
    assert F.open_picture(buf.getvalue()).size == (48, 48)


def test_only_https_is_ever_opened(monkeypatch):
    monkeypatch.setattr(F.urllib.request, "urlopen", lambda *a, **k: pytest.fail("opened"))
    for url in ("http://www.example.com/a.png", "file:///C:/secret.png", "data:image/png;base64,AAAA", "ftp://x/a.png", "/a.png"):
        assert F._read(url) is None


class _Reply:
    def __init__(self, url, body=b"picture"):
        self._url, self._body = url, body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def geturl(self):
        return self._url

    def read(self, n=-1):
        return self._body


@pytest.mark.parametrize("ended_at, kept", [
    ("https://www.example.com/a.png", True),
    ("https://example.com/a.png", True),                      # www to the bare domain, or back
    ("http://www.example.com/a.png", False),                  # a redirect that leaves https
    ("https://tracker.other.net/a.png", False),               # ... or the host
    ("https://cdn.example.com/a.png", False),
])
def test_a_redirect_may_not_leave_https_or_the_host(monkeypatch, ended_at, kept):
    monkeypatch.setattr(F.urllib.request, "urlopen", lambda req, timeout=None: _Reply(ended_at))
    assert F._read("https://www.example.com/a.png") == (b"picture" if kept else None)


def test_a_host_is_the_companys_only_on_a_dot_boundary():
    assert F.own_host("https://axt.com/a.png", "axt.com") and F.own_host("https://WWW.AXT.com:443/a.png", "axt.com")
    assert F.own_host("https://news.skhynix.com/x.png", "skhynix.com")
    assert not F.own_host("https://evilaxt.com/a.png", "axt.com")
    assert not F.own_host("https://axt.com.evil.net/a.png", "axt.com")
    assert not F.own_host("not a url", "axt.com")


# ── where it looks ─────────────────────────────────────────────────────────────────────────
HOME = b"""<html><head>
<link rel="icon" sizes="32x32" href="/img/fav-32.png">
<link rel="alternate icon" href="/img/alt.png">
<link rel="icon" media="(prefers-color-scheme: dark)" href="/img/white-on-nothing.png">
<link rel="mask-icon" href="/img/mask.svg">
<link rel="icon" href="http://www.example.com/img/plain-http.png">
<link rel="icon" href="data:image/png;base64,AAAA">
<link rel="apple-touch-icon" href="https://cdn.example-static.net/touch.png">
<link rel="manifest" href="/site.webmanifest">
<link rel="stylesheet" href="/x.css">
</head></html>"""
MANIFEST = {"icons": [{"src": "/img/app-512.png"}, {"src": "/img/mono.png", "purpose": "monochrome"}]}


def _site(asked):
    def read(url):
        asked.append(url)
        if url == "https://www.example.com/":
            return HOME
        if url == "https://www.example.com/site.webmanifest":
            return json.dumps(MANIFEST).encode()
        return None
    return read


def test_it_lists_the_companys_own_icons_and_reads_only_the_companys_site(monkeypatch):
    asked = []
    monkeypatch.setattr(F, "_read", _site(asked))
    own, other = F.icon_addresses("example.com")
    assert own == ["https://www.example.com/img/fav-32.png", "https://www.example.com/img/alt.png",
                   "https://www.example.com/img/app-512.png",
                   "https://www.example.com/apple-touch-icon.png", "https://www.example.com/favicon.ico",
                   "https://example.com/apple-touch-icon.png", "https://example.com/favicon.ico"]
    # a picture on another host is listed with the company page that names it, and not read here
    assert other == [("https://cdn.example-static.net/touch.png", "https://www.example.com/")]
    listed = " ".join(own + [u for u, _ in other])
    for left_out in ("white-on-nothing", "mask.svg", "plain-http", "data:", "mono.png", "x.css"):
        assert left_out not in listed
    assert all(F.own_host(u, "example.com") for u in asked)


def test_the_usual_addresses_are_tried_when_the_home_page_cannot_be_read(monkeypatch):
    monkeypatch.setattr(F, "_read", lambda url: None)
    own, other = F.icon_addresses("example.com")
    assert own == ["https://www.example.com/apple-touch-icon.png", "https://www.example.com/favicon.ico",
                   "https://example.com/apple-touch-icon.png", "https://example.com/favicon.ico"] and other == []


def test_a_manifest_on_another_host_is_not_read(monkeypatch):
    asked = []

    def read(url):
        asked.append(url)
        return b'<link rel="manifest" href="https://elsewhere.net/m.json">' if url == "https://www.example.com/" else None

    monkeypatch.setattr(F, "_read", read)
    F.icon_addresses("example.com")
    assert "https://elsewhere.net/m.json" not in asked


def _pictures(monkeypatch, own, other):
    pics = {**own, **other}
    monkeypatch.setattr(F, "icon_addresses", lambda domain: (list(own), [(u, "https://www.example.com/") for u in other]))
    asked = []

    def read(url):
        asked.append(url)
        return pics.get(url)

    monkeypatch.setattr(F, "_read", read)
    return asked


def test_the_largest_squarish_picture_on_the_companys_own_domain_wins(monkeypatch):
    asked = _pictures(monkeypatch,
                      {"https://www.example.com/a.png": _png(_solid((32, 32), (1, 1, 1, 255))),
                       "https://www.example.com/b.png": _png(_solid((180, 180), (2, 2, 2, 255))),
                       "https://www.example.com/banner.png": _png(_solid((600, 60), (3, 3, 3, 255))),   # more pixels, a sliver in a square
                       "https://www.example.com/c.svg": b"<svg/>"},
                      {"https://cdn.other.net/huge.png": _png(_solid((512, 512), (4, 4, 4, 255)))})
    im, url, page = F.best_icon("example.com")
    assert im.size == (180, 180) and url.endswith("/b.png") and page is None
    assert "https://cdn.other.net/huge.png" not in asked           # another host is not asked when the company's own will do


def test_a_picture_that_cannot_be_used_never_beats_one_that_can(monkeypatch):
    white = _png(_solid((512, 512), (255, 255, 255, 0)))                       # large, and nothing on it
    _pictures(monkeypatch, {"https://www.example.com/tiny.ico": _png(_solid((16, 16), (1, 1, 1, 255))),
                            "https://www.example.com/dark-mode.png": white,
                            "https://www.example.com/word.png": _png(_solid((120, 60), (3, 3, 3, 255)))}, {})
    im, url, page = F.best_icon("example.com")
    assert url.endswith("/word.png")                                           # a wordmark, not the 16px icon or the blank
    # a banner on the company's own domain does not stop a square icon its page names elsewhere
    asked = _pictures(monkeypatch, {"https://www.example.com/banner.png": _png(_solid((1000, 40), (3, 3, 3, 255)))},
                      {"https://cdn.other.net/icon.png": _png(_solid((256, 256), (4, 4, 4, 255)))})
    im, url, page = F.best_icon("example.com")
    assert im.size == (256, 256) and page == "https://www.example.com/" and "https://cdn.other.net/icon.png" in asked
    # nothing usable anywhere: the small one comes back so the command can say why
    _pictures(monkeypatch, {"https://www.example.com/tiny.ico": _png(_solid((16, 16), (1, 1, 1, 255)))}, {})
    assert F.best_icon("example.com")[0].size == (16, 16)


def test_another_host_is_read_only_when_the_companys_own_gives_nothing_usable(monkeypatch):
    asked = _pictures(monkeypatch, {"https://www.example.com/tiny.ico": _png(_solid((16, 16), (1, 1, 1, 255)))},
                      {"https://cdn.other.net/logo.png": _png(_solid((256, 256), (4, 4, 4, 255)))})
    im, url, page = F.best_icon("example.com")
    assert im.size == (256, 256) and url == "https://cdn.other.net/logo.png" and page == "https://www.example.com/"
    assert asked == ["https://www.example.com/tiny.ico", "https://cdn.other.net/logo.png"]
    _pictures(monkeypatch, {}, {})
    assert F.best_icon("example.com") is None


# ── the command ────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def site(monkeypatch, tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "catalog.json").write_text(
        json.dumps({"tickers": {"domain": {"AAA": "aaa.example", "BBB": "bbb.example", "000660_KS": "kkk.example"}}}),
        encoding="utf-8")
    monkeypatch.setattr(F, "ROOT", tmp_path)
    monkeypatch.setattr(F, "OUT", tmp_path / "assets" / "logos")
    return tmp_path / "assets" / "logos"


def _book(site):
    return json.loads((site / "sources.json").read_text(encoding="utf-8"))


def _saved(tmp_path, size=(120, 120), colour=(7, 7, 7, 255)):
    pic = tmp_path / "saved.png"
    pic.write_bytes(_png(_solid(size, colour)))
    return str(pic)


def test_a_fetched_icon_is_written_with_its_address(site, monkeypatch, capsys):
    monkeypatch.setattr(F, "best_icon", lambda d: (_solid((64, 64), (5, 5, 5, 255)), f"https://www.{d}/icon.png", None))
    assert F.main(["AAA", "BBB"]) == 0
    assert sorted(p.name for p in site.iterdir()) == ["AAA.png", "BBB.png", "sources.json"]
    assert Image.open(site / "AAA.png").size == (48, 48)
    assert _book(site) == {"AAA": {"url": "https://www.aaa.example/icon.png", "named_by": None, "by_hand": False},
                           "BBB": {"url": "https://www.bbb.example/icon.png", "named_by": None, "by_hand": False}}
    # a run with no keys leaves a company that has a file alone, and fetches the one that has none
    monkeypatch.setattr(F, "best_icon", lambda d: (_solid((64, 64), (5, 5, 5, 255)), f"https://cdn.net/{d}.png", f"https://www.{d}/"))
    assert F.main([]) == 0
    assert _book(site)["AAA"]["url"] == "https://www.aaa.example/icon.png"
    assert _book(site)["000660_KS"] == {"url": "https://cdn.net/kkk.example.png", "named_by": "https://www.kkk.example/", "by_hand": False}


def test_a_small_a_missing_or_a_blank_icon_is_not_written(site, monkeypatch, capsys):
    got = {"aaa.example": (_solid((16, 16), (5, 5, 5, 255)), "https://x/f.ico", None), "bbb.example": None,
           "kkk.example": (_solid((64, 64), (255, 255, 255, 0)), "https://x/empty.png", None)}
    monkeypatch.setattr(F, "best_icon", got.get)
    assert F.main(["--all"]) == 1
    assert not site.exists() or not list(site.iterdir())           # a soft, missing or blank icon is worse than a letter
    out = capsys.readouterr().out
    assert "only 16x16" in out and "no icon read from the site" in out and "nothing is drawn on it" in out
    assert "done by hand (--file): AAA, BBB, 000660_KS" in out


def test_a_picture_saved_by_hand_needs_an_address_the_company_stands_behind(site, tmp_path, capsys):
    pic = _saved(tmp_path)
    assert F.main(["AAA", "--file", pic]) == 2                                             # no address
    assert F.main(["AAA", "--file", pic, "--source", "http://www.aaa.example/logo.png"]) == 2      # not https
    assert F.main(["AAA", "--file", pic, "--source", "https://cdn.net/logo.png"]) == 2    # another host, no company page
    assert F.main(["AAA", "--file", pic, "--source", "https://cdn.net/logo.png", "--named-by", "https://evil.net/"]) == 2
    assert F.main(["AAA", "--file", pic, "--source", "https://www.aaa.example/logo.png", "--named-by", "https://evil.net/"]) == 2
    assert F.main(["AAA", "--file", pic, "--source", "https://", "--named-by", "https://www.aaa.example/"]) == 2
    assert not site.exists()
    assert F.main(["AAA", "--file", pic, "--source", "https://www.aaa.example/logo.svg"]) == 0
    assert F.main(["BBB", "--file", pic, "--source", "https://cdn.net/logo.png", "--named-by", "https://ir.bbb.example/"]) == 0
    assert F.main(["000660.KS", "--file", pic, "--source", "https://news.kkk.example/i.png"]) == 0      # the dotted form of a key
    assert sorted(p.name for p in site.iterdir()) == ["000660_KS.png", "AAA.png", "BBB.png", "sources.json"]
    assert _book(site)["BBB"] == {"url": "https://cdn.net/logo.png", "named_by": "https://ir.bbb.example/", "by_hand": True}


def test_a_by_hand_picture_that_would_not_do_is_refused(site, tmp_path, capsys):
    src = ["--source", "https://www.aaa.example/logo.png"]
    assert F.main(["AAA", "--file", str(tmp_path / "nowhere.png"), *src]) == 1                       # no such file
    text = tmp_path / "saved.txt"
    text.write_text("not a picture", encoding="utf-8")
    assert F.main(["AAA", "--file", str(text), *src]) == 1
    assert F.main(["AAA", "--file", _saved(tmp_path, (16, 16)), *src]) == 1                          # too small
    assert F.main(["AAA", "--file", _saved(tmp_path, (64, 64), (255, 255, 255, 255)), *src]) == 1    # nothing on it
    assert not site.exists() or not list(site.iterdir())


def test_fetching_them_all_again_keeps_a_picture_saved_by_hand(site, tmp_path, monkeypatch, capsys):
    assert F.main(["AAA", "--file", _saved(tmp_path), "--source", "https://www.aaa.example/logo.svg"]) == 0
    before = (site / "AAA.png").read_bytes()
    monkeypatch.setattr(F, "best_icon", lambda d: (_solid((64, 64), (200, 0, 0, 255)), f"https://www.{d}/icon.png", None))
    assert F.main(["--all"]) == 0
    assert (site / "AAA.png").read_bytes() == before and _book(site)["AAA"]["by_hand"] is True
    assert "kept (saved by hand)" in capsys.readouterr().out
    assert _book(site)["BBB"]["by_hand"] is False
    assert F.main(["AAA"]) == 0                                    # named outright, it is fetched again
    assert _book(site)["AAA"] == {"url": "https://www.aaa.example/icon.png", "named_by": None, "by_hand": False}


def test_a_key_the_catalog_does_not_have_is_refused(site, capsys):
    assert F.main(["AAA", "ZZZ"]) == 2
    assert 'not in catalog.json "domain": ZZZ' in capsys.readouterr().out
    assert not site.exists()


def test_check_lists_the_companies_with_no_file_and_changes_nothing(site, tmp_path, capsys):
    assert F.main(["--check"]) == 0
    assert capsys.readouterr().out.strip() == "no file: AAA, BBB, 000660_KS"
    assert not site.exists()
    assert F.main(["BBB", "--file", _saved(tmp_path), "--source", "https://www.bbb.example/logo.png"]) == 0
    capsys.readouterr()
    before = sorted((p.name, p.read_bytes()) for p in site.iterdir())
    assert F.main(["--check"]) == 0
    assert capsys.readouterr().out.strip() == "no file: AAA, 000660_KS"
    assert sorted((p.name, p.read_bytes()) for p in site.iterdir()) == before
