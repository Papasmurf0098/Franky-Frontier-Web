"""Bounded Robots Exclusion Protocol policy (RFC 9309).

The scanner declines uncertain responses rather than treating them as permission.
No network operations live here; Fetcher owns status handling and caching.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Tuple
from urllib.parse import urlsplit

MAX_ROBOTS_BYTES = 512 * 1024
MAX_MATCH_WORK = 8_000_000
MAX_TARGET_LENGTH = 64 * 1024
_UNRESERVED = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._~")
_RAW_URL = _UNRESERVED | frozenset("/:@!&'()+,;=?")
_HEX = frozenset("0123456789abcdefABCDEF")
_AGENT = re.compile(r"(?:[A-Za-z_-]+|\*)\Z")
_FIELD = re.compile(r"[A-Za-z][A-Za-z0-9_-]*\Z")


class RobotsParseError(ValueError):
    """A fixed, publisher-text-free diagnostic for a rejected policy."""


def _encoded_octet(value: int) -> str:
    # Distinguish encoded reserved octets from real URL separators. One
    # character per octet also prevents a wildcard matching half of %HH.
    return chr(value) if chr(value) in _UNRESERVED else chr(256 + value)


def _normalize(value: str, pattern: bool = False) -> str:
    result = []
    i = 0
    while i < len(value):
        char = value[i]
        if char == "%":
            pair = value[i+1:i+3]
            if len(pair) != 2 or any(digit not in _HEX for digit in pair):
                raise RobotsParseError("invalid percent escape in robots path")
            result.append(_encoded_octet(int(pair, 16)))
            i += 3
            continue
        if ord(char) < 32 or ord(char) == 127:
            raise RobotsParseError("invalid control in robots path")
        if char in _RAW_URL or (pattern and char == "*"):
            result.append(char)
        else:
            result.extend(_encoded_octet(octet) for octet in char.encode("utf-8"))
        i += 1
    return "".join(result)


@dataclass(frozen=True)
class _Rule:
    allow: bool
    path: str
    anchored: bool

    @property
    def length(self) -> int:
        # Compare normalized rule lengths including the wildcard/anchor.
        return len(self.path) + self.anchored

    @property
    def escaped_length(self) -> int:
        return self.length + 2 * sum(ord(c) >= 256 for c in self.path)

    def matches(self, target: str) -> bool:
        if "*" not in self.path:
            return target == self.path if self.anchored else target.startswith(self.path)

        # Split literal chunks, anchor the prefix and (if requested) suffix.
        # The earliest match of each middle chunk leaves maximum room for
        # subsequent chunks. No recursive regex or combinatorial backtracking.
        chunks = self.path.split("*")
        if not target.startswith(chunks[0]):
            return False
        position = len(chunks[0])
        limit = len(target)
        if self.anchored:
            if not target.endswith(chunks[-1]):
                return False
            limit -= len(chunks[-1])
            if position > limit:
                return False
            chunks = chunks[:-1]
        for chunk in chunks[1:]:
            if not chunk:
                continue
            found = target.find(chunk, position, limit)
            if found < 0:
                return False
            position = found + len(chunk)
        return True


@dataclass(frozen=True)
class RobotsPolicy:
    groups: Tuple[Tuple[Tuple[str, ...], Tuple[_Rule, ...]], ...] = ()
    disallow_all: bool = False

    @classmethod
    def parse(cls, body: bytes) -> RobotsPolicy:
        if len(body) > MAX_ROBOTS_BYTES:
            raise RobotsParseError("robots.txt exceeds bounded size")
        text = body.decode("utf-8-sig", "strict")
        # A challenge/error document must not become an empty allow policy.
        if text.lstrip().startswith(("<", "{", "[")) or any(ord(c) < 32 and c not in "\t\r\n" for c in text):
            raise RobotsParseError("robots.txt is not a plain rules document")
        groups = []
        agents = []
        rules = []
        seen_rule = False
        meaningful = False
        noncomment = False
        for line in re.split(r"\r\n|\r|\n", text):
            line = line.partition("#")[0].strip()
            if not line:
                continue
            noncomment = True
            if line.startswith(("<", "{", "[")):
                raise RobotsParseError("robots.txt contains an unexpected document")
            field, sep, value = line.partition(":")
            field, value = field.strip().lower(), value.strip()
            if not sep or not _FIELD.fullmatch(field):
                # Malformed recognized directives are ambiguous; do not turn
                # a possible denial into permission.
                if line.lower().startswith(("user-agent", "allow", "disallow")):
                    raise RobotsParseError("robots.txt contains malformed directive")
                continue
            if field == "user-agent":
                if not _AGENT.fullmatch(value):
                    raise RobotsParseError("robots.txt contains invalid user-agent")
                meaningful = True
                if seen_rule:
                    groups.append((tuple(agents), tuple(rules)))
                    agents, rules = [], []
                    seen_rule = False
                agents.append(value.lower())
            elif field in ("allow", "disallow") and agents:
                meaningful = True
                seen_rule = True
                if not value:
                    continue
                if not value.startswith("/") or any(c.isspace() for c in value):
                    raise RobotsParseError("robots.txt contains invalid rule path")
                anchored = value.endswith("$")
                path = _normalize(value[:-1] if anchored else value, pattern=True)
                rules.append(_Rule(field == "allow", path, anchored))
            elif field in ("sitemap", "crawl-delay", "request-rate"):
                meaningful = True
        if agents:
            groups.append((tuple(agents), tuple(rules)))
        if noncomment and not meaningful:
            raise RobotsParseError("robots.txt contains no recognizable rules")
        return cls(tuple(groups))

    def can_fetch(self, agent: str, url: str) -> bool:
        if self.disallow_all:
            return False
        parts = urlsplit(url)
        path = (parts.path or "/") + ("?" + parts.query if parts.query else "")
        if len(path) > MAX_TARGET_LENGTH:
            return False
        try:
            target = _normalize(path)
        except ValueError:
            return False
        token = agent.lower()
        explicit = [rules for agents, rules in self.groups if token in agents]
        applicable = explicit or [rules for agents, rules in self.groups if "*" in agents]
        matches = []
        budget = 0
        for rules in applicable:
            for rule in rules:
                budget += len(rule.path) + (len(target) if "*" in rule.path else 0)
                if budget > MAX_MATCH_WORK:
                    return False
                if rule.matches(target):
                    matches.append(rule)
        if not matches:
            return True

        # The normalized-octet and percent-spelling lengths can differ.
        # Where they disagree, permit only if both interpretations permit.
        # Equivalent allow/disallow ties allow; other equal-length conflicts
        # remain conservative rather than guessing a publisher's intent.
        def permits(key):
            longest = max(key(rule) for rule in matches)
            winners = [rule for rule in matches if key(rule) == longest]
            allowed = {(r.path, r.anchored) for r in winners if r.allow}
            return bool(allowed) and all(r.allow or (r.path, r.anchored) in allowed for r in winners)

        return permits(lambda r: r.length) and permits(lambda r: r.escaped_length)
