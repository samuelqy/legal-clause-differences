"""Ch 7 pipeline, step 4: NLS packaging.

Joins the 132 NLS clauses (IV gold scope and bindingness), their BIT corpus
identity (129 resolve; the 3 outside the BIT subset are kept with
`treaty_id: null`), and the Chapter 6 evidence spans of one reference run,
and builds the example index the worked examples are picked from: pairs of
clauses with the same gold values, ranked by how much their text differs
(unmatched and non-identical matched sentences from step 1).

Records only per-clause data: clause, treaty, year, scope, bindingness,
evidence. Nothing about design templates is computed or stored (decision of
2026-09-07: the temporal view shows each dimension separately).

Usage (from the repo root):
    python3 -m src.tool.pipeline.package_nls [--config src/tool/runs/0917_final/0917_a_30b.yaml]
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import yaml

from src.data.paths import MNT_ROOT
from src.tool.pipeline.build_pairs import NLS_CLAUSE_TYPE, resolve_nls_clauses
from src.tool.pipeline.explain_differences import check_span

DEFAULT_CONFIG = Path(__file__).parents[1] / "runs" / "0917_final" / "0917_a_30b.yaml"
DIMENSIONS = ("scope", "bindingness")


def resolve_output(path_str: str) -> Path:
    p = Path(path_str)
    return p if p.is_absolute() else MNT_ROOT / p


def evidence_for(result: dict, text: str) -> dict:
    """Chapter 6 evidence items of one clause with located, checked spans."""
    out = {}
    for dim in DIMENSIONS:
        ev = result["evidence"].get(dim, {})
        items = []
        for item in ev.get("items", []) or []:
            items.append({
                "label": item.get("label"),
                "rationale": item.get("rationale", ""),
                "spans": [check_span(sp.get("quote", ""), text) for sp in item.get("spans", [])],
            })
        out[dim] = {"parse_error": bool(ev.get("parse_error")), "items": items}
    return out


def example_index(stage1: dict, clauses: list) -> list:
    """Same-gold-value clause pairs ranked by textual difference.

    For every NLS pair of step 1 whose two clauses carry the same scope set
    and bindingness: the number of unmatched sentences on both sides and of
    non-identical matched sentence pairs. Sorted by (unmatched + matched)
    descending, so the top rows are the same-values / different-text cases.
    """
    by_id = {c["article_id"]: c for c in clauses}
    rows = []
    for p in stage1["pairs"]:
        if p["clause_type"] != NLS_CLAUSE_TYPE:
            continue
        ca, cb = by_id.get(p["a"]), by_id.get(p["b"])
        if not ca or not cb:
            continue
        if sorted(ca["scope"]) != sorted(cb["scope"]) or ca["bindingness"] != cb["bindingness"]:
            continue
        n_unmatched = len(p["unmatched_a"]) + len(p["unmatched_b"])
        n_matched = len(p["matched"])
        rows.append({
            "pair_id": p["pair_id"],
            "a": ca["clause_index"], "b": cb["clause_index"],
            "scope": sorted(ca["scope"]), "bindingness": ca["bindingness"],
            "unmatched_sentences": n_unmatched,
            "non_identical_matched": n_matched,
            "identical": len(p["identical"]),
            "difference_score": n_unmatched + n_matched,
        })
    rows.sort(key=lambda r: (-r["difference_score"], -r["unmatched_sentences"], r["pair_id"]))
    return rows


def main():
    parser = argparse.ArgumentParser(description="Ch 7 NLS packaging")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    cfg = yaml.safe_load(open(args.config))
    pkg = cfg["nls_package"]

    clauses, unresolved = resolve_nls_clauses()
    evidence_path = resolve_output(pkg["evidence_file"])
    evidence_doc = json.load(open(evidence_path))
    ev_by_key = defaultdict(list)
    for r in evidence_doc["results"]:
        ev_by_key[(r["document_name"], str(r["article_num"]))].append(r)
    # Two clauses share (document_name, article_num) in the China-EU CAI, so
    # results are consumed in file order per key.
    consumed = defaultdict(int)

    out_clauses, n_with_evidence = [], 0
    for c in clauses:
        key = (c["document_name"], c["article_num"])
        cands = ev_by_key.get(key, [])
        result = cands[consumed[key]] if consumed[key] < len(cands) else None
        consumed[key] += 1
        rec = {
            "clause_index": c["clause_index"],
            "article_id": c["article_id"],
            "document_name": c["document_name"],
            "treaty_id": c["treaty_id"],
            "treaty_code": c["treaty_code"],
            "year": c["year"],
            "date_signed": c["date_signed"],
            "article_num": c["article_num"],
            "article_link": c["article_link"],
            "text": c["article_text"],
            "scope": sorted(c["scope"]),
            "bindingness": c["bindingness"],
            "resolved": c["resolved"],
            "evidence": evidence_for(result, c["article_text"]) if result else None,
        }
        n_with_evidence += result is not None
        out_clauses.append(rec)

    temporal = [{"clause_index": c["clause_index"], "document_name": c["document_name"],
                 "treaty_id": c["treaty_id"], "year": c["year"],
                 "scope": c["scope"], "bindingness": c["bindingness"]}
                for c in out_clauses]

    stage1 = json.load(open(resolve_output(cfg["sentence_pairs_output"])))
    index = example_index(stage1, clauses)

    out = {
        "meta": {
            "task": "ch7_nls_package",
            "config": str(args.config),
            "evidence_file": str(evidence_path),
            "evidence_model": pkg.get("evidence_model", evidence_doc["meta"].get("model")),
            "sentence_pairs_input": cfg["sentence_pairs_output"],
            "n_clauses": len(out_clauses),
            "n_resolved": sum(c["resolved"] for c in out_clauses),
            "n_with_evidence": n_with_evidence,
            "unresolved": unresolved,
        },
        "clauses": out_clauses,
        "temporal_records": temporal,
        "example_index": index,
    }
    out_path = resolve_output(pkg["output"])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print(f"{len(out_clauses)} clauses, {out['meta']['n_resolved']} resolved, "
          f"{n_with_evidence} with evidence; {len(index)} same-value pairs in the example index")
    if index:
        top = index[0]
        print(f"  top example: clauses {top['a']} and {top['b']} "
              f"({top['bindingness']}, {'+'.join(top['scope'])}): "
              f"{top['unmatched_sentences']} unmatched, {top['non_identical_matched']} matched")
    print(f"Saved to {out_path}")


if __name__ == "__main__":
    main()
