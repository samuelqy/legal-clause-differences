"""Ch 6 rule/lexicon evidence baseline (method 2).

Deterministic pattern matching, no model. For each of the 132 NLS clauses and
each dimension, the lexicon of the *assigned* value is matched in the clause
text and each match is extended to its enclosing punctuation-delimited
segment. Spans are cut from the original string by character offset, so they
are verbatim and correctly attributed by construction; the only mechanical
check this method can fail is non-degeneracy, and the interesting numbers are
coverage (how many (clause, label) pairs get any span at all) and the manual
support judgment.

Output mirrors extract_evidence.py exactly (evidence[dim] = {"items": [...]}),
so the mechanical-check aggregation in ch6_stats.py consumes it unchanged.

Usage (from the repo root):
    python3 -m src.evidence.rule_evidence [--config src/evidence/configs/0822_rule.yaml]

or via the runner:
    bash src/evidence/scripts/run_evidence_rule.sh
"""

import argparse
import json
import re
from pathlib import Path

import yaml

from src.data import load_nls_clauses
from src.data.paths import MNT_ROOT

DEFAULT_CONFIG = Path(__file__).parent / "configs" / "0822_rule.yaml"
DIMENSIONS = ("scope", "bindingness")


# ---------------------------------------------------------------------------
# Matching
# ---------------------------------------------------------------------------

def term_regex(term: str) -> re.Pattern:
    """Word-boundary, case-insensitive, whitespace-flexible, plural-tolerant."""
    parts = [re.escape(w) for w in term.split()]
    return re.compile(r"\b" + r"\s+".join(parts) + r"s?\b", re.IGNORECASE)


def segments(text: str) -> list[tuple[int, int]]:
    """Punctuation-delimited segments as (char_start, char_end), stripped.

    Split on . ; and newlines only — commas are kept inside, so enumerations
    ("health, safety or environmental measures") stay in one segment. Colons
    are also kept inside so a lead-in ("recognise that:") is not severed from
    its operative list items.
    """
    spans = []
    for m in re.finditer(r"[^.;\n]+", text):
        seg = m.group()
        lead = len(seg) - len(seg.lstrip())
        trail = len(seg) - len(seg.rstrip())
        if m.end() - trail > m.start() + lead:
            spans.append((m.start() + lead, m.end() - trail))
    return spans


def enclosing_span(text, segs, m_start, m_end, max_words, window):
    """The segment containing the match; a word window fallback if too long."""
    seg = next(((s, e) for s, e in segs if s <= m_start < e), (m_start, m_end))
    if len(text[seg[0]: seg[1]].split()) <= max_words:
        return seg
    # Window fallback, clamped to the segment so it never crosses a . ; boundary.
    words = [(seg[0] + w.start(), seg[0] + w.end())
             for w in re.finditer(r"\S+", text[seg[0]: seg[1]])]
    idx = [i for i, (s, e) in enumerate(words) if e > m_start and s < m_end]
    lo, hi = max(0, idx[0] - window), min(len(words) - 1, idx[-1] + window)
    return (words[lo][0], words[hi][1])


def merge_spans(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[list[int]] = []
    for s, e in sorted(spans):
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return [tuple(m) for m in merged]


def locate(text, patterns, seg_cfg):
    """All merged evidence spans for one (clause, label), plus matched terms."""
    segs = segments(text)
    spans, matched = [], []
    for term in patterns:
        for m in term_regex(term).finditer(text):
            spans.append(enclosing_span(
                text, segs, m.start(), m.end(),
                seg_cfg["max_segment_words"], seg_cfg["window_words"]))
            matched.append(term)
    return merge_spans(spans), sorted(set(matched), key=matched.index)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Ch 6 rule/lexicon evidence baseline")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output", help="Override config output path")
    parser.add_argument("--limit", type=int, help="Pilot over the first N clauses")
    args = parser.parse_args()

    cfg = yaml.safe_load(open(args.config))
    for key in ("output", "limit"):
        if getattr(args, key) is not None:
            cfg[key] = getattr(args, key)
    lexicons = {"scope": cfg["scope_lexicon"], "bindingness": cfg["bindingness_patterns"]}
    seg_cfg = cfg["segmentation"]

    clauses = load_nls_clauses()
    if cfg.get("limit"):
        clauses = clauses[: cfg["limit"]]
    print(f"Loaded {len(clauses)} NLS clauses (config: {args.config})")

    results = []
    stats = {dim: {"pairs": 0, "covered": 0, "spans": 0, "words": 0} for dim in DIMENSIONS}
    for clause in clauses:
        text = clause["article_text"]
        assigned = {
            "scope": [s.strip() for s in clause["scope"].split(",") if s.strip()],
            "bindingness": [clause["bindingness"]],
        }
        record = {
            "document_name": clause["document_name"],
            "article_num": clause["article_num"],
            "article_link": clause["article_link"],
            "scope": assigned["scope"],
            "bindingness": clause["bindingness"],
            "evidence": {},
        }
        for dim in DIMENSIONS:
            items = []
            for label in assigned[dim]:
                patterns = lexicons[dim].get(label)
                if patterns is None:  # label outside the defined set
                    continue
                spans, matched = locate(text, patterns, seg_cfg)
                st = stats[dim]
                st["pairs"] += 1
                st["covered"] += bool(spans)
                st["spans"] += len(spans)
                st["words"] += sum(len(text[s:e].split()) for s, e in spans)
                items.append({
                    "label": label,
                    "spans": [
                        {
                            "quote": text[s:e],
                            "article": clause["article_num"],
                            "char_start": s,
                            "char_end": e,
                        }
                        for s, e in spans
                    ],
                    "rationale": (
                        f"Lexicon terms {matched} matched for '{label}'; each match "
                        "extended to its enclosing punctuation-delimited segment."
                        if matched else
                        f"No lexicon term for '{label}' matched in the clause text."
                    ),
                })
            record["evidence"][dim] = {"parse_error": False, "items": items}
        results.append(record)

    print("\nRule baseline complete:")
    for dim in DIMENSIONS:
        st = stats[dim]
        cov = 100 * st["covered"] / st["pairs"] if st["pairs"] else 0.0
        mean_w = st["words"] / st["spans"] if st["spans"] else 0.0
        print(f"  {dim}: {st['covered']}/{st['pairs']} (clause, label) pairs covered "
              f"({cov:.1f}%), {st['spans']} spans, {mean_w:.1f} words/span")

    out_path = Path(cfg["output"])
    out_path = out_path if out_path.is_absolute() else MNT_ROOT / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(
            {
                "meta": {
                    "task": "ch6_rule_lexicon_evidence",
                    "config": str(args.config),
                    "scope_lexicon": lexicons["scope"],
                    "bindingness_patterns": lexicons["bindingness"],
                    "segmentation": seg_cfg,
                    "n_clauses": len(clauses),
                    "limit": cfg.get("limit"),
                },
                "results": results,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )
    print(f"\nSaved to {out_path}")


if __name__ == "__main__":
    main()
