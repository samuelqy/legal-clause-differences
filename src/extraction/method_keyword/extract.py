"""
Keyword matching method for scope and bindingness extraction.
"""

import re

SCOPE_KEYWORDS = {
    "environmental": ["environmental", "environment"],
    "labour": ["labour", "labor"],
    "health": ["health"],
    "safety": ["safety"],
}

def extract_scope(text: str) -> list[str]:
    """Extract scope using keyword matching."""
    text_lower = text.lower()
    found = set()
    for scope, keywords in SCOPE_KEYWORDS.items():
        for kw in keywords:
            if kw in text_lower:
                found.add(scope)
                break
    return sorted(found)

def extract_bindingness(text: str) -> str:
    """Classify bindingness using regex patterns."""
    text_lower = text.lower()
    # Mandatory: binding prohibitions or obligations
    if re.search(r'\b(shall not|must not|may not|shall ensure|will ensure)\b', text_lower):
        return "mandatory"
    # Hortatory: best-effort / should language
    if re.search(r'\b(should not|strive to ensure)\b', text_lower):
        return "hortatory"
    # Aspirational: recognition statements
    if re.search(r'(recognize the unacceptability|do not encourage)', text_lower):
        return "aspirational"
    return "aspirational"
