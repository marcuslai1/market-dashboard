"""Briefing · the drawings beside the main stories, and the dated events of the text.

A separate step (MarketReport, after the text is final) turns a story's own figures into one small drawing and lists
the dated events the text states. The text is never changed for it. Nothing is drawn that the text does not say:
``problems`` checks every figure, quote and number in a label against the story it stands beside, and a drawing with a
problem is left out, never repaired.

One way of drawing everywhere: an outline is what was expected, solid is what happened, stripes are what is reported and
not confirmed, grey is the figure before, a dashed outline is a goal or a ceiling somebody set.
"""
from __future__ import annotations

import datetime as _dt
import re

from components.briefing.day_strip import _num
from components.briefing.sections import _txt

STATES = ("goal", "expected", "happened", "reported", "before")
_KEY = {"goal": "a goal or a ceiling", "expected": "expected", "happened": "happened", "reported": "reported, not confirmed", "before": "before",
        "agreed": "time added or cut"}
_LABEL_WORDS, _NOTE_WORDS = 14, 30
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December")


def plain(text: str) -> str:
    """The text as a reader sees it: link marks and stars gone, a run of spaces as one."""
    text = re.sub(r"\[([^\]]+)\]\([^)\s]+\)", r"\1", str(text or ""))
    return re.sub(r"\s+", " ", text.replace("*", "")).strip()


def _value(text: str) -> float | None:
    m = re.search(r"\d[\d,]*(?:\.\d+)?", text)
    if not m:
        return None
    v = float(m.group(0).replace(",", ""))
    return -v if re.search(r"[−-]\s*[$€£¥]?\s*$", text[:m.start()]) else v


def _unit(text: str) -> str:
    """What is left of a printed figure without its digits and its "about": two figures compare only when it is equal."""
    left = re.sub(r"[\d.,\s−+-]|about|around|roughly|nearly|almost|over", "", text.lower())
    return left.replace("billion", "bn").replace("million", "m").replace("trillion", "tn")


def _numbers(text: str) -> set:
    return set(re.findall(r"\d+(?:\.\d+)?", str(text or "").replace(",", "")))


def _date(value) -> _dt.date | None:
    try:
        return _dt.date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _points(draw: dict) -> list:
    kind = draw.get("kind")
    if kind == "share":
        return [draw.get("whole"), draw.get("part")]
    if kind == "bars":
        return list(draw.get("bars") or [])
    if kind == "scale":
        return [p for r in draw.get("rows") or [] if isinstance(r, dict) for p in r.get("points") or []]
    return []


def problems(draw: dict, story: str) -> list:
    """Why a drawing may not stand beside this story; empty when it may."""
    if not isinstance(draw, dict) or draw.get("kind") not in ("share", "bars", "scale", "span"):
        return ["not a drawing this page knows"]
    said, bad = plain(story), []

    def label(text, most: int) -> None:
        if len(str(text or "").split()) > most:
            bad.append(f"too many words: {text}")
        if not _numbers(text) <= _numbers(said):
            bad.append(f"a number the story does not give: {text}")

    label(draw.get("note"), _NOTE_WORDS)
    label(draw.get("title"), _LABEL_WORDS)
    if draw["kind"] == "span":
        was, now, start = draw.get("was") or {}, draw.get("now") or {}, draw.get("start") or {}
        days = [_date(d.get("date")) for d in (start, was, now)]
        if None in days or not days[0] < days[1] or not days[0] < days[2] or days[1] == days[2]:
            return [*bad, "dates that make no span"]
        for d, day in zip((was, now), days[1:], strict=True):
            if plain(d.get("quote")) not in said or plain(d.get("text")) not in plain(d.get("quote")):
                bad.append(f"not in the story: {d.get('text')}")
            if f"{day.day} {_MONTHS[day.month - 1]}" not in str(d.get("text")):
                bad.append(f"the date drawn is not the date printed: {d.get('text')}")
            label(d.get("label"), _LABEL_WORDS)
        return bad
    points = _points(draw)
    if not all(isinstance(p, dict) and _num(p.get("value")) is not None and p.get("text") and p.get("quote") for p in points):
        return [*bad, "a figure without its value, its words or its quote"]
    if draw["kind"] == "scale":
        if not all(2 <= len(r.get("points") or []) <= 4 for r in draw["rows"]) or not 1 <= len(draw["rows"]) <= 2:
            bad.append("a scale takes one or two rows of two to four figures")
        for r in draw["rows"]:
            label(r.get("title"), _LABEL_WORDS)
        if len({p["value"] for p in points}) < 2:
            bad.append("figures that are all the same")
    elif not 2 <= len(points) <= 4:
        bad.append("two to four figures")
    for p in points:
        if plain(p["quote"]) not in said or plain(p["text"]) not in plain(p["quote"]):
            bad.append(f"not in the story: {p['text']}")
        if _value(p["text"]) != float(p["value"]):
            bad.append(f"the value drawn is not the value printed: {p['text']}")
        if p.get("state") not in STATES:
            bad.append(f"no such state: {p.get('state')}")
        if draw["kind"] != "scale" and p["value"] <= 0:
            bad.append(f"no length for {p['text']}")
        label(p.get("label"), _LABEL_WORDS)
    if len({_unit(p["text"]) for p in points}) > 1:
        bad.append("figures in different units")
    if draw["kind"] == "share" and draw["part"]["value"] >= draw["whole"]["value"]:
        bad.append("the part is not smaller than the whole")
    return bad


def _figure(p: dict, cls: str = "") -> str:
    """The printed figure large, a word before it such as "about" small but kept, and what it is."""
    m = re.match(r"([a-z ]+)(?=[^a-z])(.+)", p["text"])
    big = f"<small>{_txt(m.group(1).strip())}</small> {_txt(m.group(2).strip())}" if m else _txt(p["text"])
    return f'<div class="dr-fig{cls}"><b>{big}</b><span>{_txt(p.get("label"))}</span></div>'


def _share(d: dict) -> str:
    part, whole = d["part"], d["whole"]
    return (f'<div class="dr-two">{_figure(part)}{_figure(whole, cls=" dr-r")}</div>'
            f'<div class="dr-box dr-{whole["state"]}"><i class="dr-{part["state"]}" style="width:{part["value"] / whole["value"] * 100:.1f}%"></i></div>')


def _bars(d: dict) -> str:
    most = max(p["value"] for p in d["bars"])
    return "".join(f'<div class="dr-row">{_figure(p)}<div class="dr-bar dr-{p["state"]}" style="width:{p["value"] / most * 100:.1f}%"></div></div>'
                   for p in d["bars"])


def _scale(d: dict) -> str:
    values = [p["value"] for p in _points(d)]
    lo, hi = min(values), max(values)

    def at(v: float) -> float:
        return 10 + (v - lo) / (hi - lo) * 80

    def title(r: dict) -> str:
        return f'<p>{_txt(r["title"])}</p>' if r.get("title") else ""

    out = ""
    for r in d["rows"]:
        marks, below = "", []
        # An arrow from the figure before to the new one: the row is in the order of size, not of time.
        then, new = ([at(p["value"]) for p in r["points"] if p["state"] == s] for s in ("before", "happened"))
        if len(then) == len(new) == 1 and abs(new[0] - then[0]) >= 12:
            marks = (f'<i class="dr-way{" dr-back" if new[0] < then[0] else ""}" style="left:{min(then[0], new[0]):.1f}%;'
                     f'width:{abs(new[0] - then[0]):.1f}%"></i>')
        for p in sorted(r["points"], key=lambda p: (p["state"] != "happened", p["value"])):
            x, over = at(p["value"]), p["state"] == "happened"
            # What happened stands above the line; a figure that would run into one below it is only in the list.
            clear = over or all(abs(x - b) >= 17 for b in below)
            below += [] if over or not clear else [x]
            words = f'<span>{_txt(p["text"])}</span>' if clear else ""
            marks += f'<i class="dr-dot dr-{p["state"]}{" dr-over" if over else ""}" style="left:{x:.1f}%">{words}</i>'
        out += (f'<div class="dr-scale">{title(r)}'
                f'<div class="dr-line" aria-hidden="true">{marks}</div><ul>'
                + "".join(f'<li><i class="dr-dot dr-{p["state"]}"></i><b>{_txt(p["text"])}</b> {_txt(p.get("label"))}</li>'
                          for p in r["points"]) + "</ul></div>")
    return out


def _span(d: dict) -> str:
    start, was, now = (_date(d[k]["date"]) for k in ("start", "was", "now"))
    end = max(was, now)
    first = (min(was, now) - start).days / (end - start).days * 100
    kinds = ("dr-expected", "dr-agreed") if now > was else ("dr-agreed", "dr-expected")
    a, b = (d["was"], d["now"]) if now > was else (d["now"], d["was"])
    # Each date stands at its own end of the bar, the one inside it above and the later one below: side by side above it, the
    # first date was read as the bar's beginning.
    side = f"margin-left:{first:.1f}%" if first <= 55 else f"margin-right:{100 - first:.1f}%"
    word = "added" if now > was else "cut"
    return (f'<div class="dr-at{"" if first <= 55 else " dr-at-r"}" style="{side}">{_figure(a)}</div>'
            f'<div class="dr-box dr-time"><i class="{kinds[0]}" style="width:{first:.1f}%"></i><i class="{kinds[1]}" style="width:{100 - first:.1f}%">{word if first <= 75 else ""}</i></div>'
            f'<div class="dr-ends"><span>{_txt(d["start"].get("text") or "Today")}</span>{_figure(b, cls=" dr-r")}</div>')


_DRAW = {"share": _share, "bars": _bars, "scale": _scale, "span": _span}
_BASIS = {"share": "Drawn to scale.", "bars": "Drawn to scale, from zero.", "scale": "The line does not start at zero."}


def drawing_html(draw: dict | None, story: str) -> str:
    """One story's drawing, or ``""`` when there is none or it says something the story does not."""
    if not draw or problems(draw, story):
        return ""
    title = f'<p class="dr-title">{_txt(draw["title"])}</p>' if draw.get("title") else ""
    note = " ".join(x for x in (_BASIS.get(draw["kind"], ""), str(draw.get("note") or "")) if x)
    return (f'<figure class="dr">{title}{_DRAW[draw["kind"]](draw)}'
            f'{f"<figcaption>{_txt(note)}</figcaption>" if note else ""}</figure>')


def states(draw: dict | None) -> set:
    return {"agreed"} if (draw or {}).get("kind") == "span" else {p.get("state") for p in _points(draw or {}) if isinstance(p, dict)}


def key_html(used: set) -> str:
    """How to read the drawings: only the ways of drawing that are on the page."""
    items = "".join(f'<li><i class="dr-{s}"></i>{_KEY[s]}</li>' for s in (*STATES, "agreed") if s in used)
    return f'<ul class="dr-legend" aria-label="How to read the drawings">{items}</ul>' if items else ""


def events(line, text: str) -> list:
    """The dated events the text states, oldest first; one whose quote is not in the text is left out."""
    said, out = plain(text), []
    for e in line if isinstance(line, list) else []:
        if (isinstance(e, dict) and _date(e.get("date")) and e.get("what") and e.get("state") in ("done", "coming")
                and e.get("quote") and plain(e["quote"]) in said and _numbers(e["what"]) <= _numbers(said)):
            out.append(e)
    return sorted(out, key=lambda e: (str(e["date"])[:10], str(e.get("time") or "99")))
