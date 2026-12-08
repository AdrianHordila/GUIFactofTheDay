import time
import xml.etree.ElementTree as ET
from copy import deepcopy
from datetime import datetime, timezone
from http.client import HTTPException
from threading import Lock
from urllib.parse import urldefrag

from adapters import ADAPTERS

MAX_ITEMS = 20
CACHE_SECONDS = 60


def merge_articles(articles, limit=MAX_ITEMS):
    ordered = sorted(
        articles,
        key=lambda article: article["published_at"] or "",
        reverse=True,
    )
    urls = set()
    titles = set()
    result = []

    for article in ordered:
        url = urldefrag(article["url"])[0].rstrip("/")
        title = " ".join(article["title"].casefold().split())
        if url in urls or title in titles:
            continue
        urls.add(url)
        titles.add(title)
        result.append(article)

    return result[:limit]


class FeedAggregator:

    def __init__(self, adapters=None, cache_seconds=CACHE_SECONDS,
                 max_items=MAX_ITEMS):
        if cache_seconds < 0 or max_items < 1:
            raise ValueError("Invalid cache duration or item limit")
        self.adapters = ADAPTERS if adapters is None else adapters
        self.cache_seconds = cache_seconds
        self.max_items = max_items
        self.cache = {}
        self.lock = Lock()

    def fetch(self, domain, force=False):
        with self.lock:
            if not force and domain in self.cache:
                saved_at, saved_result = self.cache[domain]
                if time.monotonic() - saved_at < self.cache_seconds:
                    result = deepcopy(saved_result)
                    result["from_cache"] = True
                    return result

            articles = []
            source_counts = {}
            errors = {}
            for adapter in self.adapters:
                try:
                    items = adapter.fetch(domain)
                except (OSError, HTTPException, ET.ParseError,
                        ValueError) as error:
                    errors[adapter.name] = str(error)
                    continue
                source_counts[adapter.name] = len(items)
                articles.extend(items)

            result = {
                "domain": domain,
                "articles": merge_articles(articles, self.max_items),
                "source_counts": source_counts,
                "errors": errors,
                "from_cache": False,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
            self.cache[domain] = (time.monotonic(), deepcopy(result))
            return result
