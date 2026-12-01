"""Ch 7 pipeline, dataset B: rank every corpus-wide article pair, keep the top.

Dataset B is the ranked corpus-wide subset: the
five generic clause types over every treaty (about 9.0M cross-treaty article
pairs at 300 to 6,000 chars), scored by edit density and cut to the top
`pairs_per_type` per type with at most `max_per_treaty` pairs per treaty.
Only the kept pairs go through sentence pairing (step 1) and generation
(step 3), so this module never stores a pair record; it stores five small
counts per pair.

Two stages, run in this order (`--config` is required):

  score    for every cross-treaty pair of every type: Legal-BERT cosine over
           the two articles' sentences (vectors from the shared cache), the
           same greedy matching as step 1, and the counts
             matched      non-identical matched sentence pairs, cos in [0.8, 1.0)
             identical    matched pairs with cos > 0.999
             disagree     matched pairs whose fired-keyword sets differ
             sentences    sentences in a plus sentences in b
           -> <ranking.dir>/scores.npz, one block per type
  select   score = matched / sentences
                   + keyword_bonus * disagree / sentences
           sorted descending, walked once per type: a pair is kept when
           both treaties are still under the cap. The score saturates (0.5
           without bonus, when every sentence of both articles is matched
           and non-identical), and 30,000 to 190,000 pairs per type tie at
           the maximum, so ties are broken by `matched` descending (more
           reworded sentences, so more for the LLM step to explain) and
           then by a seeded random draw (`tie_seed`), never by article order.
           -> <ranking.dir>/selected_pairs.json (the pair list step 1 reads)
              <ranking.dir>/ranking.json, ranking.md (score distribution,
              per-type cut-off, kept counts)

Edit density is a selection aid only: it picks the pairs whose sentences
say almost the same thing in different words, which is what the LLM step
explains. It appears in no thesis table.

Usage (from the repo root; the ranking that produced the frozen B list,
`mnt/tool/sel_0917/b_selected_pairs.json`, ran on 2026-09-08 with the config
`0907_b/0907_b.yaml`; that config and its output are not part of this
repository):
    python3 -m src.tool.pipeline.rank_pairs --config <config.yaml> --stage score
    python3 -m src.tool.pipeline.rank_pairs --config <config.yaml> --stage select
"""

import argparse
import json
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import yaml

from src.data import load_keywords2level
from src.tool.pipeline.build_pairs import _count_cross_treaty_pairs, _eligible_articles
from src.tool.pipeline.pair_sentences import embed_with_cache, match_sentences, resolve_output
from src.tool.pipeline.segment import build_keyword_index, compile_keyword_index, split_sentences, tag_sentence



def _slug(clause_type: str) -> str:
    return clause_type.replace(" ", "_").replace("-", "_").lower()


def _out_dir(cfg: dict) -> Path:
    d = resolve_output(cfg["ranking"]["dir"])
    d.mkdir(parents=True, exist_ok=True)
    return d


def _pool(cfg: dict) -> dict:
    """clause type -> eligible articles in the fixed order step 1 uses."""
    gen = cfg["pools"]["generic"]
    if gen.get("country_code"):
        raise ValueError("dataset B ranks the whole corpus: set pools.generic.country_code null")
    by_type = _eligible_articles(set(gen["clause_types"]), gen["min_chars"], gen["max_chars"])
    return {ct: sorted(by_type.get(ct, []),
                       key=lambda a: (a["treaty_name"], a["treaty_id"], str(a["article_num"])))
            for ct in gen["clause_types"]}


# ---------------------------------------------------------------------------
# score
# ---------------------------------------------------------------------------

def _segment_and_tag(cfg: dict, arts: list, compiled_index: list) -> list:
    """Per article: (sentence texts, fired-keyword frozensets), step-1 rules."""
    min_words = cfg["segmentation"]["min_words"]
    out = []
    for a in arts:
        sents = split_sentences(a["article_text"], min_words=min_words)
        texts = [s["text"] for s in sents]
        keys = [frozenset(tag_sentence(t, compiled_index)["keywords"]) for t in texts]
        out.append((texts, keys))
    return out


def score_type(clause_type: str, arts: list, segs: list, vectors: np.ndarray,
               row_of: dict, pairing: dict, log_every: int = 500_000) -> dict:
    """Counts for every cross-treaty pair of one type, as flat int arrays."""
    n = len(arts)
    n_pairs = _count_cross_treaty_pairs(arts)
    idx_a = np.zeros(n_pairs, dtype=np.int32)
    idx_b = np.zeros(n_pairs, dtype=np.int32)
    matched = np.zeros(n_pairs, dtype=np.int16)
    identical = np.zeros(n_pairs, dtype=np.int16)
    disagree = np.zeros(n_pairs, dtype=np.int16)
    sentences = np.zeros(n_pairs, dtype=np.int16)
    treaty = [a["treaty_id"] for a in arts]
    rows = [[row_of[t] for t in texts] for texts, _ in segs]
    vecs = [vectors[r] if r else None for r in rows]
    keys = [k for _, k in segs]
    n_sent = [len(r) for r in rows]

    k = 0
    t0 = time.perf_counter()
    for i in range(n):
        va = vecs[i]
        for j in range(i + 1, n):
            if treaty[i] == treaty[j]:
                continue
            idx_a[k], idx_b[k] = i, j
            sentences[k] = n_sent[i] + n_sent[j]
            vb = vecs[j]
            if va is not None and vb is not None:
                ident, match = match_sentences(
                    va @ vb.T, pairing["identical_min"], pairing["match_min"], pairing["match_max"])
                identical[k] = len(ident)
                matched[k] = len(match)
                disagree[k] = sum(1 for ia, jb, _ in match if keys[i][ia] != keys[j][jb])
            k += 1
            if k % log_every == 0:
                rate = k / (time.perf_counter() - t0)
                print(f"    {k:,}/{n_pairs:,} pairs, {rate:,.0f}/s, "
                      f"{(n_pairs - k) / rate / 60:.1f} min left", flush=True)
    assert k == n_pairs, (k, n_pairs)
    print(f"  {clause_type}: {n_pairs:,} pairs in {time.perf_counter() - t0:.0f} s")
    return {"idx_a": idx_a, "idx_b": idx_b, "matched": matched, "identical": identical,
            "disagree": disagree, "sentences": sentences}


def stage_score(cfg: dict) -> None:
    pool = _pool(cfg)
    keywords2level = load_keywords2level()
    print("Segmenting and tagging:")
    segs, vocab = {}, {}
    for ct, arts in pool.items():
        index = build_keyword_index(keywords2level, ct)
        vocab[ct] = len(index)
        segs[ct] = _segment_and_tag(cfg, arts, compile_keyword_index(index))
        print(f"  {ct}: {len(arts)} articles, {sum(len(t) for t, _ in segs[ct])} sentences, "
              f"{vocab[ct]} keywords")

    unique = sorted({t for ct in pool for texts, _ in segs[ct] for t in texts})
    print(f"\nVectors for {len(unique)} unique sentences ({cfg['embedding']['model']}):")
    vectors = embed_with_cache(unique, cfg)
    row_of = {t: i for i, t in enumerate(unique)}

    print("\nScoring every cross-treaty pair:")
    blocks, meta = {}, {}
    for ct, arts in pool.items():
        block = score_type(ct, arts, segs[ct], vectors, row_of, cfg["pairing"])
        slug = _slug(ct)
        for name, arr in block.items():
            blocks[f"{slug}__{name}"] = arr
        blocks[f"{slug}__article_ids"] = np.array([a["article_id"] for a in arts])
        blocks[f"{slug}__treaty_ids"] = np.array([a["treaty_id"] for a in arts])
        meta[ct] = {
            "slug": slug,
            "treaties": len({a["treaty_id"] for a in arts}),
            "articles": len(arts),
            "sentences": sum(len(t) for t, _ in segs[ct]),
            "article_pairs": int(len(block["matched"])),
            "keyword_vocabulary": vocab[ct],
        }
    out = _out_dir(cfg) / "scores.npz"
    np.savez_compressed(out, **blocks)
    json.dump({
        "written": datetime.now(timezone.utc).isoformat(),
        "config": cfg.get("_config_path"),
        "embedding_model": cfg["embedding"]["model"],
        "segmentation": cfg["segmentation"],
        "pairing": cfg["pairing"],
        "selection": {k: v for k, v in cfg["pools"]["generic"].items()},
        "per_type": meta,
        "totals": {"article_pairs": sum(m["article_pairs"] for m in meta.values()),
                   "articles": sum(m["articles"] for m in meta.values())},
    }, open(_out_dir(cfg) / "scores_meta.json", "w"), indent=1)
    print(f"\nSaved {out} ({out.stat().st_size / 1e6:.0f} MB) and scores_meta.json")


# ---------------------------------------------------------------------------
# select
# ---------------------------------------------------------------------------

def _score(block: dict, keyword_bonus: float) -> np.ndarray:
    sents = np.maximum(block["sentences"].astype(np.float64), 1.0)
    density = block["matched"] / sents
    bonus = block["disagree"] / sents
    return density + keyword_bonus * bonus


def select_type(block: dict, article_ids: np.ndarray, treaty_ids: np.ndarray,
                keyword_bonus: float, pairs_per_type: int, max_per_treaty: int,
                tie_seed: int = 0) -> tuple:
    """Top pairs of one type under the per-treaty cap. Returns (kept, stats)."""
    score = _score(block, keyword_bonus)
    # Highest score first; ties by matched count (descending), then a seeded
    # random draw so the order is fixed across runs but not alphabetical.
    rand = np.random.RandomState(tie_seed).random_sample(len(score))
    order = np.lexsort((rand, -block["matched"].astype(np.int64), -score))
    per_treaty = Counter()
    kept, walked, cutoff = [], 0, None
    for k in order:
        walked += 1
        if score[k] <= 0:
            break
        i, j = int(block["idx_a"][k]), int(block["idx_b"][k])
        ta, tb = str(treaty_ids[i]), str(treaty_ids[j])
        if per_treaty[ta] >= max_per_treaty or per_treaty[tb] >= max_per_treaty:
            continue
        per_treaty[ta] += 1
        per_treaty[tb] += 1
        kept.append({
            "a": str(article_ids[i]), "b": str(article_ids[j]),
            "rank": len(kept) + 1,
            "score": round(float(score[k]), 6),
            "edit_density": round(float(block["matched"][k] / max(int(block["sentences"][k]), 1)), 6),
            "matched": int(block["matched"][k]),
            "identical": int(block["identical"][k]),
            "keyword_disagree": int(block["disagree"][k]),
            "sentences": int(block["sentences"][k]),
        })
        cutoff = float(score[k])
        if len(kept) >= pairs_per_type:
            break
    positive = int((score > 0).sum())
    top = float(score.max()) if len(score) else None
    hist_edges = [0, 0.1, 0.2, 0.3, 0.4, 0.5, 1.0, 10.0]
    hist, _ = np.histogram(score, bins=hist_edges)
    stats = {
        "article_pairs": int(len(score)),
        "pairs_with_positive_score": positive,
        "pairs_walked": walked,
        "kept": len(kept),
        "cutoff_score": round(cutoff, 6) if cutoff is not None else None,
        "max_score": round(top, 6) if top is not None else None,
        "pairs_at_max_score": int((score == top).sum()) if top is not None else 0,
        "kept_at_max_score": sum(1 for p in kept if p["score"] == round(top, 6)),
        "treaties_in_kept": len(per_treaty),
        "treaties_at_cap": sum(1 for v in per_treaty.values() if v >= max_per_treaty),
        "score_histogram": {f"[{lo}, {hi})": int(c) for lo, hi, c in
                            zip(hist_edges[:-1], hist_edges[1:], hist)},
        "kept_mean_matched": round(float(np.mean([p["matched"] for p in kept])), 2) if kept else None,
        "kept_mean_sentences": round(float(np.mean([p["sentences"] for p in kept])), 2) if kept else None,
    }
    return kept, stats


def stage_select(cfg: dict) -> None:
    rk = cfg["ranking"]
    out_dir = _out_dir(cfg)
    data = np.load(out_dir / "scores.npz", allow_pickle=False)
    meta = json.load(open(out_dir / "scores_meta.json"))
    bonus = float(rk.get("keyword_bonus", 0.0))
    n_keep, cap = int(rk["pairs_per_type"]), int(rk["max_per_treaty"])
    tie_seed = int(rk.get("tie_seed", 0))
    print(f"Selecting top {n_keep} per type, at most {cap} per treaty, "
          f"score = matched/sentences + {bonus} * disagree/sentences; "
          f"ties by matched desc, then seed {tie_seed}")

    pairs, stats = [], {}
    print(f"{'clause type':<32}{'pairs':>12}{'score>0':>10}{'kept':>6}{'cutoff':>9}{'treaties':>9}")
    for ct in cfg["pools"]["generic"]["clause_types"]:
        slug = meta["per_type"][ct]["slug"]
        block = {name: data[f"{slug}__{name}"]
                 for name in ("idx_a", "idx_b", "matched", "identical", "disagree", "sentences")}
        kept, st = select_type(block, data[f"{slug}__article_ids"], data[f"{slug}__treaty_ids"],
                               bonus, n_keep, cap, tie_seed)
        for p in kept:
            pairs.append({"pair_id": f"{slug}_{p['rank'] - 1:05d}", "clause_type": ct, **p})
        stats[ct] = st
        print(f"{ct:<32}{st['article_pairs']:>12,}{st['pairs_with_positive_score']:>10,}"
              f"{st['kept']:>6}{st['cutoff_score'] or 0:>9.3f}{st['treaties_in_kept']:>9}")

    selected = {
        "meta": {
            "task": "ch7_dataset_b_selection",
            "written": datetime.now(timezone.utc).isoformat(),
            "config": cfg.get("_config_path"),
            "scores": str(out_dir / "scores.npz"),
            "score": "matched / sentences + keyword_bonus * disagree / sentences",
            "keyword_bonus": bonus,
            "tie_break": "matched descending, then seeded random",
            "tie_seed": tie_seed,
            "pairs_per_type": n_keep,
            "max_per_treaty": cap,
            "pool": meta["per_type"],
        },
        "stats": stats,
        "pairs": pairs,
    }
    sel_path = out_dir / "selected_pairs.json"
    json.dump(selected, open(sel_path, "w"), indent=1)

    lines = ["# Dataset B selection", "",
             f"Written {selected['meta']['written']}. Score = edit density + "
             f"{bonus} x keyword-disagreement density; top {n_keep} per type, "
             f"at most {cap} pairs per treaty; ties by matched count descending, "
             f"then a seeded random draw (seed {tie_seed}).", "",
             "| clause type | article pairs | score > 0 | max score | pairs at max | kept | kept at max | cut-off score | treaties in kept | treaties at cap | mean matched | mean sentences |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for ct, st in stats.items():
        lines.append(f"| {ct} | {st['article_pairs']:,} | {st['pairs_with_positive_score']:,} | "
                     f"{st['max_score']} | {st['pairs_at_max_score']:,} | {st['kept']} | "
                     f"{st['kept_at_max_score']} | {st['cutoff_score']} | {st['treaties_in_kept']} | "
                     f"{st['treaties_at_cap']} | {st['kept_mean_matched']} | {st['kept_mean_sentences']} |")
    lines += ["", "Score histogram (all pairs, per type):", "",
              "| clause type | " + " | ".join(next(iter(stats.values()))["score_histogram"]) + " |",
              "|---|" + "---|" * len(next(iter(stats.values()))["score_histogram"])]
    for ct, st in stats.items():
        lines.append(f"| {ct} | " + " | ".join(f"{v:,}" for v in st["score_histogram"].values()) + " |")
    (out_dir / "ranking.md").write_text("\n".join(lines) + "\n")
    json.dump({"meta": selected["meta"], "stats": stats}, open(out_dir / "ranking.json", "w"), indent=1)
    print(f"\n{len(pairs)} pairs kept. Saved {sel_path}, ranking.json, ranking.md")


def main():
    parser = argparse.ArgumentParser(description="Ch 7 dataset B ranking")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--stage", choices=["score", "select"], required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(open(args.config))
    cfg["_config_path"] = str(args.config)
    {"score": stage_score, "select": stage_select}[args.stage](cfg)


if __name__ == "__main__":
    main()
