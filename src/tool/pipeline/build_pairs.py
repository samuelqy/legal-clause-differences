"""Ch 7 article pair selection: which two clauses get compared.

Two articles form a pair when they carry the same Level-2 clause type (from
`title2level`) and come from two different treaties. Three selectors:

  build_pairs       0819: seeded random sample of `pairs_per_type` per type.
  build_pool_pairs  0907: every cross-treaty pair inside one country's pool
                    (party ISO code, all eligible articles per treaty kept);
                    country_code None = the whole corpus, and `sample` draws
                    a seeded random subset of pairs per type instead of all.
  build_nls_pairs   0907: every pair of the NLS clauses that resolve to a
                    BIT treaty (129 of 132).
  build_selected_pairs  0907, dataset B: the pairs `rank_pairs.py` kept
                    (`pools.generic.selected_pairs`), over the corpus-wide pool.
  build_treaty_pairs  0912, dataset T: two whole treaties side by side. Every
                    article of each treaty; two articles are aligned when they
                    share a Level-2 label, else when their titles are equal
                    (case-folded); the rest stay unaligned and are reported.
  build_manifest_pairs  0917, dataset A (final): the pairs listed in a frozen
                    selection manifest written by `select_pairs.py` (a seeded
                    sample of the country pool and of the NLS pool). The
                    manifest is authoritative; the pool is only used to
                    resolve article records and to report pool sizes.

Runnable on its own to inspect the selection:

    python3 -m src.tool.pipeline.build_pairs --config src/tool/runs/0917_final/0917_a_30b.yaml
"""

import argparse
import json
import random
import re
from collections import defaultdict
from pathlib import Path

import yaml

from src.data import load_articles, load_nls_clauses, load_title2level, load_treaties

NLS_CLAUSE_TYPE = "Non-lowering of Standards (NLS)"

_PARTY_CODE = re.compile(r'<partyisocode n="\d+">([A-Z]{3})</partyisocode>')


def article_id(treaty_id: str, article_num: str) -> str:
    return f"{treaty_id}:{article_num}"


def treaty_party_codes(treaties=None) -> dict:
    """treaty_id -> list of party ISO codes, parsed from the treaty XML.

    The `code` column is the EDIT treaty code (T1991-28), not a country, so
    the parties come from the <partyisocode> elements of `xml_content`.
    """
    treaties = treaties if treaties is not None else load_treaties()
    return {tid: _PARTY_CODE.findall(xml or "")
            for tid, xml in zip(treaties["treaty_id"], treaties["xml_content"])}


def _treaty_year(name: str):
    m = re.search(r"\((\d{4})\)", name or "")
    return int(m.group(1)) if m else None


def _eligible_articles(clause_types: set, min_chars: int, max_chars: int) -> dict:
    """clause type (the L2 name) -> list of article records that could be paired.

    Length bounds drop the two degenerate ends: cross-reference stubs that say
    nothing comparable, and consolidated mega-articles whose text swamps the
    prompt.
    """
    articles = load_articles()
    title2level = load_title2level()
    treaties = load_treaties()
    treaty_name = dict(zip(treaties["treaty_id"], treaties["name"]))
    treaty_code = dict(zip(treaties["treaty_id"], treaties["code"]))
    treaty_date = dict(zip(treaties["treaty_id"], treaties["date_signed"]))

    by_type = defaultdict(list)
    for row in articles:
        text = row["article_text"] or ""
        if not (min_chars <= len(text) <= max_chars):
            continue
        title = (row["article_title"] or "").strip()
        for _l1, l2 in title2level.get(title.lower(), []):
            if l2 not in clause_types:
                continue
            by_type[l2].append({
                "article_id": article_id(row["treaty_id"], row["article_num"]),
                "treaty_id": row["treaty_id"],
                "treaty_name": treaty_name.get(row["treaty_id"], ""),
                "treaty_code": treaty_code.get(row["treaty_id"], ""),
                "year": _treaty_year(treaty_name.get(row["treaty_id"], "")),
                "date_signed": treaty_date.get(row["treaty_id"], ""),
                "article_num": row["article_num"],
                "article_title": title,
                "article_text": text,
            })
    return by_type


# ---------------------------------------------------------------------------
# 0907: exhaustive pairs inside a country pool, and the NLS pool
# ---------------------------------------------------------------------------

def _all_cross_treaty_pairs(clause_type: str, arts: list, prefix: str) -> list:
    """Every pair of articles from two different treaties, in a fixed order."""
    arts = sorted(arts, key=lambda a: (a["treaty_name"], a["treaty_id"],
                                       str(a["article_num"])))
    pairs = []
    for i in range(len(arts)):
        for j in range(i + 1, len(arts)):
            if arts[i]["treaty_id"] == arts[j]["treaty_id"]:
                continue
            pairs.append({
                "pair_id": f"{prefix}_{len(pairs):05d}",
                "clause_type": clause_type,
                "a": arts[i]["article_id"],
                "b": arts[j]["article_id"],
            })
    return pairs


def _count_cross_treaty_pairs(arts: list) -> int:
    """Number of pairs `_all_cross_treaty_pairs` would return, without building them."""
    per_treaty = defaultdict(int)
    for a in arts:
        per_treaty[a["treaty_id"]] += 1
    n = len(arts)
    return n * (n - 1) // 2 - sum(k * (k - 1) // 2 for k in per_treaty.values())


def _sample_cross_treaty_pairs(clause_type: str, arts: list, prefix: str,
                               n_pairs: int, seed: int) -> list:
    """A seeded uniform sample of `n_pairs` cross-treaty pairs (all if fewer exist).

    Draws index pairs instead of enumerating the full set, so a corpus-wide
    pool (millions of pairs) costs nothing beyond the sample itself.
    """
    arts = sorted(arts, key=lambda a: (a["treaty_name"], a["treaty_id"],
                                       str(a["article_num"])))
    available = _count_cross_treaty_pairs(arts)
    if n_pairs >= available:
        return _all_cross_treaty_pairs(clause_type, arts, prefix)
    rng = random.Random(seed)
    chosen = set()
    while len(chosen) < n_pairs:
        i, j = rng.sample(range(len(arts)), 2)
        if i > j:
            i, j = j, i
        if arts[i]["treaty_id"] != arts[j]["treaty_id"]:
            chosen.add((i, j))
    return [{
        "pair_id": f"{prefix}_{k:05d}",
        "clause_type": clause_type,
        "a": arts[i]["article_id"],
        "b": arts[j]["article_id"],
    } for k, (i, j) in enumerate(sorted(chosen))]


def build_pool_pairs(clause_types: list, min_chars: int, max_chars: int,
                     country_code, sample: dict | None = None) -> tuple:
    """All article pairs per clause type inside one country's treaties.

    A treaty is in the pool when `country_code` is one of its party ISO
    codes; `country_code` None takes every treaty (datasets B and C). Every
    eligible article of every pool treaty is kept, so a treaty with two
    articles under one label contributes both (the multi-article case
    Chapter 7 has to report). `sample` = {"article_pairs_per_type", "seed"}
    draws a random subset per type instead of every pair (the B/C timing
    run); `article_pairs_available` in the stats still counts every pair.
    Returns (articles, pairs, stats) with `articles` keyed by article_id and
    pairs referring to those ids.
    """
    by_type = _eligible_articles(set(clause_types), min_chars, max_chars)
    codes = treaty_party_codes() if country_code else None
    articles, pairs, stats = {}, [], {}
    for clause_type in clause_types:
        pool = [a for a in by_type.get(clause_type, [])
                if codes is None or country_code in codes.get(a["treaty_id"], [])]
        by_treaty = defaultdict(list)
        for a in pool:
            by_treaty[a["treaty_id"]].append(a)
            articles.setdefault(a["article_id"], a)
        n_multi = sum(1 for arts in by_treaty.values() if len(arts) > 1)
        prefix = clause_type.replace(" ", "_").replace("-", "_").lower()
        available = _count_cross_treaty_pairs(pool)
        if sample:
            type_pairs = _sample_cross_treaty_pairs(
                clause_type, pool, prefix, int(sample["article_pairs_per_type"]),
                int(sample.get("seed", 0)))
        else:
            type_pairs = _all_cross_treaty_pairs(clause_type, pool, prefix)
        pairs.extend(type_pairs)
        stats[clause_type] = {
            "country_code": country_code,
            "eligible_treaties": len(by_treaty),
            "eligible_articles": len(pool),
            "treaties_with_multiple_articles": n_multi,
            "article_pairs_available": available,
            "article_pairs": len(type_pairs),
        }
        print(f"  {clause_type}: {len(by_treaty)} treaties, {len(pool)} articles, "
              f"{n_multi} treaties with >1 article, {len(type_pairs)} pairs"
              + (f" (sampled from {available:,})" if sample else ""))
    return articles, pairs, stats


def build_selected_pairs(clause_types: list, min_chars: int, max_chars: int,
                         selected_path) -> tuple:
    """The article pairs of a ranking file (dataset B). Returns (articles, pairs, stats).

    `selected_path` is `rank_pairs.py`'s selected_pairs.json: pairs refer to
    articles of the corpus-wide pool by article_id, and the file's `stats`
    carry each type's full pair count as `article_pairs_available`.
    """
    from src.data.paths import MNT_ROOT
    path = Path(selected_path)
    path = path if path.is_absolute() else MNT_ROOT / path
    selected = json.load(open(path))
    by_type = _eligible_articles(set(clause_types), min_chars, max_chars)
    pool = {a["article_id"]: a for arts in by_type.values() for a in arts}
    articles, pairs, stats = {}, [], {}
    per_type = defaultdict(list)
    for p in selected["pairs"]:
        per_type[p["clause_type"]].append(p)
    for clause_type in clause_types:
        type_pairs = per_type.get(clause_type, [])
        missing = [p for p in type_pairs if p["a"] not in pool or p["b"] not in pool]
        if missing:
            raise KeyError(f"{len(missing)} selected {clause_type} pairs refer to articles "
                           f"outside the pool; rerun rank_pairs with this config")
        by_treaty = defaultdict(set)
        for p in type_pairs:
            for side in ("a", "b"):
                articles.setdefault(p[side], pool[p[side]])
                by_treaty[pool[p[side]]["treaty_id"]].add(p[side])
            pairs.append({"pair_id": p["pair_id"], "clause_type": clause_type,
                          "a": p["a"], "b": p["b"]})
        sel = selected["stats"].get(clause_type, {})
        arts_all = by_type.get(clause_type, [])
        n_treaties_pool = len({a["treaty_id"] for a in arts_all})
        stats[clause_type] = {
            "country_code": None,
            "selected_pairs": str(path),
            "eligible_treaties": n_treaties_pool,
            "eligible_articles": len(arts_all),
            "treaties_with_multiple_articles": sum(1 for s in by_treaty.values() if len(s) > 1),
            "article_pairs_available": sel.get("article_pairs", _count_cross_treaty_pairs(arts_all)),
            "article_pairs": len(type_pairs),
            "cutoff_score": sel.get("cutoff_score"),
        }
        print(f"  {clause_type}: {len(type_pairs)} selected pairs over {len(by_treaty)} treaties "
              f"(pool {n_treaties_pool} treaties, {len(arts_all)} articles, "
              f"{stats[clause_type]['article_pairs_available']:,} pairs)")
    return articles, pairs, stats


def build_manifest_pairs(manifest_path, clause_types: list, min_chars: int, max_chars: int,
                         country_code, nls_enabled: bool) -> tuple:
    """The article pairs of a frozen selection manifest (dataset A, 0917).

    `manifest_path` is `select_pairs.py`'s selected_pairs.json: pairs carry
    `pair_id`, `clause_type`, `a`, `b` (article ids of the country pool, or
    `nls:<i>` clause ids), and `stats[type]` carries the eligible pool
    counts the sample was drawn from. Every referenced article must resolve
    in the same pool under the same eligibility rules, else the manifest
    and the config disagree and this raises. Returns (articles, pairs, stats)
    in the shape of `build_pool_pairs`.
    """
    from src.data.paths import MNT_ROOT
    path = Path(manifest_path)
    path = path if path.is_absolute() else MNT_ROOT / path
    manifest = json.load(open(path))
    by_type = _eligible_articles(set(clause_types), min_chars, max_chars)
    codes = treaty_party_codes() if country_code else None
    pool = {}
    pool_by_type = {}
    for ct in clause_types:
        arts = [a for a in by_type.get(ct, [])
                if codes is None or country_code in codes.get(a["treaty_id"], [])]
        pool_by_type[ct] = arts
        for a in arts:
            pool.setdefault(a["article_id"], a)
    if nls_enabled:
        clauses, _unresolved = resolve_nls_clauses()
        nls_arts = [c for c in clauses if c["resolved"]]
        pool_by_type[NLS_CLAUSE_TYPE] = nls_arts
        for c in nls_arts:
            pool.setdefault(c["article_id"], c)
    per_type = defaultdict(list)
    for p in manifest["pairs"]:
        per_type[p["clause_type"]].append(p)
    articles, pairs, stats = {}, [], {}
    for ct in list(clause_types) + ([NLS_CLAUSE_TYPE] if nls_enabled else []):
        type_pairs = per_type.get(ct, [])
        missing = [p for p in type_pairs if p["a"] not in pool or p["b"] not in pool]
        if missing:
            raise KeyError(f"{len(missing)} manifest {ct} pairs refer to articles outside the "
                           f"pool of this config ({path}); the manifest and the config "
                           f"disagree on eligibility")
        by_treaty = defaultdict(set)
        for p in type_pairs:
            for side in ("a", "b"):
                articles.setdefault(p[side], pool[p[side]])
                by_treaty[pool[p[side]]["treaty_id"]].add(p[side])
            pairs.append({"pair_id": p["pair_id"], "clause_type": ct, "a": p["a"], "b": p["b"]})
        arts_all = pool_by_type[ct]
        m_stats = manifest["stats"].get(ct, {})
        stats[ct] = {
            "country_code": None if ct == NLS_CLAUSE_TYPE else country_code,
            "selection_manifest": str(path),
            "eligible_treaties": len({a["treaty_id"] for a in arts_all}),
            "eligible_articles": len(arts_all),
            "treaties_with_multiple_articles": sum(1 for s in by_treaty.values() if len(s) > 1),
            "article_pairs_available": m_stats.get("eligible_pairs",
                                                   _count_cross_treaty_pairs(arts_all)),
            "article_pairs": len(type_pairs),
            "requested_pairs": m_stats.get("requested_pairs"),
            "shortfall": m_stats.get("shortfall"),
        }
        if ct == NLS_CLAUSE_TYPE:
            stats[ct]["unresolved_clauses"] = _unresolved
        print(f"  {ct}: {len(type_pairs)} manifest pairs over {len(by_treaty)} treaties "
              f"(pool {stats[ct]['eligible_treaties']} treaties, {len(arts_all)} articles, "
              f"{stats[ct]['article_pairs_available']:,} pairs)")
    return articles, pairs, stats


def resolve_nls_clauses() -> tuple:
    """Join the NLS clauses to the BIT corpus. Returns (clauses, unresolved).

    Each clause dict gains `clause_index`, `treaty_id`, `treaty_code`,
    `year`, `date_signed`, `resolved`. A clause resolves when its
    `document_name` is a BIT treaty name and `(treaty_id, article_num)` is
    an article of that treaty. The clause text stays the NLS gold text.
    """
    treaties = load_treaties()
    by_name = defaultdict(list)
    for tid, name, code, date in zip(treaties["treaty_id"], treaties["name"],
                                     treaties["code"], treaties["date_signed"]):
        by_name[name].append((tid, code, date))
    article_keys = {(row["treaty_id"], str(row["article_num"]))
                    for row in load_articles()}

    clauses, unresolved = [], []
    for i, c in enumerate(load_nls_clauses()):
        rec = {
            "clause_index": i,
            "article_id": f"nls:{i}",
            "document_name": c["document_name"],
            "treaty_name": c["document_name"],
            "article_num": str(c["article_num"]),
            "article_link": c["article_link"],
            "article_title": "",
            "article_text": c["article_text"],
            "scope": [s.strip() for s in c["scope"].split(",") if s.strip()],
            "bindingness": c["bindingness"],
            "year": _treaty_year(c["document_name"]),
            "treaty_id": None, "treaty_code": None, "date_signed": None,
            "resolved": False,
        }
        candidates = [(tid, code, date) for tid, code, date in by_name.get(c["document_name"], [])
                      if (tid, rec["article_num"]) in article_keys]
        if candidates:
            rec["treaty_id"], rec["treaty_code"], rec["date_signed"] = candidates[0]
            rec["resolved"] = True
        else:
            unresolved.append({"clause_index": i, "document_name": c["document_name"],
                               "article_num": rec["article_num"]})
        clauses.append(rec)
    return clauses, unresolved


def _treaty_articles(treaty_id: str, min_chars: int) -> list:
    """Every article of one treaty at or above `min_chars`, with its L2 labels."""
    articles = load_articles()
    title2level = load_title2level()
    treaties = load_treaties()
    treaty_name = dict(zip(treaties["treaty_id"], treaties["name"]))
    treaty_code = dict(zip(treaties["treaty_id"], treaties["code"]))
    treaty_date = dict(zip(treaties["treaty_id"], treaties["date_signed"]))
    out = []
    for row in articles:
        if row["treaty_id"] != treaty_id:
            continue
        text = row["article_text"] or ""
        title = (row["article_title"] or "").strip()
        out.append({
            "article_id": article_id(row["treaty_id"], row["article_num"]),
            "treaty_id": row["treaty_id"],
            "treaty_name": treaty_name.get(row["treaty_id"], ""),
            "treaty_code": treaty_code.get(row["treaty_id"], ""),
            "year": _treaty_year(treaty_name.get(row["treaty_id"], "")),
            "date_signed": treaty_date.get(row["treaty_id"], ""),
            "article_num": row["article_num"],
            "article_title": title,
            "article_text": text,
            "l2_labels": sorted({l2 for _l1, l2 in title2level.get(title.lower(), [])}),
            "too_short": len(text) < min_chars,
        })
    return out


def _title_key(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()


def build_treaty_pairs(treaty_pairs: list, min_chars: int) -> tuple:
    """Article pairs for whole-treaty comparison (dataset T).

    `treaty_pairs` is a list of {"a": treaty_id, "b": treaty_id, "label"?}.
    For each, every article of A is aligned with every article of B that
    shares a Level-2 label (the pair's clause_type is that label; an article
    with two labels is paired under each). Articles left without a label
    match are aligned by equal case-folded title, under clause_type
    "<title>" (no keyword vocabulary). Articles under `min_chars` are kept
    out of pairing but counted. Returns (articles, pairs, stats) in the
    shape of `build_pool_pairs`; stats is keyed by clause type and carries a
    per-treaty-pair block under "treaty_pairs".
    """
    articles, pairs = {}, []
    per_type = defaultdict(lambda: {"article_pairs": 0, "articles": set(), "treaties": set()})
    per_treaty_pair = []
    for tp in treaty_pairs:
        arts_a = [a for a in _treaty_articles(tp["a"], min_chars)]
        arts_b = [b for b in _treaty_articles(tp["b"], min_chars)]
        if not arts_a or not arts_b:
            raise KeyError(f"treaty pair {tp} has no articles in the BIT corpus")
        for a in arts_a + arts_b:
            articles.setdefault(a["article_id"], a)
        usable_a = [a for a in arts_a if not a["too_short"]]
        usable_b = [b for b in arts_b if not b["too_short"]]
        aligned_a, aligned_b = set(), set()
        block = []
        for a in usable_a:
            for b in usable_b:
                for l2 in sorted(set(a["l2_labels"]) & set(b["l2_labels"])):
                    block.append((l2, a, b, "label"))
                    aligned_a.add(a["article_id"]); aligned_b.add(b["article_id"])
        for a in usable_a:
            if a["article_id"] in aligned_a or not _title_key(a["article_title"]):
                continue
            for b in usable_b:
                if b["article_id"] in aligned_b:
                    continue
                if _title_key(a["article_title"]) == _title_key(b["article_title"]):
                    block.append((a["article_title"], a, b, "title"))
                    aligned_a.add(a["article_id"]); aligned_b.add(b["article_id"])
        label = tp.get("label") or f"{articles[arts_a[0]['article_id']]['treaty_name']} vs " \
                                   f"{articles[arts_b[0]['article_id']]['treaty_name']}"
        prefix = "t" + re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")[:40]
        for k, (ct, a, b, how) in enumerate(block):
            pairs.append({"pair_id": f"{prefix}_{k:04d}", "clause_type": ct,
                          "a": a["article_id"], "b": b["article_id"],
                          "treaty_pair": label, "alignment": how})
            st = per_type[ct]
            st["article_pairs"] += 1
            st["articles"].update((a["article_id"], b["article_id"]))
            st["treaties"].update((a["treaty_id"], b["treaty_id"]))
        per_treaty_pair.append({
            "label": label, "a": tp["a"], "b": tp["b"],
            "articles_a": len(arts_a), "articles_b": len(arts_b),
            "too_short_a": sum(a["too_short"] for a in arts_a),
            "too_short_b": sum(b["too_short"] for b in arts_b),
            "aligned_a": len(aligned_a), "aligned_b": len(aligned_b),
            "unaligned_a": [a["article_num"] for a in usable_a if a["article_id"] not in aligned_a],
            "unaligned_b": [b["article_num"] for b in usable_b if b["article_id"] not in aligned_b],
            "article_pairs": len(block),
            "by_label": sum(1 for x in block if x[3] == "label"),
            "by_title": sum(1 for x in block if x[3] == "title"),
        })
        print(f"  {label}: {len(arts_a)}+{len(arts_b)} articles, {len(block)} aligned pairs "
              f"({per_treaty_pair[-1]['by_label']} by label, {per_treaty_pair[-1]['by_title']} "
              f"by title), unaligned {len(per_treaty_pair[-1]['unaligned_a'])}+"
              f"{len(per_treaty_pair[-1]['unaligned_b'])}")
    stats = {}
    for ct, st in per_type.items():
        stats[ct] = {"country_code": None, "eligible_treaties": len(st["treaties"]),
                     "eligible_articles": len(st["articles"]),
                     "treaties_with_multiple_articles": None,
                     "article_pairs_available": st["article_pairs"],
                     "article_pairs": st["article_pairs"]}
    stats["treaty_pairs"] = per_treaty_pair
    return articles, pairs, stats


def build_nls_pairs() -> tuple:
    """All pairs of the resolved NLS clauses. Returns (articles, pairs, stats)."""
    clauses, unresolved = resolve_nls_clauses()
    resolved = [c for c in clauses if c["resolved"]]
    articles = {c["article_id"]: c for c in resolved}
    pairs = _all_cross_treaty_pairs(NLS_CLAUSE_TYPE, resolved, "nls")
    per_treaty = defaultdict(int)
    for c in resolved:
        per_treaty[c["treaty_id"]] += 1
    stats = {
        "eligible_treaties": len(per_treaty),
        "eligible_articles": len(resolved),
        "treaties_with_multiple_articles": sum(1 for n in per_treaty.values() if n > 1),
        "article_pairs": len(pairs),
        "unresolved_clauses": unresolved,
    }
    print(f"  {NLS_CLAUSE_TYPE}: {len(resolved)} clauses resolved, "
          f"{len(unresolved)} unresolved, {len(pairs)} pairs")
    return articles, pairs, stats


def build_pairs(clause_types: list, n_pairs: int, seed: int,
                min_chars: int, max_chars: int) -> tuple:
    """Sample `n_pairs` article pairs per clause type. Deterministic given seed.

    Returns (pairs, stats). `stats` carries the edge case §7.3 asks to be
    reported: selecting a clause type and a treaty does not always determine a
    unique article, because a treaty may carry more than one article under the
    same Level-2 label. Here the sampler picks one of them at random; the
    interactive tool has to let the user choose.
    """
    by_type = _eligible_articles(set(clause_types), min_chars, max_chars)
    rng = random.Random(seed)
    pairs, stats = [], {}

    for clause_type in clause_types:
        candidates = by_type.get(clause_type, [])
        # Group by treaty so the two sides always come from different treaties,
        # and so no single treaty dominates the sample for this type.
        by_treaty = defaultdict(list)
        for art in candidates:
            by_treaty[art["treaty_id"]].append(art)
        treaty_ids = sorted(by_treaty)
        if len(treaty_ids) < 2:
            print(f"  ! {clause_type}: only {len(treaty_ids)} treaty(s) eligible, skipped")
            continue

        n_multi = sum(1 for arts in by_treaty.values() if len(arts) > 1)
        stats[clause_type] = {
            "eligible_articles": len(candidates),
            "eligible_treaties": len(treaty_ids),
            "treaties_with_multiple_articles": n_multi,
            "pct_treaties_with_multiple_articles": round(
                100 * n_multi / len(treaty_ids), 2),
        }

        seen = set()
        n_before = len(pairs)
        # Bounded draw: the budget stops the loop when a small type runs out of
        # distinct treaty pairs.
        for _ in range(n_pairs * 200):
            if len(pairs) - n_before >= n_pairs:
                break
            t_a, t_b = rng.sample(treaty_ids, 2)
            key = tuple(sorted((t_a, t_b)))
            if key in seen:
                continue
            seen.add(key)
            art_a = rng.choice(by_treaty[t_a])
            art_b = rng.choice(by_treaty[t_b])
            pairs.append({
                "pair_id": f"{clause_type.replace(' ', '_').lower()}_{len(pairs) - n_before:03d}",
                "clause_type": clause_type,
                "a": art_a,
                "b": art_b,
            })
        got = len(pairs) - n_before
        stats[clause_type]["sampled_pairs"] = got
        print(f"  {clause_type}: {got} pairs from {len(treaty_ids)} treaties "
              f"({len(candidates)} eligible articles, {n_multi} treaties carry "
              f"more than one article under this label)")

    return pairs, stats


def main():
    parser = argparse.ArgumentParser(description="Ch 7 pair sampling")
    parser.add_argument("--config", type=Path,
                        default=Path(__file__).parents[1] / "runs" / "0917_final" / "0917_a_30b.yaml")
    parser.add_argument("--dump", type=Path, help="Write the sampled pairs to this JSON file")
    args = parser.parse_args()

    cfg = yaml.safe_load(open(args.config))
    if "pools" in cfg and cfg["pools"].get("treaty_pairs"):
        tp = cfg["pools"]["treaty_pairs"]
        _articles, pairs, stats = build_treaty_pairs(tp["pairs"], tp["min_chars"])
    elif "pools" in cfg:
        gen = cfg["pools"]["generic"]
        if gen.get("selected_pairs"):
            _articles, pairs, stats = build_selected_pairs(
                clause_types=gen["clause_types"], min_chars=gen["min_chars"],
                max_chars=gen["max_chars"], selected_path=gen["selected_pairs"])
        else:
            _articles, pairs, stats = build_pool_pairs(
                clause_types=gen["clause_types"], min_chars=gen["min_chars"],
                max_chars=gen["max_chars"], country_code=gen.get("country_code"),
                sample=gen.get("sample"))
        if cfg["pools"].get("nls", {}).get("enabled"):
            _a, nls_pairs, nls_stats = build_nls_pairs()
            pairs += nls_pairs
            stats[NLS_CLAUSE_TYPE] = nls_stats
    else:
        sampling = cfg["sampling"]
        pairs, stats = build_pairs(
            clause_types=sampling["clause_types"],
            n_pairs=sampling["pairs_per_type"],
            seed=sampling["seed"],
            min_chars=sampling["min_chars"],
            max_chars=sampling["max_chars"],
        )
    print(f"\n{len(pairs)} pairs total")
    print(json.dumps(stats, indent=2))
    if args.dump:
        args.dump.parent.mkdir(parents=True, exist_ok=True)
        with open(args.dump, "w") as f:
            json.dump(pairs, f, indent=2, ensure_ascii=False)
        print(f"Saved to {args.dump}")


if __name__ == "__main__":
    main()
