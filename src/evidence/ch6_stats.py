"""Ch 6 evidence statistics: every number quoted in Chapter 6.

Reads the finished evidence runs (three zero-shot LLMs, the rule/lexicon
baseline, the embedding and reranker runs) and the NLS article texts, and
computes:

  * the mechanical checks of Section 6.2, per method and dimension
    (Table: evidence-mechanical);
  * label discrimination and evidence economy on scope, Section 6.3
    (Table: evidence-discrimination);
  * agreement of each retrieval method's top span with the reference LLM run,
    Section 6.4 (Table: evidence-agreement);
  * the per-label and per-class pass-rate breakdown quoted in the Section 6.2
    discussion;
  * the remaining figures quoted in the Chapter 6 prose: single-word and
    repeated-quote span shares, the share of clauses given multi-span
    bindingness evidence, the anatomy of the reference run's failures, the
    embedding pipeline's recall@k and rank-1 rate, and the word distance
    between different scope labels' keyword hits.

All settings come from the YAML config; no other arguments.

Usage:
    python3 -m src.evidence.ch6_stats [--config src/evidence/configs/0906_stats.yaml]
"""

import argparse
import json
import os
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import yaml

DEFAULT_CONFIG = Path(__file__).parent / "configs" / "0906_stats.yaml"
MNT = Path(os.path.expanduser(os.environ.get(
    "THESIS_MNT", str(Path(__file__).resolve().parents[2] / "mnt"))))
EVD = MNT / "evidence"
NLS_ARTICLES = Path(__file__).parent / ".." / "extraction" / "data" / "nls_articles.json"


def norm_ws(s):
    s = s.replace("‘", "'").replace("’", "'")
    s = s.replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip()


def check_span(quote, art_text, clause_art, cited_art, max_coverage):
    """The three mechanical checks of Section 6.2, per span.

    Non-degeneracy = uniquely localizable: the (whitespace/quote-normalized)
    span occurs at most once in the article and does not cover ~the whole
    article. A word-count floor is deliberately NOT used: the prompt asks for
    the shortest verbatim span, so a single word from an enumeration like
    "health, safety or environmental measures" is often the only verbatim
    minimal constituent, and it still resolves to a unique offset.
    """
    nq, na = norm_ws(quote), norm_ws(art_text)
    occurrences = na.count(nq) if nq else 0
    verbatim = occurrences >= 1
    correct_article = str(cited_art) == str(clause_art)
    coverage = len(quote) / max(1, len(art_text))
    non_degenerate = occurrences <= 1 and coverage < max_coverage
    return dict(
        exact=quote in art_text,
        verbatim=verbatim,
        correct_article=correct_article,
        non_degenerate=non_degenerate,
        multi_occur=occurrences >= 2,
        all_pass=verbatim and correct_article and non_degenerate,
        words=len(quote.split()),
        coverage=coverage,
    )


def discrimination_stats(results, key=None):
    """Scope-dimension capability the mechanical gates cannot see.

    separate_pct: share of the clauses carrying two or more distinct scope
    labels where no two labels' first spans overlap in the clause text, the
    per-label pinpointing the task actually asks for. Identity of the quote
    string would be too lenient for window-based methods (two overlapping
    windows over one enumeration would count as different).

    spans/words per label: how much text the reader must inspect per label,
    over ALL clauses, not only the multi-label ones.

    key=None reads zero-shot/rule output; key="bare"/"reranked" reads the
    retrieval output, where each label carries one ranked candidate list.
    """
    n_multi = separate = pairs = spans = words = 0
    for r in results:
        if key is None:
            # One unit per label, not per returned object: a run that returns
            # several evidence objects for the same label still owes that label
            # one piece of evidence, and the clause is multi-label only if two
            # or more distinct labels are present.
            by_label = defaultdict(list)
            for it in r["evidence"]["scope"]["items"]:
                by_label[it["label"]].extend(it["spans"])
            items = list(by_label.values())
        else:
            items = [g[key][:1] for g in r["evidence"]["scope"].values() if g.get(key)]
        for sps in items:
            pairs += 1
            spans += len(sps)
            words += sum(len(sp["quote"].split()) for sp in sps)
        first = sorted((sp[0]["char_start"], sp[0]["char_end"])
                       for sp in items if sp and sp[0].get("char_end"))
        if len(items) >= 2:
            n_multi += 1
            # an unlocatable (paraphrased) first span cannot be separate evidence
            separate += len(first) == len(items) and all(
                first[i][1] <= first[i + 1][0] for i in range(len(first) - 1))
    return dict(
        n_clauses=len(results),
        n_multi=n_multi,
        separate_pct=100.0 * separate / max(1, n_multi),
        spans_per_label=spans / max(1, pairs),
        words_per_label=words / max(1, pairs),
    )


def llm_spans(result, dim):
    """Located character intervals of every span the reference run returned."""
    return [(sp["char_start"], sp["char_end"])
            for item in result["evidence"][dim]["items"]
            for sp in item["spans"] if sp.get("char_end")]


def mechanical_stats(spans, articles, dims, max_coverage):
    """spans: {dim: [(quote, cited_article, clause_key, clause_article)]}."""
    out = {}
    for dim in dims:
        agg = defaultdict(float)
        lengths = []
        for quote, cited, clause_key, clause_art in spans[dim]:
            c = check_span(quote, articles[clause_key], clause_art, cited, max_coverage)
            agg["n"] += 1
            for k in ("exact", "verbatim", "correct_article", "non_degenerate",
                      "multi_occur", "all_pass"):
                agg[k] += c[k]
            agg["coverage"] += c["coverage"]
            agg["single_word"] += c["words"] == 1
            lengths.append(c["words"])
        out[dim] = dict(agg, mean_words=sum(lengths) / max(1, len(lengths)))
    return out


def zeroshot_spans(results, dims):
    spans = {dim: [] for dim in dims}
    for r in results:
        key = (r["document_name"], r["article_num"])
        for dim in dims:
            for item in r["evidence"][dim]["items"]:
                for sp in item["spans"]:
                    spans[dim].append((sp["quote"], sp.get("article"), key,
                                       r["article_num"]))
    return spans


def retrieval_spans(results, dims, key):
    """Top-ranked candidate only: the span the method would actually show."""
    spans = {dim: [] for dim in dims}
    for r in results:
        ckey = (r["document_name"], r["article_num"])
        for dim in dims:
            for g in r["evidence"][dim].values():
                cand = g.get(key) or []
                if cand:
                    spans[dim].append((cand[0]["quote"], cand[0].get("article"),
                                       ckey, r["article_num"]))
    return spans


def breakdown(results, articles, max_coverage):
    """All-pass rate per scope label and per bindingness class."""
    by_label = defaultdict(lambda: defaultdict(float))
    by_class = defaultdict(lambda: defaultdict(float))
    for r in results:
        art_text = articles[(r["document_name"], r["article_num"])]
        for item in r["evidence"]["scope"]["items"]:
            for sp in item["spans"]:
                c = check_span(sp["quote"], art_text, r["article_num"],
                               sp.get("article"), max_coverage)
                by_label[item["label"]]["n"] += 1
                by_label[item["label"]]["all_pass"] += c["all_pass"]
        for item in r["evidence"]["bindingness"]["items"]:
            for sp in item["spans"]:
                c = check_span(sp["quote"], art_text, r["article_num"],
                               sp.get("article"), max_coverage)
                by_class[r["bindingness"]]["n"] += 1
                by_class[r["bindingness"]]["all_pass"] += c["all_pass"]
    return ({k: dict(v) for k, v in by_label.items()},
            {k: dict(v) for k, v in by_class.items()})


def agreement(ref_results, method_results, dims, key):
    """Share of (clause, label) pairs whose top span overlaps a reference span."""
    by_clause = {(r["document_name"], r["article_num"]): r for r in method_results}
    out = {}
    for dim in dims:
        n = hit = 0
        for r in ref_results:
            m = by_clause.get((r["document_name"], r["article_num"]))
            if not m:
                continue
            ref = llm_spans(r, dim)
            if not ref:
                continue
            for g in m["evidence"][dim].values():
                cand = g.get(key) or []
                if not cand:
                    continue
                s, e = cand[0]["char_start"], cand[0]["char_end"]
                n += 1
                hit += any(not (e <= a or s >= b) for a, b in ref)
        out[dim] = dict(hit=hit, n=n, pct=100.0 * hit / max(1, n))
    return out


def failure_anatomy(results, articles, dims, max_coverage):
    """Why the spans that fail the gates fail, for one run.

    Splits failures into those whose quote recurs in the article and the rest
    (paraphrases that were never located), and counts them by label/class and
    by quote string.
    """
    out = {}
    for dim in dims:
        fails = []
        for r in results:
            art_text = articles[(r["document_name"], r["article_num"])]
            for item in r["evidence"][dim]["items"]:
                for sp in item["spans"]:
                    c = check_span(sp["quote"], art_text, r["article_num"],
                                   sp.get("article"), max_coverage)
                    if not c["all_pass"]:
                        key = item["label"] if dim == "scope" else r["bindingness"]
                        fails.append((key, norm_ws(sp["quote"]).lower(), c["multi_occur"]))
        repeated = [f for f in fails if f[2]]
        out[dim] = dict(
            n_fail=len(fails),
            n_repeated=len(repeated),
            n_other=len(fails) - len(repeated),
            by_key=dict(Counter(f[0] for f in fails)),
            top_quotes=Counter(f[1] for f in fails).most_common(5),
        )
    return out


def multi_span_share(results, dim="bindingness"):
    """Share of clauses for which the run returned more than one span."""
    n_multi = sum(
        sum(len(it["spans"]) for it in r["evidence"][dim]["items"]) > 1
        for r in results
    )
    return dict(n=len(results), n_multi=n_multi,
                pct=100.0 * n_multi / max(1, len(results)))


def candidate_recall(ref_results, method_results, dims, key, top_k):
    """Is the reference run's span in the candidate list, and is it ranked first?

    Reported per dimension and pooled, since the pooled figure is the one the
    text quotes: retrieval is a single ranked list per (clause, label) either way.
    """
    by_clause = {(r["document_name"], r["article_num"]): r for r in method_results}
    out, tot = {}, defaultdict(int)
    for dim in dims:
        n = in_k = first = 0
        for r in ref_results:
            m = by_clause.get((r["document_name"], r["article_num"]))
            if not m:
                continue
            ref = llm_spans(r, dim)
            if not ref:
                continue
            for g in m["evidence"][dim].values():
                cand = g.get(key) or []
                if not cand:
                    continue
                hit = [any(not (c["char_end"] <= a or c["char_start"] >= b) for a, b in ref)
                       for c in cand[:top_k]]
                n += 1
                in_k += any(hit)
                first += hit[0]
        out[dim] = dict(n=n, recall_at_k=100.0 * in_k / max(1, n),
                        rank1=100.0 * first / max(1, n))
        tot["n"] += n
        tot["in_k"] += in_k
        tot["first"] += first
    out["pooled"] = dict(n=tot["n"],
                         recall_at_k=100.0 * tot["in_k"] / max(1, tot["n"]),
                         rank1=100.0 * tot["first"] / max(1, tot["n"]))
    return out


def label_proximity(articles, scope_lexicon):
    """Words strictly between the nearest keyword hits of two different labels.

    Uses the rule baseline's own gazetteer, single-word terms only (a plural
    "s" tolerated, as in the baseline), one distance per (clause, label pair).
    """
    dists = []
    for art_text in articles.values():
        words = re.findall(r"[A-Za-z]+", norm_ws(art_text).lower())
        pos = {}
        for lab, terms in scope_lexicon.items():
            single = [t for t in terms if " " not in t]
            p = [i for i, w in enumerate(words) if any(w == t or w == t + "s" for t in single)]
            if p:
                pos[lab] = p
        labs = list(pos)
        for i in range(len(labs)):
            for j in range(i + 1, len(labs)):
                dists.append(min(abs(a - b) for a in pos[labs[i]] for b in pos[labs[j]]) - 1)
    return dict(n=len(dists), median=statistics.median(dists),
                mean=sum(dists) / max(1, len(dists)),
                distribution=dict(Counter(dists).most_common(5)))


def pct(agg, key):
    return 100.0 * agg[key] / max(1.0, agg["n"])


def report(stats, dims):
    """The three Chapter 6 tables, as plain text."""
    lines = ["", "Mechanical checks (Table 6.x, Section 6.2)",
             f"{'Method':<28}{'Dim':<13}{'Spans':>7}{'Verb%':>8}{'Uniq%':>8}"
             f"{'Words':>8}{'All%':>8}"]
    for method, per_dim in stats["mechanical"].items():
        for dim in dims:
            a = per_dim[dim]
            lines.append(f"{method:<28}{dim:<13}{int(a['n']):>7}"
                         f"{pct(a, 'verbatim'):>8.1f}{pct(a, 'non_degenerate'):>8.1f}"
                         f"{a['mean_words']:>8.1f}{pct(a, 'all_pass'):>8.1f}")

    lines += ["", "Label discrimination and evidence economy (Section 6.3)",
              f"{'Method':<28}{'Sep%':>8}{'Multi':>8}{'Clauses':>9}"
              f"{'Spans/lab':>11}{'Words/lab':>11}"]
    for method, d in stats["discrimination"].items():
        lines.append(f"{method:<28}{d['separate_pct']:>8.1f}{d['n_multi']:>8}"
                     f"{d['n_clauses']:>9}{d['spans_per_label']:>11.2f}"
                     f"{d['words_per_label']:>11.1f}")

    lines += ["", f"Agreement with {stats['agreement_reference']} (Section 6.4)",
              f"{'Method':<28}" + "".join(f"{d:>16}" for d in dims)]
    for method, per_dim in stats["agreement"].items():
        lines.append(f"{method:<28}"
                     + "".join(f"{per_dim[d]['pct']:>16.1f}" for d in dims))

    lines += ["", "Span shape (Section 6.2 prose)",
              f"{'Method':<28}{'Dim':<13}{'1-word%':>9}{'Repeated%':>11}"
              f"{'Multi-span clauses%':>21}"]
    for method, per_dim in stats["mechanical"].items():
        for dim in dims:
            a = per_dim[dim]
            ms = stats["multi_span"].get(method, {}).get(dim)
            lines.append(f"{method:<28}{dim:<13}{pct(a, 'single_word'):>9.1f}"
                         f"{pct(a, 'multi_occur'):>11.1f}"
                         + (f"{ms['pct']:>21.1f}" if ms else f"{'-':>21}"))

    lines += ["", f"Failure anatomy ({stats['failure_run']})"]
    for dim, f in stats["failures"].items():
        lines.append(f"  {dim}: {f['n_fail']} failures, {f['n_repeated']} repeated quotes, "
                     f"{f['n_other']} other")
        lines.append(f"     by label/class: {f['by_key']}")
        lines.append(f"     top quotes: {f['top_quotes']}")

    rec = stats["candidate_recall"]
    lines += ["", f"Candidate recall of the {stats['agreement_reference']} span in "
                  f"{stats['recall_run']} (top {stats['top_k']})",
              f"{'Dimension':<28}{'Pairs':>8}{'In list%':>10}{'Rank-1%':>10}"]
    for dim, d in rec.items():
        lines.append(f"{dim:<28}{d['n']:>8}{d['recall_at_k']:>10.1f}{d['rank1']:>10.1f}")

    prox = stats["label_proximity"]
    lines += ["", "Words strictly between different scope labels' keyword hits",
              f"  pairs={prox['n']}  median={prox['median']:.0f}  mean={prox['mean']:.1f}"
              f"  most common={prox['distribution']}"]

    lines += ["", "All-pass rate by scope label and bindingness class "
                  f"({stats['breakdown_run']})"]
    for name, table in (("label", stats["by_label"]), ("class", stats["by_class"])):
        for k, v in sorted(table.items()):
            lines.append(f"  {name:<6}{str(k):<16}{int(v['n']):>6}"
                         f"{100.0 * v['all_pass'] / max(1.0, v['n']):>8.1f}%")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Ch 6 evidence statistics")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    cfg = yaml.safe_load(open(args.config))
    dims = cfg["dimensions"]
    max_coverage = cfg["max_coverage"]

    articles = {(a["document_name"], a["article_num"]): a["article_text"]
                for a in json.load(open(NLS_ARTICLES))}

    runs = {}
    for r in cfg["zeroshot"]:
        runs[r["name"]] = (json.load(open(EVD / r["file"]))["results"], None)
    for r in cfg["retrieval"]:
        runs[r["name"]] = (json.load(open(EVD / r["file"]))["results"], r["key"])

    mechanical, discrim = {}, {}
    for name, (results, key) in runs.items():
        spans = (zeroshot_spans(results, dims) if key is None
                 else retrieval_spans(results, dims, key))
        mechanical[name] = mechanical_stats(spans, articles, dims, max_coverage)
        discrim[name] = discrimination_stats(results, key)

    ref_results = runs[cfg["agreement_reference"]][0]
    agree = {r["name"]: agreement(ref_results, runs[r["name"]][0], dims, r["key"])
             for r in cfg["retrieval"]}
    by_label, by_class = breakdown(runs[cfg["breakdown_run"]][0], articles, max_coverage)

    # figures quoted in the prose rather than in a table
    multi_span = {name: {dim: multi_span_share(results, dim) for dim in dims}
                  for name, (results, key) in runs.items() if key is None}
    failures = failure_anatomy(runs[cfg["failure_run"]][0], articles, dims, max_coverage)
    recall = candidate_recall(ref_results, runs[cfg["recall_run"]][0], dims,
                              cfg["recall_key"], cfg["top_k"])
    scope_lexicon = yaml.safe_load(open(Path(cfg["rule_config"])))["scope_lexicon"]
    proximity = label_proximity(articles, scope_lexicon)

    stats = dict(
        config=str(args.config),
        agreement_reference=cfg["agreement_reference"],
        breakdown_run=cfg["breakdown_run"],
        mechanical=mechanical,
        discrimination=discrim,
        agreement=agree,
        by_label=by_label,
        by_class=by_class,
        failure_run=cfg["failure_run"],
        recall_run=cfg["recall_run"],
        top_k=cfg["top_k"],
        multi_span=multi_span,
        failures=failures,
        candidate_recall=recall,
        label_proximity=proximity,
    )
    out = MNT / cfg["output"]
    out.parent.mkdir(parents=True, exist_ok=True)
    json.dump(stats, open(out, "w"), indent=2, default=float)
    print(report(stats, dims))
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
