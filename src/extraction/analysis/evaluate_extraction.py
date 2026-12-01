"""
Evaluate LLM scope extraction accuracy against manual annotations.

Metrics:
- Exact match accuracy: % where LLM scope == annotated scope
- Partial match (F1): For multi-term scopes, compute set-based F1
- Precision/Recall: For individual scope terms

Usage:
    python evaluate_extraction.py
"""

import json
from pathlib import Path
from collections import Counter


DATA_DIR = Path(__file__).parent.parent / "data"
RESULTS_DIR = Path(__file__).parent / "results"


def normalize_scope(scope_str: str) -> set:
    """Normalize a scope string to a set of terms."""
    if not scope_str:
        return set()

    terms = [t.strip().lower() for t in scope_str.split(",")]
    # Normalize common variants
    normalized = set()
    for term in terms:
        # Normalize spelling variants
        if term in ("environment", "environmental"):
            normalized.add("environmental")
        elif term in ("labor", "labour"):
            normalized.add("labour")
        else:
            normalized.add(term)
    return normalized


def compute_set_metrics(predicted: set, gold: set) -> dict:
    """Compute precision, recall, F1 for set comparison."""
    if not predicted and not gold:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0}

    if not predicted:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}

    if not gold:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}

    tp = len(predicted & gold)
    precision = tp / len(predicted)
    recall = tp / len(gold)

    if precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)

    return {"precision": precision, "recall": recall, "f1": f1}


def main():
    # Load annotations
    annotations_path = DATA_DIR / "annotations" / "manual_annotations.json"

    if not annotations_path.exists():
        print(f"Annotation file not found: {annotations_path}")
        print("Please run create_annotation_template.py first and complete annotations.")
        return

    with open(annotations_path) as f:
        annotations = json.load(f)

    # Check if annotations are complete
    incomplete = [a for a in annotations if not a.get("annotated_scope")]
    if incomplete:
        print(f"Warning: {len(incomplete)} articles have no annotations yet")
        print("Evaluating only completed annotations...")
        annotations = [a for a in annotations if a.get("annotated_scope")]

    if not annotations:
        print("No completed annotations found. Please annotate articles first.")
        return

    print(f"Evaluating {len(annotations)} annotated articles")
    print()

    # Compute metrics
    exact_matches = 0
    f1_scores = []
    precision_scores = []
    recall_scores = []
    errors = []

    all_predicted_terms = Counter()
    all_gold_terms = Counter()

    for item in annotations:
        llm_scope = normalize_scope(item.get("llm_extracted_scope", ""))
        gold_scope = normalize_scope(item["annotated_scope"])

        # Track term distributions
        all_predicted_terms.update(llm_scope)
        all_gold_terms.update(gold_scope)

        # Exact match
        if llm_scope == gold_scope:
            exact_matches += 1
        else:
            errors.append({
                "doc_name": item["doc_name"],
                "article_num": item["article_num"],
                "predicted": ", ".join(sorted(llm_scope)),
                "gold": ", ".join(sorted(gold_scope)),
                "notes": item.get("notes", "")
            })

        # Set-based metrics
        metrics = compute_set_metrics(llm_scope, gold_scope)
        f1_scores.append(metrics["f1"])
        precision_scores.append(metrics["precision"])
        recall_scores.append(metrics["recall"])

    # Aggregate metrics
    n = len(annotations)
    results = {
        "num_evaluated": n,
        "exact_match_accuracy": exact_matches / n,
        "exact_match_count": exact_matches,
        "mean_f1": sum(f1_scores) / n,
        "mean_precision": sum(precision_scores) / n,
        "mean_recall": sum(recall_scores) / n,
        "predicted_term_distribution": dict(all_predicted_terms),
        "gold_term_distribution": dict(all_gold_terms),
        "errors": errors
    }

    # Save results
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = RESULTS_DIR / "extraction_accuracy.json"
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2)

    print(f"Results saved to: {output_path}")
    print()

    # Print summary
    print("=" * 60)
    print("EXTRACTION ACCURACY RESULTS")
    print("=" * 60)
    print(f"Articles evaluated: {n}")
    print()
    print(f"Exact Match Accuracy: {results['exact_match_accuracy']:.1%}")
    print(f"  ({exact_matches}/{n} articles)")
    print()
    print("Set-based Metrics (for multi-term scopes):")
    print(f"  Mean Precision: {results['mean_precision']:.1%}")
    print(f"  Mean Recall:    {results['mean_recall']:.1%}")
    print(f"  Mean F1:        {results['mean_f1']:.1%}")
    print()

    if errors:
        print(f"Errors ({len(errors)} mismatches):")
        print("-" * 60)
        for err in errors[:10]:  # Show first 10
            print(f"  {err['doc_name']}, Art. {err['article_num']}")
            print(f"    Predicted: {err['predicted']}")
            print(f"    Gold:      {err['gold']}")
            if err.get("notes"):
                print(f"    Notes:     {err['notes']}")
            print()

        if len(errors) > 10:
            print(f"  ... and {len(errors) - 10} more errors")


if __name__ == "__main__":
    main()
