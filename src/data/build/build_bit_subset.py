"""
Build the BIT-only subset of the corpus.

Filters the full EDIT corpus down to bilateral investment treaties, then drops
the BIT treaties that yielded no article at all — 222 of them, whose XML has no
`div[@type='article']` for `build_articles.py` to collect (see README.md).
Every treaty in the output therefore has at least one article, and every
article has a treaty.

Input:  mnt/data/edit-xml-treaties/  (4,064 treaties)
        mnt/data/articles/           (107,057 articles)
Output: mnt/data/bit/treaties/       (3,290 BIT treaties, Hub parquet layout)
        mnt/data/bit/articles/       (45,947 articles, save_to_disk layout)

The output is THE working corpus of the thesis: `load_treaties()` and
`load_articles()` read it. The two output layouts mirror their upstream
sources on purpose, so the loaders stay interchangeable.

Usage:
    python3 -m src.data.build.build_bit_subset            # report only
    python3 -m src.data.build.build_bit_subset --write    # write the subset
"""

import argparse

from ..paths import ARTICLES_DIR, TREATIES_PARQUET
from ..sources import load_all_articles, load_all_treaties

TREATY_TYPE = "BIT"


def build_subset():
    """Return (bit_treaties, bit_articles) as HuggingFace Datasets."""
    treaties = load_all_treaties()
    articles = load_all_articles()

    bit = treaties.filter(lambda row: row["type"] == TREATY_TYPE)
    bit_ids = set(bit["treaty_id"])

    bit_articles = articles.filter(lambda row: row["treaty_id"] in bit_ids)
    with_articles = set(bit_articles["treaty_id"])

    # Drop the BIT treaties that contributed nothing — keeping them would leave
    # rows in `treaties` that no article can ever join to.
    dropped = len(bit_ids) - len(with_articles)
    bit_treaties = bit.filter(lambda row: row["treaty_id"] in with_articles)

    print(f"treaties:  {len(treaties)} total")
    print(f"           {len(bit)} {TREATY_TYPE}")
    print(f"           {len(bit_treaties)} kept ({dropped} dropped: no articles)")
    print(f"articles:  {len(articles)} total -> {len(bit_articles)} {TREATY_TYPE}")

    empty_titles = sum(
        1 for t in bit_articles["article_title"] if t is None or str(t).strip() == ""
    )
    print(
        f"           {len(bit_articles) - empty_titles} with a title, "
        f"{empty_titles} without"
    )
    print(
        f"           {len(bit_articles) / len(bit_treaties):.1f} articles per treaty on average"
    )

    return bit_treaties, bit_articles


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument(
        "--write",
        action="store_true",
        help="write the subset to the mount (otherwise only report the counts)",
    )
    args = parser.parse_args()

    bit_treaties, bit_articles = build_subset()

    if not args.write:
        print("\nnothing written — pass --write to save to the mount")
        return

    TREATIES_PARQUET.parent.mkdir(parents=True, exist_ok=True)
    bit_treaties.to_parquet(str(TREATIES_PARQUET))
    print(f"\nwrote {TREATIES_PARQUET}")

    bit_articles.save_to_disk(str(ARTICLES_DIR))
    print(f"wrote {ARTICLES_DIR}")


if __name__ == "__main__":
    main()
