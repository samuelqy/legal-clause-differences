"""Sentence extraction and Level-3 keyword tagging (Xiang et al. Steps 1 and 5).

Two pieces of the baseline pipeline survive into the generic comparison tool:
its sentence segmentation, and its Category-3 (EDIT Level-3) keyword tagging.
The score-band classification that Xiang et al. built on top of the tags is
dropped — it exists to harvest a high-precision dataset by discarding most
candidates, and this tool keeps every matched pair instead (§7.3).

The baseline's first-word-dropping bug is fixed here (see `strip_enumeration`).
"""

import re

# Xiang et al. split on periods for the finer of their two granularities. The
# baseline segments the two sides differently (one broken, one unbroken); that
# asymmetry is not reproduced — a comparison view must segment both sides the
# same way or the partition is not symmetric.
_SENTENCE_SPLIT = re.compile(r"\.")

# An enumeration marker opening a sentence: "(a)", "(iv)", "2)", "b.".
# The bracket or trailing "." is REQUIRED: without it the pattern matches any
# short word ("The", "No", "Any") and re-creates the very bug it fixes.
_ENUMERATION = re.compile(
    r"^(?:\((?:\d{1,3}|[a-zA-Z]|[ivxlIVXL]{1,5})\)"      # (1) (a) (iv)
    r"|(?:\d{1,3}|[a-zA-Z]|[ivxlIVXL]{1,5})[.)])$")       # 1. a) iv.



def strip_enumeration(sentence: str) -> tuple:
    """Drop a leading enumeration marker. Returns (sentence, dropped).

    The baseline wrote `if len(sent[0]) <= 3: sent = sent.split(' ', 1)[1]`.
    `sent[0]` is the first CHARACTER, so the length test is always true and the
    first word of every sentence is dropped (~3.7% of sentences visibly
    damaged, per the algorithm notes). The intent was to strip list markers, so
    that is what this does: the leading token goes only when it is short AND
    actually looks like a marker.
    """
    parts = sentence.split(" ", 1)
    if len(parts) == 2 and _ENUMERATION.match(parts[0]):
        return parts[1].strip(), True
    return sentence, False


def split_sentences(article_text: str, min_words: int = 1) -> list:
    """Segment an article into sentences, keeping each one's char offsets.

    Returns [{"text", "char_start", "char_end", "enumeration_stripped"}], with
    offsets into `article_text` so the view can highlight in the original.
    """
    sentences = []
    cursor = 0
    for chunk in _SENTENCE_SPLIT.split(article_text):
        start = cursor
        cursor += len(chunk) + 1  # + the period the split consumed

        stripped = chunk.strip()
        if not stripped:
            continue
        # Offsets of the stripped chunk inside the original text.
        offset = start + chunk.index(stripped)
        text, dropped = strip_enumeration(stripped)
        if dropped:
            offset += len(stripped) - len(text)
        if len(text.split()) < min_words:
            continue
        sentences.append({
            "text": text,
            "char_start": offset,
            "char_end": offset + len(text),
            "enumeration_stripped": dropped,
        })
    return sentences


# ---------------------------------------------------------------------------
# Level-3 keyword tagging
# ---------------------------------------------------------------------------

def build_keyword_index(keywords2level: dict, clause_type: str) -> dict:
    """keyword -> {"l3": set, "l4": set}, restricted to one Level-2 clause type.

    A keyword can sit under several paths ("health" appears under both the
    Preamble and the Exceptions branches). Restricting to the clause type being
    compared is what makes the tag mean "which sub-topic of THIS clause type",
    which is the only reading under which two tags are comparable. NLS has no
    keywords under its own Level-2 label, so its index is empty.
    """
    index = {}
    for keyword, paths in keywords2level.items():
        in_type = [p for p in paths if p[1] == clause_type]
        l3 = {p[2] for p in in_type if p[2]}
        l4 = {p[3] for p in in_type if len(p) > 3 and p[3]}
        if l3 or l4:
            index[keyword] = {"l3": l3, "l4": l4}
    return index


def _keyword_pattern(keyword: str) -> re.Pattern:
    return re.compile(rf"\b{re.escape(keyword)}\b", re.IGNORECASE)


def compile_keyword_index(index: dict) -> list:
    """Precompile the index into [(keyword, pattern, labels)]: matching is the hot loop."""
    return [(kw, _keyword_pattern(kw), labels) for kw, labels in index.items()]


def tag_sentence(sentence: str, compiled_index: list) -> dict:
    """Fired keywords and their Level-3 / Level-4 labels for one sentence.

    Whole-word matching, unlike the baseline's bare substring test, so
    "health" no longer fires inside "healthcare". Returns sorted lists:
    {"keywords": [...], "l3": [...], "l4": [...]}.
    """
    keywords, l3, l4 = set(), set(), set()
    for keyword, pattern, labels in compiled_index:
        if pattern.search(sentence):
            keywords.add(keyword)
            l3 |= labels["l3"]
            l4 |= labels["l4"]
    return {"keywords": sorted(keywords), "l3": sorted(l3), "l4": sorted(l4)}


def tag_l3(sentence: str, compiled_index: list) -> set:
    """Level-3 labels only (the 0819 interface)."""
    return set(tag_sentence(sentence, compiled_index)["l3"])


AGREEMENT_EQUAL = "equal"
AGREEMENT_PARTIAL = "partial"
AGREEMENT_DISJOINT = "disjoint"
AGREEMENT_ONE_SIDED = "one_sided"
AGREEMENT_ABSENT = "absent"


def agreement(tags_a: set, tags_b: set) -> tuple:
    """Level-3 agreement between two tagged sentences. Returns (label, iou).

    `absent` (neither sentence carries a Level-3 keyword) is kept distinct from
    `disjoint` (both are tagged, and the tags do not overlap): the first says
    the tagger has nothing to offer about this pair, the second is a real
    signal that the two sentences are about different sub-topics. Collapsing
    them would read as disagreement where there is only silence.
    """
    if not tags_a and not tags_b:
        return AGREEMENT_ABSENT, None
    if not tags_a or not tags_b:
        return AGREEMENT_ONE_SIDED, 0.0
    iou = len(tags_a & tags_b) / len(tags_a | tags_b)
    if tags_a == tags_b:
        return AGREEMENT_EQUAL, iou
    if iou > 0:
        return AGREEMENT_PARTIAL, iou
    return AGREEMENT_DISJOINT, iou
