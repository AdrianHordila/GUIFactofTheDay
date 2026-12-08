import json
from datetime import datetime
from pathlib import Path

from aggregation import MAX_ITEMS, merge_articles
from console import DOMAINS

INTERVALS = (15, 30, 60)
STATE_FILE = Path(__file__).with_name("config.json")
FIELDS = ("title", "description", "url", "image_url", "published_at",
          "source")


def valid_article(article):
    if not isinstance(article, dict):
        return False
    for field in FIELDS:
        if field not in article:
            return False
        value = article[field]
        if field in ("image_url", "published_at") and value is None:
            continue
        if not isinstance(value, str):
            return False
    return bool(article["title"] and article["url"].startswith(
        ("http://", "https://")))


def load_state(path=STATE_FILE):
    state = {"domain": DOMAINS[0], "interval": INTERVALS[0], "feeds": {}}
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, ValueError):
        return state
    if not isinstance(data, dict):
        return state
    if data.get("domain") in DOMAINS:
        state["domain"] = data["domain"]
    if type(data.get("interval")) is int and data["interval"] in INTERVALS:
        state["interval"] = data["interval"]
    feeds = data.get("feeds")
    if not isinstance(feeds, dict):
        return state
    for domain in DOMAINS:
        feed = feeds.get(domain)
        if not isinstance(feed, dict):
            continue
        articles = feed.get("articles")
        updated_at = feed.get("updated_at")
        if not isinstance(articles, list) or not articles:
            continue
        if not all(valid_article(article) for article in articles):
            continue
        try:
            datetime.fromisoformat(updated_at)
        except (TypeError, ValueError):
            continue
        state["feeds"][domain] = {
            "articles": merge_articles(articles, MAX_ITEMS),
            "updated_at": updated_at,
        }
    return state


def save_state(state, path=STATE_FILE):
    path = Path(path)
    temporary = path.with_suffix(".tmp")
    try:
        with temporary.open("w", encoding="utf-8") as file:
            json.dump(state, file, indent=2)
        temporary.replace(path)
        return True
    except (OSError, ValueError):
        return False


def update_feed(state, result):
    domain = result["domain"]
    previous = state["feeds"].get(domain)
    if not result["articles"] or (result["from_cache"] and previous):
        return False
    articles = list(result["articles"])
    if previous:
        for article in previous["articles"]:
            if article["source"] in result["errors"]:
                articles.append(article)
    state["feeds"][domain] = {
        "articles": merge_articles(articles),
        "updated_at": result["updated_at"],
    }
    return True
