"""
Evaluate 4 extraction methods against pseudo gold labels.
Outputs metrics for the paper's results table.

Run:
    python src/run_evaluation.py keyword --data path/to/labels.json --output-dir results/n80
    python src/run_evaluation.py all --data path/to/labels.json
"""

import json
from pathlib import Path

from method_keyword.extract import extract_scope as keyword_scope
from method_keyword.extract import extract_bindingness as keyword_bind
from method_pos.extract import extract_scope as pos_scope
from method_pos.extract import extract_bindingness as pos_bind
from method_bert.extract import extract_scope as bert_scope
from method_bert.extract import extract_bindingness as bert_bind
from method_llm.extract import extract_scope as llm_scope
from method_llm.extract import extract_bindingness as llm_bind
from method_llm.extract_fewshot import extract_scope as llm_fewshot_scope
from method_llm.extract_fewshot import extract_bindingness as llm_fewshot_bind

# ============================================================================
# Load Data
# ============================================================================

DEFAULT_DATA = Path(__file__).parent.parent / "data" / "labeled" / "nls_labeled_20.json"

def load_data(data_path: Path = None):
    """Load labeled dataset (contains both articles and gold labels)."""
    path = data_path or DEFAULT_DATA
    with open(path) as f:
        data = json.load(f)
    # The labeled file contains both article_text and labels
    return data, data

def parse_scope(scope_str):
    """Parse scope string like 'health, safety, environmental' into sorted list."""
    if not scope_str:
        return []
    return sorted([s.strip() for s in scope_str.split(",")])

# ============================================================================
# Metrics
# ============================================================================

def scope_metrics(predictions, gold_labels):
    """Multi-label metrics for scope extraction."""
    tp = fp = fn = 0
    exact_match = 0

    for pred, gold_set in zip(predictions, gold_labels):
        pred_set = set(pred)
        gold_set = set(gold_set)

        tp += len(pred_set & gold_set)
        fp += len(pred_set - gold_set)
        fn += len(gold_set - pred_set)

        if pred_set == gold_set:
            exact_match += 1

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
    exact_match_rate = exact_match / len(predictions)

    return {"precision": precision, "recall": recall, "f1": f1, "exact_match": exact_match_rate}

def bindingness_metrics(predictions, gold_labels):
    """3-class classification metrics."""
    # Count parse failures (None values)
    n_failed = sum(1 for p in predictions if p is None)
    if n_failed > 0:
        print(f"  Warning: {n_failed}/{len(predictions)} predictions failed to parse")

    # For metrics, treat None as wrong (doesn't match any gold label)
    correct = sum(1 for p, g in zip(predictions, gold_labels) if p == g and p is not None)
    accuracy = correct / len(predictions)

    # Macro F1
    classes = ["mandatory", "hortatory", "aspirational"]
    f1_scores = []
    for cls in classes:
        tp = sum(1 for p, g in zip(predictions, gold_labels) if p == cls and g == cls)
        fp = sum(1 for p, g in zip(predictions, gold_labels) if p == cls and g != cls)
        fn = sum(1 for p, g in zip(predictions, gold_labels) if p != cls and g == cls)

        precision = tp / (tp + fp) if (tp + fp) > 0 else 0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
        f1_scores.append(f1)

    macro_f1 = sum(f1_scores) / len(f1_scores)
    return {"accuracy": accuracy, "macro_f1": macro_f1, "n_failed": n_failed}

# ============================================================================
# Run Evaluation
# ============================================================================

def run_single(method: str, verbose: bool = False, data_path: Path = None, model_id: str = None, num_shots: int = 5, bindingness_only: bool = False):
    """Run a single method and show detailed results."""
    articles, gold = load_data(data_path)

    gold_bind = [g["bindingness"] for g in gold]
    gold_scope = [parse_scope(g["scope"]) for g in gold] if not bindingness_only else None

    # Select extraction functions
    if method == "keyword":
        scope_fn = keyword_scope
        bind_fn = keyword_bind
    elif method == "pos":
        scope_fn = pos_scope
        bind_fn = pos_bind
    elif method == "bert":
        scope_fn = bert_scope
        bind_fn = bert_bind
    elif method == "llm":
        scope_fn = lambda t: llm_scope(t, 0, model_id=model_id)
        bind_fn = lambda t: llm_bind(t, 0, model_id=model_id)
    elif method == "llm_fewshot":
        scope_fn = lambda t: llm_fewshot_scope(t, 0, model_id=model_id, num_shots=num_shots)
        bind_fn = lambda t: llm_fewshot_bind(t, 0, model_id=model_id, num_shots=num_shots)
    else:
        raise ValueError(f"Unknown method: {method}")

    print(f"Running {method}{'(bindingness only)' if bindingness_only else ''}...")
    bind_preds = [bind_fn(a["article_text"]) for a in articles]
    scope_preds = [scope_fn(a["article_text"]) for a in articles] if not bindingness_only else None

    # Show per-article results if verbose
    if verbose:
        print("\n" + "="*70)
        print("PER-ARTICLE RESULTS")
        print("="*70)
        for i, (art, gb, pb) in enumerate(zip(articles, gold_bind, bind_preds)):
            bind_match = "✓" if pb == gb else "✗"
            print(f"\n[{i}] {art['document_name']}")
            if not bindingness_only:
                gs, ps = gold_scope[i], scope_preds[i]
                scope_match = "✓" if set(ps) == set(gs) else "✗"
                print(f"    Scope:  pred={ps} gold={gs} {scope_match}")
            print(f"    Bind:   pred={pb} gold={gb} {bind_match}")

    # Compute metrics
    bind_m = bindingness_metrics(bind_preds, gold_bind)
    scope_m = scope_metrics(scope_preds, gold_scope) if not bindingness_only else None

    print("\n" + "="*70)
    print(f"RESULTS: {method.upper()}")
    print("="*70)
    if scope_m:
        print(f"Scope:      F1={scope_m['f1']:.2%}  Exact={scope_m['exact_match']:.2%}  P={scope_m['precision']:.2%}  R={scope_m['recall']:.2%}")
    print(f"Bindingness: Acc={bind_m['accuracy']:.2%}  F1={bind_m['macro_f1']:.2%}")

    return {"scope": scope_m, "bindingness": bind_m}


def run_all(use_bert=False, use_llm=False, data_path: Path = None):
    """Run all methods and compute metrics."""
    articles, gold = load_data(data_path)

    # Parse scope strings into lists
    gold_scope = [parse_scope(g["scope"]) for g in gold]
    gold_bind = [g["bindingness"] for g in gold]

    results = {}

    # Method 1: Keyword
    print("Running Keyword...")
    kw_scope_preds = [keyword_scope(a["article_text"]) for a in articles]
    kw_bind_preds = [keyword_bind(a["article_text"]) for a in articles]
    results["Keyword"] = {
        "scope": scope_metrics(kw_scope_preds, gold_scope),
        "bindingness": bindingness_metrics(kw_bind_preds, gold_bind)
    }

    # Method 2: POS
    print("Running POS-tagging...")
    pos_scope_preds = [pos_scope(a["article_text"]) for a in articles]
    pos_bind_preds = [pos_bind(a["article_text"]) for a in articles]
    results["POS-tagging"] = {
        "scope": scope_metrics(pos_scope_preds, gold_scope),
        "bindingness": bindingness_metrics(pos_bind_preds, gold_bind)
    }

    # Method 3: BERT (optional - slow)
    if use_bert:
        print("Running Zero-shot BERT (this takes a while)...")
        bert_scope_preds = [bert_scope(a["article_text"]) for a in articles]
        bert_bind_preds = [bert_bind(a["article_text"]) for a in articles]
        results["Zero-shot BERT"] = {
            "scope": scope_metrics(bert_scope_preds, gold_scope),
            "bindingness": bindingness_metrics(bert_bind_preds, gold_bind)
        }
    else:
        print("Zero-shot BERT: skipped (run with --bert to compute)")
        results["Zero-shot BERT"] = {
            "scope": {"f1": 0.0, "exact_match": 0.0, "precision": 0.0, "recall": 0.0},
            "bindingness": {"accuracy": 0.0, "macro_f1": 0.0}
        }

    # Method 4: LLM (optional - requires GPU)
    if use_llm:
        print("Running Zero-shot LLM...")
        llm_scope_preds = [llm_scope(a["article_text"], i) for i, a in enumerate(articles)]
        llm_bind_preds = [llm_bind(a["article_text"], i) for i, a in enumerate(articles)]
        results["Zero-shot LLM"] = {
            "scope": scope_metrics(llm_scope_preds, gold_scope),
            "bindingness": bindingness_metrics(llm_bind_preds, gold_bind)
        }
    else:
        print("Zero-shot LLM: skipped (run with --llm to compute)")
        results["Zero-shot LLM"] = {
            "scope": {"f1": 0.0, "exact_match": 0.0, "precision": 0.0, "recall": 0.0},
            "bindingness": {"accuracy": 0.0, "macro_f1": 0.0}
        }

    return results

def print_results(results):
    """Print results in LaTeX table format."""
    print("\n" + "="*70)
    print("RESULTS TABLE (for paper)")
    print("="*70)

    print("\nMethod & Scope F1 & Scope Exact & Bind Acc & Bind F1 \\\\")
    print("\\midrule")

    for method in ["Keyword", "POS-tagging", "Zero-shot BERT", "Zero-shot LLM"]:
        r = results[method]
        sf1 = r["scope"]["f1"] * 100
        sem = r["scope"]["exact_match"] * 100
        ba = r["bindingness"]["accuracy"] * 100
        bf1 = r["bindingness"]["macro_f1"] * 100
        print(f"{method} & {sf1:.0f} & {sem:.0f} & {ba:.0f} & {bf1:.0f} \\\\")

    print("\n" + "="*70)
    print("Raw results:")
    print("="*70)
    for method, r in results.items():
        print(f"\n{method}:")
        print(f"  Scope: F1={r['scope']['f1']:.2%}, Exact={r['scope']['exact_match']:.2%}")
        print(f"  Bind:  Acc={r['bindingness']['accuracy']:.2%}, F1={r['bindingness']['macro_f1']:.2%}")

if __name__ == "__main__":
    import argparse
    import sys
    parser = argparse.ArgumentParser()
    parser.add_argument("method", nargs="?", choices=["keyword", "pos", "bert", "llm", "llm_fewshot", "all"],
                        default="all", help="Which method to run")
    parser.add_argument("-v", "--verbose", action="store_true", help="Show per-article results")
    parser.add_argument("-d", "--data", type=str, help="Path to labeled data JSON file")
    parser.add_argument("-o", "--output-dir", type=str, help="Output directory for results")
    parser.add_argument("-m", "--model", type=str, help="Model ID for LLM methods (e.g., meta-llama/Llama-3.3-70B-Instruct)")
    parser.add_argument("-n", "--num", type=int, default=5, help="Number of few-shot examples (1, 3, 5, etc.) for llm_fewshot method")
    parser.add_argument("-b", "--bindingness-only", action="store_true", help="Only evaluate bindingness (skip scope)")
    args = parser.parse_args()

    data_path = Path(args.data) if args.data else None

    # Determine output file path
    output_file_path = None
    if args.output_dir:
        output_dir = Path(args.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        # Build filename with method, model, and num_shots
        filename_parts = [args.method]
        if args.method == "llm_fewshot":
            filename_parts.append(f"{args.num}shot")
        if args.model and args.method in ["llm", "llm_fewshot"]:
            model_short = args.model.split("/")[-1]  # e.g., "Llama-3.3-70B-Instruct"
            filename_parts.append(model_short)
        output_file_path = output_dir / f"{'_'.join(filename_parts)}.txt"

    # Redirect output to file if specified
    if output_file_path:
        output_file = open(output_file_path, "w")
        sys.stdout = output_file

    try:
        if args.method == "all":
            results = run_all(use_bert=False, use_llm=False, data_path=data_path)
            print_results(results)
        else:
            run_single(args.method, verbose=args.verbose, data_path=data_path, model_id=args.model, num_shots=args.num, bindingness_only=args.bindingness_only)
    finally:
        if output_file_path:
            output_file.close()
            sys.stdout = sys.__stdout__
            print(f"Output saved to {output_file_path}")
