import unittest
from threading import Event, current_thread
from unittest.mock import Mock, patch
from urllib.error import URLError

from aggregation import FeedAggregator, merge_articles
from scheduler import FeedScheduler


def make_article(title, url, date=None):
    return {
        "title": title,
        "description": "Sample description",
        "url": url,
        "image_url": None,
        "published_at": date,
        "source": "Test source",
    }


def make_adapter(name, articles):
    adapter = Mock()
    adapter.name = name
    adapter.fetch.return_value = articles
    return adapter


class AggregationTests(unittest.TestCase):
    def test_duplicates_and_sorting(self):
        old = make_article("Discovery", "https://a.org/1",
                           "2026-01-01T10:00:00+00:00")
        new = make_article("DISCOVERY", "https://b.org/2",
                           "2026-01-03T10:00:00+00:00")
        same_url = make_article("Other title", "https://b.org/2#part",
                                "2026-01-02T10:00:00+00:00")
        other = make_article("Independent", "https://c.org/3",
                             "2026-01-02T10:00:00+00:00")
        undated = make_article("No date", "https://d.org/4")
        result = merge_articles([old, undated, same_url, other, new])
        self.assertEqual(result, [new, other, undated])

    def test_limit(self):
        articles = [make_article(str(i), f"https://a.org/{i}")
                    for i in range(25)]
        self.assertEqual(len(merge_articles(articles + articles)), 20)
        self.assertEqual(merge_articles(articles, 2), articles[:2])

    def test_merge_sources(self):
        first = make_article("First", "https://a.org/1")
        second = make_article("Second", "https://b.org/2")
        a = make_adapter("A", [first])
        b = make_adapter("B", [first, second])
        result = FeedAggregator([a, b]).fetch("astronomy")
        self.assertEqual(result["articles"], [first, second])
        self.assertEqual(result["source_counts"], {"A": 1, "B": 2})
        self.assertFalse(result["from_cache"])
        a.fetch.assert_called_once_with("astronomy")
        b.fetch.assert_called_once_with("astronomy")

    def test_cache_hit_and_expiry(self):
        adapter = make_adapter("A", [])
        aggregator = FeedAggregator([adapter], cache_seconds=60)
        with patch("aggregation.time.monotonic") as clock:
            clock.return_value = 100
            self.assertFalse(aggregator.fetch("physics")["from_cache"])
            clock.return_value = 159
            self.assertTrue(aggregator.fetch("physics")["from_cache"])
            adapter.fetch.assert_called_once_with("physics")
            clock.return_value = 160
            self.assertFalse(aggregator.fetch("physics")["from_cache"])
        self.assertEqual(adapter.fetch.call_count, 2)

    def test_cache_separate_domains(self):
        adapter = make_adapter("A", [])
        aggregator = FeedAggregator([adapter])
        aggregator.fetch("biology")
        aggregator.fetch("astronomy")
        self.assertTrue(aggregator.fetch("biology")["from_cache"])
        self.assertEqual(adapter.fetch.call_count, 2)

    def test_cache_copy(self):
        article = make_article("Original", "https://a.org/1")
        aggregator = FeedAggregator([make_adapter("A", [article])])
        result = aggregator.fetch("biology")
        result["articles"][0]["title"] = "Changed"
        self.assertEqual(aggregator.fetch("biology")["articles"][0]["title"],
                         "Original")

    def test_source_error(self):
        bad = make_adapter("Bad", [])
        bad.fetch.side_effect = URLError("offline")
        good = make_adapter("Good", [make_article("A", "https://a.org")])
        result = FeedAggregator([bad, good]).fetch("biology")
        self.assertIn("Bad", result["errors"])
        self.assertEqual(len(result["articles"]), 1)

    def test_invalid_settings(self):
        with self.assertRaises(ValueError):
            FeedAggregator(cache_seconds=-1)
        with self.assertRaises(ValueError):
            FeedAggregator(max_items=0)


class SchedulerTests(unittest.TestCase):
    def test_periodic_updates(self):
        aggregator = Mock()
        updates = []
        ready = Event()

        def on_result(result):
            updates.append(current_thread())
            if len(updates) == 2:
                ready.set()
                scheduler.stop()

        scheduler = FeedScheduler(aggregator, "astronomy", on_result, 0.01)
        scheduler.start()
        try:
            self.assertTrue(ready.wait(2))
        finally:
            scheduler.stop()
            scheduler.thread.join(2)
        self.assertFalse(scheduler.thread.is_alive())
        self.assertEqual(len(updates), 2)
        self.assertTrue(all(thread is not current_thread()
                            for thread in updates))
        self.assertEqual(aggregator.fetch.call_count, 2)

    def test_start_does_not_block(self):
        started = Event()
        release = Event()
        aggregator = Mock()
        callback = Mock()

        def slow_fetch(domain):
            started.set()
            release.wait(2)
            return {}

        aggregator.fetch.side_effect = slow_fetch
        scheduler = FeedScheduler(aggregator, "physics", callback)
        scheduler.start()
        try:
            self.assertTrue(started.wait(1))
            worker = scheduler.thread
            scheduler.start()
            self.assertIs(scheduler.thread, worker)
            self.assertFalse(release.is_set())
            scheduler.stop()
        finally:
            scheduler.stop()
            release.set()
            scheduler.thread.join(2)
        self.assertFalse(scheduler.thread.is_alive())
        callback.assert_not_called()

    def test_invalid_interval(self):
        with self.assertRaises(ValueError):
            FeedScheduler(Mock(), "physics", Mock(), 0)


if __name__ == "__main__":
    unittest.main()
