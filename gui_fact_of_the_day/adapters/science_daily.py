from .base import RSSAdapter


class ScienceDailyAdapter(RSSAdapter):

    name = "ScienceDaily"
    base_url = "https://www.sciencedaily.com/rss/"
    feeds = {
        "astronomy": base_url + "space_time/astronomy.xml",
        "biology": base_url + "plants_animals/biology.xml",
        "physics": base_url + "matter_energy/physics.xml",
    }
