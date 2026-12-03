import io
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch
from urllib.error import URLError

from adapters import ADAPTERS
from aggregation import FeedAggregator
from main import choose_domain, show_result
from normalization import normalize_date, normalize_item

SAMPLE_RSS = b"""<rss version="2.0"
    xmlns:media="http://search.yahoo.com/mrss/">
    <channel>
        <item>
            <title>Example &amp; discovery</title>
            <description>&lt;p&gt;A sample article.&lt;/p&gt;</description>
            <link>https://example.org/article</link>
            <pubDate>Wed, 02 Dec 2026 10:00:00 +0200</pubDate>
            <media:thumbnail url="https://example.org/image.jpg" />
        </item>
    </channel>
</rss>"""

FIELDS = {
    "title", "description", "url", "image_url", "published_at", "source"
}


class PhaseOneTests(unittest.TestCase):
    def test_adapters(self):
        for adapter in ADAPTERS:
            for domain in ("astronomy", "biology", "physics"):
                with self.subTest(source=adapter.name, domain=domain):
                    with patch("adapters.base.urlopen") as mock_open:
                        mock_open.return_value = io.BytesIO(SAMPLE_RSS)
                        articles = adapter.fetch(domain)
                        request = mock_open.call_args.args[0]
                        self.assertEqual(request.full_url,
                                         adapter.feeds[domain])
                        self.assertEqual(mock_open.call_args.kwargs,
                                         {"timeout": 5})
                    self.assertEqual(len(articles), 1)
                    article = articles[0]
                    self.assertEqual(set(article), FIELDS)
                    self.assertEqual(article["source"], adapter.name)
                    self.assertEqual(article["title"], "Example & discovery")
                    self.assertEqual(
                        article["description"], "A sample article."
                    )
                    self.assertEqual(article["published_at"],
                                     "2026-12-02T08:00:00+00:00")
                    self.assertEqual(article["image_url"],
                                     "https://example.org/image.jpg")

    def test_optional_fields(self):
        item = ET.fromstring(
            "<item><title>Title</title><link>/news</link></item>"
        )
        article = normalize_item(item, "Test", "https://example.org/rss")
        self.assertEqual(article["url"], "https://example.org/news")
        self.assertEqual(article["description"], "")
        self.assertIsNone(article["image_url"])
        self.assertIsNone(article["published_at"])

    def test_invalid_item(self):
        item = ET.fromstring("<item><title>Title</title></item>")
        self.assertIsNone(normalize_item(item, "Test", "https://example.org"))

    def test_dates(self):
        self.assertEqual(normalize_date("2026-12-02T10:00:00Z"),
                         "2026-12-02T10:00:00+00:00")
        self.assertIsNone(normalize_date("unknown"))

    def test_image_in_description(self):
        item = ET.fromstring("""<item><title>Title</title><link>/news</link>
            <description><![CDATA[<img src="/image.jpg"> Text]]></description>
            </item>""")
        article = normalize_item(item, "Test", "https://example.org/rss")
        self.assertEqual(article["image_url"], "https://example.org/image.jpg")
        self.assertEqual(article["description"], "Text")

    def test_invalid_domain(self):
        with self.assertRaises(ValueError):
            ADAPTERS[0].fetch("music")

    def test_invalid_xml(self):
        with patch("adapters.base.urlopen", return_value=io.BytesIO(b"<rss")):
            with self.assertRaises(ET.ParseError):
                ADAPTERS[0].fetch("biology")

    def test_choose_domain(self):
        with patch("builtins.input", side_effect=["music", " Biology "]):
            with patch("sys.stdout", new_callable=io.StringIO):
                self.assertEqual(choose_domain(), "biology")

    def test_console_continues_after_error(self):
        responses = [URLError("offline")]
        responses.extend(io.BytesIO(SAMPLE_RSS) for _ in range(3))
        with patch("adapters.base.urlopen", side_effect=responses):
            result = FeedAggregator().fetch("astronomy")
        with patch("sys.stdout", new_callable=io.StringIO) as output:
            show_result(result)
        self.assertIn("Could not fetch articles", output.getvalue())
        self.assertIn("Sources with articles: 3/4", output.getvalue())
        self.assertIn("arXiv: 1 articles", output.getvalue())


if __name__ == "__main__":
    unittest.main()
