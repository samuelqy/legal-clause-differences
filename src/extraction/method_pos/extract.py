"""
POS-tagging method for scope and bindingness extraction.
Uses spaCy for dependency parsing.
"""

# ============================================================================
# Old algorithm (vocab-based, same as keyword)
# ============================================================================

# SCOPE_VOCAB = {
#     "environmental": "environmental",
#     "environment": "environmental",
#     "labour": "labour",
#     "labor": "labour",
#     "health": "health",
#     "safety": "safety",
# }
#
# def extract_scope_old(text: str) -> list[str]:
#     """Extract scope using POS tagging + lemmatization."""
#     doc = nlp(text)
#     found = set()
#     for token in doc:
#         if token.pos_ in ["ADJ", "NOUN"]:
#             lemma = token.lemma_.lower()
#             if lemma in SCOPE_VOCAB:
#                 found.add(SCOPE_VOCAB[lemma])
#     return sorted(found)

# ============================================================================
# New algorithm (noun phrase pattern matching)
# ============================================================================

import re

# Pattern: "X measures" or "X standards" or "X laws" etc.
# where X is the scope word we want to extract
SCOPE_PATTERN = re.compile(
    r'\b(environmental|environment|labour|labor|health|safety|human\s+rights?|'
    r'natural\s+resources?|security|anti-corruption|governance)\b[,\s]+'
    r'(?:and\s+|or\s+|,\s*)*'
    r'(?=measures?|standards?|laws?|legislation|protection|policies?|rights?)',
    re.IGNORECASE
)

# Simpler pattern: just find scope words near HEAD_WORDS
HEAD_PATTERN = re.compile(
    r'(environmental|environment|labour|labor|health|safety)\s*'
    r'(?:,\s*(?:and\s+|or\s+)?)*(environmental|environment|labour|labor|health|safety)?\s*'
    r'(?:,\s*(?:and\s+|or\s+)?)*(environmental|environment|labour|labor|health|safety)?\s*'
    r'(?:,\s*(?:and\s+|or\s+)?)*(environmental|environment|labour|labor|health|safety)?\s*'
    r'(?=measures?|standards?|laws?|legislation)',
    re.IGNORECASE
)

# Normalize common variants
NORMALIZE = {
    "labor": "labour",
    "environment": "environmental",
}

_nlp = None

def get_nlp():
    global _nlp
    if _nlp is None:
        import spacy
        _nlp = spacy.load("en_core_web_sm")
    return _nlp

def extract_scope(text: str) -> list[str]:
    """
    Extract scope using spaCy noun chunk analysis.
    Looks for noun phrases containing scope words + head words.
    """
    try:
        nlp = get_nlp()
    except:
        return []

    doc = nlp(text)
    found = set()

    # Known scope terms we're looking for
    SCOPE_TERMS = {"environmental", "environment", "labour", "labor", "health", "safety"}
    HEAD_TERMS = {"measure", "measures", "standard", "standards", "law", "laws",
                  "legislation", "protection", "policy", "policies"}

    # Method 1: Check noun chunks
    for chunk in doc.noun_chunks:
        chunk_text = chunk.text.lower()
        chunk_lemmas = {t.lemma_.lower() for t in chunk}

        # If chunk contains a head word, extract scope words from it
        if chunk_lemmas & HEAD_TERMS:
            for token in chunk:
                lemma = token.lemma_.lower()
                if lemma in SCOPE_TERMS or token.text.lower() in SCOPE_TERMS:
                    normalized = NORMALIZE.get(lemma, lemma)
                    found.add(normalized)

    # Method 2: Look for patterns like "health, safety or environmental measures"
    for match in re.finditer(r'((?:(?:environmental|labour|labor|health|safety)[,\s]+(?:and\s+|or\s+)?)+)(?:measures?|standards?|laws?|legislation)', text, re.IGNORECASE):
        scope_part = match.group(1)
        for word in re.findall(r'(environmental|labour|labor|health|safety)', scope_part, re.IGNORECASE):
            normalized = NORMALIZE.get(word.lower(), word.lower())
            found.add(normalized)

    return sorted(found)

def extract_bindingness(text: str) -> str:
    """
    Classify bindingness using dependency parsing.
    Looks for modal verbs and their negation patterns.
    """
    text_lower = text.lower()

    # Check regex patterns first for additional markers
    # Mandatory: binding obligations
    if re.search(r'\b(shall ensure|will ensure)\b', text_lower):
        return "mandatory"
    # Hortatory: best-effort
    if re.search(r'\bstrive to ensure\b', text_lower):
        return "hortatory"

    try:
        nlp = get_nlp()
    except:
        # Fallback to regex-only
        if re.search(r'\b(shall not|must not|may not)\b', text_lower):
            return "mandatory"
        if re.search(r'\bshould not\b', text_lower):
            return "hortatory"
        if re.search(r'(recognize the unacceptability|do not encourage)', text_lower):
            return "aspirational"
        return "aspirational"

    doc = nlp(text)

    # Find modal auxiliaries and check for negation
    for token in doc:
        if token.pos_ == "AUX" and token.lemma_.lower() in ["shall", "must", "may"]:
            # Check if followed by "not"
            for child in token.children:
                if child.dep_ == "neg" or child.text.lower() == "not":
                    return "mandatory"
            # Check next token
            if token.i + 1 < len(doc) and doc[token.i + 1].text.lower() == "not":
                return "mandatory"

        if token.pos_ == "AUX" and token.lemma_.lower() == "should":
            for child in token.children:
                if child.dep_ == "neg" or child.text.lower() == "not":
                    return "hortatory"
            if token.i + 1 < len(doc) and doc[token.i + 1].text.lower() == "not":
                return "hortatory"

    # Aspirational patterns
    if re.search(r'(recognize the unacceptability|do not encourage)', text_lower):
        return "aspirational"

    return "aspirational"
