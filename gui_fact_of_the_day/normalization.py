"""Convert RSS items into dictionaries with a common structure."""

import html
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin, urlsplit

MEDIA = "{http://search.yahoo.com/mrss/}"
DC = "{http://purl.org/dc/elements/1.1/}"


def clean_text(value):
    """Return value as plain text without HTML tags or extra whitespace."""
    value = html.unescape(value or "")
    value = re.sub(r"<[^>]+>", " ", value)
    return " ".join(value.split())


def normalize_date(value):
    """Return the RSS date as an ISO 8601 UTC string, or None if invalid."""
    if not value:
        return None

    try:
        date = parsedate_to_datetime(value)
    except (ValueError, TypeError, OverflowError):
        try:
            date = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None

    if date.tzinfo is None:
        date = date.replace(tzinfo=timezone.utc)
    return date.astimezone(timezone.utc).isoformat()


def normalize_url(value, base_url):
    """Return an absolute HTTP(S) URL, or None for a missing/invalid URL."""
    if not value or not value.strip():
        return None

    try:
        url = urljoin(base_url, value.strip())
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme in ("http", "https") and parts.netloc:
        return url
    return None


def get_image_url(item, base_url):
    """Return the first image URL in an RSS item, or None if unavailable."""
    for tag in (MEDIA + "thumbnail", MEDIA + "content", "enclosure"):
        for element in item.iter(tag):
            media_type = element.get("type", "")
            is_image = media_type.startswith("image/")
            if tag == MEDIA + "thumbnail":
                is_image = True
            elif tag == MEDIA + "content":
                is_image = is_image or element.get("medium") == "image"
            if is_image:
                url = normalize_url(element.get("url"), base_url)
                if url:
                    return url

    description = html.unescape(item.findtext("description") or "")
    match = re.search(
        r'<img\b[^>]*\bsrc\s*=\s*["\']([^"\']+)["\']',
        description,
        re.IGNORECASE,
    )
    if match:
        return normalize_url(match.group(1), base_url)
    return None


def normalize_item(item, source, base_url):
    """Return a six-field dictionary from an RSS XML item.

    item is an XML element, source is the provider name and base_url is
    the feed address. Return None if the title or article URL is missing.
    """
    title = clean_text(item.findtext("title"))
    url = normalize_url(item.findtext("link"), base_url)
    if not title or not url:
        return None

    date = item.findtext("pubDate") or item.findtext(DC + "date")
    description = item.findtext("description")
    if not description:
        description = item.findtext(MEDIA + "description")

    return {
        "title": title,
        "description": clean_text(description),
        "url": url,
        "image_url": get_image_url(item, base_url),
        "published_at": normalize_date(date),
        "source": source,
    }
