"""Bounded extraction from the separate official LM Studio and Bionic stable listings."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from html.parser import HTMLParser
from typing import Dict, List, Tuple

from .parsing import FeedError

LISTING = "https://lmstudio.ai/changelog/lmstudio"
NAME = "LM Studio Stable Changelog"
BIONIC_LISTING = "https://lmstudio.ai/changelog"
BIONIC_NAME = "Bionic Stable Changelog"
ORIGIN = "https://lmstudio.ai"
VERSION_PATH = re.compile(r"/changelog/lmstudio/lmstudio-v(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})", re.ASCII)
BIONIC_VERSION_PATH = re.compile(r"/changelog/bionic-v(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})", re.ASCII)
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
                raise FeedError("Stable changelog exceeds bounded card limit")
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


def _version_link(card: Node, pattern):
    first = next(iter(card.children), None)
    if first is None or first.tag != "a":
        return "", None
    href = first.attrs.get("href") or ""
    if href.startswith(ORIGIN + "/"):
        href = href[len(ORIGIN):]
    return href, pattern.fullmatch(href)


def _card_fields(card: Node, today: date, pattern, product: str):
    # Observed shape: direct anchor + wrapper; wrapper has content and a
    # dedicated final date div. Do not search arbitrary prose for dates.
    children = card.children
    if len(children) != 2 or [n.tag for n in children] != ["a", "div"]:
        return None
    anchor, wrapper = children
    href, version_match = _version_link(card, pattern)
    if not version_match:
        return None
    version = ".".join(version_match.groups())
    title = product + " " + version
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
    return ({"link": ORIGIN + href, "title": title, "published": day.isoformat(),
             "published_at": "", "version": tuple(int(v) for v in version_match.groups())},
            markdown[0].children)


def _parse_card(card: Node, today: date):
    fields = _card_fields(card, today, VERSION_PATH, "LM Studio")
    if fields is None:
        return None
    row, blocks = fields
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
    return {**row, "title": f"{row['title']} (Build {build})",
            "summary": f"Publisher lists Build {build} on {row['published']}. {notes}", "build": build}


def _parse_bionic_card(card: Node, today: date):
    fields = _card_fields(card, today, BIONIC_VERSION_PATH, "Bionic")
    if fields is None:
        return None
    row, blocks = fields
    # Bionic's observed listing has version-level bullets, not native build
    # sections. Never satisfy the desktop build parser from these cards.
    if len(blocks) != 1 or blocks[0].tag != "ul":
        return None
    bullets = blocks[0].children
    if not bullets or any(n.tag != "li" or not n.text() for n in bullets):
        return None
    notes = " ".join(n.text() for n in bullets[:2])[:220]
    return {**row, "summary": f"Publisher lists {row['title']} on {row['published']}. {notes}"}


def _parse_listing(html: str, today: date, pattern, parse_card, product: str) -> Tuple[List[Dict], int]:
    if not isinstance(html, str) or len(html) > 5_000_000:
        raise FeedError(product + " changelog exceeds bounded response size")
    parser = ListingParser()
    try:
        parser.feed(html)
        parser.close()
    except (AssertionError, ValueError, RecursionError):
        raise FeedError(product + " changelog markup could not be parsed") from None
    rejected = parser.invalid + bool(parser.depth)
    counts = {}
    # A malformed duplicate of an otherwise valid version is still ambiguous.
    for card in parser.cards:
        href, valid = _version_link(card, pattern)
        if valid:
            counts[href] = counts.get(href, 0) + 1
    rows = []
    for card in parser.cards:
        href, valid = _version_link(card, pattern)
        row = parse_card(card, today) if valid and counts[href] == 1 else None
        if row is None:
            rejected += 1
        else:
            rows.append(row)
    return sorted(rows, key=lambda row: (row["published"], row["version"]), reverse=True), rejected


def parse_changelog(html: str, today: date) -> Tuple[List[Dict], int]:
    """Return only LM Studio desktop version/build cards."""
    return _parse_listing(html, today, VERSION_PATH, _parse_card, "LM Studio")


def parse_bionic_changelog(html: str, today: date) -> Tuple[List[Dict], int]:
    """Return only Bionic app version cards; no desktop build claims."""
    return _parse_listing(html, today, BIONIC_VERSION_PATH, _parse_bionic_card, "Bionic")
