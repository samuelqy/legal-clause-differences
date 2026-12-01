"""
Prepare data for ICAIL paper analysis.

Creates:
1. Consolidated analysis data file
2. Random sample of 30 articles for evaluation
"""

import json
import random
from pathlib import Path

# Set seed for reproducibility
random.seed(42)

# Paths
REPO_ROOT = Path(__file__).parent.parent.parent.parent
NLS_RAW = REPO_ROOT / "data/processed/public_policy/nls.json"
NLS_RULES = REPO_ROOT / "explore/e-nls_analysis/nls_rules_check.json"
NLS_PREPARED = REPO_ROOT / "explore/l-nls_visualize/nls_prepared.json"

OUTPUT_DIR = Path(__file__).parent.parent / "data"
PREPARED_DIR = OUTPUT_DIR / "prepared"


def load_json(path):
    with open(path) as f:
        return json.load(f)


def save_json(data, path):
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    print(f"Saved: {path}")


def main():
    # Load all data sources
    nls_raw = load_json(NLS_RAW)
    nls_rules = load_json(NLS_RULES)
    nls_prepared = load_json(NLS_PREPARED)

    print(f"Raw NLS articles: {len(nls_raw)}")
    print(f"Rules extracted: {len(nls_rules)}")
    print(f"Prepared with years: {len(nls_prepared)}")

    # Create lookup from prepared data (has years)
    prepared_lookup = {
        (item["doc_name"], item["article_num"]): item
        for item in nls_prepared
    }

    # Create lookup from rules data (has extracted scope)
    rules_lookup = {
        (item["document_name"], item["article_num"]): item
        for item in nls_rules
    }

    # Consolidate into analysis data
    analysis_data = []
    for raw in nls_raw:
        key = (raw["document_name"], raw["article_num"])

        # Get year from prepared data
        prepared = prepared_lookup.get(key)
        rules = rules_lookup.get(key)

        if prepared and rules:
            analysis_data.append({
                "doc_name": raw["document_name"],
                "article_num": raw["article_num"],
                "article_link": raw.get("article_link", ""),
                "article_text": raw["article_text"],
                "year": prepared["year"],
                "extracted_rule": rules.get("rule", ""),
                "extracted_scope": rules.get("scope", ""),
                "raw_llm_response": rules.get("raw_response", ""),
            })

    print(f"\nConsolidated data: {len(analysis_data)} articles")

    # Save consolidated data
    PREPARED_DIR.mkdir(parents=True, exist_ok=True)
    save_json(analysis_data, PREPARED_DIR / "nls_analysis_data.json")

    # Generate statistics
    scopes = [item["extracted_scope"] for item in analysis_data]
    unique_scopes = sorted(set(scopes))

    scope_counts = {}
    for scope in scopes:
        scope_counts[scope] = scope_counts.get(scope, 0) + 1

    years = [item["year"] for item in analysis_data]
    year_range = (min(years), max(years))

    stats = {
        "total_articles": len(analysis_data),
        "unique_scopes": len(unique_scopes),
        "year_range": year_range,
        "scope_distribution": dict(sorted(scope_counts.items(), key=lambda x: -x[1])),
        "unique_rules": len(set(item["extracted_rule"] for item in analysis_data)),
    }

    save_json(stats, PREPARED_DIR / "data_statistics.json")

    print(f"\nStatistics:")
    print(f"  Total articles: {stats['total_articles']}")
    print(f"  Unique scopes: {stats['unique_scopes']}")
    print(f"  Year range: {stats['year_range']}")
    print(f"  Unique rules: {stats['unique_rules']}")

    # Sample 30 articles for manual evaluation
    # Stratified by scope complexity (number of terms)
    def scope_complexity(item):
        return len(item["extracted_scope"].split(","))

    # Sort by complexity, then sample evenly across the range
    sorted_data = sorted(analysis_data, key=scope_complexity)

    # Use stratified sampling: divide into 6 strata based on complexity
    n_strata = 6
    n_per_stratum = 30 // n_strata  # 5 per stratum

    strata_size = len(sorted_data) // n_strata
    sample = []

    for i in range(n_strata):
        start = i * strata_size
        end = start + strata_size if i < n_strata - 1 else len(sorted_data)
        stratum = sorted_data[start:end]
        stratum_sample = random.sample(stratum, min(n_per_stratum, len(stratum)))
        sample.extend(stratum_sample)

    # If we need more to reach 30, sample from remaining
    remaining_ids = {(s["doc_name"], s["article_num"]) for s in sample}
    remaining = [item for item in analysis_data
                 if (item["doc_name"], item["article_num"]) not in remaining_ids]

    if len(sample) < 30 and remaining:
        extra = random.sample(remaining, 30 - len(sample))
        sample.extend(extra)

    print(f"\nSampled {len(sample)} articles for evaluation")

    # Save sample
    save_json(sample, OUTPUT_DIR / "nls_sample_30.json")

    # Print sample summary
    sample_complexities = [scope_complexity(s) for s in sample]
    print(f"  Complexity range: {min(sample_complexities)} - {max(sample_complexities)}")
    print(f"  Mean complexity: {sum(sample_complexities)/len(sample_complexities):.1f}")


if __name__ == "__main__":
    main()
