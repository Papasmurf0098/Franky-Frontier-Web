"""Deterministic scoring, ported from the original franky_frontier.py engine.

The weights match the original: freshness, trust, commercial relevance and solo
usefulness at 0.2 each; novelty and anti-hype at 0.1 each. Changes from the original,
each fixing something that made its results unusable:

- Terms match whole words. The original's substring checks read "new" in "news",
  "ops" in "stops", "api" in "rapid" and "ai" in "email", so nearly everything scored high.
- Only the title, description and opening text are read, not a whole page of site chrome.
- An unknown publish date no longer counts as published today.
- A "practicality" adjustment rewards things you can use. On top of the score, corporate
  news can't rise above Low, and nothing is High without a sign that you can use it.
  That is how the "practical and allergic to hype" goal in the original dashboard copy
  becomes something the score can measure.
- Corporate and hype terms are only read from the headline and description, because
  article bodies mention "enterprise" or "soon" in passing all the time.
- "Desktop" became "Laptop", because the dashboard filter only ever offered "Laptop".

Community sources (Tier 3) are new since the original. They lose points on trust, can win a
little back through attention (stars, upvotes), and need strong attention to reach High.
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit
from datetime import date, datetime
from functools import lru_cache
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

MAX_FRESHNESS_DAYS = 60
HIGH_THRESHOLD = 4.2
MEDIUM_THRESHOLD = 3.4
SCORED_TEXT_CHARS = 2000
ENGAGEMENT_BONUS = {1: 0.15, 2: 0.3}

COMMERCIAL_HIGH = ("automation", "automate", "workflow", "workflows", "client", "clients", "business", "sales", "leads")
COMMERCIAL_MID = ("productivity", "creator", "creators", "marketing")
SOLO_HIGH = ("solo", "freelancer", "freelancers", "small business", "creator", "creators", "individual", "individuals")
SOLO_MID = ("team", "teams", "workspace")
NOVELTY = ("launch", "launches", "launching", "new", "introducing", "release", "released", "now available", "announcing")
HYPE = ("coming soon", "waitlist", "soon", "roadmap", "research preview", "limited preview", "early access", "private beta")
PHONE = ("iphone", "iphones", "ios", "android", "mobile app", "mobile apps", "phone", "phones", "smartphone", "smartphones")
LAPTOP = (
    "laptop", "laptops", "desktop", "desktops", "macos", "mac", "macs", "windows", "linux",
    "terminal", "cli", "command line", "browser extension", "personal computer", "personal computers", "your computer",
)
NO_CODE = ("no-code", "no code", "drag-and-drop", "template", "templates", "no coding")
CODE = ("api", "sdk", "python", "javascript", "cli", "github", "open-source", "open source", "pip install")
# A local-use lead does not establish actual hardware support or offline inference.
# An on-device app alone may send inference to a provider.
ON_DEVICE = (
    "on-device inference", "on device inference", "on-device model", "on device model",
    "runs locally", "run locally", "running locally", "local model", "local models", "local inference",
    "runs offline", "run offline", "running offline", "offline inference", "offline model", "fully offline",
    "runs on your own device", "no server and no network",
    "open-weight", "open weight", "open weights", "mlx", "gguf", "ollama", "llama.cpp",
)
LOCAL_HINTS = ("on-device", "on device", "offline", "edge device", "edge devices")
MODEL_DEVICE_HINTS = ("on-device", "on device", "edge device", "edge devices")
MODEL_ARTIFACTS = ("model", "models", "vlm", "vlms", "llm", "llms", "tts", "speech", "text-to-speech")
PROVIDER_HINTS = ("model provider", "provider api", "cloud inference", "hosted api", "api key")
MODEL_SIZE = re.compile(r"(?<![a-z0-9])\d+(?:\.\d+)?[bm](?:[-_][a-z0-9]+|\s+parameters?)(?![a-z0-9])")
ACCESS_RESTRICTED = ("join the waitlist", "waitlist only", "private beta", "invite-only", "invitation only",
                     "not yet available", "not available yet")
FUTURE_ONLY = ("coming soon", "will be available")
CURRENT_ACCESS = ("available today", "now available", "available now", "generally available", "public beta")
USABLE = (
    "now available", "available today", "free", "how to", "guide", "tutorial", "template", "templates",
    "open-source", "open source", "you can", "try it", "get started", "step-by-step", "app", "integration",
    "should you use", "connector", "create", "build", "built", "run", "how i", "show hn",
)
CORPORATE = (
    "acquire", "acquires", "acquisition", "funding", "investment", "investing", "valuation", "partnership",
    "partners with", "government", "governance", "lawsuit", "earnings", "board of directors", "compliance",
    "public benefit", "hiring", "memorandum", "regulation", "enterprise", "ipo", "initial public offering",
    "appoints", "appointed", "joins", "chief", "trust", "govcloud", "approved customers", "customers",
    "discover how", "utilities", "foundations", "institutions", "evaluators", "digital economy",
    "guest investigators", "xprize",
)
AT_HOME_THEMES = (
    (("image", "images", "video", "videos", "photo", "photos", "animation"), "image or video"),
    (("voice", "speech", "audio", "transcription", "transcribe", "podcast"), "voice or audio"),
    (("agent", "agents", "automation", "automate", "workflow", "workflows", "integration", "zap"), "automation or agent workflows"),
    (("code", "coding", "api", "sdk", "developer", "developers"), "coding or APIs"),
    (("document", "documents", "notebook", "research", "search", "summarize", "writing"), "research, writing or documents"),
)
NO_CLEAR_USE = "No clear at-home use yet. Skim it, then decide."
TRY_IT = "Possible hands-on lead. Verify that a usable tool, access and setup instructions are actually available."
STOP_WORDS = {"the", "and", "for", "with", "from", "that", "this", "new", "how", "your", "you", "are", "now", "into"}


@lru_cache(maxsize=512)
def _term_pattern(term: str):
    return re.compile(r"(?<![a-z0-9])" + re.escape(term.lower()) + r"(?![a-z0-9])")


def has_term(text: str, term: str) -> bool:
    return _term_pattern(term).search(text) is not None


def has_any(text: str, terms: Iterable[str]) -> bool:
    return any(has_term(text, term) for term in terms)


def similarity(a: str, b: str) -> float:
    def tokens(value: str) -> set:
        found = re.findall(r"[a-z0-9]+", value.lower())
        return {word for word in found if len(word) > 2 and word not in STOP_WORDS}

    left, right = tokens(a), tokens(b)
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def repeat_marker(headline: str, prior_headlines: Sequence[str]) -> str:
    count = 1 + sum(1 for prior in prior_headlines if similarity(headline, prior) >= 0.45)
    if count <= 1:
        return ""
    return "R%d" % min(count, 4)


def priority_from_score(score: float) -> str:
    if score >= HIGH_THRESHOLD:
        return "High"
    if score >= MEDIUM_THRESHOLD:
        return "Medium"
    return "Low"


def _local_lead(headline: str, text: str) -> bool:
    if has_any(text, ON_DEVICE):
        return True
    # Explicit device/edge claims attached to a model release are useful leads,
    # including model size identifiers. A generic app or an unresolved provider
    # setup is not enough evidence of local inference.
    return (has_any(headline, MODEL_DEVICE_HINTS) and not has_any(headline, PROVIDER_HINTS)
            and (has_any(headline, MODEL_ARTIFACTS) or MODEL_SIZE.search(headline) is not None))


def _device(text: str, default: str) -> str:
    phone, laptop = has_any(text, PHONE), has_any(text, LAPTOP)
    if phone and laptop:
        return "Both"
    if phone:
        return "Phone"
    if laptop:
        return "Laptop"
    return "Laptop" if default == "Desktop" else (default or "Both")


def _barrier(text: str, default: str) -> str:
    if has_any(text, NO_CODE):
        return "No-code"
    if has_any(text, CODE):
        return "Code"
    return default or "Low-code"


def _openai_article_path(item: Dict, source: Dict) -> str:
    if source.get("name") != "OpenAI News":
        return ""
    url = item.get("url")
    if not isinstance(url, str) or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in url):
        return ""
    try:
        parts = urlsplit(url)
    except ValueError:
        return ""
    return parts.path if parts.scheme == "https" and parts.netloc.lower() in ("openai.com", "www.openai.com") else ""


def publisher_case_study(item: Dict, source: Dict) -> bool:
    """Recognize an exact, documented publisher article class, not keyword guesses."""
    return re.fullmatch(r"/business/customer-stories/[a-z0-9][a-z0-9-]*/?", _openai_article_path(item, source)) is not None


def publisher_learning_format(item: Dict, source: Dict) -> str:
    """Use the publisher's explicit RSS category, not a title or mixed route alone."""
    if not re.fullmatch(r"/business/learn/[a-z0-9][a-z0-9-]*/?", _openai_article_path(item, source)):
        return ""
    category = item.get("feed_category")
    if not isinstance(category, str):
        return ""
    return {"Webinar":"webinar","Webinars":"webinar","Demos":"demo","Guides":"guide"}.get(category, "")


def _at_home_use(headline: str, text: str, on_device: bool, usable: bool,
                 device: str, hosted_only: bool, local_hint: bool, unavailable: bool, discussion: bool,
                 case_study: bool = False, learning_format: str = "", corporate: bool = False) -> str:
    if case_study:
        return "Read the publisher's customer example for workflow ideas; check separately which tools and access are available to you."
    if learning_format == "webinar":
        return "Read or watch the publisher's webinar for ideas; check separately which demonstrated tools and access are available to you."
    if unavailable:
        return "Check availability before planning a hands-on trial."
    if discussion:
        return "Read the discussion for ideas; verify any concrete suggestion before trying it."
    if corporate:
        return "Business or organizational context, not a confirmed personal-use opportunity. Verify any separate tool release."
    if hosted_only:
        return "Check hosted API access, account requirements and usage limits before trying it."
    if learning_format == "demo":
        return "Review the publisher's demonstration; verify the demonstrated tool, access and requirements separately."
    if on_device:
        target = {"Phone": "phone", "Laptop": "laptop", "Both": "phone or laptop"}.get(device, "device")
        return "Before running locally, check runtime and memory requirements for your %s." % target
    if local_hint:
        return "Check whether AI processing runs on your device or uses a provider; verify access and setup."
    # Keyword themes are editorial leads, not evidence of a tool or access.
    # Prefer the headline/description, and distinguish body-only context.
    for scope, field in ((headline, "headline or description"), (text, "article text")):
        topics = [label for terms, label in AT_HOME_THEMES if has_any(scope, terms)]
        if topics:
            label = "Multiple topic leads" if len(topics) > 1 else "Topic lead"
            topic = "; ".join(topics[:2]) + ("; more" if len(topics) > 2 else "")
            return "%s from %s: %s. Verify whether a usable tool, access and setup are actually offered." % (label, field, topic)
    return TRY_IT if usable else NO_CLEAR_USE


def freshness_evidence(item: Dict[str, str], today: date) -> Tuple[Optional[int], bool]:
    """The shared dated/unknown age gate; no user relevance or similarity scoring."""
    published = item.get("published") or ""
    freshness_days = None
    if published:
        freshness_days = max(0, (today - datetime.strptime(published, "%Y-%m-%d").date()).days)
    # Keep the old-signal gate for modification-only entries, without claiming
    # publication freshness for a modification date alone.
    age_bound = freshness_days
    if age_bound is None and item.get("feed_updated"):
        try:
            age_bound = max(0, (today - datetime.strptime(item["feed_updated"], "%Y-%m-%d").date()).days)
        except (TypeError, ValueError):
            pass
    return freshness_days, age_bound is not None and age_bound > MAX_FRESHNESS_DAYS


def assess(item: Dict[str, str], source: Dict, prior_headlines: Sequence[str], today: date) -> Dict:
    """Score one collected item. Pure function: same input, same output."""
    headline = " ".join((item.get("title", ""), item.get("description", ""))).lower()
    text = " ".join((headline, item.get("text", "")[:SCORED_TEXT_CHARS].lower()))
    tier = source.get("trust_tier", "Tier 2")
    # Ask HN is a question and may offer useful discussion, not a released tool.
    # We do not read the answers, so the headline cannot establish a High opportunity.
    discussion = source.get("adapter") == "hacker_news" and item.get("title", "").strip().lower().startswith("ask hn:")

    positive = [kw for kw in source.get("positive_keywords", []) if has_term(text, kw)]
    negative = [kw for kw in source.get("negative_keywords", []) if has_term(text, kw)]
    pos, neg = min(1, len(positive)), min(1, len(negative))

    commercial = 5 if has_any(text, COMMERCIAL_HIGH) else 4 if has_any(text, COMMERCIAL_MID) else 3
    solo = 5 if has_any(text, SOLO_HIGH) else 4 if has_any(text, SOLO_MID) else 3
    novelty = 5 if has_any(text, NOVELTY) else 3
    commercial = min(5, max(1, commercial + pos - neg))
    solo = min(5, max(1, solo - neg))
    novelty = min(5, max(1, novelty + (1 if item.get("status") == "new" else 0) - neg))
    # A usable public preview can coexist with language about a future feature.
    # Explicit restricted access is a stronger caution than a generic preview.
    unavailable = has_any(headline, ACCESS_RESTRICTED) or (
        has_any(headline, FUTURE_ONLY) and not has_any(headline, CURRENT_ACCESS)
    )
    frontier = has_any(headline, HYPE) or unavailable
    hype_risk = 4 if frontier else 2
    trust = 5 if tier == "Tier 1" else 4 if tier == "Tier 2" else 3

    published = item.get("published") or ""
    freshness_days, stale = freshness_evidence(item, today)
    if freshness_days is not None:
        freshness = 5 if freshness_days <= 7 else 4 if freshness_days <= 30 else 3 if freshness_days <= MAX_FRESHNESS_DAYS else 2
    else:
        freshness = 3

    # A publisher customer story may describe another team's implementation, not a released tool.
    case_study = publisher_case_study(item, source)
    learning_format = publisher_learning_format(item, source)
    contextual = case_study or learning_format == "webinar"
    # A hosted API can serve an open-weight model, but using it there isn't running it locally.
    hosted_only = bool(source.get("hosted_only"))
    on_device = _local_lead(headline, text) and not hosted_only and not contextual
    local_hint = not hosted_only and not on_device and not contextual and has_any(headline, LOCAL_HINTS)
    device = _device(text, source.get("device_access", "Both"))
    usable = (has_any(headline, USABLE) or on_device or local_hint) and not unavailable and not contextual
    corporate = has_any(headline, CORPORATE)
    practicality = 0.25 if usable else 0.0

    publish_bonus = 0.15 if item.get("published_source", "unknown") != "unknown" else 0.0
    keyword_bonus = min(0.2, 0.05 * len(positive))
    keyword_penalty = min(0.2, 0.05 * len(negative))
    marker = repeat_marker(item.get("title", ""), prior_headlines)
    # Community sources score low on trust, so real attention can win some of that back.
    engagement = ENGAGEMENT_BONUS.get(item.get("strength", 0), 0.0)

    total = (
        freshness * 0.2
        + trust * 0.2
        + commercial * 0.2
        + solo * 0.2
        + novelty * 0.1
        + (5 - hype_risk) * 0.1
        + publish_bonus
        + keyword_bonus
        - keyword_penalty
        + practicality
        + engagement
        + (0.15 if marker else 0.0)
    )

    flags: List[str] = []
    if not published:
        flags.append("publish_date_unknown")
    if frontier:
        flags.append("speculative")
    if corporate:
        flags.append("corporate_news")
    if local_hint:
        flags.append("local_inference_unverified")
    if unavailable:
        flags.append("availability_unverified")
    if discussion:
        flags.append("discussion_only")
    if case_study:
        flags.append("publisher_case_study")
    if learning_format:
        flags.append("publisher_" + learning_format)

    priority = priority_from_score(total)
    if corporate:
        priority = "Low"
    elif priority == "High" and (not usable or discussion):
        priority = "Medium"
    elif priority == "High" and tier == "Tier 3" and item.get("strength", 0) < 2:
        # Anyone can post to a community source, so High takes strong attention as well.
        priority = "Medium"

    return {
        "score": round(total, 2),
        "priority": priority,
        "usable": usable,
        "device_access": device,
        "technical_barrier": _barrier(text, source.get("technical_barrier", "Low-code")),
        "on_device": on_device,
        "at_home_use": _at_home_use(headline, text, on_device, usable, device, hosted_only, local_hint, unavailable, discussion, case_study, learning_format, corporate),
        "repeat_marker": marker,
        "frontier": frontier,
        "freshness_days": freshness_days,
        "stale": stale,
        "flags": flags,
        "breakdown": {
            "freshness": freshness,
            "trust": trust,
            "commercial": commercial,
            "solo": solo,
            "novelty": novelty,
            "anti_hype": 5 - hype_risk,
            "publish_bonus": round(publish_bonus, 2),
            "keyword_bonus": round(keyword_bonus - keyword_penalty, 2),
            "practicality": round(practicality, 2),
            "engagement": engagement,
        },
    }
