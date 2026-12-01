"""
Compute per-class bindingness metrics for the best method (few-shot LLM).
"""
import json
from pathlib import Path

# Load test data (gold labels)
TEST_FILE = Path(__file__).parent.parent / "data" / "labeled" / "nls_test_117.json"

with open(TEST_FILE) as f:
    data = json.load(f)

gold_labels = [d["bindingness"] for d in data]

# Run few-shot LLM to get predictions
from method_llm.extract_fewshot import extract_bindingness

MODEL_ID = "Qwen/Qwen3-4B-Instruct-2507"

print(f"Running few-shot LLM predictions with {MODEL_ID}...")
predictions = []
for i, d in enumerate(data):
    pred = extract_bindingness(d["article_text"], i, model_id=MODEL_ID, num_shots=5)
    predictions.append(pred)
    if (i + 1) % 20 == 0:
        print(f"  {i+1}/{len(data)}")

print("\n" + "="*60)
print("PER-CLASS BINDINGNESS METRICS (Few-shot LLM, 5-shot)")
print("="*60)

classes = ["mandatory", "hortatory", "aspirational"]

for cls in classes:
    tp = sum(1 for p, g in zip(predictions, gold_labels) if p == cls and g == cls)
    fp = sum(1 for p, g in zip(predictions, gold_labels) if p == cls and g != cls)
    fn = sum(1 for p, g in zip(predictions, gold_labels) if p != cls and g == cls)

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0

    print(f"{cls:12s}: P={precision:.2%}  R={recall:.2%}  F1={f1:.2%}  (TP={tp}, FP={fp}, FN={fn})")

# Macro averages
all_f1 = []
for cls in classes:
    tp = sum(1 for p, g in zip(predictions, gold_labels) if p == cls and g == cls)
    fp = sum(1 for p, g in zip(predictions, gold_labels) if p == cls and g != cls)
    fn = sum(1 for p, g in zip(predictions, gold_labels) if p != cls and g == cls)
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
    all_f1.append(f1)

print(f"\nMacro avg F1: {sum(all_f1)/len(all_f1):.2%}")
print(f"Accuracy: {sum(1 for p, g in zip(predictions, gold_labels) if p == g) / len(predictions):.2%}")
