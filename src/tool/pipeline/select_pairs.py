"""Ch 7 pipeline, step 0 (0917): freeze the article-pair selection of a dataset.

Writes the selection manifest that step 1 (`pair_sentences.py`) reads, so
that the three models of the final run see exactly the same article pairs
and nothing is sampled per model or per run. The manifest is authoritative:
its `pairs` list is what gets paired and generated; `stats` records the
eligible population each type was drawn from, the requested size and any
shortfall. Which dataset is frozen follows from the config:

  dataset A   `pools.selection_manifest` (output) + `pools.generic.sample`
              {article_pairs_per_type, seed} and, when the NLS pool is on,
              `pools.nls.sample` {article_pairs}. The eligible population is
              A's usual one: every cross-treaty pair of the five generic
              types inside the country pool (party ISO code, length bounds)
              and every pair of the resolved NLS clauses. Sampling: the
              eligible pairs of each type are sorted by (clause type,
              article id A, article id B), then `random.Random(seed).sample`
              draws `n` of them without replacement, one RNG walked through
              the types in config order (generic types, then NLS). A type
              with fewer than `n` eligible pairs keeps them all and records
              the shortfall; nothing is duplicated.
  dataset B   `pools.generic.selected_pairs` (output) + `pools.generic.freeze`
              {source, pairs_per_type}: the first `pairs_per_type` pairs per
              type of the source ranking file (`rank_pairs.py` output, in
              rank order) are copied. No re-ranking, no sampling.
  dataset T   `pools.treaty_pairs.manifest` (output): the aligned article
              pairs `build_treaty_pairs` produces for the listed treaty
              pairs are recorded; step 1 later checks it reproduces them.

An existing manifest is never overwritten unless `--force` is given.

Usage (from the repo root):
    python3 -m src.tool.pipeline.select_pairs --config src/tool/runs/0917_final/0917_a_30b.yaml
"""

import argparse
import hashlib
import json
import random
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import yaml

from src.data.paths import MNT_ROOT
from src.tool.pipeline.build_pairs import (
    NLS_CLAUSE_TYPE, build_nls_pairs, build_pool_pairs, build_treaty_pairs,
)


def resolve_output(path_str: str) -> Path:
    p = Path(path_str)
    return p if p.is_absolute() else MNT_ROOT / p


def implementation_sha256() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def sort_key(p: dict) -> tuple:
    return (p["clause_type"], p["a"], p["b"])


def sample_type(rng: random.Random, clause_type: str, eligible: list, n: int) -> tuple:
    """Sorted eligible pairs -> n sampled without replacement, in sorted order."""
    eligible = sorted(eligible, key=sort_key)
    if n >= len(eligible):
        chosen = list(eligible)
    else:
        chosen = sorted(rng.sample(eligible, n), key=sort_key)
    prefix = clause_type.replace(" ", "_").replace("-", "_").lower()
    if clause_type == NLS_CLAUSE_TYPE:
        prefix = "nls"
    pairs = [{"pair_id": f"{prefix}_{k:05d}", "clause_type": clause_type, "a": p["a"], "b": p["b"]}
             for k, p in enumerate(chosen)]
    stats = {"eligible_pairs": len(eligible), "requested_pairs": n, "selected_pairs": len(pairs),
             "shortfall": max(0, n - len(pairs))}
    return pairs, stats


def freeze_a(cfg: dict, config_path: Path) -> dict:
    pools = cfg["pools"]
    gen = pools["generic"]
    sample = gen["sample"]
    seed = int(sample["seed"])
    n_generic = int(sample["article_pairs_per_type"])
    nls_cfg = pools.get("nls") or {}
    rng = random.Random(seed)
    print(f"Dataset A selection: seed {seed}, {n_generic} pairs per generic type")
    _arts, all_pairs, pool_stats = build_pool_pairs(
        clause_types=gen["clause_types"], min_chars=gen["min_chars"],
        max_chars=gen["max_chars"], country_code=gen.get("country_code"))
    by_type = defaultdict(list)
    for p in all_pairs:
        by_type[p["clause_type"]].append(p)
    pairs, stats = [], {}
    for ct in gen["clause_types"]:
        type_pairs, st = sample_type(rng, ct, by_type.get(ct, []), n_generic)
        pairs += type_pairs
        stats[ct] = {**st, "eligible_treaties": pool_stats[ct]["eligible_treaties"],
                     "eligible_articles": pool_stats[ct]["eligible_articles"],
                     "treaties_with_multiple_articles":
                         pool_stats[ct]["treaties_with_multiple_articles"]}
    if nls_cfg.get("enabled"):
        n_nls = int((nls_cfg.get("sample") or {}).get("article_pairs", n_generic))
        _a, nls_pairs, nls_stats = build_nls_pairs()
        type_pairs, st = sample_type(rng, NLS_CLAUSE_TYPE, nls_pairs, n_nls)
        pairs += type_pairs
        stats[NLS_CLAUSE_TYPE] = {**st, "eligible_treaties": nls_stats["eligible_treaties"],
                                  "eligible_articles": nls_stats["eligible_articles"],
                                  "treaties_with_multiple_articles":
                                      nls_stats["treaties_with_multiple_articles"],
                                  "unresolved_clauses": nls_stats["unresolved_clauses"]}
    return {
        "meta": {
            "task": "ch7_dataset_a_selection",
            "dataset": "A",
            "written": datetime.now(timezone.utc).isoformat(),
            "config": str(config_path),
            "seed": seed,
            "article_pairs_per_type": n_generic,
            "nls_article_pairs": stats.get(NLS_CLAUSE_TYPE, {}).get("requested_pairs"),
            "method": ("eligible pairs of each type sorted by (clause type, article id A, "
                       "article id B); random.Random(seed).sample(n) without replacement, one "
                       "RNG walked through the types in config order (generic types, then NLS); "
                       "a type with fewer than n eligible pairs keeps them all"),
            "population": {"country_code": gen.get("country_code"), "min_chars": gen["min_chars"],
                           "max_chars": gen["max_chars"], "clause_types": list(gen["clause_types"]),
                           "nls_enabled": bool(nls_cfg.get("enabled"))},
            "implementation": "src/tool/pipeline/select_pairs.py",
            "implementation_sha256": implementation_sha256(),
            "n_pairs": len(pairs),
        },
        "stats": stats,
        "pairs": pairs,
    }


def freeze_b(cfg: dict, config_path: Path) -> dict:
    gen = cfg["pools"]["generic"]
    fz = gen["freeze"]
    n = int(fz["pairs_per_type"])
    src_path = resolve_output(fz["source"])
    source = json.load(open(src_path))
    print(f"Dataset B selection: first {n} ranked pairs per type of {src_path}")
    seen = Counter()
    pairs, stats = [], {}
    for p in source["pairs"]:
        ct = p["clause_type"]
        if ct not in gen["clause_types"]:
            continue
        if seen[ct] < n:
            pairs.append({"pair_id": p["pair_id"], "clause_type": ct, "a": p["a"], "b": p["b"],
                          "rank": p.get("rank"), "score": p.get("score")})
            seen[ct] += 1
    ranked = Counter(p["clause_type"] for p in source["pairs"])
    for ct in gen["clause_types"]:
        src_st = source["stats"].get(ct, {})
        stats[ct] = {"eligible_pairs": src_st.get("article_pairs"), "ranked_pairs_kept": ranked[ct],
                     "requested_pairs": n, "selected_pairs": seen[ct],
                     "shortfall": max(0, n - seen[ct]), "cutoff_score": src_st.get("cutoff_score")}
    return {
        "meta": {
            "task": "ch7_dataset_b_selection",
            "dataset": "B",
            "written": datetime.now(timezone.utc).isoformat(),
            "config": str(config_path),
            "source": str(src_path),
            "source_meta": source.get("meta"),
            "pairs_per_type": n,
            "method": "first pairs_per_type pairs per type of the source ranking in its rank "
                      "order (the ranking's treaty cap and tie-break apply); no re-ranking",
            "implementation": "src/tool/pipeline/select_pairs.py",
            "implementation_sha256": implementation_sha256(),
            "n_pairs": len(pairs),
        },
        "stats": stats,
        "pairs": pairs,
    }


def freeze_t(cfg: dict, config_path: Path) -> dict:
    tp = cfg["pools"]["treaty_pairs"]
    print(f"Dataset T selection: {len(tp['pairs'])} treaty pairs, articles >= {tp['min_chars']} chars")
    _arts, pairs, stats = build_treaty_pairs(tp["pairs"], tp["min_chars"])
    per_type = Counter(p["clause_type"] for p in pairs)
    return {
        "meta": {
            "task": "ch7_dataset_t_selection",
            "dataset": "T",
            "written": datetime.now(timezone.utc).isoformat(),
            "config": str(config_path),
            "treaty_pairs": tp["pairs"],
            "min_chars": tp["min_chars"],
            "method": "every article of each treaty; aligned by shared Level-2 label, else by "
                      "equal case-folded title (build_pairs.build_treaty_pairs); deterministic",
            "implementation": "src/tool/pipeline/select_pairs.py",
            "implementation_sha256": implementation_sha256(),
            "n_pairs": len(pairs),
        },
        "stats": {**{ct: {"selected_pairs": n} for ct, n in sorted(per_type.items())},
                  "treaty_pairs": stats["treaty_pairs"]},
        "pairs": [{"pair_id": p["pair_id"], "clause_type": p["clause_type"], "a": p["a"],
                   "b": p["b"], "treaty_pair": p["treaty_pair"], "alignment": p["alignment"]}
                  for p in pairs],
    }


def main():
    parser = argparse.ArgumentParser(description="Ch 7 freeze the article-pair selection")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--force", action="store_true", help="overwrite an existing manifest")
    args = parser.parse_args()
    cfg = yaml.safe_load(open(args.config))
    pools = cfg.get("pools") or {}
    if pools.get("treaty_pairs"):
        out = resolve_output(pools["treaty_pairs"]["manifest"])
        manifest = freeze_t(cfg, args.config)
    elif pools.get("selection_manifest"):
        out = resolve_output(pools["selection_manifest"])
        manifest = freeze_a(cfg, args.config)
    elif (pools.get("generic") or {}).get("freeze"):
        out = resolve_output(pools["generic"]["selected_pairs"])
        manifest = freeze_b(cfg, args.config)
    else:
        raise SystemExit("config has no selection to freeze (selection_manifest, generic.freeze "
                         "or treaty_pairs.manifest)")
    if out.exists() and not args.force:
        raise SystemExit(f"{out} exists; the frozen selection is not rewritten without --force")
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w") as f:
        json.dump(manifest, f, indent=1, ensure_ascii=False)
    print(f"\n{manifest['meta']['n_pairs']} pairs")
    for ct, st in manifest["stats"].items():
        if isinstance(st, dict) and "selected_pairs" in st:
            extra = f" (shortfall {st['shortfall']})" if st.get("shortfall") else ""
            print(f"  {ct:<34} {st['selected_pairs']:>6}" +
                  (f" of {st['eligible_pairs']:,} eligible" if st.get("eligible_pairs") else "") + extra)
    print(f"Saved to {out}")


if __name__ == "__main__":
    main()
