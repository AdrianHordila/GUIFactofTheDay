from .base import RSSAdapter


class PhysOrgAdapter(RSSAdapter):

    name = "Phys.org"
    feeds = {
        "astronomy": "https://phys.org/rss-feed/space-news/",
        "biology": "https://phys.org/rss-feed/biology-news/",
        "physics": "https://phys.org/rss-feed/physics-news/",
    }
