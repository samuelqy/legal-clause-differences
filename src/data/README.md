# src/data

Data access for the thesis codebase. Everything lives under `mnt/data/` at
the repository root (exception: the small NLS dataset, which sits next to the
extraction code, see below). Set `THESIS_MNT` to use another location:

```
MNT_ROOT  = Path(os.getenv("THESIS_MNT", "<repo>/mnt"))
DATA_ROOT = MNT_ROOT / "data"
```

The two upstream sources (`all_treaties`, `all_articles`) are not shipped in
this repository; `verify` reports them as `SKIP`. See `mnt/README.md`.

## The corpus is BIT-only

**The thesis analyses bilateral investment treaties and nothing else.**
`treaties` / `articles` — the default names, what `load_treaties()` and
`load_articles()` return — ARE the BIT sets. The full multi-type corpus is
still on the mount as `all_treaties` / `all_articles`, but it exists only as
the upstream input to the subset and as the source of the funnel counts
reported in the thesis. Do not analyse it.

The funnel: 4,064 treaties → 3,512 with `type == "BIT"` → 3,290 kept (222
BITs dropped because their XML yields no article, which would leave treaty
rows no article can join to). Articles follow: 107,057 → 45,947.

## What data we have

Verified on disk 2026-08-15 (`python3 -m src.data.verify`, all sources OK):

| name | path under `mnt/data/` | size | loader |
|---|---|---|---|
| `treaties` | `bit/treaties/` | 3,290 rows | `load_treaties()` |
| `articles` | `bit/articles/` | 45,947 rows | `load_articles()` |
| `all_treaties` *(upstream)* | `edit-xml-treaties/` | 4,064 rows | `load_all_treaties()` |
| `all_articles` *(upstream)* | `articles/` | 107,057 rows | `load_all_articles()` |
| `title2level` | `title2level_12.json` | 2,514 keys | `load_title2level()` |
| `keywords2level` | `keywords2level_1234.json` | 702 keys | `load_keywords2level()` |
| `all_levels` | `all_levels.json` | 9 top-level keys | `load_all_levels()` |

NLS sources (verified 2026-08-15, repo-local under
`src/extraction/data/labeled/`, ~500KB of hand-annotated ground truth kept
with the frozen IV-paper pipeline rather than on the mount):

| name | file | size | loader |
|---|---|---|---|
| `nls_clauses` | `nls_merged_132.json` | 132 rows | `load_nls_clauses()` |
| `nls_fewshot` | `nls_fewshot_15.json` | 15 rows | `load_nls_fewshot()` |
| `nls_test` | `nls_test_117.json` | 117 rows | `load_nls_test()` |

Two on-disk layouts, **not interchangeable**: `bit/articles/` and `articles/`
are `save_to_disk` output (`load_from_disk`); `bit/treaties/` and
`edit-xml-treaties/` are bare parquet shards (`load_dataset(dir)["train"]`).

## Fields

**`treaties`** — one row per treaty (`all_treaties` has the same columns):

| column | notes |
|---|---|
| `filename` | `<uuid>.xml`, unique |
| `treaty_id` | UUID, unique, = filename stem |
| `name` | `France - Malta BIT (1976)` — year in parentheses |
| `code` | `T1976-8`, unique |
| `date_signed` | ISO date; 113 empty (146 in `all_treaties`); years 1948–2025 |
| `date_into_force` | ISO date; 690 empty (1,004 in `all_treaties`) |
| `xml_content` | full document, mean ~47k chars |
| `type` | always `BIT` (`all_treaties`: `BIT` 3,512 · `Other` 331 · `FTA` 221) |

**`articles`** — one row per article (`all_articles` has the same columns):

| column | notes |
|---|---|
| `filename` | joins `treaties.filename` |
| `treaty_id` | joins `treaties.treaty_id`; 3,290 distinct (3,818 in `all_articles`) |
| `article_num` | string; 72 empty across the full corpus |
| `article_title` | 7,518 empty (14,854 in `all_articles`) |
| `article_text` | mean 1,135 chars, median 805, max 50,937 (full corpus) |

**`title2level`** — lowercased article title → `[[L1, L2], ...]`. 2,514 keys,
129 with more than one pair; 36,902 BIT articles match (50,686 across the
full corpus).

**`keywords2level`** — keyword → `[[L1, L2, L3, L4], ...]`. 702 keys, 35 with
more than one path. L3/L4 may be the empty string = no label at that level.

**`all_levels`** — union tree `L1 → L2 → L3 → [L4]`. 9 L1, 85 L2, 146 L3 paths
(144 unique), 301 L4 paths (286 unique). L2 = 73 from titles ∪ 60 from
keywords, 48 shared. L3/L4 come from keywords only. NLS is the L4 leaf
`Non-Protection Provisions > Public Policy > Non-Derogation Obligations > Not
Lowering standards`.

## Functions

```python
from src.data import (
    load_treaties,        # HF Dataset, 3,290 BIT treaties      <- the corpus
    load_articles,        # HF Dataset, 45,947 BIT articles      <- the corpus
    load_all_treaties,    # HF Dataset, 4,064 raw XML treaties   (upstream only)
    load_all_articles,    # HF Dataset, 107,057 parsed articles  (upstream only)
    load_title2level,     # dict: title -> [[L1, L2], ...]
    load_keywords2level,  # dict: keyword -> [[L1, L2, L3, L4], ...]
    load_all_levels,      # dict: L1 -> L2 -> L3 -> [L4, ...]
    load_nls_clauses,     # list of 132 dicts: NLS clauses + scope/bindingness labels
    load_nls_fewshot,     # list of 15 dicts: few-shot pool (5 per bindingness class)
    load_nls_test,        # list of 117 dicts: evaluation split
    SOURCES,              # name -> DataSource(path, kind, loader, expected_len, schema)
    verify,               # shape check over all sources
)

articles = load_articles()
results = verify()  # [{name, ok, actual_len, expected_len, notes}, ...]
```

Loaders return native shapes (HF `Dataset`, plain `dict`) — no wrapper type.
`datasets` is imported lazily, only where needed.

Scripts, run manually and rarely:

```bash
python3 -m src.data.verify                      # check every source; exit 1 on mismatch
python3 -m src.data.build.build_articles        # all_treaties -> all_articles (OVERWRITES)
python3 -m src.data.build.build_bit_subset      # all_* -> treaties/articles; --write to save
```

Both build scripts need the upstream corpus under `mnt/data/edit-xml-treaties/`
and `mnt/data/articles/`, which is not shipped here.

`build_articles.py` defines the corpus unit: `div[@type='article']` under
`<body>`, text from `<p>` descendants, empty articles dropped — change it and
every count above changes. `build_keywords_dataset.py` reads the EDIT category spreadsheet under
`mnt/data/raw/`.
