"""Ch 7 pipeline, step 1: sentence pairing and keyword tagging.

Keeps Xiang et al.'s Step 4 (sentence pairing) and replaces Steps 0, 3 and 5:

  Step 0  random per-category document sampling  -> pair selection by clause type
  Step 3  greedy article alignment at cos >= 0.7 -> alignment IS the shared L2 label
  Step 4  similarity matrix + greedy matching    -> KEPT, plus unmatched surfaced
  Step 5  score-band STYLISTIC/RELEVANT/IRRELEVANT -> Level-3 agreement, nothing dropped

Dropping Step 3 is a semantic choice, not a shortcut: the baseline's embedding
alignment doubles as a filter that silently discards article pairs which share
a label but read very differently, and for a comparison tool those are exactly
the interesting pairs.

Two config styles:
  `sampling:` (0819)  seeded random sample of article pairs per type; output in
                      the 0819 shape (each pair carries both article records).
  `pools:` (0907)     every pair in one country's pool of the generic types,
                      plus every pair of the resolved NLS clauses; output in the
                      compact shape (articles stored once, pairs refer to them
                      by article_id and sentence index). With
                      `pools.generic.selected_pairs` (dataset B) the pairs are
                      the ones `rank_pairs.py` kept, over the corpus-wide pool.
                      With `pools.treaty_pairs` (dataset T) the pairs are the
                      aligned articles of whole treaty pairs.

Near-identical pairs (0912): with `pairing.near_identical_to_matched: true`
a pair above `identical_min` whose two texts are not the same string is
moved from `identical` to `matched` with `near_identical: true`, so it gets
an LLM analysis instead of being shown as identical. Literal equality is
exact string equality of the segmented sentence texts; no normalisation.

Usage (from the repo root):
    python3 -m src.tool.pipeline.pair_sentences [--config src/tool/runs/0917_final/0917_a_30b.yaml]
"""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch
import yaml

from src.data import load_keywords2level
from src.data.paths import MNT_ROOT
from src.tool.pipeline.build_pairs import (
    NLS_CLAUSE_TYPE, build_manifest_pairs, build_nls_pairs, build_pairs,
    build_pool_pairs, build_selected_pairs, build_treaty_pairs,
)
from src.tool.pipeline.segment import (
    agreement, build_keyword_index, compile_keyword_index, split_sentences,
    tag_sentence,
)

DEFAULT_CONFIG = Path(__file__).parents[1] / "runs" / "0917_final" / "0917_a_30b.yaml"


def resolve_output(path_str: str) -> Path:
    p = Path(path_str)
    return p if p.is_absolute() else MNT_ROOT / p


# ---------------------------------------------------------------------------
# Embedding (Xiang et al. Step 2)
# ---------------------------------------------------------------------------

def embed_sentences(sentences: list, cfg: dict) -> np.ndarray:
    """Legal-BERT embeddings, mean-pooled over tokens and L2-normalized.

    Mean pooling reproduces what sentence-transformers does when it wraps a
    plain BERT checkpoint, which is how the baseline encoded its sentences.
    Normalizing here makes the later cosine similarity a plain dot product.
    """
    from transformers import AutoModel, AutoTokenizer

    emb_cfg = cfg["embedding"]
    device = emb_cfg.get("device", "cuda" if torch.cuda.is_available() else "cpu")
    if device == "cuda" and not torch.cuda.is_available():
        print("  ! cuda requested but unavailable, embedding on cpu")
        device = "cpu"
    tokenizer = AutoTokenizer.from_pretrained(emb_cfg["model"])
    model = AutoModel.from_pretrained(emb_cfg["model"]).to(device).eval()

    vectors = []
    batch_size = emb_cfg["batch_size"]
    for start in range(0, len(sentences), batch_size):
        batch = sentences[start : start + batch_size]
        encoded = tokenizer(batch, padding=True, truncation=True,
                            max_length=emb_cfg["max_seq_length"],
                            return_tensors="pt").to(device)
        with torch.no_grad():
            hidden = model(**encoded).last_hidden_state
        mask = encoded["attention_mask"].unsqueeze(-1).float()
        pooled = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1e-9)
        vectors.append(torch.nn.functional.normalize(pooled, dim=1).cpu().numpy())
        if (start // batch_size) % 20 == 0:
            print(f"  embedded {min(start + batch_size, len(sentences))}/{len(sentences)}",
                  flush=True)
    if not vectors:
        return np.zeros((0, model.config.hidden_size), dtype=np.float32)
    return np.vstack(vectors).astype(np.float32)


def _cache_path(cfg: dict) -> Path | None:
    cache_dir = cfg["embedding"].get("cache_dir")
    if not cache_dir:
        return None
    slug = re.sub(r"[^A-Za-z0-9]+", "_", cfg["embedding"]["model"]).strip("_").lower()
    return resolve_output(cache_dir) / f"{slug}_L{cfg['embedding']['max_seq_length']}.npz"


def embed_with_cache(unique: list, cfg: dict) -> np.ndarray:
    """Embed only the sentences the cache does not hold, then extend the cache.

    The cache is one .npz per (embedding model, max_seq_length) under
    `embedding.cache_dir`, keyed by sentence text, so a rerun or a second
    dataset over the same corpus does not re-embed.
    """
    path = _cache_path(cfg)
    cached_texts, cached_vecs = [], None
    if path and path.exists():
        data = np.load(path, allow_pickle=False)
        cached_texts, cached_vecs = list(data["texts"]), data["vectors"]
        print(f"  embedding cache: {len(cached_texts)} sentences in {path}")
    row_of = {t: i for i, t in enumerate(cached_texts)}
    missing = [t for t in unique if t not in row_of]
    print(f"  {len(unique) - len(missing)} cached, {len(missing)} to embed", flush=True)
    new_vecs = embed_sentences(missing, cfg) if missing else None
    if missing and path:
        all_texts = cached_texts + missing
        all_vecs = new_vecs if cached_vecs is None else np.vstack([cached_vecs, new_vecs])
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez(path, texts=np.array(all_texts, dtype=object).astype(str), vectors=all_vecs)
        print(f"  embedding cache written: {len(all_texts)} sentences")
    # Assemble in `unique` order.
    out = np.zeros((len(unique), (cached_vecs if cached_vecs is not None else new_vecs).shape[1]),
                   dtype=np.float32)
    new_row = {t: i for i, t in enumerate(missing)}
    for i, t in enumerate(unique):
        out[i] = cached_vecs[row_of[t]] if t in row_of else new_vecs[new_row[t]]
    return out


# ---------------------------------------------------------------------------
# Sentence pairing (Xiang et al. Step 4)
# ---------------------------------------------------------------------------

def match_sentences(scores: np.ndarray, identical_min: float,
                    match_min: float, match_max: float) -> tuple:
    """Greedy one-to-one sentence matching. Returns (identical, matched).

    Two greedy passes over the similarity matrix, highest score first, each
    sentence usable once: the baseline's Step 4D. Near-identical pairs are
    taken first and consume their sentences, so they cannot be re-matched;
    whatever neither pass claims is left over as one-sided text.
    """
    used_a, used_b = set(), set()

    def greedy(candidates):
        taken = []
        for score, i, j in sorted(candidates, key=lambda c: -c[0]):
            if i in used_a or j in used_b:
                continue
            used_a.add(i)
            used_b.add(j)
            taken.append((i, j, float(score)))
        return taken

    rows, cols = scores.shape
    all_cells = [(scores[i, j], i, j) for i in range(rows) for j in range(cols)]
    identical = greedy([c for c in all_cells if c[0] > identical_min])
    matched = greedy([c for c in all_cells if match_min <= c[0] < match_max])
    return identical, matched


# ---------------------------------------------------------------------------
# Selection
# ---------------------------------------------------------------------------

def select_pairs(cfg: dict) -> tuple:
    """Return (articles, pairs, selection_stats, clause_types) for either config style."""
    if "pools" in cfg and cfg["pools"].get("treaty_pairs"):
        tp = cfg["pools"]["treaty_pairs"]
        print(f"Treaty pairs ({len(tp['pairs'])}, articles >= {tp['min_chars']} chars):")
        articles, pairs, stats = build_treaty_pairs(tp["pairs"], tp["min_chars"])
        if tp.get("manifest"):
            # 0917: the frozen T manifest (select_pairs.py) must list exactly
            # the aligned article pairs the rule produces; otherwise the data
            # or the alignment rule changed under the run.
            m_path = resolve_output(tp["manifest"])
            frozen = {(p["clause_type"], p["a"], p["b"]) for p in json.load(open(m_path))["pairs"]}
            now = {(p["clause_type"], p["a"], p["b"]) for p in pairs}
            if frozen != now:
                raise SystemExit(f"treaty-pair alignment differs from the frozen manifest "
                                 f"{m_path}: {len(now - frozen)} new, {len(frozen - now)} missing")
            print(f"  matches the frozen manifest {tp['manifest']} ({len(pairs)} pairs)")
        clause_types = sorted({p["clause_type"] for p in pairs})
        return articles, pairs, stats, clause_types
    if "pools" in cfg:
        gen = cfg["pools"]["generic"]
        clause_types = list(gen["clause_types"])
        print(f"Generic pool ({gen.get('country_code') or 'all treaties'}, "
              f"{gen['min_chars']}-{gen['max_chars']} chars):")
        if cfg["pools"].get("selection_manifest"):
            # 0917 dataset A: the frozen seeded sample (select_pairs.py) of the
            # country pool and of the NLS pool; the manifest decides the pairs.
            nls_on = bool(cfg["pools"].get("nls", {}).get("enabled"))
            print(f"  selection manifest {cfg['pools']['selection_manifest']}"
                  + (" (with NLS pool)" if nls_on else ""))
            articles, pairs, stats = build_manifest_pairs(
                manifest_path=cfg["pools"]["selection_manifest"], clause_types=clause_types,
                min_chars=gen["min_chars"], max_chars=gen["max_chars"],
                country_code=gen.get("country_code"), nls_enabled=nls_on)
            if nls_on:
                clause_types.append(NLS_CLAUSE_TYPE)
            return articles, pairs, stats, clause_types
        if gen.get("selected_pairs"):
            articles, pairs, stats = build_selected_pairs(
                clause_types=clause_types, min_chars=gen["min_chars"],
                max_chars=gen["max_chars"], selected_path=gen["selected_pairs"])
        else:
            articles, pairs, stats = build_pool_pairs(
                clause_types=clause_types, min_chars=gen["min_chars"],
                max_chars=gen["max_chars"], country_code=gen.get("country_code"),
                sample=gen.get("sample"))
        if cfg["pools"].get("nls", {}).get("enabled"):
            print("NLS pool:")
            nls_articles, nls_pairs, nls_stats = build_nls_pairs()
            articles.update(nls_articles)
            pairs += nls_pairs
            stats[NLS_CLAUSE_TYPE] = nls_stats
            clause_types.append(NLS_CLAUSE_TYPE)
        return articles, pairs, stats, clause_types

    sampling = cfg["sampling"]
    print(f"Sampling article pairs (seed {sampling['seed']}):")
    sampled, stats = build_pairs(
        clause_types=sampling["clause_types"], n_pairs=sampling["pairs_per_type"],
        seed=sampling["seed"], min_chars=sampling["min_chars"],
        max_chars=sampling["max_chars"])
    articles, pairs = {}, []
    for p in sampled:
        for side in ("a", "b"):
            articles.setdefault(p[side]["article_id"], p[side])
        pairs.append({"pair_id": p["pair_id"], "clause_type": p["clause_type"],
                      "a": p["a"]["article_id"], "b": p["b"]["article_id"]})
    return articles, pairs, stats, list(sampling["clause_types"])


def apply_limit(pairs: list, limit) -> list:
    """Keep the first `limit` pairs per clause type (pilot runs)."""
    if not limit:
        return pairs
    kept, seen = [], Counter()
    for p in pairs:
        if seen[p["clause_type"]] < limit:
            kept.append(p)
            seen[p["clause_type"]] += 1
    return kept


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Ch 7 sentence pairing + keyword tagging")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output", help="Override config sentence_pairs_output")
    parser.add_argument("--limit", type=int, help="Override config limit (pilot run)")
    args = parser.parse_args()

    cfg = yaml.safe_load(open(args.config))
    if args.output:
        cfg["sentence_pairs_output"] = args.output
    if args.limit is not None:
        cfg["limit"] = args.limit

    articles, pairs, selection_stats, clause_types = select_pairs(cfg)
    pairs = apply_limit(pairs, cfg.get("limit"))
    used = {p[s] for p in pairs for s in ("a", "b")}
    articles = {k: v for k, v in articles.items() if k in used}
    print(f"\n{len(pairs)} article pairs over {len(articles)} articles\n")

    # --- Segment and tag (Step 1 + Step 5 replacement) --------------------
    keywords2level = load_keywords2level()
    indices, vocab_size = {}, {}
    for ct in clause_types:
        index = build_keyword_index(keywords2level, ct)
        indices[ct] = compile_keyword_index(index)
        vocab_size[ct] = len(index)
    print("Keyword vocabulary per clause type: "
          + ", ".join(f"{ct}={n}" for ct, n in vocab_size.items()))

    # An article can carry more than one clause-type label (National Treatment
    # and MFN share 35 Canadian articles), so it is tagged once per type it is
    # paired under. `clause_type` keeps the first type in config order;
    # `clause_types` lists all of them.
    article_types = defaultdict(set)
    for p in pairs:
        for side in ("a", "b"):
            article_types[p[side]].add(p["clause_type"])

    seg_cfg = cfg["segmentation"]
    n_stripped = 0
    for aid, art in articles.items():
        types = [ct for ct in clause_types if ct in article_types[aid]]
        sentences = split_sentences(art["article_text"], min_words=seg_cfg["min_words"])
        for s in sentences:
            by_type = {ct: tag_sentence(s["text"], indices[ct]) for ct in types}
            s["tags_by_type"] = by_type
            for field in ("keywords", "l3", "l4"):
                s[field] = sorted(set().union(*(t[field] for t in by_type.values())))
            n_stripped += s["enumeration_stripped"]
        art["clause_type"] = types[0]
        art["clause_types"] = types
        art["sentences"] = sentences
    shared = sum(1 for a in articles.values() if len(a["clause_types"]) > 1)
    if shared:
        print(f"{shared} articles carry more than one clause-type label and are "
              f"counted under each")

    # --- Embed every unique sentence once (Step 2) -------------------------
    unique = sorted({s["text"] for art in articles.values() for s in art["sentences"]})
    print(f"\nEmbedding {len(unique)} unique sentences ({cfg['embedding']['model']}):",
          flush=True)
    vectors = embed_with_cache(unique, cfg)
    row_of = {text: i for i, text in enumerate(unique)}

    # --- Pair, tag, partition (Step 4 + Step 5 replacement) ----------------
    pairing = cfg["pairing"]
    records = []
    per_type = defaultdict(lambda: {"article_pairs": 0, "identical": 0, "matched": 0,
                                    "near_identical": 0, "unmatched": 0,
                                    "l3_agreement": Counter(), "unique_matched": set()})
    for p in pairs:
        sents_a = articles[p["a"]]["sentences"]
        sents_b = articles[p["b"]]["sentences"]
        st = per_type[p["clause_type"]]
        st["article_pairs"] += 1
        if not sents_a or not sents_b:
            records.append({**p, "identical": [], "matched": [],
                            "unmatched_a": list(range(len(sents_a))),
                            "unmatched_b": list(range(len(sents_b)))})
            st["unmatched"] += len(sents_a) + len(sents_b)
            continue
        vec_a = vectors[[row_of[s["text"]] for s in sents_a]]
        vec_b = vectors[[row_of[s["text"]] for s in sents_b]]
        scores = vec_a @ vec_b.T
        identical, matched = match_sentences(
            scores, pairing["identical_min"], pairing["match_min"], pairing["match_max"])
        near = []
        if pairing.get("near_identical_to_matched"):
            exact = [(i, j, s) for i, j, s in identical
                     if sents_a[i]["text"] == sents_b[j]["text"]]
            near = [(i, j, s) for i, j, s in identical
                    if sents_a[i]["text"] != sents_b[j]["text"]]
            identical = exact
            matched = matched + near
        near_keys = {(i, j) for i, j, _ in near}

        matched_records = []
        ct = p["clause_type"]
        for i, j, score in matched:
            label, iou = agreement(set(sents_a[i]["tags_by_type"][ct]["l3"]),
                                   set(sents_b[j]["tags_by_type"][ct]["l3"]))
            st["l3_agreement"][label] += 1
            st["unique_matched"].add((sents_a[i]["text"], sents_b[j]["text"]))
            rec = {"i": i, "j": j, "score": round(score, 6),
                   "l3_agreement": label, "l3_iou": iou}
            if (i, j) in near_keys:
                rec["near_identical"] = True
                st["near_identical"] += 1
            matched_records.append(rec)
        used_a = {i for i, _, _ in identical} | {i for i, _, _ in matched}
        used_b = {j for _, j, _ in identical} | {j for _, j, _ in matched}
        record = {
            **p,
            "identical": [[i, j, round(score, 6)] for i, j, score in identical],
            "matched": matched_records,
            "unmatched_a": [i for i in range(len(sents_a)) if i not in used_a],
            "unmatched_b": [j for j in range(len(sents_b)) if j not in used_b],
        }
        st["identical"] += len(identical)
        st["matched"] += len(matched)
        st["unmatched"] += len(record["unmatched_a"]) + len(record["unmatched_b"])
        records.append(record)

    # --- Report ------------------------------------------------------------
    total_sentences = sum(len(a["sentences"]) for a in articles.values())
    tagged = sum(1 for a in articles.values() for s in a["sentences"] if s["keywords"])
    per_type_out = {}
    for ct in clause_types:
        st = per_type[ct]
        sel = selection_stats.get(ct, {})
        arts = [a for a in articles.values() if ct in a["clause_types"]]
        per_type_out[ct] = {
            "eligible_treaties": sel.get("eligible_treaties"),
            "eligible_articles": sel.get("eligible_articles"),
            "treaties_with_multiple_articles": sel.get("treaties_with_multiple_articles"),
            "article_pairs_available": sel.get("article_pairs_available",
                                               sel.get("article_pairs", sel.get("sampled_pairs"))),
            "article_pairs": st["article_pairs"],
            "treaties_used": len({a["treaty_id"] for a in arts}),
            "articles_used": len(arts),
            "articles_shared_with_other_types": sum(1 for a in arts if len(a["clause_types"]) > 1),
            "sentences": sum(len(a["sentences"]) for a in arts),
            "keyword_vocabulary": vocab_size[ct],
            "sentences_with_keyword": sum(1 for a in arts for s in a["sentences"]
                                          if s["tags_by_type"][ct]["keywords"]),
            "identical": st["identical"],
            "matched": st["matched"],
            "near_identical": st["near_identical"],
            "unique_matched": len(st["unique_matched"]),
            "unmatched": st["unmatched"],
            "l3_agreement": dict(st["l3_agreement"]),
        }
    all_unique = set().union(*(st["unique_matched"] for st in per_type.values())) if per_type else set()
    totals = {
        "article_pairs": len(records),
        "articles": len(articles),
        "sentences": total_sentences,
        "unique_sentences": len(unique),
        "enumeration_stripped": n_stripped,
        "sentences_with_keyword": tagged,
        "articles_shared_with_other_types": shared,
        "identical": sum(st["identical"] for st in per_type.values()),
        "matched": sum(st["matched"] for st in per_type.values()),
        "near_identical": sum(st["near_identical"] for st in per_type.values()),
        "unique_matched": len(all_unique),
        "unmatched": sum(st["unmatched"] for st in per_type.values()),
    }
    print(f"\n{total_sentences} sentences ({len(unique)} unique), "
          f"{n_stripped} enumeration markers stripped, {tagged} carry a keyword")
    print(f"{'clause type':<34}{'pairs':>7}{'ident':>7}{'match':>8}{'near':>6}{'uniq':>8}{'unmatch':>9}")
    for ct, st in per_type_out.items():
        print(f"{ct[:33]:<34}{st['article_pairs']:>7}{st['identical']:>7}{st['matched']:>8}"
              f"{st['near_identical']:>6}{st['unique_matched']:>8}{st['unmatched']:>9}")
    print(f"{'all':<34}{totals['article_pairs']:>7}{totals['identical']:>7}"
          f"{totals['matched']:>8}{totals['near_identical']:>6}{totals['unique_matched']:>8}"
          f"{totals['unmatched']:>9}")

    out_path = resolve_output(cfg["sentence_pairs_output"])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        json.dump({
            "meta": {
                "task": "ch7_sentence_pairing",
                "schema": "compact_v1",
                "config": str(args.config),
                "embedding_model": cfg["embedding"]["model"],
                "segmentation": seg_cfg,
                "pairing": pairing,
                "selection": cfg.get("pools") or cfg.get("sampling"),
                "limit": cfg.get("limit"),
                "clause_types": clause_types,
                "n_article_pairs": len(records),
                "n_articles": len(articles),
            },
            "stats": {
                "selection": selection_stats,
                "per_clause_type": per_type_out,
                "totals": totals,
            },
            "articles": articles,
            "pairs": records,
        }, f, indent=1, ensure_ascii=False)
    print(f"\nSaved to {out_path}")


if __name__ == "__main__":
    main()
