"""
Data-access package: single source of truth for locating and loading the
thesis's datasets on the R2 mount (see README.md in this folder).
"""

from .paths import MNT_ROOT, DATA_ROOT
from .sources import (
    SOURCES,
    DataSource,
    load_treaties,
    load_articles,
    load_all_treaties,
    load_all_articles,
    load_title2level,
    load_keywords2level,
    load_all_levels,
    load_nls_clauses,
    load_nls_fewshot,
    load_nls_test,
)
from .verify import verify

__all__ = [
    "MNT_ROOT",
    "DATA_ROOT",
    "SOURCES",
    "DataSource",
    "load_treaties",
    "load_articles",
    "load_all_treaties",
    "load_all_articles",
    "load_title2level",
    "load_keywords2level",
    "load_all_levels",
    "load_nls_clauses",
    "load_nls_fewshot",
    "load_nls_test",
    "verify",
]
