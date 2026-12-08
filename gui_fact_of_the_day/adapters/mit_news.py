from .base import RSSAdapter


class MitNewsAdapter(RSSAdapter):

    name = "MIT News"
    feeds = {
        "astronomy": "https://news.mit.edu/topic/mitspace-rss.xml",
        "biology": "https://news.mit.edu/rss/topic/biology-and-genetics",
        "physics": "https://news.mit.edu/rss/topic/physics",
    }
