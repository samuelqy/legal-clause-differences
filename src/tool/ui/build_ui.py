"""Ch 7 site: build the comparison-tool site from the pipeline outputs.

Reads, per dataset, `sentence_pairs.json` (articles, sentence partitions,
identical / matched / unmatched pairs), `pair_differences_<model>.json`
(one analysis per (sentence pair, clause type): same_meaning, explanation,
grounding quote lists and contrast groups with mechanical checks), and, when
present, `nls_package.json` (gold values, Chapter 6 evidence, temporal
records, example index) and `keyword_recovery.json` (withheld keywords per
pair and which ones the explanation recovered).

Schema generation_v4 (0917): contrast groups carry `kind` (meaning or
stylistic); grounding is two lists of quotes (`a`, `b`), each quote checked
on its own, with a per-output status and `grounded` flag; there are no
shared groups. Analyses carry `consistency` flags and `near_identical`. A
dataset with `mode: treaty_pairs` (T) is grouped per treaty pair instead of
per clause type; its pairs carry the clause type and alignment method, and
the group record lists the unaligned articles. Older schemas are refused.

Writes a static site: `index.html` next to a `data/` folder. Every data file
is a `.js` file assigning into `CT_DATA[...]`, so the page loads them with
`<script>` tags and works from `file://` as well as over HTTP.

Nothing is computed here beyond slimming and re-keying; the page renders
precomputed pipeline output only.

Usage:  python -m src.tool.ui.build_ui --config src/tool/runs/0917_ui/0917_ui.yaml
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
NLS_TYPE = "Non-lowering of Standards (NLS)"
SCHEMA = "generation_v4"


def mnt_path(mnt: str, rel: str | None) -> str | None:
    if rel is None:
        return None
    return rel if os.path.isabs(rel) else os.path.join(mnt, rel)


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def load_json(path: str):
    with open(path) as f:
        return json.load(f)


# --- slimming -------------------------------------------------------------

def slim_span(sp: dict | None) -> dict:
    """Quote, offsets and check outcome of one generated quote.

    p: passes (verbatim and non-degenerate); v: verbatim level
    (exact / normalized / normalized_ci / none); nd: non-degenerate.
    An empty side is {emp: 1}.
    """
    if not sp or sp.get("empty"):
        return {"emp": 1}
    out = {"q": sp.get("quote") or "", "p": 1 if sp.get("passes") else 0,
           "nd": 1 if sp.get("non_degenerate") else 0}
    if sp.get("verbatim"):
        out["v"] = "exact"
    elif sp.get("verbatim_normalized"):
        out["v"] = "normalized"
    elif sp.get("verbatim_normalized_ci"):
        out["v"] = "normalized_ci"
    else:
        out["v"] = "none"
    if sp.get("char_start") is not None and sp.get("char_end") is not None:
        out["s"], out["e"] = sp["char_start"], sp["char_end"]
    return out


def slim_group(g: dict) -> dict:
    """One contrast group. k: kind ("meaning" | "stylistic"), absent when missing."""
    out = {"a": slim_span(g.get("a")), "b": slim_span(g.get("b")),
           "st": g.get("status") or "invalid"}
    if g.get("kind") in ("meaning", "stylistic"):
        out["k"] = g["kind"]
    return out


def slim_grounding(g: dict) -> dict:
    """Grounding lists. a, b: checked quotes per side (blank entries already
    dropped); st: empty / valid / partial / invalid; gr: 1 when at least one
    quote on either side passes (two empty lists never ground)."""
    return {"a": [slim_span(sp) for sp in (g.get("a") or {}).get("quotes") or []],
            "b": [slim_span(sp) for sp in (g.get("b") or {}).get("quotes") or []],
            "st": g.get("status") or "empty", "gr": 1 if g.get("grounded") else 0}


def slim_analysis(a: dict, recovery: dict | None) -> dict:
    """ni: near-identical item (cosine bucket, not string-equal); cf: names of
    the consistency flags that fired (present only when consistency.any)."""
    if a.get("parse_error"):
        out = {"err": 1, "sm": None, "ex": "", "g": None, "co": []}
        if a.get("near_identical"):
            out["ni"] = 1
        return out
    out = {
        "sm": bool(a.get("same_meaning")),
        "ex": a.get("explanation") or "",
        "g": slim_grounding(a.get("grounding") or {}),
        "co": [slim_group(g) for g in a.get("contrast_spans") or []],
    }
    if a.get("near_identical"):
        out["ni"] = 1
    cons = a.get("consistency") or {}
    if cons.get("any"):
        out["cf"] = [k for k, v in cons.items() if k != "any" and v]
    if recovery is not None:
        out["kw"] = {"diff": recovery.get("differing_keywords") or [],
                     "rec": recovery.get("recovered") or []}
    return out


def slim_sentence(s: dict, clause_type: str) -> dict:
    tags = (s.get("tags_by_type") or {}).get(clause_type) or {}
    out = {"s": s["char_start"], "e": s["char_end"]}
    if tags.get("keywords"):
        out["kw"] = tags["keywords"]
    if tags.get("l3"):
        out["l3"] = tags["l3"]
    if tags.get("l4"):
        out["l4"] = tags["l4"]
    return out


def slim_evidence(ev: dict | None) -> dict | None:
    if not ev:
        return None

    def items(dim):
        block = ev.get(dim) or {}
        out = []
        for item in block.get("items") or []:
            spans = []
            for sp in item.get("spans") or []:
                spans.append(slim_span(sp))
            out.append({"label": item.get("label"),
                        "rationale": item.get("rationale") or "",
                        "spans": spans})
        return {"err": 1 if block.get("parse_error") else 0, "items": out}

    return {"scope": items("scope"), "bind": items("bindingness")}


# --- per dataset ----------------------------------------------------------

def build_dataset(ds: dict, mnt: str, out_data: str, cfg: dict) -> dict | None:
    sp_path = mnt_path(mnt, ds["sentence_pairs"])
    pd_path = mnt_path(mnt, ds["pair_differences"])
    if not (sp_path and os.path.exists(sp_path) and pd_path and os.path.exists(pd_path)):
        print(f"[skip] dataset {ds['id']}: missing {sp_path} or {pd_path}", file=sys.stderr)
        return None
    print(f"[{ds['id']}] reading {sp_path}")
    sp = load_json(sp_path)
    print(f"[{ds['id']}] reading {pd_path}")
    pdiff = load_json(pd_path)
    if pdiff.get("meta", {}).get("schema") != SCHEMA:
        raise SystemExit(f"{pd_path}: schema {pdiff.get('meta', {}).get('schema')!r}; "
                         f"this site reads {SCHEMA} only (prompt v4 grounding lists)")

    nls_pkg = None
    p = mnt_path(mnt, ds.get("nls_package"))
    if p and os.path.exists(p):
        nls_pkg = load_json(p)
    recovery = {}
    p = mnt_path(mnt, ds.get("keyword_recovery"))
    if p and os.path.exists(p):
        for r in load_json(p).get("pairs") or []:
            recovery[(r["pair_key"], r["clause_type"])] = r
    manifest = {}
    p = mnt_path(mnt, ds.get("manifest"))
    if p and os.path.exists(p):
        manifest = load_json(p)

    articles = sp["articles"]
    clause_types = list(sp["meta"]["clause_types"])

    # analyses keyed by (pair_id, matched_index) through their occurrences
    an_by_occ: dict[tuple[str, int], dict] = {}
    an_by_type: dict[str, dict[str, dict]] = {t: {} for t in clause_types}
    for a in pdiff["analyses"]:
        t = a.get("clause_type")
        if t not in an_by_type:
            an_by_type[t] = {}
        key = a["pair_key"]
        an_by_type[t][key] = slim_analysis(a, recovery.get((key, t)))
        for occ in a.get("occurrences") or []:
            an_by_occ.setdefault((occ["pair_id"], occ["matched_index"]), {})[t] = key

    # NLS package lookups
    nls_by_article: dict[str, dict] = {}
    if nls_pkg:
        for c in nls_pkg["clauses"]:
            nls_by_article[c["article_id"]] = c

    ds_dir = os.path.join(out_data, ds["id"])
    os.makedirs(ds_dir, exist_ok=True)
    mode = ds.get("mode") or "clause_types"
    sel_all = (sp.get("stats") or {}).get("selection", {})

    # groups: one output file each. Clause types by default; for
    # `mode: treaty_pairs` (dataset T) one group per treaty pair, in the order of
    # stats.selection.treaty_pairs, with its pairs in file order (treaty order).
    if mode == "treaty_pairs":
        tp_recs = sel_all.get("treaty_pairs") or []
        groups = [(r["label"], [p for p in sp["pairs"] if p.get("treaty_pair") == r["label"]], r)
                  for r in tp_recs]
    else:
        groups = [(t, [p for p in sp["pairs"] if p["clause_type"] == t], None) for t in clause_types]

    types_out = []
    for gkey, pairs_t, tp_rec in groups:
        if not pairs_t:
            continue
        art_ids = sorted({p["a"] for p in pairs_t} | {p["b"] for p in pairs_t})
        # clause type used for the sentence tags of each article
        tag_type = {}
        for p in pairs_t:
            tag_type.setdefault(p["a"], p["clause_type"])
            tag_type.setdefault(p["b"], p["clause_type"])
        arts_out = {}
        for aid in art_ids:
            a = articles[aid]
            t = tag_type[aid]
            rec = {
                "treaty": a.get("treaty_name") or a.get("document_name"),
                "tid": a.get("treaty_id"),
                "code": a.get("treaty_code"),
                "year": a.get("year"),
                "art": a.get("article_num"),
                "title": a.get("article_title") or "",
                "text": a["article_text"],
                "sents": [slim_sentence(s, t) for s in a["sentences"]],
            }
            if a.get("article_link"):
                rec["link"] = a["article_link"]
            if t == NLS_TYPE:
                c = nls_by_article.get(aid)
                rec["ci"] = a.get("clause_index")
                rec["scope"] = a.get("scope")
                rec["bind"] = a.get("bindingness")
                if c is not None:
                    rec["ev"] = slim_evidence(c.get("evidence"))
                    if c.get("scope") is not None:
                        rec["scope"] = c["scope"]
                    if c.get("bindingness") is not None:
                        rec["bind"] = c["bindingness"]
            arts_out[aid] = rec

        pairs_out = []
        an_used = {}
        for p in pairs_t:
            t = p["clause_type"]
            m_out = []
            for mi, m in enumerate(p["matched"]):
                key = (an_by_occ.get((p["pair_id"], mi)) or {}).get(t)
                rec = {"i": m["i"], "j": m["j"], "sc": round(m["score"], 4),
                       "agr": m.get("l3_agreement")}
                if key is not None:
                    rec["k"] = key
                    an_used[key] = an_by_type[t][key]
                    if an_used[key].get("ni"):
                        rec["ni"] = 1
                m_out.append(rec)
            prec = {
                "id": p["pair_id"], "a": p["a"], "b": p["b"],
                "ident": [[i, j] for i, j, _ in p["identical"]],
                "m": m_out,
                "ua": list(p.get("unmatched_a") or []),
                "ub": list(p.get("unmatched_b") or []),
            }
            if mode == "treaty_pairs":
                prec["ct"] = t
                prec["al"] = p.get("alignment")
            pairs_out.append(prec)

        payload = {"type": gkey, "articles": arts_out, "pairs": pairs_out, "an": an_used}
        fn = f"{slug(gkey)}.js"
        write_js(os.path.join(ds_dir, fn), f"{ds['id']}/{slug(gkey)}", payload)
        n_missing = sum(1 for p in pairs_out for m in p["m"] if "k" not in m)
        sel = sel_all.get(gkey, {}) if mode != "treaty_pairs" else {}
        trec = {
            "key": gkey, "slug": slug(gkey), "file": f"{ds['id']}/{fn}",
            "schema": gkey == NLS_TYPE,
            "n_articles": len(arts_out), "n_pairs": len(pairs_out),
            "n_analyses": len(an_used), "n_matched_without_analysis": n_missing,
            "n_treaties": sel.get("eligible_treaties"),
            "n_multi": sel.get("treaties_with_multiple_articles"),
            "articles": [{"id": aid, "treaty": r["treaty"], "year": r["year"],
                          "art": r["art"], "title": r["title"]}
                         for aid, r in arts_out.items()],
        }
        if tp_rec is not None:
            trec["tp"] = {
                "a": tp_rec["a"], "b": tp_rec["b"],
                "articles_a": tp_rec.get("articles_a"), "articles_b": tp_rec.get("articles_b"),
                "aligned_a": tp_rec.get("aligned_a"), "aligned_b": tp_rec.get("aligned_b"),
                "unaligned_a": list(tp_rec.get("unaligned_a") or []),
                "unaligned_b": list(tp_rec.get("unaligned_b") or []),
                "by_label": tp_rec.get("by_label"), "by_title": tp_rec.get("by_title"),
            }
            trec["pairs"] = [{"a": p["a"], "b": p["b"], "ct": p["ct"], "al": p["al"]} for p in pairs_out]
        types_out.append(trec)
        print(f"[{ds['id']}] {gkey}: {len(arts_out)} articles, {len(pairs_out)} pairs, "
              f"{len(an_used)} analyses, {n_missing} matched pairs without analysis")

    ds_out = {
        "id": ds["id"], "label": ds.get("label") or ds["id"],
        "embedding_model": sp["meta"].get("embedding_model"),
        "generation_model": pdiff["meta"].get("model"),
        "prompt_version": pdiff["meta"].get("prompt_version"),
        "temperature": pdiff["meta"].get("temperature"),
        "pairing": sp["meta"].get("pairing"),
        "segmentation": sp["meta"].get("segmentation"),
        "counts": manifest.get("counts") or {},
        "mode": mode,
        "types": types_out,
    }
    if nls_pkg:
        top = int(cfg.get("example_index_top") or 40)
        examples = sorted(nls_pkg.get("example_index") or [],
                          key=lambda e: (-e["difference_score"], e["pair_id"]))[:top]
        # example entries name clauses by clause_index; the page needs article ids
        by_ci = {c["clause_index"]: c["article_id"] for c in nls_pkg["clauses"] if c.get("resolved")}
        art_of = lambda x: x if isinstance(x, str) else by_ci.get(x)
        ds_out["nls"] = {
            "evidence_model": nls_pkg["meta"].get("evidence_model"),
            "clauses": [{
                "ci": c["clause_index"], "id": c["article_id"] if c.get("resolved") else None,
                "treaty": c.get("document_name"), "year": c.get("year"),
                "art": c.get("article_num"), "scope": c.get("scope"),
                "bind": c.get("bindingness"), "resolved": bool(c.get("resolved")),
            } for c in nls_pkg["clauses"]],
            "examples": [{
                "pair": e["pair_id"], "a": art_of(e["a"]), "b": art_of(e["b"]),
                "scope": e["scope"], "bind": e["bindingness"],
                "um": e["unmatched_sentences"], "ni": e["non_identical_matched"],
                "id": e["identical"], "score": e["difference_score"],
            } for e in examples],
        }
    return ds_out


def write_js(path: str, key: str, payload) -> None:
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    body = body.replace("</", "<\\/")
    with open(path, "w") as f:
        f.write(f"CT_DATA[{json.dumps(key)}] = {body};\n")
    print(f"  wrote {path} ({os.path.getsize(path)/1e6:.1f} MB)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    args = ap.parse_args()
    with open(args.config) as f:
        cfg = yaml.safe_load(f)
    mnt = os.path.expanduser(os.environ.get(
        "THESIS_MNT", os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "mnt")))
    out_dir = mnt_path(mnt, cfg["output_dir"])
    out_data = os.path.join(out_dir, "data")
    os.makedirs(out_data, exist_ok=True)

    datasets = []
    for ds in cfg["datasets"]:
        d = build_dataset(ds, mnt, out_data, cfg)
        if d:
            datasets.append(d)
    index = {
        "built": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "config": args.config,
        "highlight_requires_pass": bool(cfg.get("highlight_requires_pass", True)),
        "nls_type": NLS_TYPE,
        "datasets": datasets,
    }
    write_js(os.path.join(out_data, "index.js"), "index", index)
    for name in ("index.html", "cosine_bins.js"):
        shutil.copyfile(os.path.join(HERE, name), os.path.join(out_dir, name))
        print(f"wrote {os.path.join(out_dir, name)}")


if __name__ == "__main__":
    main()
