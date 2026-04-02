"""
AFI Database Package
PostgreSQL persistence for intelligence documents, entities, and claims
"""

from db.migrations import CREATE_TABLES_SQL, run_migrations
from db.queries import DocQueries, EntityQueries, ClaimQueries

__all__ = [
    "CREATE_TABLES_SQL",
    "run_migrations",
    "DocQueries",
    "EntityQueries",
    "ClaimQueries",
]
