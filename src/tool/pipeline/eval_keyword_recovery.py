"""Ch 7 pipeline, step 5, experiment 1: keyword recovery.

Question: when the two sentences of a matched pair fire different keyword
sets, does the model's explanation mention the keywords that differ?

The keyword tags were withheld from the prompt, so this is an independent
check. Eligible pairs are the non-identical matched pairs in clause types
that have a keyword vocabulary (General Exception has none; NLS has none)
whose fired-keyword sets differ. For each, the symmetric difference of the two
keyword sets is matched against the explanation text only (quotes excluded),
as case-folded whole-word lemma sequences. Any-keyword and all-keyword
recovery are reported per clause type and overall, in two rows by
`same_meaning`. Pairs with a missing or unparsable explanation count as
non-recovery and are reported separately.

Lemmatizer: spaCy en_core_web_sm when importable; otherwise a suffix stemmer
(-ies -> y, -es, -s, -ed, -ing), recorded in the output.

Usage (from the repo root):
    python3 -m src.tool.pipeline.eval_keyword_recovery [--config src/tool/runs/0917_final/0917_a_30b.yaml]
"""

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

import yaml

from src.data.paths import MNT_ROOT

DEFAULT_CONFIG = Path(__file__).parents[1] / "runs" / "0917_final" / "0917_a_30b.yaml"
_TOKEN = re.compile(r"[a-z0-9]+")


def resolve_output(path_str: str) -> Path:
    p = Path(path_str)
    return p if p.is_absolute() else MNT_ROOT / p


# ---------------------------------------------------------------------------
# Lemmatization
# ---------------------------------------------------------------------------

def _suffix_stem(token: str) -> str:
    for suffix, repl in (("ies", "y"), ("sses", "ss"), ("ing", ""), ("ed", ""),
                         ("es", ""), ("s", "")):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            return token[: -len(suffix)] + repl
    return token


class Lemmatizer:
    def __init__(self, prefer: str = "spacy"):
        self.name = "suffix_stemmer"
        self._nlp = None
        if prefer == "spacy":
            try:
                import spacy
                self._nlp = spacy.load("en_core_web_sm", disable=["parser", "ner"])
                self.name = "spacy:en_core_web_sm"
            except Exception:  # not installed, or model missing
                self._nlp = None

    def lemmas(self, text: str) -> list:
        text = text.lower()
        if self._nlp is not None:
            return [t.lemma_.lower() for t in self._nlp(text) if _TOKEN.fullmatch(t.text)]
        return [_suffix_stem(t) for t in _TOKEN.findall(text)]


def contains_sequence(haystack: list, needle: list) -> bool:
    if not needle:
        return False
    n = len(needle)
    return any(haystack[i : i + n] == needle for i in range(len(haystack) - n + 1))


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------

def new_bucket():
    return {"eligible": 0, "evaluable": 0, "missing": 0, "any": 0, "all": 0,
            "keywords_total": 0, "keywords_recovered": 0}


def evaluate(analyses: list, clause_types: set, lemmatizer: Lemmatizer) -> dict:
    """buckets[clause_type][same_meaning] -> counts, plus per-pair rows."""
    buckets = defaultdict(lambda: defaultdict(new_bucket))
    rows = []
    for a in analyses:
        # One analysis per (sentence pair, clause type); its keywords are the
        # ones of its own clause type's vocabulary.
        for ct in [a["clause_type"]]:
            if ct not in clause_types:
                continue
            ka, kb = set(a.get("keywords_a", [])), set(a.get("keywords_b", []))
            diff = sorted(ka ^ kb)
            if not diff:
                continue
            # `same_meaning` is unknown for a parse error; such pairs go to a
            # third row so that neither same_meaning row absorbs them.
            sm = "unparsed" if a.get("parse_error") else str(bool(a.get("same_meaning")))
            b = buckets[ct][sm]
            b["eligible"] += 1
            explanation = a.get("explanation") or ""
            if a.get("parse_error") or not explanation.strip():
                b["missing"] += 1
                rows.append({"pair_key": a["pair_key"], "clause_type": ct,
                             "same_meaning": None if a.get("parse_error") else a.get("same_meaning"),
                             "differing_keywords": diff, "recovered": [], "evaluable": False})
                continue
            b["evaluable"] += 1
            expl_lemmas = lemmatizer.lemmas(explanation)
            recovered = [kw for kw in diff
                         if contains_sequence(expl_lemmas, lemmatizer.lemmas(kw))]
            b["keywords_total"] += len(diff)
            b["keywords_recovered"] += len(recovered)
            b["any"] += bool(recovered)
            b["all"] += len(recovered) == len(diff)
            rows.append({"pair_key": a["pair_key"], "clause_type": ct,
                         "same_meaning": a.get("same_meaning"), "differing_keywords": diff,
                         "recovered": recovered, "evaluable": True})
    return buckets, rows


def add(into: dict, b: dict):
    for k, v in b.items():
        into[k] += v


def with_rates(b: dict) -> dict:
    ev = b["evaluable"]
    el = b["eligible"]
    return {**b,
            "any_pct_of_evaluable": round(100 * b["any"] / ev, 1) if ev else None,
            "all_pct_of_evaluable": round(100 * b["all"] / ev, 1) if ev else None,
            "any_pct_of_eligible": round(100 * b["any"] / el, 1) if el else None,
            "all_pct_of_eligible": round(100 * b["all"] / el, 1) if el else None,
            "keyword_pct": round(100 * b["keywords_recovered"] / b["keywords_total"], 1)
                           if b["keywords_total"] else None}


def main():
    parser = argparse.ArgumentParser(description="Ch 7 keyword recovery (experiment 1)")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    cfg = yaml.safe_load(open(args.config))
    kr = cfg["keyword_recovery"]

    gen_path = resolve_output(cfg["output"])
    gen = json.load(open(gen_path))
    lemmatizer = Lemmatizer(kr.get("lemmatizer", "spacy"))
    print(f"Loaded {len(gen['analyses'])} unique pairs from {gen_path}; lemmatizer {lemmatizer.name}")

    buckets, rows = evaluate(gen["analyses"], set(kr["clause_types"]), lemmatizer)

    per_type, overall = {}, defaultdict(new_bucket)
    for ct in kr["clause_types"]:
        per_type[ct] = {}
        for sm in ("False", "True", "unparsed"):
            b = buckets[ct][sm]
            per_type[ct][sm] = with_rates(b)
            add(overall[sm], b)
    overall_out = {sm: with_rates(b) for sm, b in overall.items()}

    print(f"\n{'clause type':<32}{'same':>9}{'elig':>7}{'eval':>7}{'miss':>6}{'any%':>8}{'all%':>8}")
    for ct, per_sm in per_type.items():
        for sm, b in per_sm.items():
            if b["eligible"]:
                print(f"{ct:<32}{sm:>9}{b['eligible']:>7}{b['evaluable']:>7}{b['missing']:>6}"
                      f"{b['any_pct_of_evaluable'] or 0:>8.1f}{b['all_pct_of_evaluable'] or 0:>8.1f}")
    for sm, b in overall_out.items():
        if b["eligible"]:
            print(f"{'all':<32}{sm:>9}{b['eligible']:>7}{b['evaluable']:>7}{b['missing']:>6}"
                  f"{b['any_pct_of_evaluable'] or 0:>8.1f}{b['all_pct_of_evaluable'] or 0:>8.1f}")

    out_path = resolve_output(kr["output"])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        json.dump({
            "meta": {
                "task": "ch7_keyword_recovery",
                "config": str(args.config),
                "generation_input": str(gen_path),
                "model": gen["meta"]["model"],
                "prompt_version": gen["meta"].get("prompt_version"),
                "lemmatizer": lemmatizer.name,
                "match_rule": "case-folded whole-word lemma sequence of each keyword in the "
                              "symmetric difference, against the explanation text only",
                "clause_types": kr["clause_types"],
                "n_unique_pairs": len(gen["analyses"]),
            },
            "per_clause_type": per_type,
            "overall": overall_out,
            "pairs": rows,
        }, f, indent=1, ensure_ascii=False)
    print(f"\nSaved to {out_path}")


if __name__ == "__main__":
    main()
