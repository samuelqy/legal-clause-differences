"""Ch 6 embedding-similarity evidence localization (method 3).

Brute force by design: every candidate chunk of every clause is embedded, and
every chunk is scored against every label definition. No pruning, no retrieval
index — 132 clauses is small enough that exhaustive scoring is cheaper to
justify in the write-up than any approximation.

Pipeline:
  1. Chunk each clause mechanically — punctuation splits plus 3..10 word
     sliding windows. Chunks are cut from the original string by character
     offset, so they are verbatim by construction.
  2. Deduplicate chunk *text* corpus-wide before embedding. The corpus is
     standardized clauses, so ~70% of chunks recur across treaties; identical
     text yields identical embeddings, making this lossless.
  3. Embed unique chunks once with Qwen3-Embedding (document side, no prompt).
  4. Embed the 7 label definitions twice — bare, and with the Qwen3 instruct
     prefix. The query side is 7 texts, so both variants are free, and the
     choice of whether an instruction belongs in the "no prompting" comparator
     stays open for the write-up.
  5. Score every (chunk, definition) pair by cosine, then rank each clause's
     own chunks against the labels Chapter 5 assigned to it.

The chunk embedding matrix is saved alongside the scores. Re-ranking,
re-thresholding and new definition wordings all reload it on CPU, so this
script needs a GPU exactly once.

Usage (from the repo root):
    python3 -m src.evidence.embed_evidence [--config src/evidence/configs/0816_embed.yaml]
"""

import argparse
import json
import re
import time
from pathlib import Path

import numpy as np
import torch
import yaml

from src.data import load_nls_clauses
from src.data.paths import MNT_ROOT

DEFAULT_CONFIG = Path(__file__).parent / "configs" / "0816_embed.yaml"

# Label definitions, kept verbatim from the method-1 prompt templates
# (prompts/scope_evidence.txt, prompts/bindingness_evidence.txt) so the two
# methods are compared against the same notion of what each label means.
SCOPE_DEFINITIONS = {
    "environmental": "environmental protection, environmental laws or measures",
    "labour": "labour standards, labour laws, workers' rights",
    "health": "public health, health measures",
    "safety": "safety standards, safety measures",
}

BINDINGNESS_DEFINITIONS = {
    "mandatory": (
        "Binding legal obligations using imperative modal verbs. Parties are "
        "legally prohibited from lowering standards. Key markers: \"shall not\", "
        "\"shall\", \"may not\", \"must not\", \"will ensure\", \"no party may\""
    ),
    "hortatory": (
        "Expectations or best-effort obligations. Softer language creating "
        "political/moral commitments rather than strict legal duties. Key "
        "markers: \"should not\", \"should\", \"shall endeavour\", \"strive to ensure\""
    ),
    "aspirational": (
        "Weakest form — merely acknowledges that lowering standards is "
        "inappropriate. No operative obligation, only recognition statements. "
        "Key markers: \"recognise that it is inappropriate\", \"do not encourage\", "
        "\"recognize the unacceptability\""
    ),
}

DIMENSIONS = {"scope": SCOPE_DEFINITIONS, "bindingness": BINDINGNESS_DEFINITIONS}

# Qwen3-Embedding is instruction-aware on the query side only. Documents are
# embedded bare; see config_sentence_transformers.json in the model repo.
INSTRUCT_TEMPLATE = (
    "Instruct: Given a definition of a legal-clause property, retrieve the "
    "span of clause text that evidences it\nQuery:{text}"
)


# ---------------------------------------------------------------------------
# Chunking
# ---------------------------------------------------------------------------

def chunk_clause(text: str, win_min: int, win_max: int) -> list[tuple[int, int]]:
    """Return (char_start, char_end) for every candidate chunk of `text`.

    Offsets index the original string, so text[start:end] is verbatim with the
    clause's own spacing and punctuation preserved.
    """
    spans: set[tuple[int, int]] = set()

    # Punctuation-based segments.
    for m in re.finditer(r"[^.;:]+", text):
        seg = m.group()
        lead = len(seg) - len(seg.lstrip())
        trail = len(seg) - len(seg.rstrip())
        start, end = m.start() + lead, m.end() - trail
        if end > start:
            spans.add((start, end))

    # Sliding word windows.
    words = [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]
    for n in range(win_min, win_max + 1):
        for i in range(len(words) - n + 1):
            spans.add((words[i][0], words[i + n - 1][1]))

    return sorted(spans)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Ch 6 embedding-similarity evidence")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--limit", type=int, help="Pilot over the first N clauses")
    parser.add_argument("--model", help="Override config model (size comparison)")
    parser.add_argument("--tag", help="Suffix for the output filenames, e.g. qwen3_0.6b")
    args = parser.parse_args()

    cfg = yaml.safe_load(open(args.config))
    if args.model:
        cfg["model"] = args.model
    if args.tag:
        cfg["output"] = f"evidence_embed_{args.tag}.json"
        cfg["embeddings_output"] = f"evidence_embed_{args.tag}_vectors.npz"
    win_min, win_max = cfg["chunking"]["window_min"], cfg["chunking"]["window_max"]
    top_k = cfg["top_k"]

    clauses = load_nls_clauses()
    if args.limit:
        clauses = clauses[: args.limit]
    print(f"Loaded {len(clauses)} NLS clauses (config: {args.config})")

    # --- 1. Chunk every clause, recording offsets -------------------------
    per_clause_spans = [chunk_clause(c["article_text"], win_min, win_max) for c in clauses]

    # --- 2. Deduplicate chunk text corpus-wide ----------------------------
    text_to_id: dict[str, int] = {}
    unique_texts: list[str] = []
    per_clause_ids: list[list[int]] = []
    for clause, spans in zip(clauses, per_clause_spans):
        body = clause["article_text"]
        ids = []
        for start, end in spans:
            frag = body[start:end]
            cid = text_to_id.get(frag)
            if cid is None:
                cid = len(unique_texts)
                text_to_id[frag] = cid
                unique_texts.append(frag)
            ids.append(cid)
        per_clause_ids.append(ids)

    n_total = sum(len(s) for s in per_clause_spans)
    print(f"Chunks: {n_total} total, {len(unique_texts)} unique "
          f"({100 * (1 - len(unique_texts) / n_total):.1f}% deduplicated)")

    # --- 3. Embed ---------------------------------------------------------
    from sentence_transformers import SentenceTransformer

    t0 = time.time()
    model = SentenceTransformer(
        cfg["model"],
        model_kwargs={"dtype": "bfloat16", "attn_implementation": "sdpa"},
        tokenizer_kwargs={"padding_side": "left"},
        device="cuda",
    )
    # Chunks are <= win_max words and definitions are one sentence; the model's
    # 32k default would pad to a ruinous length.
    model.max_seq_length = cfg["max_seq_length"]
    print(f"Loaded {cfg['model']} in {time.time() - t0:.1f}s "
          f"(dim={model.get_sentence_embedding_dimension()})")

    t0 = time.time()
    chunk_emb = model.encode(
        unique_texts,
        batch_size=cfg["batch_size"],
        normalize_embeddings=True,
        show_progress_bar=True,
        convert_to_numpy=True,
    )
    print(f"Embedded {len(unique_texts)} unique chunks in {time.time() - t0:.1f}s")

    # Query side: 7 definitions, embedded bare and with the instruct prefix.
    labels = [(dim, lab, text) for dim, defs in DIMENSIONS.items() for lab, text in defs.items()]
    bare = [t for _, _, t in labels]
    instructed = [INSTRUCT_TEMPLATE.format(text=t) for t in bare]
    def_emb = {
        "bare": model.encode(bare, normalize_embeddings=True, convert_to_numpy=True),
        "instruct": model.encode(instructed, normalize_embeddings=True, convert_to_numpy=True),
    }

    # --- 4. Score and rank ------------------------------------------------
    label_index = {(dim, lab): i for i, (dim, lab, _) in enumerate(labels)}
    results = []
    for clause, spans, ids in zip(clauses, per_clause_spans, per_clause_ids):
        body = clause["article_text"]
        sub = chunk_emb[ids]  # (n_chunks_this_clause, dim)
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
            "n_chunks": len(ids),
            "evidence": {},
        }
        for dim, labs in assigned.items():
            record["evidence"][dim] = {}
            for lab in labs:
                col = label_index.get((dim, lab))
                if col is None:  # label outside the defined set
                    continue
                record["evidence"][dim][lab] = {}
                for variant, emb in def_emb.items():
                    sims = sub @ emb[col]
                    order = np.argsort(-sims)[:top_k]
                    record["evidence"][dim][lab][variant] = [
                        {
                            "quote": body[spans[i][0]: spans[i][1]],
                            "char_start": int(spans[i][0]),
                            "char_end": int(spans[i][1]),
                            "article": clause["article_num"],
                            "cosine": round(float(sims[i]), 4),
                        }
                        for i in order
                    ]
        results.append(record)

    # --- 5. Save ----------------------------------------------------------
    out_dir = MNT_ROOT / "evidence"
    out_dir.mkdir(parents=True, exist_ok=True)

    scores_path = out_dir / cfg["output"]
    with open(scores_path, "w") as f:
        json.dump(
            {
                "meta": {
                    "task": "ch6_embedding_similarity_evidence",
                    "config": str(args.config),
                    "model": cfg["model"],
                    "embedding_dim": int(chunk_emb.shape[1]),
                    "chunking": cfg["chunking"],
                    "max_seq_length": cfg["max_seq_length"],
                    "top_k": top_k,
                    "n_clauses": len(clauses),
                    "n_chunks_total": n_total,
                    "n_chunks_unique": len(unique_texts),
                    "definitions": {d: DIMENSIONS[d] for d in DIMENSIONS},
                    "instruct_template": INSTRUCT_TEMPLATE,
                },
                "results": results,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )
    print(f"Saved scores to {scores_path}")

    # Embeddings, so re-ranking never needs the GPU again.
    emb_path = out_dir / cfg["embeddings_output"]
    np.savez_compressed(
        emb_path,
        chunk_embeddings=chunk_emb.astype(np.float16),
        chunk_texts=np.array(unique_texts, dtype=object),
        definition_labels=np.array([f"{d}:{l}" for d, l, _ in labels]),
        definition_embeddings_bare=def_emb["bare"].astype(np.float16),
        definition_embeddings_instruct=def_emb["instruct"].astype(np.float16),
        clause_chunk_ids=np.array([np.array(i) for i in per_clause_ids], dtype=object),
        clause_chunk_spans=np.array([np.array(s) for s in per_clause_spans], dtype=object),
    )
    print(f"Saved embeddings to {emb_path} "
          f"({emb_path.stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
