"""Bounded extraction from the official LM Studio stable-version listing only."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from html.parser import HTMLParser
from typing import Dict, List, Tuple

from .parsing import FeedError

LISTING = "https://lmstudio.ai/changelog/lmstudio"
NAME = "LM Studio Stable Changelog"
ORIGIN = "https://lmstudio.ai"
VERSION_PATH = re.compile(r"/changelog/lmstudio/lmstudio-v(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})", re.ASCII)
BUILD = re.compile(r"Build ([1-9][0-9]{0,5})", re.ASCII)
DATE = re.compile(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) ([1-9]|[12][0-9]|3[01]), ([0-9]{4})", re.ASCII)
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
MAX_CARDS = 24
MAX_NODES = 2400
MAX_CHARS = 48000
MAX_DEPTH = 64
VOID = {"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}
UNTRUSTED = {"script","style","template","noscript","iframe","svg","math"}


@dataclass
class Node:
    tag: str
    attrs: Dict[str, str] = field(default_factory=dict)
    parts: list = field(default_factory=list)

    @property
    def children(self):
        return [part for part in self.parts if isinstance(part, Node)]

    def text(self):
        return " ".join("".join(part.text() if isinstance(part, Node) else part for part in self.parts).split())

    def descendants(self, tag):
        for child in self.children:
            if child.tag == tag:
                yield child
            yield from child.descendants(tag)


class ListingParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cards = []
        self.stack = []
        self.depth = 0
        self.ignore = 0
        self.bad = False
        self.nodes = 0
        self.chars = 0
        self.invalid = 0

    def handle_starttag(self, tag, attrs):
        if not self.depth:
            if tag in UNTRUSTED:
                self.ignore += 1
            if self.ignore or tag != "article":
                return
            if len(self.cards) + self.invalid >= MAX_CARDS:
                raise FeedError("LM Studio changelog exceeds bounded card limit")
            self.depth, self.nodes, self.chars, self.bad = 1, 1, 0, False
            self.stack = [Node("article")]
            return
        if tag == "article":
            self.depth += 1
            self.bad = True
        if self.bad:
            return
        self.nodes += 1
        if self.nodes > MAX_NODES or len(self.stack) >= MAX_DEPTH or tag in UNTRUSTED:
            self.bad = True
            return
        attrs_dict = dict(attrs)
        if len(attrs_dict) != len(attrs):
            self.bad = True
            return
        node = Node(tag, attrs_dict)
        self.stack[-1].parts.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if not self.depth:
            if tag in UNTRUSTED and self.ignore:
                self.ignore -= 1
            return
        if tag == "article":
            self.depth -= 1
            if self.depth == 0:
                if not self.bad and len(self.stack) == 1:
                    self.cards.append(self.stack[0])
                else:
                    self.invalid += 1
                self.stack = []
                return
        if not self.bad:
            if self.stack[-1].tag != tag:
                self.bad = True
            else:
                self.stack.pop()

    def handle_data(self, data):
        if self.depth and not self.bad:
            self.chars += len(data)
            if self.chars > MAX_CHARS:
                self.bad = True
            else:
                self.stack[-1].parts.append(data)


def _parse_card(card: Node, today: date):
    # Observed shape: direct anchor + wrapper; wrapper has content and a
    # dedicated final date div. Do not search arbitrary prose for dates.
    children = card.children
    if len(children) != 2 or [n.tag for n in children] != ["a", "div"]:
        return None
    anchor, wrapper = children
    href = anchor.attrs.get("href") or ""
    if href.startswith(ORIGIN + "/"):
        href = href[len(ORIGIN):]
    version_match = VERSION_PATH.fullmatch(href)
    if not version_match:
        return None
    version = ".".join(version_match.groups())
    title = "LM Studio " + version
    pieces = wrapper.children
    if len(pieces) != 2 or any(n.tag != "div" for n in pieces):
        return None
    content, date_node = pieces
    headings = list(content.descendants("h2"))
    if anchor.text() != title or len(headings) != 1 or headings[0].text() != title:
        return None
    # Date is a plain dedicated element, not a nested link or arbitrary string.
    match = DATE.fullmatch(date_node.text()) if not date_node.children else None
    if not match:
        return None
    try:
        day = date(int(match[3]), MONTHS.index(match[1]) + 1, int(match[2]))
    except ValueError:
        return None
    if day > today:
        return None
    markdown = [n for n in content.descendants("div") if "markdown-body" in (n.attrs.get("class") or "").split()]
    if len(markdown) != 1:
        return None
    blocks = markdown[0].children
    if len(blocks) < 2 or blocks[0].tag != "p" or blocks[1].tag != "ul":
        return None
    build_labels = [BUILD.fullmatch(n.text()) for n in blocks if n.tag == "p"]
    numbers = [int(m[1]) for m in build_labels if m]
    first = BUILD.fullmatch(blocks[0].text())
    if (not first or len(blocks[0].children) != 1 or blocks[0].children[0].tag != "strong" or
            blocks[0].children[0].text() != blocks[0].text() or not numbers or
            numbers[0] != int(first[1]) or numbers != sorted(set(numbers), reverse=True)):
        return None
    build = numbers[0]
    latest_notes = [n.text() for n in blocks[1].children if n.tag == "li" and n.text()]
    if not latest_notes:
        return None
    notes = " ".join(latest_notes[:2])[:220]
    day_text = day.isoformat()
    return {"link": ORIGIN + href, "title": f"{title} (Build {build})",
            "summary": f"Publisher lists Build {build} on {day_text}. {notes}",
            "published": day_text, "published_at": "", "build": build,
            "version": tuple(int(v) for v in version_match.groups())}


def parse_changelog(html: str, today: date) -> Tuple[List[Dict], int]:
    """Return strict, unique stable-version records plus rejected card count."""
    if not isinstance(html, str) or len(html) > 5_000_000:
        raise FeedError("LM Studio changelog exceeds bounded response size")
    parser = ListingParser()
    try:
        parser.feed(html)
        parser.close()
    except (AssertionError, ValueError, RecursionError):
        raise FeedError("LM Studio changelog markup could not be parsed") from None
    rejected = parser.invalid + bool(parser.depth)
    records = {}
    counts = {}
    for card in parser.cards:
        row = _parse_card(card, today)
        if row is None:
            rejected += 1
            continue
        link = row["link"]
        counts[link] = counts.get(link, 0) + 1
        records[link] = row
    rejected += sum(count for count in counts.values() if count > 1)
    rows = [row for link, row in records.items() if counts[link] == 1]
    return sorted(rows, key=lambda row: (row["published"], row["version"]), reverse=True), rejected
