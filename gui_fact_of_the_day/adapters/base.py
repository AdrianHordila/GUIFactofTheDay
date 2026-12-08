import xml.etree.ElementTree as ET
from urllib.request import Request, urlopen

from normalization import normalize_item

REQUEST_TIMEOUT = 5


class RSSAdapter:

    name = "RSS"
    feeds = {}

    def fetch(self, domain):
        if domain not in self.feeds:
            raise ValueError(f"Unsupported domain: {domain}")

        feed_url = self.feeds[domain]
        request = Request(
            feed_url,
            headers={"User-Agent": "FactOfTheDay/1.0 (student RSS reader)"},
        )
        with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            root = ET.fromstring(response.read())

        channel = root.find("channel")
        if channel is None:
            raise ValueError("Invalid RSS feed: missing channel")

        articles = []
        for item in channel.findall("item"):
            article = normalize_item(item, self.name, feed_url)
            if article is not None:
                articles.append(article)

        return articles
