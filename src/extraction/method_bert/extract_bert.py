"""
Zero-shot BERT method for scope and bindingness extraction.
Uses actual BERT model (not BART) fine-tuned on MNLI.
"""

_classifier = None

def get_classifier():
    global _classifier
    if _classifier is None:
        from transformers import pipeline
        # Use actual BERT-based model fine-tuned on MNLI
        _classifier = pipeline(
            "zero-shot-classification",
            model="typeform/distilbert-base-uncased-mnli",
            device=0  # GPU
        )
        print(f"Loaded model: typeform/distilbert-base-uncased-mnli")
    return _classifier

SCOPE_LABELS = [
    "environmental protection",
    "labour standards",
    "health standards",
    "safety standards",
]

SCOPE_LABEL_MAP = {
    "environmental protection": "environmental",
    "labour standards": "labour",
    "health standards": "health",
    "safety standards": "safety",
}

BINDINGNESS_LABELS = [
    "mandatory legal obligation that must be followed",
    "hortatory recommendation or suggestion",
    "aspirational statement of principle",
]

BINDINGNESS_LABEL_MAP = {
    "mandatory legal obligation that must be followed": "mandatory",
    "hortatory recommendation or suggestion": "hortatory",
    "aspirational statement of principle": "aspirational",
}

def extract_scope(text: str, threshold: float = 0.5) -> list[str]:
    """Extract scope using zero-shot BERT classification."""
    classifier = get_classifier()

    result = classifier(text, SCOPE_LABELS, multi_label=True)

    found = []
    for label, score in zip(result["labels"], result["scores"]):
        if score > threshold:
            found.append(SCOPE_LABEL_MAP[label])

    return sorted(found)

def extract_bindingness(text: str) -> str:
    """Classify bindingness using zero-shot BERT."""
    classifier = get_classifier()

    result = classifier(text, BINDINGNESS_LABELS)
    return BINDINGNESS_LABEL_MAP[result["labels"][0]]
