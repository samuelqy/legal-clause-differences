"""
Build articles dataset from EDIT XML treaties.

This script:
1. Loads treaties from the local edit-xml-treaties dataset on the mount
2. Parses each XML to extract articles with num, title, and text
3. Saves all articles as a single HuggingFace Dataset to the mount's
   articles/ directory

Rebuilding OVERWRITES the canonical articles dataset (107,057 rows) on the
mount — run only deliberately.

Usage:
    python3 -m data.build.build_articles
"""

import xml.etree.ElementTree as ET
from html import unescape
from typing import List
from datasets import load_dataset, Dataset
from tqdm import tqdm

from ..paths import ALL_ARTICLES_DIR, ALL_TREATIES_DIR

# Full multi-type corpus. The BIT working corpus is derived from this output by
# `build_bit_subset.py`; this script never writes the BIT sets directly.
TREATIES_PATH = ALL_TREATIES_DIR
OUTPUT_PATH = ALL_ARTICLES_DIR


def extract_articles_from_xml(xml_content: str) -> List[dict]:
    """Extract articles with num, title, and text from XML content."""
    xml_text = xml_content.replace("&nbsp;", " ")

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []

    articles = []
    for div in root.findall(".//body//div[@type='article']"):
        num = div.get('num', '')
        title = div.get('title', '')

        # Extract text from <p> elements
        lines = []
        for p in div.iter("p"):
            txt = unescape("".join(p.itertext())).strip()
            if txt:
                lines.append(txt)
        text = "\n".join(lines)

        # Skip empty articles
        if not text.strip():
            continue

        articles.append({
            'num': num,
            'title': title,
            'text': text
        })

    return articles


def build_dataset() -> Dataset:
    """Build dataset of all articles from XML treaties."""

    # Load treaties
    print(f"Loading treaties from {TREATIES_PATH}...")
    treaties = load_dataset(str(TREATIES_PATH))['train']
    print(f"Loaded {len(treaties)} treaties")

    # Process all treaties
    rows = []

    print("Extracting articles...")
    for treaty in tqdm(treaties):
        filename = treaty['filename']
        treaty_id = treaty['treaty_id']
        xml_content = treaty['xml_content']

        articles = extract_articles_from_xml(xml_content)

        for article in articles:
            rows.append({
                'filename': filename,
                'treaty_id': treaty_id,
                'article_num': article['num'],
                'article_title': article['title'],
                'article_text': article['text'],
            })

    print(f"\nTotal articles: {len(rows)}")
    has_title = sum(1 for r in rows if r['article_title'].strip())
    print(f"  With title: {has_title}")
    print(f"  Without title: {len(rows) - has_title}")

    return Dataset.from_list(rows)


def main():
    dataset = build_dataset()

    print(f"\nDataset: {dataset}")

    # Show sample
    print("\n=== Sample entry ===")
    sample = dataset[0]
    for k, v in sample.items():
        if k == 'article_text':
            print(f"{k}: {v[:200]}...")
        else:
            print(f"{k}: {v}")

    # Save to disk
    dataset.save_to_disk(str(OUTPUT_PATH))
    print(f"\nSaved to {OUTPUT_PATH}")
    print("Done!")


if __name__ == "__main__":
    main()
