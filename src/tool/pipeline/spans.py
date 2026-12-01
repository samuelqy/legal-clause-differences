"""Verbatim-span location, shared by every stage that grounds text.

Chapter 6 leaves the verbatim-check normalization rules open ("whitespace,
curly quotes, ellipses"). This module fixes them: the primary check is exact,
and two secondary levels fold away artefacts that belong to the source XML
rather than to the model. Offsets always point into the ORIGINAL text, so a
match at any level can still be highlighted.
"""

# The EDIT XML carries curly quotes and dashes and wraps articles across
# lines, so a model that quotes correctly across a line break still misses a
# strict comparison by a newline.
_TRANSLATE = str.maketrans({
    "‘": "'", "’": "'", "“": '"', "”": '"',
    "–": "-", "—": "-", " ": " ",
})

MATCH_EXACT = "exact"
MATCH_NORMALIZED = "normalized"        # + whitespace collapse, quote/dash folding
MATCH_NORMALIZED_CI = "normalized_ci"  # + case folding
MATCH_NONE = "none"
MATCH_LEVELS = (MATCH_EXACT, MATCH_NORMALIZED, MATCH_NORMALIZED_CI)


def _normalize(text: str, fold_case: bool) -> tuple:
    """Normalized text plus, per normalized char, its index in the original."""
    chars, source_index = [], []
    prev_space = False
    for i, raw_char in enumerate(text):
        char = raw_char.translate(_TRANSLATE)
        if char.isspace():
            if prev_space or not chars:  # collapse runs, drop the leading run
                continue
            char, prev_space = " ", True
        else:
            prev_space = False
        chars.append(char.lower() if fold_case else char)
        source_index.append(i)
    while chars and chars[-1] == " ":
        chars.pop()
        source_index.pop()
    return "".join(chars), source_index


def locate(quote: str, text: str) -> tuple:
    """Find `quote` in `text`, loosening one step at a time.

    Returns (match_level, char_start, char_end) with offsets into `text`.
    """
    if not quote:
        return MATCH_NONE, None, None

    idx = text.find(quote)
    if idx >= 0:
        return MATCH_EXACT, idx, idx + len(quote)

    for level, fold_case in ((MATCH_NORMALIZED, False), (MATCH_NORMALIZED_CI, True)):
        haystack, source_index = _normalize(text, fold_case)
        needle, _ = _normalize(quote, fold_case)
        if not needle:
            continue
        pos = haystack.find(needle)
        if pos >= 0:
            return level, source_index[pos], source_index[pos + len(needle) - 1] + 1
    return MATCH_NONE, None, None
