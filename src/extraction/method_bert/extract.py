"""
Zero-shot BERT method for scope and bindingness extraction.
Uses BART-large-MNLI for natural language inference.
"""

# Fallback imports for when transformers is not available
def _keyword_scope_fallback(text):
    from method_keyword.extract import extract_scope
    return extract_scope(text)

def _keyword_bindingness_fallback(text):
    from method_keyword.extract import extract_bindingness
    return extract_bindingness(text)

_classifier = None

def get_classifier():
    global _classifier
    if _classifier is None:
        try:
            from transformers import pipeline
            _classifier = pipeline(
                "zero-shot-classification",
                model="facebook/bart-large-mnli",
                device=0  # GPU
            )
        except Exception as e:
            print(f"Warning: Could not load BERT classifier: {e}")
            return None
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
    if classifier is None:
        return _keyword_scope_fallback(text)  # fallback

    result = classifier(text, SCOPE_LABELS, multi_label=True)

    found = []
    for label, score in zip(result["labels"], result["scores"]):
        if score > threshold:
            found.append(SCOPE_LABEL_MAP[label])

    return sorted(found)  # empty list if no labels pass threshold

def extract_bindingness(text: str) -> str:
    """Classify bindingness using zero-shot BERT."""
    classifier = get_classifier()
    if classifier is None:
        return _keyword_bindingness_fallback(text)  # fallback

    result = classifier(text, BINDINGNESS_LABELS)
    return BINDINGNESS_LABEL_MAP[result["labels"][0]]
