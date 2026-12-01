"""Ch 6 cross-encoder reranking of embedding candidates (method 3b).

The bi-encoder of method 3 compares two independently computed vectors, which
cannot represent the polarity contrast the bindingness dimension turns on
("shall not" vs. "should not"). Its measured behaviour on the 132 clauses is a
ranking failure rather than a retrieval failure: the marker-bearing span is in
the top-10 candidates 96% of the time but ranked first only 68% of the time.

This stage rescores those already-retrieved candidates with Qwen3-Reranker, a
cross-encoder that reads (definition, chunk) jointly with full cross-attention.
It therefore inherits the bi-encoder's recall ceiling by construction — the
candidate pool is never widened here — and can only convert recall into
precision. That is the intended comparison.

Candidates are the union of the bare and instruct top-k from the embedding run,
deduplicated by character span, so the reranker is not handed one variant's
ordering as a prior.

Usage (from the repo root):
    python3 -m src.evidence.rerank_evidence --model Qwen/Qwen3-Reranker-0.6B --tag qwen3_rerank_0_6b
"""

import argparse
import json
import time
from pathlib import Path

from src.data.paths import MNT_ROOT

# The reranker's query side takes a task instruction; this mirrors the
# instruct template used for the bi-encoder so the two are asked the same thing.
INSTRUCTION = (
    "Given a definition of a legal-clause property, retrieve the span of "
    "clause text that evidences it"
)


def main():
    parser = argparse.ArgumentParser(description="Ch 6 cross-encoder reranking")
    parser.add_argument("--candidates", default="evidence_embed_qwen3_8b.json",
                        help="Embedding-run JSON under THESIS_MNT/evidence/")
    parser.add_argument("--model", default="Qwen/Qwen3-Reranker-0.6B")
    parser.add_argument("--tag", default="qwen3_rerank_0_6b")
    parser.add_argument("--batch-size", type=int, default=64)
    args = parser.parse_args()

    ev_dir = MNT_ROOT / "evidence"
    src = json.load(open(ev_dir / args.candidates))
    definitions = src["meta"]["definitions"]

    # --- Collect candidate pairs -----------------------------------------
    # jobs[i] = (result_idx, dimension, label); pairs[i] = (query, chunk)
    jobs, pairs, cand_spans = [], [], []
    for ri, r in enumerate(src["results"]):
        for dim, labs in r["evidence"].items():
            for lab, variants in labs.items():
                seen, cands = set(), []
                for variant in ("bare", "instruct"):
                    for c in variants.get(variant, []):
                        key = (c["char_start"], c["char_end"])
                        if key not in seen:
                            seen.add(key)
                            cands.append(c)
                if not cands:
                    continue
                jobs.append((ri, dim, lab))
                cand_spans.append(cands)
                query = definitions[dim][lab]
                pairs.append([(query, c["quote"]) for c in cands])

    flat = [p for group in pairs for p in group]
    print(f"{len(jobs)} (clause, label) groups, {len(flat)} candidate pairs to score")

    # --- Score ------------------------------------------------------------
    from sentence_transformers import CrossEncoder

    t0 = time.time()
    model = CrossEncoder(
        args.model,
        model_kwargs={"dtype": "bfloat16", "attn_implementation": "sdpa"},
        device="cuda",
    )
    model.max_length = 512
    print(f"Loaded {args.model} in {time.time() - t0:.1f}s")

    t0 = time.time()
    scores = model.predict(flat, batch_size=args.batch_size, show_progress_bar=True,
                           prompt=INSTRUCTION)
    print(f"Scored {len(flat)} pairs in {time.time() - t0:.1f}s")

    # --- Reassemble -------------------------------------------------------
    results = [
        {k: v for k, v in r.items() if k != "evidence"} | {"evidence": {}}
        for r in src["results"]
    ]
    pos = 0
    for (ri, dim, lab), cands in zip(jobs, cand_spans):
        group = scores[pos: pos + len(cands)]
        pos += len(cands)
        ranked = sorted(
            (
                {
                    "quote": c["quote"],
                    "char_start": c["char_start"],
                    "char_end": c["char_end"],
                    "article": c["article"],
                    "rerank_score": round(float(s), 4),
                    "cosine": c["cosine"],
                }
                for c, s in zip(cands, group)
            ),
            key=lambda d: -d["rerank_score"],
        )
        results[ri]["evidence"].setdefault(dim, {})[lab] = {"reranked": ranked}

    out = ev_dir / f"evidence_{args.tag}.json"
    with open(out, "w") as f:
        json.dump(
            {
                "meta": {
                    "task": "ch6_crossencoder_rerank_evidence",
                    "reranker": args.model,
                    "candidate_source": args.candidates,
                    "candidate_pool": "union of bare and instruct top-k, deduplicated by span",
                    "instruction": INSTRUCTION,
                    "n_groups": len(jobs),
                    "n_pairs": len(flat),
                    "definitions": definitions,
                },
                "results": results,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )
    print(f"Saved to {out}")


if __name__ == "__main__":
    main()
