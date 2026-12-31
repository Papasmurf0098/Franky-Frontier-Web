"""Polite, bounded HTTP fetching for the scanner.

Integration rules applied here:
- retry only what can recover (network errors, 429, 5xx), with exponential backoff and jitter
- honor Retry-After (seconds or HTTP-date); defer instead of retrying too early
- send conditional requests so unchanged feeds cost almost nothing
- obey robots.txt
- never follow a link or redirect off the source's own domain
- every failure surfaces as a FetchError, so one bad URL or response never ends a whole source
"""

from __future__ import annotations

import http.client
import math
import random
import re
import socket
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Callable, Dict, Optional, Tuple
from urllib.parse import quote, urlsplit, urlunsplit

from .parsing import web_url_parts
from .parsing import URL_PATH_SAFE
from .timeutil import iso
from .robots import MAX_ROBOTS_BYTES, RobotsParseError, RobotsPolicy

USER_AGENT = "FrankyFrontier/0.1 (personal news scanner)"
ROBOTS_AGENT = "FrankyFrontier"
TEXT_TYPES = ("text/", "application/xml", "application/rss", "application/atom", "application/xhtml", "application/json")
URL_QUERY_SAFE = URL_PATH_SAFE + "?"
DECLARED_CHARSET = re.compile(rb"""(?:encoding|charset)\s*=\s*["']?([A-Za-z0-9_.:-]+)""")
# Network errors mean "couldn't reach it". The server never answered, so it may be us.
NETWORK_ERRORS = (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, OSError)


class FetchError(Exception):
    def __init__(self, reason: str, status: Optional[int] = None, retryable: bool = False, network: bool = False,
                 retry_not_before: Optional[str] = None):
        super().__init__(reason)
        self.reason = reason
        self.status = status
        self.retryable = retryable
        # True when no server answered at all, which is what being offline looks like.
        self.network = network
        self.retry_not_before = retry_not_before


class RobotsBlocked(FetchError):
    """robots.txt asks us not to fetch this URL."""


class OffDomain(FetchError):
    """A link or redirect tried to leave the source's domain."""


@dataclass
class FetchResult:
    url: str
    final_url: str
    status: int
    text: str = ""
    etag: str = ""
    last_modified: str = ""
    not_modified: bool = False
    attempts: int = 1
    headers: Dict[str, str] = field(default_factory=dict)


def host_in_domain(host: str, domain: str) -> bool:
    host = (host or "").lower().rstrip(".")
    domain = (domain or "").lower().rstrip(".")
    return bool(host) and bool(domain) and (host == domain or host.endswith("." + domain))


def site_domain(url: str) -> str:
    """The domain a source may stay inside: its host without a leading www."""
    host = (urlsplit(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def _check_url(url: str, allowed_domain: Optional[str]) -> None:
    try:
        scheme = urlsplit(url).scheme
    except ValueError:
        raise FetchError("malformed web URL") from None
    if scheme not in ("http", "https"):
        raise OffDomain("refusing non-web URL")
    try:
        parts = web_url_parts(url)
    except ValueError:
        raise FetchError("refusing malformed or credentialed web URL") from None
    if allowed_domain and not host_in_domain(parts.hostname or "", allowed_domain):
        raise OffDomain("refusing off-domain host: %s" % (parts.hostname or "")[:253])


def _encode_url(url: str) -> str:
    """Percent-encode spaces and non-ASCII, which real feeds contain and http.client refuses."""
    parts = urlsplit(url)
    return urlunsplit(
        (parts.scheme, parts.netloc, quote(parts.path, safe=URL_PATH_SAFE), quote(parts.query, safe=URL_QUERY_SAFE), "")
    )


class _SameDomainRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, allowed_domain: Optional[str], before_redirect: Optional[Callable] = None):
        self.allowed_domain = allowed_domain
        self.before_redirect = before_redirect

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        try:
            _check_url(newurl, self.allowed_domain)
            if self.before_redirect is not None:
                self.before_redirect(req.full_url, newurl, code, headers)
        except FetchError:
            fp.close()
            raise
        # Python 3.9's base class refuses 308, but for a GET it means the same as 307.
        return super().redirect_request(req, fp, min(code, 307), msg, headers, newurl)

    # Python 3.9 has no handler for 308, which Next.js sites use for trailing slashes.
    http_error_308 = urllib.request.HTTPRedirectHandler.http_error_302


def _retry_after(value: Optional[str], now: datetime) -> Optional[Tuple[int, str]]:
    """Parse RFC 9110 delta-seconds or HTTP-date, never round a wait down."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    latest = datetime.max.replace(tzinfo=timezone.utc, microsecond=0)
    max_seconds = max(0, int((latest - now).total_seconds()))
    if re.fullmatch(r"[0-9]+", value):
        # Absurdly large but valid delay-seconds must not overflow or become a
        # short retry. Keep the furthest representable deadline instead.
        digits = value.lstrip("0") or "0"
        delay = min(max_seconds, int(digits)) if len(digits) <= 12 else max_seconds
    else:
        try:
            target = parsedate_to_datetime(value)
            if target.tzinfo is None:
                target = target.replace(tzinfo=timezone.utc)
            delay = min(max_seconds, max(0, math.ceil((target - now).total_seconds())))
        except (TypeError, ValueError, OverflowError, IndexError):
            return None
    deadline = min(latest, now + timedelta(seconds=delay))
    if deadline.microsecond:
        deadline = min(latest, deadline.replace(microsecond=0) + timedelta(seconds=1))
    return delay, iso(deadline)


class Fetcher:
    def __init__(
        self,
        timeout: float = 20.0,
        max_bytes: int = 5_000_000,
        attempts: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        per_host_delay: float = 0.5,
        respect_robots: bool = True,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.timeout = timeout
        self.max_bytes = max_bytes
        self.attempts = attempts
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.per_host_delay = per_host_delay
        self.respect_robots = respect_robots
        self.sleep = sleep
        self.clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc)
        self._robots: Dict[str, RobotsPolicy] = {}
        self._robots_lock = threading.Lock()
        self._robots_locks: Dict[str, threading.Lock] = {}
        self._robots_failures: Dict[str, FetchError] = {}
        self._retry_lock = threading.Lock()
        self._retry_limits: Dict[str, Tuple[float, str, Optional[int]]] = {}
        self._invalid_saved_retry_hosts = set()
        self._last_hit: Dict[str, float] = {}
        self._hit_lock = threading.Lock()

    def _throttle(self, host: str) -> None:
        if self.per_host_delay <= 0:
            return
        with self._hit_lock:
            now = time.monotonic()
            ready_at = self._last_hit.get(host, 0.0) + self.per_host_delay
            wait = max(0.0, ready_at - now)
            self._last_hit[host] = now + wait
        if wait:
            self.sleep(wait)

    def _remember_retry(self, url: str, status: int, header: Optional[str],
                        final_url: Optional[str] = None) -> Optional[Tuple[int, str]]:
        retry = _retry_after(header, self.clock())
        if retry is None:
            return None
        delay, deadline = retry
        hosts = {urlsplit(url).netloc.lower()}
        if final_url:
            hosts.add(urlsplit(final_url).netloc.lower())
        until = time.monotonic() + delay
        with self._retry_lock:
            for host in hosts:
                previous = self._retry_limits.get(host)
                if previous is None or until > previous[0]:
                    self._retry_limits[host] = (until, deadline, status)
        return retry

    def restore_retry_boundaries(self, deadlines: Dict[str, datetime], invalid_hosts, now: datetime) -> None:
        """Restore durable authority boundaries before any scan request."""
        with self._retry_lock:
            self._invalid_saved_retry_hosts = set(invalid_hosts)
            for authority, deadline in deadlines.items():
                remaining = (deadline - now).total_seconds()
                if remaining <= 0:
                    continue
                until = time.monotonic() + remaining
                previous = self._retry_limits.get(authority)
                if previous is None or until > previous[0]:
                    self._retry_limits[authority] = (until, deadline.isoformat().replace("+00:00","Z"), None)

    def retry_boundaries_snapshot(self) -> Dict[str, str]:
        """Capture all still-active requested/responding authority gates."""
        with self._retry_lock:
            now = time.monotonic()
            return {authority: deadline for authority, (until, deadline, _) in self._retry_limits.items()
                    if until > now}

    def _wait_for_retry(self, url: str) -> None:
        host = urlsplit(url).netloc.lower()
        while True:
            with self._retry_lock:
                if host in self._invalid_saved_retry_hosts:
                    raise FetchError("Invalid saved server retry timing for this authority; no request made")
                limit = self._retry_limits.get(host)
                if limit is None:
                    return
                until, deadline, status = limit
                wait = max(0, math.ceil(until - time.monotonic()))
                if not wait:
                    self._retry_limits.pop(host, None)
                    return
            if wait > self.max_delay:
                raise FetchError(("HTTP %d; " % status if status is not None else "") + "server Retry-After until %s" % deadline,
                                 status, retryable=True, retry_not_before=deadline)
            self.sleep(wait)
            # Another worker may have received a longer server delay while
            # this one slept. Honor the newer gate before doing any I/O.
            with self._retry_lock:
                latest = self._retry_limits.get(host)
                if latest is None or latest[0] <= until:
                    return

    def _before_redirect(self, responding_url: str, url: str, status: int, headers, allowed_domain: Optional[str],
                         check_robots: bool) -> None:
        self._remember_retry(responding_url, status, headers.get("Retry-After"), final_url=url)
        self._wait_for_retry(url)
        if check_robots and self.respect_robots:
            parser = self._robots_for(url, allowed_domain)
            if not parser.can_fetch(ROBOTS_AGENT, url):
                raise RobotsBlocked("robots.txt disallows redirected URL: %s" % url)
        self._throttle(urlsplit(url).netloc.lower())

    def _open(self, url: str, allowed_domain: Optional[str], headers: Dict[str, str],
              check_redirect_robots: bool = True):
        self._wait_for_retry(url)
        callback = lambda responding, target, status, response_headers: self._before_redirect(
            responding, target, status, response_headers, allowed_domain, check_redirect_robots)
        opener = urllib.request.build_opener(_SameDomainRedirect(allowed_domain, callback))
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **headers})
        return opener.open(request, timeout=self.timeout)

    def _robots_for(self, url: str, allowed_domain: Optional[str]) -> RobotsPolicy:
        parts = urlsplit(url)
        origin = "%s://%s" % (parts.scheme, parts.netloc)
        with self._robots_lock:
            lock = self._robots_locks.setdefault(origin, threading.Lock())
        # Concurrent feeds on the same origin share one robots request and
        # result (including a failure), without blocking other origins.
        with lock:
            cached = self._robots.get(origin)
            if cached is not None:
                return cached
            failed = self._robots_failures.get(origin)
            if failed is not None:
                raise failed
            try:
                parser = self._read_robots(origin, allowed_domain)
            except FetchError as exc:
                self._robots_failures[origin] = exc
                raise
            self._robots[origin] = parser
            return parser

    def _read_robots(self, origin: str, allowed_domain: Optional[str]) -> RobotsPolicy:
        url = origin + "/robots.txt"
        self._throttle(urlsplit(url).netloc.lower())
        try:
            with self._open(url, allowed_domain, {}, check_redirect_robots=False) as response:
                if response.status != 200:
                    raise FetchError("robots.txt returned unexpected HTTP %d" % response.status, response.status)
                if response.headers.get("Content-Range") is not None:
                    raise FetchError("robots.txt returned a partial response")
                body = response.read(MAX_ROBOTS_BYTES + 1)
                if len(body) > MAX_ROBOTS_BYTES:
                    raise FetchError("robots.txt exceeds bounded size")
                lengths = response.headers.get_all("Content-Length", [])
                if any(not value.isascii() or not value.isdecimal() or int(value) != len(body)
                       for value in lengths):
                    raise FetchError("robots.txt incomplete or inconsistent response")
            try:
                return RobotsPolicy.parse(body)
            except UnicodeError as exc:
                # Decoder errors can include untrusted bytes. Never echo them.
                raise FetchError("robots.txt could not be interpreted safely: invalid UTF-8") from exc
            except RobotsParseError as exc:
                # Only fixed parser-authored diagnostics, not raw directive text.
                raise FetchError("robots.txt could not be interpreted safely: %s" % exc) from exc
            except ValueError as exc:
                raise FetchError("robots.txt could not be interpreted safely") from exc
        except urllib.error.HTTPError as exc:
            exc.close()
            if exc.code in (401, 403):
                return RobotsPolicy(disallow_all=True)
            elif exc.code == 429 or exc.code >= 500:
                retry = self._remember_retry(url, exc.code, exc.headers.get("Retry-After") if exc.headers else None,
                                             final_url=exc.geturl())
                deadline = retry[1] if retry else None
                detail = "robots.txt returned %d" % exc.code
                if deadline:
                    detail += "; server Retry-After until %s" % deadline
                raise FetchError(detail, exc.code, retryable=True, retry_not_before=deadline) from exc
            elif exc.code in (404, 410):
                return RobotsPolicy()
            else:
                raise FetchError("robots.txt returned unexpected HTTP %d" % exc.code, exc.code) from exc
        except OffDomain as exc:
            # Following a different authority is outside this scanner's domain rule;
            # the inability to read its rules is not permission to crawl.
            raise FetchError("robots.txt redirects off-domain; rules not checked") from exc
        except http.client.HTTPException as exc:
            raise FetchError("could not read robots.txt: %s" % exc, retryable=True) from exc
        except NETWORK_ERRORS as exc:
            raise FetchError("could not read robots.txt: %s" % _reason(exc), retryable=True, network=True) from exc
        except (ValueError, OverflowError) as exc:
            raise FetchError("could not read robots.txt: %s" % exc) from exc

    def _backoff(self, attempt: int) -> float:
        ceiling = min(self.max_delay, self.base_delay * (2 ** attempt))
        return random.uniform(ceiling / 2, ceiling)

    def get(
        self,
        url: str,
        allowed_domain: Optional[str] = None,
        etag: str = "",
        last_modified: str = "",
    ) -> FetchResult:
        _check_url(url, allowed_domain)
        url = _encode_url(url)
        if self.respect_robots:
            parser = self._robots_for(url, allowed_domain)
            if not parser.can_fetch(ROBOTS_AGENT, url):
                raise RobotsBlocked("robots.txt disallows %s" % url)

        headers: Dict[str, str] = {}
        if etag:
            headers["If-None-Match"] = etag
        if last_modified:
            headers["If-Modified-Since"] = last_modified

        host = urlsplit(url).netloc.lower()
        last_error: Optional[FetchError] = None
        for attempt in range(self.attempts):
            self._throttle(host)
            retry_after: Optional[Tuple[int, str]] = None
            try:
                with self._open(url, allowed_domain, headers) as response:
                    return self._read(url, response, attempt + 1)
            except urllib.error.HTTPError as exc:
                exc.close()
                if exc.code == 304:
                    return FetchResult(url, url, 304, not_modified=True, attempts=attempt + 1)
                retryable = exc.code == 429 or exc.code >= 500
                retry_after = self._remember_retry(url, exc.code, exc.headers.get("Retry-After") if exc.headers else None,
                                                   final_url=exc.geturl()) if retryable else None
                deadline = retry_after[1] if retry_after else None
                detail = "HTTP %d" % exc.code
                if deadline:
                    detail += "; server Retry-After until %s" % deadline
                last_error = FetchError(detail, exc.code, retryable=retryable, retry_not_before=deadline)
            except FetchError:
                raise
            except http.client.InvalidURL as exc:
                raise FetchError("malformed URL: %s" % url) from exc
            except http.client.HTTPException as exc:
                # A server answered, but not with valid HTTP.
                last_error = FetchError("bad response: %s" % (exc or type(exc).__name__), retryable=True)
            except NETWORK_ERRORS as exc:
                if isinstance(getattr(exc, "reason", None), FetchError):
                    raise exc.reason
                last_error = FetchError("network error: %s" % _reason(exc), retryable=True, network=True)
            except (ValueError, OverflowError) as exc:
                # For example a non-ASCII host name or an out-of-range port.
                raise FetchError("malformed URL: %s" % url) from exc

            if not last_error.retryable or attempt == self.attempts - 1:
                break
            if retry_after is not None:
                if retry_after[0] > self.max_delay:
                    break
                # The next _open waits for this host's shared Retry-After gate.
                continue
            self.sleep(self._backoff(attempt))

        assert last_error is not None
        raise last_error

    def _read(self, url: str, response, attempts: int) -> FetchResult:
        content_type = (response.headers.get("Content-Type") or "").lower()
        if content_type and not content_type.startswith(TEXT_TYPES):
            raise FetchError("unsupported content type: %s" % content_type)
        body = response.read(self.max_bytes + 1)
        if len(body) > self.max_bytes:
            raise FetchError("response larger than %d bytes" % self.max_bytes)
        charset = response.headers.get_content_charset()
        if not charset:
            # No charset in the header, so use what the feed or page declares about itself.
            declared = DECLARED_CHARSET.search(body[:1024])
            charset = declared.group(1).decode("ascii") if declared else "utf-8"
        try:
            text = body.decode(charset, "replace")
        except LookupError:
            text = body.decode("utf-8", "replace")
        return FetchResult(
            url=url,
            final_url=response.geturl(),
            status=response.status,
            text=text,
            etag=response.headers.get("ETag") or "",
            last_modified=response.headers.get("Last-Modified") or "",
            attempts=attempts,
        )


def _reason(exc: Exception) -> object:
    return getattr(exc, "reason", None) or exc
