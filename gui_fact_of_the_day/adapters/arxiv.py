from .base import RSSAdapter


class ArxivAdapter(RSSAdapter):

    name = "arXiv"
    feeds = {
        "astronomy": "https://rss.arxiv.org/rss/astro-ph",
        "biology": "https://rss.arxiv.org/rss/q-bio",
        "physics": "https://rss.arxiv.org/rss/physics",
    }
