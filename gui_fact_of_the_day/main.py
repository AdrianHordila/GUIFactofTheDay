import xml.etree.ElementTree as ET

from adapters import ADAPTERS

DOMAINS = ("astronomy", "biology", "physics")
PREVIEW_COUNT = 3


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


def main():
    print("Prima parte\n")
    domain = choose_domain()
    successful_sources = 0
    for adapter in ADAPTERS:
        print(f"\n--- {adapter.name} ---")
        try:
            articles = adapter.fetch(domain)
        except (OSError, ET.ParseError, ValueError) as error:
            print(f"Could not fetch articles: {error}")
            continue

        print(f"Articles fetched: {len(articles)}\n")
        if articles:
            successful_sources += 1
            for article in articles[:PREVIEW_COUNT]:
                print_article(article)
        else:
            print("No articles available.")

    print(f"Sources with articles: {successful_sources}/{len(ADAPTERS)}")


if __name__ == "__main__":
    main()
