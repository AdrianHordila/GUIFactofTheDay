import argparse
from datetime import datetime

from aggregation import CACHE_SECONDS, FeedAggregator
from scheduler import DEFAULT_INTERVAL, FeedScheduler

DOMAINS = ("astronomy", "biology", "physics")
PREVIEW_COUNT = 5


def choose_domain():
    print("Available domains: " + ", ".join(DOMAINS))
    while True:
        domain = input("Choose a domain: ").strip().lower()
        if domain in DOMAINS:
            return domain
        print("Invalid domain. Try again.")


def print_article(article):
    for field, value in article.items():
        print(f"{field}: {value if value is not None else 'N/A'}")
    print()


def show_result(result):
    now = datetime.now().strftime("%H:%M:%S")
    mode = "cache" if result["from_cache"] else "network"
    print(f"\n{result['domain']} | {now} | {mode}")
    for source, count in result["source_counts"].items():
        print(f"{source}: {count} articles")
    for source, error in result["errors"].items():
        print(f"{source}: Could not fetch articles: {error}")

    counts = result["source_counts"]
    successful = sum(count > 0 for count in counts.values())
    total = len(counts) + len(result["errors"])
    print(f"Sources with articles: {successful}/{total}")
    articles = result["articles"]
    print(f"Unique articles after limit: {len(articles)}\n")
    for article in articles[:PREVIEW_COUNT]:
        print_article(article)
    print("Waiting for the next update. Press Enter to stop.")


def read_arguments():
    parser = argparse.ArgumentParser(description="Science feed reader")
    parser.add_argument("--interval-seconds", type=int,
                        default=DEFAULT_INTERVAL)
    parser.add_argument("--cache-seconds", type=int, default=CACHE_SECONDS)
    args = parser.parse_args()
    if args.interval_seconds <= 0 or args.cache_seconds < 0:
        parser.error("Interval must be positive and cache cannot be negative")
    return args


def main():
    args = read_arguments()
    print("GUI Fact of The Day - final\n")
    domain = choose_domain()
    aggregator = FeedAggregator(cache_seconds=args.cache_seconds)
    scheduler = FeedScheduler(aggregator, domain, show_result,
                              args.interval_seconds)
    print(f"Update interval: {args.interval_seconds} seconds")
    print(f"Cache duration: {args.cache_seconds} seconds")
    print("Fetching in background. Press Enter to stop.")
    scheduler.start()
    try:
        input()
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        scheduler.stop()
    print("Scheduler stopped.")


if __name__ == "__main__":
    main()
