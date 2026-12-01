"""
Core registry of data sources for the thesis codebase.

Each source is described by a DataSource record (path, loader, expected
shape) and loader functions return native Python/HuggingFace shapes rather
than a custom wrapper type, so callers can use them directly with pandas,
datasets, etc.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .paths import (
    TREATIES_DIR,
    ARTICLES_DIR,
    ALL_TREATIES_DIR,
    ALL_ARTICLES_DIR,
    TITLE2LEVEL_PATH,
    KEYWORDS2LEVEL_PATH,
    ALL_LEVELS_PATH,
    NLS_MERGED_PATH,
    NLS_FEWSHOT_PATH,
    NLS_TEST_PATH,
)

TREATY_COLUMNS = (
    "filename",
    "treaty_id",
    "name",
    "code",
    "date_signed",
    "date_into_force",
    "xml_content",
    "type",
)
ARTICLE_COLUMNS = ("filename", "treaty_id", "article_num", "article_title", "article_text")
NLS_COLUMNS = (
    "document_name",
    "article_num",
    "article_link",
    "article_text",
    "scope",
    "bindingness",
)


@dataclass(frozen=True)
class DataSource:
    name: str
    path: Path
    kind: str  # "records" | "mapping"
    loader: Callable
    expected_len: int
    schema: tuple = field(default_factory=tuple)  # column names for "records"; empty for "mapping"
    description: str = ""


def load_treaties():
    """Load the working treaty corpus (BIT only) as a HuggingFace Dataset.

    `type == "BIT"`, restricted to treaties that actually yielded articles.
    Hub layout — a bare parquet shard with no `state.json` — so it goes
    through `load_dataset`, unlike the article sets below.

    Each row carries the full `xml_content` (~47k chars on average); pass
    `columns=` to a parquet reader instead if you only need the metadata.
    """
    import datasets  # lazy import: only needed for this loader

    return datasets.load_dataset(str(TREATIES_DIR))["train"]


def load_articles():
    """Load the working article corpus (BIT only) as a HuggingFace Dataset.

    Every row joins to a row of `load_treaties()` on `treaty_id`, and vice
    versa — no orphans on either side. `save_to_disk` layout, so
    `load_from_disk`.
    """
    import datasets  # lazy import: only needed for this loader

    return datasets.load_from_disk(str(ARTICLES_DIR))


def load_all_treaties():
    """Load the full multi-type treaty corpus (BIT + FTA + Other).

    Upstream input to the BIT subset; use only for funnel counts, never for
    analysis. Hub layout, so `load_dataset`.
    """
    import datasets  # lazy import: only needed for this loader

    return datasets.load_dataset(str(ALL_TREATIES_DIR))["train"]


def load_all_articles():
    """Load the articles of the full multi-type corpus.

    Upstream input to the BIT subset; use only for funnel counts, never for
    analysis. `save_to_disk` layout, so `load_from_disk`.
    """
    import datasets  # lazy import: only needed for this loader

    return datasets.load_from_disk(str(ALL_ARTICLES_DIR))


def _load_nls(path: Path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_nls_clauses():
    """Load all 132 hand-annotated NLS clauses as a list of dicts.

    One dict per clause with NLS_COLUMNS keys. `scope` is a comma-joined
    string of domains (e.g. "labour, environmental"); `bindingness` is one of
    mandatory / hortatory / aspirational. Drawn from the full EDIT corpus
    before the BIT restriction, so some source treaties are FTAs — do not
    pool with the BIT corpus.
    """
    return _load_nls(NLS_MERGED_PATH)


def load_nls_fewshot():
    """Load the 15-clause few-shot pool (5 per bindingness class)."""
    return _load_nls(NLS_FEWSHOT_PATH)


def load_nls_test():
    """Load the 117-clause evaluation split (disjoint from the few-shot pool)."""
    return _load_nls(NLS_TEST_PATH)


def load_title2level():
    """Load the article-title -> [L1, L2] mapping as a plain dict."""
    with open(TITLE2LEVEL_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_keywords2level():
    """Load the keyword -> [L1, L2, L3, L4] mapping as a plain dict."""
    with open(KEYWORDS2LEVEL_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_all_levels():
    """Load the full label hierarchy tree (L1 -> L2 -> L3 -> L4) as a plain dict."""
    with open(ALL_LEVELS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


SOURCES: dict[str, DataSource] = {
    "treaties": DataSource(
        name="treaties",
        path=TREATIES_DIR,
        kind="records",
        loader=load_treaties,
        expected_len=3290,
        schema=TREATY_COLUMNS,
        description="THE working treaty corpus: BITs with at least one article "
        "(type == 'BIT', 222 article-less BITs excluded). Built by "
        "`build/build_bit_subset.py` from `all_treaties`.",
    ),
    "articles": DataSource(
        name="articles",
        path=ARTICLES_DIR,
        kind="records",
        loader=load_articles,
        expected_len=45947,
        schema=ARTICLE_COLUMNS,
        description="THE working article corpus: articles of the BIT treaties; joins "
        "`treaties` on treaty_id with no orphans on either side.",
    ),
    "all_treaties": DataSource(
        name="all_treaties",
        path=ALL_TREATIES_DIR,
        kind="records",
        loader=load_all_treaties,
        expected_len=4064,
        schema=TREATY_COLUMNS,
        description="Full multi-type corpus (BIT + FTA + Other) of raw EDIT treaty XML. "
        "Upstream input to `treaties`; funnel counts only, not analysed.",
    ),
    "all_articles": DataSource(
        name="all_articles",
        path=ALL_ARTICLES_DIR,
        kind="records",
        loader=load_all_articles,
        expected_len=107057,
        schema=ARTICLE_COLUMNS,
        description="Articles of the full multi-type corpus. Upstream input to "
        "`articles`; funnel counts only, not analysed.",
    ),
    "nls_clauses": DataSource(
        name="nls_clauses",
        path=NLS_MERGED_PATH,
        kind="records",
        loader=load_nls_clauses,
        expected_len=132,
        schema=NLS_COLUMNS,
        description="All 132 hand-annotated NLS clauses (IV paper ground truth); "
        "union of the few-shot and test splits. Repo-local under src/extraction.",
    ),
    "nls_fewshot": DataSource(
        name="nls_fewshot",
        path=NLS_FEWSHOT_PATH,
        kind="records",
        loader=load_nls_fewshot,
        expected_len=15,
        schema=NLS_COLUMNS,
        description="15-clause few-shot pool (5 per bindingness class).",
    ),
    "nls_test": DataSource(
        name="nls_test",
        path=NLS_TEST_PATH,
        kind="records",
        loader=load_nls_test,
        expected_len=117,
        schema=NLS_COLUMNS,
        description="117-clause NLS evaluation split, disjoint from the few-shot pool.",
    ),
    "title2level": DataSource(
        name="title2level",
        path=TITLE2LEVEL_PATH,
        kind="mapping",
        loader=load_title2level,
        expected_len=2514,
        schema=(),
        description="Lowercased article title -> list of [L1, L2] pairs.",
    ),
    "keywords2level": DataSource(
        name="keywords2level",
        path=KEYWORDS2LEVEL_PATH,
        kind="mapping",
        loader=load_keywords2level,
        expected_len=702,
        schema=(),
        description="Keyword phrase -> list of [L1, L2, L3, L4] paths.",
    ),
    "all_levels": DataSource(
        name="all_levels",
        path=ALL_LEVELS_PATH,
        kind="mapping",
        loader=load_all_levels,
        expected_len=9,
        schema=(),
        description="Full label-hierarchy tree, L1 -> L2 -> L3 -> L4 (leaves are lists of strings).",
    ),
}
