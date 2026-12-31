"""Turn JSON from public, no-account APIs into plain entries the scanner can score.

Each adapter is a pure function: JSON in, entries out, no network. API responses are
untrusted, so a wrong type on one field costs that entry, not the whole source. Only a
response with the wrong overall shape raises AdapterError, because that means the API
changed, and source health needs to say so.

An entry has: title, link, published (YYYY-MM-DD or ""), published_at (a UTC timestamp or
""), summary, signal (how much attention
it has, in words), and strength (0 to 2, used as a small scoring bonus). These results can
link anywhere on the web. The scanner only shows those links and never fetches them.
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Callable, Dict, List

from .parsing import normalize_space, parse_date, parse_timestamp, strip_tags

URL_IN_TEXT = re.compile(r"https?://\S+")


class AdapterError(ValueError):
    """The response wasn't the shape this API is documented to return."""


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _count(value: object) -> int:
    # bool is an int in Python, and neither it nor a negative number is a real count.
    if (isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0
            or (isinstance(value, float) and not math.isfinite(value))):
        return 0
    return int(value)


def _rows(data: object, key: str = "") -> List[Dict]:
    if key:
        rows = data.get(key) if isinstance(data, dict) else None
    else:
        rows = data
    if not isinstance(rows, list):
        raise AdapterError("expected a list%s in the response" % (" under '%s'" % key if key else ""))
    return [row for row in rows if isinstance(row, dict)]


def _strength(value: int, strong: int, solid: int) -> int:
    return 2 if value >= strong else 1 if value >= solid else 0


def _plural(count: int, word: str) -> str:
    return "%s %s%s" % (format(count, ","), word, "" if count == 1 else "s")


def hacker_news(data: object) -> List[Dict]:
    """https://hn.algolia.com/api"""
    entries = []
    for hit in _rows(data, "hits"):
        title = strip_tags(_text(hit.get("title")))
        story_id = _text(hit.get("objectID"))
        if not title or not re.fullmatch(r"[1-9][0-9]{0,19}", story_id):
            continue
        discussion = "https://news.ycombinator.com/item?id=%s" % story_id
        points, comments = _count(hit.get("points")), _count(hit.get("num_comments"))
        entries.append(
            {
                "title": title,
                # Ask HN and some Show HN posts have no outside link, only the discussion.
                "link": _text(hit.get("url")).strip() or discussion,
                "discussion_id": story_id,
                "published": parse_date(_text(hit.get("created_at"))) or "",
                "published_at": parse_timestamp(_text(hit.get("created_at"))),
                "summary": normalize_space(URL_IN_TEXT.sub("", strip_tags(_text(hit.get("story_text"))))),
                "signal": "%s and %s on Hacker News" % (_plural(points, "point"), _plural(comments, "comment")),
                "strength": _strength(points, 300, 100),
            }
        )
    return entries


def github_repositories(data: object) -> List[Dict]:
    """https://docs.github.com/en/rest/search/search#search-repositories"""
    entries = []
    for repo in _rows(data, "items"):
        name = _text(repo.get("full_name"))
        link = _text(repo.get("html_url"))
        if not name or not link or repo.get("fork") is True or repo.get("archived") is True:
            continue
        stars = _count(repo.get("stargazers_count"))
        language = _text(repo.get("language"))
        entries.append(
            {
                "title": name,
                "link": link,
                "published": parse_date(_text(repo.get("created_at"))) or "",
                "published_at": parse_timestamp(_text(repo.get("created_at"))),
                "summary": strip_tags(_text(repo.get("description"))),
                "signal": "%s on GitHub%s" % (_plural(stars, "star"), ", written in %s" % language if language else ""),
                "strength": _strength(stars, 2000, 500),
            }
        )
    return entries


def _catalog_tag(value: object) -> str:
    # Catalog tags are labels, not arbitrary prose, links or compatibility evidence.
    return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", value) else ""


def _hub_model_id(value: object) -> str:
    """Keep the exact namespace/repository identifier, never a URL or path."""
    if not isinstance(value, str):
        return ""
    parts = value.split("/")
    # The listing already uses namespaced model repositories. Mirror the Hub
    # identifier constraints without importing its client or fetching model cards.
    if (len(parts) != 2 or value.lower().endswith(".git") or "--" in value or ".." in value
            or any(not re.fullmatch(r"[A-Za-z0-9_](?:[A-Za-z0-9._-]{0,94}[A-Za-z0-9_])?", part)
                   for part in parts)):
        return ""
    return value


def hugging_face_models(data: object) -> List[Dict]:
    """https://huggingface.co/docs/hub/api"""
    entries = []
    for model in _rows(data):
        primary, alias = model.get("id"), model.get("modelId")
        if primary not in (None, "") and alias not in (None, "") and primary != alias:
            continue
        model_id = _hub_model_id(primary if primary not in (None, "") else alias)
        if not model_id or model.get("private") is True or model.get("disabled") is True:
            continue
        likes, downloads = _count(model.get("likes")), _count(model.get("downloads"))
        tags = [tag for tag in model.get("tags", []) if isinstance(tag, str)] if isinstance(model.get("tags"), list) else []
        license_tags = {tag.split(":", 1)[1] for tag in tags if tag.startswith("license:")}
        licence = _catalog_tag(next(iter(license_tags))) if len(license_tags) == 1 else ""
        # GGUF is an explicit format tag, not proof of access or device compatibility.
        # A missing tag never means open weights or a permissive license.
        format_name = "GGUF " if "gguf" in tags else ""
        summary = "Trending %smodel on Hugging Face%s." % (format_name, ", license %s" % licence if licence else "")
        signal = "%s and %s on Hugging Face" % (_plural(likes, "like"), _plural(downloads, "download"))
        if len(license_tags) > 1:
            signal += "; conflicting license tags"
        # These optional fields already come from the listing, so no model-card
        # fetch (or per-item authentication) is needed. Keep metadata in the
        # signal so additional context alone does not create a new finding.
        task, library = _catalog_tag(model.get("pipeline_tag")), _catalog_tag(model.get("library_name"))
        if task:
            signal += "; task tag: %s" % task
        if library:
            signal += "; library tag: %s" % library
        gated = model.get("gated")
        if gated == "manual":
            signal += "; gated access (manual approval)"
        elif gated == "auto":
            signal += "; gated access (automatic approval mode)"
        elif gated is True:
            signal += "; gated access (account and request required)"
        elif gated is False:
            signal += "; access gate: explicitly not gated"
        entries.append(
            {
                "title": model_id,
                "link": "https://huggingface.co/%s" % model_id,
                "published": parse_date(_text(model.get("createdAt"))) or "",
                "published_at": parse_timestamp(_text(model.get("createdAt"))),
                "summary": summary,
                "signal": signal,
                "strength": _strength(likes, 300, 50),
            }
        )
    return entries


# The model catalog exposes default and conditional per-token/per-request
# prices. Image and web-search add-ons are separate from ordinary text.
TEXT_PRICE_FIELDS = ("prompt", "completion", "request", "internal_reasoning", "input_cache_read", "input_cache_write")


def _zero_price(value: object) -> bool:
    # Decimal avoids floating-point underflow (a tiny positive price is still paid).
    # Do not interpret bool, missing values, NaN or variable-pricing -1 as free.
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return False
    try:
        return Decimal(str(value)).is_zero()
    except (InvalidOperation, ValueError):
        return False


def _is_free(pricing: object) -> bool:
    if not isinstance(pricing, dict):
        return False
    if not all(_zero_price(pricing.get(key)) for key in ("prompt", "completion")):
        return False
    if any(key in pricing and not _zero_price(pricing[key]) for key in TEXT_PRICE_FIELDS):
        return False
    # Do not promote a catalog entry whose text pricing can become positive
    # depending on a time or token threshold. Missing rate keys inherit base.
    overrides = pricing.get("overrides", [])
    if not isinstance(overrides, list):
        return False
    return all(isinstance(override, dict) and
               all(key not in override or _zero_price(override[key]) for key in TEXT_PRICE_FIELDS)
               for override in overrides)


def _text_modalities(architecture: object) -> bool:
    # Older listing responses may omit architecture. When it explicitly
    # describes modalities, do not call an image/audio-only model free text.
    if architecture is None:
        return True
    if not isinstance(architecture, dict):
        return False
    for key in ("input_modalities", "output_modalities"):
        if key in architecture:
            modalities = architecture[key]
            if not isinstance(modalities, list) or "text" not in modalities:
                return False
    return True


def openrouter_free_models(data: object) -> List[Dict]:
    """https://openrouter.ai/docs/api-reference/list-available-models"""
    entries = []
    for model in _rows(data, "data"):
        model_id = _text(model.get("id"))
        if not model_id or not _is_free(model.get("pricing")) or not _text_modalities(model.get("architecture")):
            continue
        name = normalize_space(_text(model.get("name")).replace("(free)", "")) or model_id
        created = _count(model.get("created"))
        try:
            added = datetime.fromtimestamp(created, timezone.utc) if created else None
        except (OverflowError, OSError, ValueError):
            added = None
        # The model catalog supplies when it was added to OpenRouter, not the
        # underlying model's release date. Keep its actual UTC precision.
        published = added.date().isoformat() if added else ""
        published_at = added.isoformat().replace("+00:00", "Z") if added else ""
        signal = "Listed at $0 text pricing; calling it needs an OpenRouter account; rate limits apply, and paid add-ons or fallbacks may charge"
        context = _count(model.get("context_length"))
        top_provider = model.get("top_provider")
        completion = _count(top_provider.get("max_completion_tokens")) if isinstance(top_provider, dict) else 0
        if context:
            signal += "; listed context: %s tokens" % format(context, ",")
        if completion:
            signal += "; top-provider completion ceiling: %s tokens (input and output share the context window)" % format(completion, ",")
        entries.append(
            {
                "title": "%s is free on OpenRouter" % name,
                "link": "https://openrouter.ai/%s" % model_id,
                "published": published,
                "published_at": published_at,
                "summary": strip_tags(_text(model.get("description"))),
                # Listing the models needs no account, but actually calling one does.
                "signal": signal,
                "strength": 0,
            }
        )
    entries.sort(key=lambda entry: entry["published_at"], reverse=True)
    return entries


def dev_articles(data: object) -> List[Dict]:
    """https://developers.forem.com/api"""
    entries = []
    for article in _rows(data):
        title = strip_tags(_text(article.get("title")))
        link = _text(article.get("url"))
        if not title or not link:
            continue
        reactions, comments = _count(article.get("public_reactions_count")), _count(article.get("comments_count"))
        entries.append(
            {
                "title": title,
                "link": link,
                "published": parse_date(_text(article.get("published_timestamp"))) or "",
                "published_at": parse_timestamp(_text(article.get("published_timestamp"))),
                "summary": strip_tags(_text(article.get("description"))),
                "signal": "%s and %s on DEV" % (_plural(reactions, "reaction"), _plural(comments, "comment")),
                "strength": _strength(reactions, 150, 50),
            }
        )
    return entries


PAPER_ID = re.compile(r"^[\w.\-]{1,40}$")


def hugging_face_papers(data: object) -> List[Dict]:
    """https://huggingface.co/api/daily_papers: research papers the community picked that day."""
    entries = []
    for row in _rows(data):
        paper = row.get("paper") if isinstance(row.get("paper"), dict) else {}
        paper_id = _text(paper.get("id"))
        title = normalize_space(strip_tags(_text(paper.get("title")) or _text(row.get("title"))))
        if not title or not PAPER_ID.match(paper_id):
            continue
        upvotes, comments = _count(paper.get("upvotes")), _count(row.get("numComments"))
        # The day it was featured, not the day it was written, because that is when it became news.
        featured = _text(paper.get("submittedOnDailyAt")) or _text(row.get("publishedAt"))
        entries.append(
            {
                "title": title,
                "link": "https://huggingface.co/papers/%s" % paper_id,
                "published": parse_date(featured) or "",
                "published_at": parse_timestamp(featured),
                "summary": strip_tags(_text(paper.get("summary")) or _text(row.get("summary"))),
                "signal": "%s and %s on Hugging Face Papers" % (_plural(upvotes, "upvote"), _plural(comments, "comment")),
                "strength": _strength(upvotes, 100, 30),
            }
        )
    return entries


def hugging_face_mlx_models(data: object) -> List[Dict]:
    """Public Hub catalog leads with explicit MLX tag or library metadata."""
    entries = []
    for model in _rows(data):
        tags = [tag for tag in model.get("tags", []) if isinstance(tag, str)] if isinstance(model.get("tags"), list) else []
        if "mlx" not in tags and model.get("library_name") != "mlx":
            continue
        if model.get("private") is True or model.get("disabled") is True:
            continue
        for entry in hugging_face_models([model]):
            license_tags = {tag.split(":", 1)[1] for tag in tags if tag.startswith("license:")}
            licence = next(iter(license_tags)) if len(license_tags) == 1 else ""
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", licence):
                licence = ""
            # Stable source-specific wording: do not alter the generic Hub
            # adapter's existing title/summary fingerprints.
            entry["summary"] = "Trending MLX catalog model on Hugging Face%s." % (", license %s" % licence if licence else "")
            signal = entry["signal"]
            if len(license_tags) > 1 and "conflicting license tags" not in signal:
                signal += "; conflicting license tags"
            for key, label in (("pipeline_tag", "task tag"), ("library_name", "library tag")):
                value = model.get(key)
                if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", value) and label + ":" not in signal:
                    signal += "; %s: %s" % (label, value)
            gated = model.get("gated")
            if "gated access" not in signal:
                if gated == "manual":
                    signal += "; gated access (manual approval)"
                elif gated == "auto":
                    signal += "; gated access (automatic approval mode)"
                elif gated is True:
                    signal += "; gated access (account and request required)"
            if gated is False and "access gate: explicitly not gated" not in signal:
                signal += "; access gate: explicitly not gated"
            entry["signal"] = signal + "; MLX catalog metadata, not verified compatibility or memory fit"
            entries.append(entry)
    return entries


def github_hermes_release(data: object) -> List[Dict]:
    """Official public latest stable release for NousResearch/hermes-agent."""
    if not isinstance(data, dict):
        raise AdapterError("expected a release object")
    tag = _text(data.get("tag_name"))
    link = _text(data.get("html_url"))
    prefix, separator, link_tag = link.rpartition("/")
    if (data.get("draft") is not False or data.get("prerelease") is not False
            or not re.fullmatch(r"v?\d{1,6}\.\d{1,6}\.\d{1,6}", tag)
            or separator != "/" or link_tag != tag
            or prefix.lower() != "https://github.com/nousresearch/hermes-agent/releases/tag"):
        return []
    # The endpoint supplies an exact UTC publication instant. Do not substitute
    # a commit / creation date, a release name, or a locally assumed timestamp.
    raw = _text(data.get("published_at"))
    published_at = parse_timestamp(raw)
    if not published_at or published_at != raw:
        return []
    summary = normalize_space(URL_IN_TEXT.sub("", strip_tags(_text(data.get("body"))[:10000])))[:600]
    return [{
        "title": "Hermes Agent " + tag,
        # GitHub owner/repo names are case-insensitive; release tags are not.
        "link": "https://github.com/NousResearch/hermes-agent/releases/tag/" + tag,
        "published": published_at[:10],
        "published_at": published_at,
        "summary": summary,
        "signal": "Official stable release",
        "strength": 0,
    }]


ADAPTERS: Dict[str, Callable[[object], List[Dict]]] = {
    "hacker_news": hacker_news,
    "github_repositories": github_repositories,
    "github_hermes_release": github_hermes_release,
    "hugging_face_models": hugging_face_models,
    "hugging_face_mlx_models": hugging_face_mlx_models,
    "hugging_face_papers": hugging_face_papers,
    "openrouter_free_models": openrouter_free_models,
    "dev_articles": dev_articles,
}
