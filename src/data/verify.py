"""
Verify that registered data sources are present on disk and match their
expected shape (row/entry count, and for record-style sources, schema).

Run directly (``python3 -m src.data.verify``) to print a table and exit 1 if any
source fails.
"""

import sys

from .sources import SOURCES, DataSource

# Extra expected values checked only for the working (BIT) "articles" source.
# The corpus's defining invariant is that its two halves cover exactly the same
# treaties, so distinct treaty_id must equal len(treaties).
ARTICLES_EXPECTED_EMPTY_TITLES = 7518
ARTICLES_EXPECTED_DISTINCT_TREATY_IDS = 3290

# Same two checks for the full upstream corpus.
ALL_ARTICLES_EXPECTED_EMPTY_TITLES = 14854
ALL_ARTICLES_EXPECTED_DISTINCT_TREATY_IDS = 3818

# The full multi-type corpus is the input to the BIT subset build only. It is
# not distributed with this repository, so its absence is not a failure.
UPSTREAM_ONLY = ("all_treaties", "all_articles")


def _verify_one(source: DataSource) -> dict:
    notes = []
    ok = True

    if not source.path.exists() and source.name in UPSTREAM_ONLY:
        return {
            "name": source.name,
            "ok": True,
            "skipped": True,
            "actual_len": None,
            "expected_len": source.expected_len,
            "notes": "upstream corpus, not shipped in this repository (see mnt/README.md)",
        }

    if not source.path.exists():
        return {
            "name": source.name,
            "ok": False,
            "actual_len": None,
            "expected_len": source.expected_len,
            "notes": f"path does not exist: {source.path}",
        }

    try:
        obj = source.loader()
    except Exception as exc:  # noqa: BLE001 - surface any loader failure as a FAIL row
        return {
            "name": source.name,
            "ok": False,
            "actual_len": None,
            "expected_len": source.expected_len,
            "notes": f"loader raised {type(exc).__name__}: {exc}",
        }

    actual_len = len(obj)
    if actual_len != source.expected_len:
        ok = False
        notes.append(f"len {actual_len} != expected {source.expected_len}")

    if source.kind == "records" and source.schema:
        actual_cols = tuple(obj.column_names) if hasattr(obj, "column_names") else tuple(obj[0].keys())
        if tuple(actual_cols) != tuple(source.schema):
            ok = False
            notes.append(f"schema {actual_cols} != expected {source.schema}")

    if source.name in ("articles", "all_articles"):
        expected_empty, expected_distinct = (
            (ARTICLES_EXPECTED_EMPTY_TITLES, ARTICLES_EXPECTED_DISTINCT_TREATY_IDS)
            if source.name == "articles"
            else (ALL_ARTICLES_EXPECTED_EMPTY_TITLES, ALL_ARTICLES_EXPECTED_DISTINCT_TREATY_IDS)
        )
        empty_titles = sum(
            1 for t in obj["article_title"] if t is None or str(t).strip() == ""
        )
        distinct_treaty_ids = len(set(obj["treaty_id"]))

        if empty_titles != expected_empty:
            ok = False
        notes.append(f"empty/whitespace titles: {empty_titles} (expected {expected_empty})")

        if distinct_treaty_ids != expected_distinct:
            ok = False
        notes.append(
            f"distinct treaty_id: {distinct_treaty_ids} (expected {expected_distinct})"
        )

    if source.name == "treaties":
        non_bit = sum(1 for t in obj["type"] if t != "BIT")
        if non_bit:
            ok = False
        notes.append(f"non-BIT rows: {non_bit} (expected 0)")

    return {
        "name": source.name,
        "ok": ok,
        "actual_len": actual_len,
        "expected_len": source.expected_len,
        "notes": "; ".join(notes) if notes else "",
    }


def verify(sources=None) -> list:
    """Verify each DataSource in `sources` (default: all of SOURCES). Returns a list of result dicts."""
    if sources is None:
        sources = SOURCES.values()
    return [_verify_one(s) for s in sources]


def _print_table(results: list) -> None:
    name_w = max(len(r["name"]) for r in results) + 2
    len_w = 10
    header = f"{'NAME':<{name_w}}{'STATUS':<8}{'ACTUAL':<{len_w}}{'EXPECTED':<{len_w}}NOTES"
    print(header)
    print("-" * len(header))
    for r in results:
        status = "SKIP" if r.get("skipped") else ("OK" if r["ok"] else "FAIL")
        actual = str(r["actual_len"]) if r["actual_len"] is not None else "-"
        expected = str(r["expected_len"])
        print(f"{r['name']:<{name_w}}{status:<8}{actual:<{len_w}}{expected:<{len_w}}{r['notes']}")


if __name__ == "__main__":
    results = verify()
    _print_table(results)
    sys.exit(0 if all(r["ok"] for r in results) else 1)
