"""
Single path-resolution point for the data-access package.

All other modules import path constants from here rather than hardcoding
paths, so the on-disk root can be relocated by setting the THESIS_MNT
environment variable.
"""

import os
from pathlib import Path

# Default: the `mnt/` folder at the repository root.
REPO_ROOT = Path(__file__).resolve().parents[2]
MNT_ROOT = Path(os.path.expanduser(os.getenv("THESIS_MNT", str(REPO_ROOT / "mnt"))))
DATA_ROOT = MNT_ROOT / "data"

TITLE2LEVEL_PATH = DATA_ROOT / "title2level_12.json"
KEYWORDS2LEVEL_PATH = DATA_ROOT / "keywords2level_1234.json"
ALL_LEVELS_PATH = DATA_ROOT / "all_levels.json"

# THE WORKING CORPUS. The thesis analyses BITs only, so these are the default
# treaty/article paths and everything downstream should point here. Derived by
# `build/build_bit_subset.py`. Two on-disk layouts: treaties as a Hub parquet
# shard, articles as `save_to_disk` output.
BIT_DIR = DATA_ROOT / "bit"
TREATIES_DIR = BIT_DIR / "treaties"
TREATIES_PARQUET = TREATIES_DIR / "train-00000-of-00001.parquet"
ARTICLES_DIR = BIT_DIR / "articles"

# Full multi-type corpus (BIT + FTA + Other). Upstream input to the BIT subset
# and the source of the funnel counts reported in the thesis — not analysed
# directly.
ALL_TREATIES_DIR = DATA_ROOT / "edit-xml-treaties"
ALL_TREATIES_PARQUET = ALL_TREATIES_DIR / "train-00000-of-00001.parquet"
ALL_ARTICLES_DIR = DATA_ROOT / "articles"

# NLS dataset (IV paper, Ch 5). Repo-local, not on the mount: ~500KB of
# hand-annotated ground truth that lives with the frozen extraction pipeline.
NLS_LABELED_DIR = Path(__file__).resolve().parent.parent / "extraction" / "data" / "labeled"
NLS_MERGED_PATH = NLS_LABELED_DIR / "nls_merged_132.json"
NLS_FEWSHOT_PATH = NLS_LABELED_DIR / "nls_fewshot_15.json"
NLS_TEST_PATH = NLS_LABELED_DIR / "nls_test_117.json"
