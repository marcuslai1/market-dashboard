"""Fetch each followed company's own icon or logo and write assets/logos/<report key>.png.

A build-time tool, run by hand when a company is added (never by the app):

    python tools/fetch_logos.py              every company in catalog.json "domain" with no file yet
    python tools/fetch_logos.py --all        fetch them all again (pictures saved by hand are kept)
    python tools/fetch_logos.py NVDA AMD     just these
    python tools/fetch_logos.py --check      list the companies with no file; change nothing
    python tools/fetch_logos.py NVDA --file some.png --source https://... [--named-by https://...]
                                             make NVDA's file from a picture saved by hand

Every picture comes from the company's own website and from nowhere else: the icons its home page
names (<link rel="icon">, "apple-touch-icon", its web manifest) and the two usual addresses
(/apple-touch-icon.png, /favicon.ico). Only https is read. A picture on another host (a company's
file host) is read only when the company's own domain gave nothing usable, and only when the
company's own page names it. The largest squarish picture wins. A site that refuses a script, or
offers a script only a 16px icon, is done by hand: open it in a browser, save its icon or its
logo, and pass it with --file, the address it came from, and (when that address is not on the
company's domain) the company page that names it. sources.json beside the files records all three
for every picture.

Each file is a 48 x 48 PNG on a white ground, so a dark mark stays visible on the dark page. A
picture keeps its shape (it is never stretched). One that fills its square is kept edge to edge.
Any other is cut to what is drawn (empty or white space around it goes) and set inside a white
square with a margin, so a small mark in a wide white field is not shown smaller than it need be.
A picture with nothing on it once it is on white is refused. The page shows the file at 16 to
22px (lib/logos.py).

Needs Pillow, which Streamlit already installs. The app itself only reads the finished files.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "logos"
SIZE, MARGIN = 48, 5
MIN_SIDE = 32                    # a smaller picture is soft at the size the page shows
MIN_DRAWN = 12                   # less than this drawn on it is a speck, not a mark
MAX_BYTES = 4_000_000
_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
       "Chrome/126.0 Safari/537.36")
_ICON_RELS = {"icon", "apple-touch-icon", "apple-touch-icon-precomposed"}


def _read(url: str) -> bytes | None:
    """The bytes at an https address, or None (any other scheme is never opened)."""
    if urllib.parse.urlparse(url).scheme != "https":
        return None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": _UA, "Accept": "*/*"})
        with urllib.request.urlopen(req, timeout=20) as r:
            end = urllib.parse.urlparse(r.geturl())
            asked = (urllib.parse.urlparse(url).hostname or "").lower()
            # a redirect may go from the bare domain to www or back, and nowhere else
            if end.scheme != "https" or (end.hostname or "").lower().removeprefix("www.") != asked.removeprefix("www."):
                return None
            return r.read(MAX_BYTES)
    except Exception:
        return None


def own_host(url: str, domain: str) -> bool:
    """True when the address is on the company's domain or a subdomain of it."""
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    domain = domain.lower()
    return host == domain or host.endswith("." + domain)


def open_picture(data: bytes | None) -> Image.Image | None:
    """The picture as RGBA (Pillow opens the largest picture of an .ico). None for anything
    Pillow cannot read (an SVG, an error page)."""
    if not data:
        return None
    try:
        return Image.open(io.BytesIO(data)).convert("RGBA")
    except Exception:
        return None


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.icons: list[str] = []
        self.manifest: str | None = None

    def handle_starttag(self, tag, attrs):
        if tag != "link":
            return
        a = {k: (v or "") for k, v in attrs}
        rel = set(a.get("rel", "").lower().split())
        if not a.get("href") or "dark" in a.get("media", "").lower():    # a dark-scheme icon is light on nothing
            return
        if rel & _ICON_RELS:
            self.icons.append(a["href"])
        elif "manifest" in rel:
            self.manifest = a["href"]


def icon_addresses(domain: str) -> tuple[list[str], list[tuple[str, str]]]:
    """(addresses on the company's own domain, [(address on another host, the company page that
    names it)]). Nothing but the company's own domain is read here."""
    own: list[str] = []
    other: list[tuple[str, str]] = []

    def add(url: str, page: str) -> None:
        if urllib.parse.urlparse(url).scheme != "https":
            return
        if own_host(url, domain):
            own.append(url)
        else:
            other.append((url, page))

    for home in (f"https://www.{domain}/", f"https://{domain}/"):
        html = _read(home)
        if html:
            links = _Links()
            with contextlib.suppress(Exception):
                links.feed(html.decode("utf-8", "replace"))
            for href in links.icons:
                add(urllib.parse.urljoin(home, href), home)
            murl = urllib.parse.urljoin(home, links.manifest) if links.manifest else None
            if murl and own_host(murl, domain):
                with contextlib.suppress(Exception):
                    for ic in json.loads((_read(murl) or b"{}").decode("utf-8", "replace")).get("icons") or []:
                        if ic.get("src") and "monochrome" not in str(ic.get("purpose", "")):
                            add(urllib.parse.urljoin(murl, ic["src"]), home)
        # the two usual addresses, whether or not the home page could be read
        own += [urllib.parse.urljoin(home, "/apple-touch-icon.png"), urllib.parse.urljoin(home, "/favicon.ico")]
    seen = set(own)
    return list(dict.fromkeys(own)), [(u, p) for u, p in dict.fromkeys(other) if u not in seen]


def _rank(im: Image.Image) -> tuple[bool, int]:
    w, h = im.size
    return (max(w, h) <= 1.5 * min(w, h), w * h)        # a squarish picture before a banner, then the larger


def best_icon(domain: str) -> tuple[Image.Image, str, str | None] | None:
    """(picture, its address, the company page that names it when the address is on another
    host). Another host is read only when the company's own domain gave no usable picture."""
    own, other = icon_addresses(domain)
    best = small = None
    for group in ([(u, None) for u in own], other):
        for url, page in group:
            im = open_picture(_read(url))
            if im is None:
                continue
            if min(im.size) < MIN_SIDE or tile(im) is None:       # too small, or nothing on it: never the pick
                small = small or (im, url, page)
                continue
            if best is None or _rank(im) > _rank(best[0]):
                best = (im, url, page)
        if best is not None and _rank(best[0])[0]:                # a usable squarish picture: look no further
            return best
    return best or small                                          # a banner if that is all there is; else why it failed


def tile(im: Image.Image) -> Image.Image | None:
    """The picture on a white SIZE x SIZE square, its shape kept; None when nothing, or only a
    speck, is drawn on it once it is on white (a white or empty picture)."""
    im = im.convert("RGBA")
    see_through = sum(im.getchannel("A").histogram()[:250]) / (im.size[0] * im.size[1])
    flat = Image.new("RGBA", im.size, (255, 255, 255, 255))
    flat.alpha_composite(im)
    flat = flat.convert("RGB")
    drawn = ImageChops.difference(flat, Image.new("RGB", flat.size, (255, 255, 255)))
    r, g, b = drawn.split()                               # the largest difference of the three channels
    box = ImageChops.lighter(ImageChops.lighter(r, g), b).point(lambda v: 255 if v > 11 else 0).getbbox()
    if box is None or max(box[2] - box[0], box[3] - box[1]) < MIN_DRAWN:
        return None
    w, h = flat.size
    ground = Image.new("RGB", (SIZE, SIZE), (255, 255, 255))
    # Fills its square: nothing see-through but, at most, an app icon's rounded corners, and drawn
    # to every edge. A mark on a see-through ground never does, however far it reaches.
    fills = see_through <= 0.14 and box == (0, 0, w, h) and abs(w - h) <= 0.03 * max(w, h)
    if fills:
        side = min(w, h)                                  # a pixel or two off square: the middle square
        left, top = (w - side) // 2, (h - side) // 2
        ground.paste(flat.crop((left, top, left + side, top + side)).resize((SIZE, SIZE), Image.LANCZOS))
        return ground
    flat = flat.crop(box)
    inner = SIZE - 2 * MARGIN
    scale = inner / max(flat.size)
    flat = flat.resize((max(1, round(flat.size[0] * scale)), max(1, round(flat.size[1] * scale))), Image.LANCZOS)
    ground.paste(flat, ((SIZE - flat.size[0]) // 2, (SIZE - flat.size[1]) // 2))
    return ground


def save(key: str, im: Image.Image, url: str, named_by: str | None = None, by_hand: bool = False) -> Path | None:
    """Write the tile and record where the picture came from. None (nothing written) for a
    picture with nothing drawn on it."""
    made = tile(im)
    if made is None:
        return None
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{key}.png"
    made.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(path, optimize=True)
    sources = read_sources()
    sources[key] = {"url": url, "named_by": named_by, "by_hand": by_hand}
    (OUT / "sources.json").write_text(json.dumps(dict(sorted(sources.items())), indent=1) + "\n",
                                      encoding="utf-8", newline="\n")
    return path


def read_sources() -> dict:
    book = OUT / "sources.json"
    return json.loads(book.read_text(encoding="utf-8")) if book.exists() else {}


def _by_hand(args, key: str, domain: str) -> int:
    for name, value in (("--source", args.source), ("--named-by", args.named_by)):
        if value and urllib.parse.urlparse(value).scheme != "https":
            print(f"{name} must be an https address")
            return 2
    if not args.source:
        print("usage: fetch_logos.py KEY --file picture --source address [--named-by page]")
        return 2
    if not urllib.parse.urlparse(args.source).hostname:
        print("--source has no host")
        return 2
    if args.named_by and not own_host(args.named_by, domain):
        print(f"--named-by must be a page on {domain}")
        return 2
    if not own_host(args.source, domain) and not args.named_by:
        print(f"{args.source} is not on {domain}: give --named-by, the page on {domain} that names it")
        return 2
    try:
        im = open_picture(Path(args.file).read_bytes())
    except OSError as exc:
        print(f"{args.file}: {exc.strerror or exc}")
        return 1
    if im is None:
        print(f"{args.file}: not a picture Pillow can read")
        return 1
    if min(im.size) < MIN_SIDE:
        print(f"{args.file}: only {im.size[0]}x{im.size[1]}, under {MIN_SIDE}px")
        return 1
    path = save(key, im, args.source, args.named_by, by_hand=True)
    if path is None:
        print(f"{args.file}: nothing is drawn on it once it is on white")
        return 1
    print(f"{key}: {im.size[0]}x{im.size[1]} -> {path.stat().st_size} bytes")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Fetch company marks from each company's own website.")
    ap.add_argument("keys", nargs="*", help="report keys (default: every company with no file yet)")
    ap.add_argument("--all", action="store_true", help="fetch every company again (by-hand pictures are kept)")
    ap.add_argument("--check", action="store_true", help="list the companies with no file; change nothing")
    ap.add_argument("--file", help="a picture saved by hand, for the one key given")
    ap.add_argument("--source", help="with --file: the address the picture came from")
    ap.add_argument("--named-by", help="with --file: the company page that names an address on another host")
    args = ap.parse_args(argv)
    domains = json.loads((ROOT / "assets" / "catalog.json").read_text(encoding="utf-8"))["tickers"]["domain"]
    keys = [k.replace(".", "_") for k in args.keys]
    unknown = [k for k in keys if k not in domains]
    if unknown:
        print("not in catalog.json \"domain\": " + ", ".join(unknown))
        return 2
    if args.check:
        missing = [k for k in domains if not (OUT / f"{k}.png").exists()]
        print("no file: " + (", ".join(missing) or "none"))
        return 0
    if args.file:
        if len(keys) != 1:
            print("usage: fetch_logos.py KEY --file picture --source address [--named-by page]")
            return 2
        return _by_hand(args, keys[0], domains[keys[0]])
    sources = read_sources()
    failed = []
    for key, domain in domains.items():
        path = OUT / f"{key}.png"
        if (keys and key not in keys) or (not keys and not args.all and path.exists()):
            continue
        if not keys and path.exists() and (sources.get(key) or {}).get("by_hand"):
            print(f"{key:10s} {domain:18s} kept (saved by hand)")
            continue
        got = best_icon(domain)
        why = None
        if got is None:
            why = "no icon read from the site"
        elif min(got[0].size) < MIN_SIDE:
            why = f"only {got[0].size[0]}x{got[0].size[1]} ({got[1]})"
        else:
            im, url, page = got
            written = save(key, im, url, page)
            if written is None:
                why = f"nothing is drawn on it once it is on white ({url})"
            else:
                print(f"{key:10s} {domain:18s} {im.size[0]:>4}x{im.size[1]:<4} {url[:70]} -> {written.stat().st_size} bytes")
        if why:
            failed.append(key)
            print(f"{key:10s} {domain:18s} NOT WRITTEN: {why}")
    if failed:
        print("done by hand (--file): " + ", ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
