from .arxiv import ArxivAdapter
from .mit_news import MitNewsAdapter
from .phys_org import PhysOrgAdapter
from .science_daily import ScienceDailyAdapter

ADAPTERS = [
    ScienceDailyAdapter(),
    PhysOrgAdapter(),
    MitNewsAdapter(),
    ArxivAdapter(),
]
