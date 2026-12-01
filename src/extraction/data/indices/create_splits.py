#!/usr/bin/env python3
"""
Create train (80) and test (32) splits from remaining articles after removing the 20 sampled ones.
"""

import json
import random

# Set seed for reproducibility
random.seed(42)

# Load original data
with open("nls_articles.json", "r") as f:
    all_articles = json.load(f)

# Load the 20 already sampled indices
with open("nls_sample_20_indices.json", "r") as f:
    sample_20_data = json.load(f)
    sample_20_indices = set(sample_20_data["indices"])

print(f"Total articles: {len(all_articles)}")
print(f"Already sampled (20): {len(sample_20_indices)}")

# Get remaining indices
remaining_indices = [i for i in range(len(all_articles)) if i not in sample_20_indices]
print(f"Remaining articles: {len(remaining_indices)}")

# Shuffle and split
random.shuffle(remaining_indices)
sample_80_indices = sorted(remaining_indices[:80])
test_32_indices = sorted(remaining_indices[80:])

print(f"Sample 80: {len(sample_80_indices)}")
print(f"Test 32: {len(test_32_indices)}")

# Save sample 80 indices
sample_80_output = {
    "description": "Indices of 80 training articles in nls_articles.json",
    "source_file": "nls_articles.json",
    "sample_file": "nls_sample_80.html",
    "indices": sample_80_indices,
    "sample_details": [
        {
            "index": idx,
            "document_name": all_articles[idx]["document_name"],
            "article_num": all_articles[idx]["article_num"]
        }
        for idx in sample_80_indices
    ]
}

with open("nls_sample_80_indices.json", "w") as f:
    json.dump(sample_80_output, f, indent=2)

print(f"\nSaved: nls_sample_80_indices.json")

# Save test 32 indices
test_32_output = {
    "description": "Indices of 32 test articles in nls_articles.json",
    "source_file": "nls_articles.json",
    "indices": test_32_indices,
    "sample_details": [
        {
            "index": idx,
            "document_name": all_articles[idx]["document_name"],
            "article_num": all_articles[idx]["article_num"]
        }
        for idx in test_32_indices
    ]
}

with open("nls_test_32_indices.json", "w") as f:
    json.dump(test_32_output, f, indent=2)

print(f"Saved: nls_test_32_indices.json")

# Verify no overlap
all_splits = set(sample_20_indices) | set(sample_80_indices) | set(test_32_indices)
print(f"\nVerification:")
print(f"  Total unique indices across all splits: {len(all_splits)}")
print(f"  Expected: {len(all_articles)}")
print(f"  Match: {len(all_splits) == len(all_articles)}")
