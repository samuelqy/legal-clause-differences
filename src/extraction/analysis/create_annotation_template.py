"""
Create annotation template from the 30 sampled articles.

Generates a JSON file for manual annotation with pre-filled LLM extractions.
"""

import json
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent / "data"


def main():
    # Load sample
    with open(DATA_DIR / "nls_sample_30.json") as f:
        sample = json.load(f)

    # Create annotation template
    annotations = []
    for item in sample:
        annotations.append({
            "doc_name": item["doc_name"],
            "article_num": item["article_num"],
            "year": item["year"],
            # Show the article text for reference
            "article_text": item["article_text"][:500] + "..." if len(item["article_text"]) > 500 else item["article_text"],
            # Show what the LLM extracted (for comparison)
            "llm_extracted_scope": item["extracted_scope"],
            # Fields to fill in manually
            "annotated_scope": "",  # TO BE FILLED
            "is_correct": None,  # TO BE FILLED: true/false
            "notes": ""  # Optional notes
        })

    # Save template
    output_path = DATA_DIR / "annotations" / "manual_annotations.json"
    with open(output_path, "w") as f:
        json.dump(annotations, f, indent=2)

    print(f"Created annotation template at: {output_path}")
    print(f"Total articles to annotate: {len(annotations)}")
    print()
    print("Instructions:")
    print("1. Open the file in your editor")
    print("2. For each article:")
    print("   - Read the article_text")
    print("   - Fill in 'annotated_scope' with the correct scope")
    print("   - Set 'is_correct' to true/false based on whether llm_extracted_scope matches")
    print("   - Add any notes about difficult decisions")
    print()
    print("Scope format: lowercase, comma-separated, alphabetically sorted")
    print("Example: 'environmental, health, labour, safety'")


if __name__ == "__main__":
    main()
