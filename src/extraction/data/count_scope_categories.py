#!/usr/bin/env python3
"""Count unique scope categories in the labeled dataset."""

import json
from pathlib import Path

data_path = Path(__file__).parent / "labeled" / "nls_merged_132.json"

with open(data_path) as f:
    data = json.load(f)

# Extract all unique scope categories
all_categories = set()
for item in data:
    scope = item.get("scope", "")
    # Split by comma and strip whitespace
    categories = [cat.strip() for cat in scope.split(",") if cat.strip()]
    all_categories.update(categories)

print(f"Total articles: {len(data)}")
print(f"Unique scope categories: {len(all_categories)}")
print(f"\nCategories:")
for cat in sorted(all_categories):
    print(f"  - {cat}")
