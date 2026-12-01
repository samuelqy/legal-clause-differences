#!/usr/bin/env python3
"""
Create few-shot (15) and test (117) splits from the 132 labeled samples.
Few-shot: 5 samples per bindingness class (mandatory, hortatory, aspirational)
"""

import json
import random
from pathlib import Path
from collections import defaultdict

# Set seed for reproducibility
random.seed(42)

data_dir = Path(__file__).parent
labeled_file = data_dir / "labeled" / "nls_merged_132.json"

# Load labeled data
with open(labeled_file) as f:
    data = json.load(f)

print(f"Total samples: {len(data)}")

# Group by bindingness class
by_class = defaultdict(list)
for i, item in enumerate(data):
    by_class[item["bindingness"]].append(i)

print("\nDistribution by bindingness:")
for cls, indices in sorted(by_class.items()):
    print(f"  {cls}: {len(indices)}")

# Select 5 from each class for few-shot
fewshot_indices = []
for cls in ["mandatory", "hortatory", "aspirational"]:
    indices = by_class[cls]
    random.shuffle(indices)
    selected = indices[:5]
    fewshot_indices.extend(selected)
    print(f"\nSelected {len(selected)} {cls} samples for few-shot:")
    for idx in selected:
        print(f"  [{idx}] {data[idx]['document_name']}")

fewshot_indices = sorted(fewshot_indices)
test_indices = sorted([i for i in range(len(data)) if i not in fewshot_indices])

print(f"\n--- Summary ---")
print(f"Few-shot samples: {len(fewshot_indices)}")
print(f"Test samples: {len(test_indices)}")

# Create few-shot dataset
fewshot_data = [data[i] for i in fewshot_indices]
test_data = [data[i] for i in test_indices]

# Verify class distribution in few-shot
print("\nFew-shot class distribution:")
for cls in ["mandatory", "hortatory", "aspirational"]:
    count = sum(1 for item in fewshot_data if item["bindingness"] == cls)
    print(f"  {cls}: {count}")

# Save files
output_dir = data_dir / "labeled"

fewshot_file = output_dir / "nls_fewshot_15.json"
with open(fewshot_file, "w") as f:
    json.dump(fewshot_data, f, indent=2)
print(f"\nSaved: {fewshot_file}")

test_file = output_dir / "nls_test_117.json"
with open(test_file, "w") as f:
    json.dump(test_data, f, indent=2)
print(f"Saved: {test_file}")

# Save indices for reference
indices_dir = data_dir / "indices"
indices_dir.mkdir(exist_ok=True)

indices_file = indices_dir / "fewshot_test_split.json"
with open(indices_file, "w") as f:
    json.dump({
        "description": "Few-shot (15) and test (117) split indices",
        "source_file": "labeled/nls_labeled_132.json",
        "fewshot_indices": fewshot_indices,
        "test_indices": test_indices,
        "fewshot_per_class": 5
    }, f, indent=2)
print(f"Saved: {indices_file}")
