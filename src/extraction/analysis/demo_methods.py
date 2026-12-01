"""
Demo: Compare 4 extraction methods on NLS clauses
Run this to see how each method works before annotation
"""

import re
import json

# ============================================================================
# Example NLS clauses (3 different scopes)
# ============================================================================

EXAMPLES = [
    {
        "id": 1,
        "name": "Japan-Korea BIT (2002) Art.21",
        "text": "Both Contracting Parties recognise that it is inappropriate to encourage investment by investors of the other Contracting Party by relaxing environmental measures. To this effect each Contracting Party should not waive or otherwise derogate from such environmental measures as an encouragement for the establishment, acquisition or expansion in its territory of investments by investors of the other Contracting Party.",
        "expected_scope": ["environmental"],
        "expected_bindingness": "hortatory"  # "should not"
    },
    {
        "id": 2,
        "name": "BLEU-UAE BIT (2004) Art.6",
        "text": "1. Recognising the right of each Contracting Party to establish its own domestic labour standards, and to adopt or modify accordingly its labour legislation;\n2. Shall no Contracting Party change or relax its domestic labour legislation to encourage investment, or investment maintenance or the expansion of the investment that shall be made in its territory.",
        "expected_scope": ["labour"],
        "expected_bindingness": "mandatory"  # "Shall no"
    },
    {
        "id": 3,
        "name": "Japan-Uzbekistan BIT (2008) Art.23",
        "text": "The Contracting Parties recognize that it is inappropriate to encourage investment by investors of the other Contracting Party and of a non-Contracting Party by relaxing its health, safety or environmental measures, or by lowering its labor standards. To this effect each Contracting Party should not waive or otherwise derogate from such measures and standards as an encouragement for the establishment, acquisition or expansion in its Area of investments by investors of the other Contracting Party and of a non-Contracting Party.",
        "expected_scope": ["environmental", "health", "labour", "safety"],
        "expected_bindingness": "hortatory"  # "should not"
    },
    {
        "id": 4,
        "name": "Austria-Tajikistan BIT (2010) Art.4",
        "text": "The Contracting Parties recognise that it is inappropriate to encourage an investment by weakening domestic environmental laws.",
        "expected_scope": ["environmental"],
        "expected_bindingness": "aspirational"  # only "recognise that it is inappropriate", no "should not" or "shall not"
    },
]

# ============================================================================
# Method 1: Keyword Matching
# ============================================================================

SCOPE_KEYWORDS = {
    "environmental": ["environmental", "environment"],
    "labour": ["labour", "labor"],
    "health": ["health"],
    "safety": ["safety"],
    "human rights": ["human rights"],
    "anti-corruption": ["anti-corruption", "corruption"],
    "corporate governance": ["corporate governance", "governance"],
}

def keyword_extract_scope(text):
    """Extract scope using keyword matching"""
    text_lower = text.lower()
    found = []
    for scope, keywords in SCOPE_KEYWORDS.items():
        for kw in keywords:
            if kw in text_lower:
                found.append(scope)
                break
    return sorted(set(found))

def keyword_classify_bindingness(text):
    """Classify bindingness using regex patterns"""
    text_lower = text.lower()
    # Check for mandatory language
    if re.search(r'\b(shall not|must not|may not|shall no)\b', text_lower):
        return "mandatory"
    # Check for hortatory language
    if re.search(r'\bshould not\b', text_lower):
        return "hortatory"
    # Default to aspirational
    return "aspirational"

# ============================================================================
# Method 2: POS-tagging (using spaCy)
# ============================================================================

def pos_extract_scope(text):
    """Extract scope using POS tagging + lemmatization"""
    try:
        import spacy
        nlp = spacy.load("en_core_web_sm")
    except:
        return ["[spacy not installed - run: pip install spacy && python -m spacy download en_core_web_sm]"]

    doc = nlp(text)

    # Scope vocabulary (lemmatized)
    scope_vocab = {
        "environmental": "environmental",
        "environment": "environmental",
        "labour": "labour",
        "labor": "labour",
        "health": "health",
        "safety": "safety",
    }

    found = set()
    for token in doc:
        if token.pos_ in ["ADJ", "NOUN"]:
            lemma = token.lemma_.lower()
            if lemma in scope_vocab:
                found.add(scope_vocab[lemma])

    return sorted(found)

def pos_classify_bindingness(text):
    """Classify bindingness using POS tagging for modal verbs"""
    try:
        import spacy
        nlp = spacy.load("en_core_web_sm")
    except:
        return "[spacy not installed]"

    doc = nlp(text)

    # Extract auxiliary verbs
    aux_verbs = [token.text.lower() for token in doc if token.pos_ == "AUX"]

    # Check patterns
    text_lower = text.lower()
    if "shall" in aux_verbs and "not" in text_lower:
        return "mandatory"
    if "should" in aux_verbs and "not" in text_lower:
        return "hortatory"
    return "aspirational"

# ============================================================================
# Method 3: Zero-shot BERT (using transformers)
# ============================================================================

def bert_extract_scope(text):
    """Extract scope using zero-shot BERT classification"""
    try:
        from transformers import pipeline
        classifier = pipeline("zero-shot-classification", model="facebook/bart-large-mnli")
    except:
        return ["[transformers not installed - run: pip install transformers]"]

    labels = ["environmental protection", "labour standards", "health standards", "safety standards"]
    result = classifier(text, labels, multi_label=True)

    # Map back to our scope names
    label_map = {
        "environmental protection": "environmental",
        "labour standards": "labour",
        "health standards": "health",
        "safety standards": "safety",
    }

    found = []
    for label, score in zip(result["labels"], result["scores"]):
        if score > 0.5:  # threshold
            found.append(label_map[label])

    return sorted(found) if found else ["(none above threshold)"]

def bert_classify_bindingness(text):
    """Classify bindingness using zero-shot BERT"""
    try:
        from transformers import pipeline
        classifier = pipeline("zero-shot-classification", model="facebook/bart-large-mnli")
    except:
        return "[transformers not installed]"

    labels = [
        "mandatory legal obligation with binding language",
        "hortatory recommendation or expectation",
        "aspirational statement acknowledging inappropriateness"
    ]
    result = classifier(text, labels)

    # Map to our categories
    label_map = {
        "mandatory legal obligation with binding language": "mandatory",
        "hortatory recommendation or expectation": "hortatory",
        "aspirational statement acknowledging inappropriateness": "aspirational"
    }

    return label_map[result["labels"][0]]

# ============================================================================
# Method 4: Zero-shot LLM (placeholder - already done in your data)
# ============================================================================

def llm_extract_scope(text):
    """
    Placeholder for LLM extraction.
    In practice, you already have this from your previous LLM runs.
    Would use OpenAI API or similar.
    """
    return ["(see llm_extracted_scope in your data)"]

def llm_classify_bindingness(text):
    """
    Placeholder for LLM classification.
    Would use OpenAI API with prompt like:
    "Classify the strength of obligation: mandatory/hortatory/aspirational"
    """
    return "(see your LLM classification data)"

# ============================================================================
# Run Demo
# ============================================================================

def run_demo():
    print("=" * 80)
    print("NLS CLAUSE EXTRACTION METHODS DEMO")
    print("=" * 80)

    for ex in EXAMPLES:
        print(f"\n{'='*80}")
        print(f"Example {ex['id']}: {ex['name']}")
        print(f"{'='*80}")
        print(f"\nText:\n{ex['text'][:300]}...")
        print(f"\n--- Expected ---")
        print(f"  Scope: {ex['expected_scope']}")
        print(f"  Bindingness: {ex['expected_bindingness']}")

        print(f"\n--- Method 1: Keyword Matching ---")
        scope = keyword_extract_scope(ex['text'])
        bind = keyword_classify_bindingness(ex['text'])
        print(f"  Scope: {scope}")
        print(f"  Bindingness: {bind}")

        print(f"\n--- Method 2: POS-tagging ---")
        scope = pos_extract_scope(ex['text'])
        bind = pos_classify_bindingness(ex['text'])
        print(f"  Scope: {scope}")
        print(f"  Bindingness: {bind}")

        # BERT is slow, skip by default
        print(f"\n--- Method 3: Zero-shot BERT ---")
        print(f"  (skipped - uncomment to run, takes ~30s per example)")
        # scope = bert_extract_scope(ex['text'])
        # bind = bert_classify_bindingness(ex['text'])
        # print(f"  Scope: {scope}")
        # print(f"  Bindingness: {bind}")

        print(f"\n--- Method 4: Zero-shot LLM ---")
        print(f"  (see your existing LLM extraction data)")

if __name__ == "__main__":
    run_demo()
