"""Ch 7 pipeline, step 5: the three thesis tables and the run manifest.

Reads the step-1 pairing output, the step-3 generation output and the
keyword-recovery output, and writes under `report.tables_dir`:

  dataset_statistics.{csv,md}   per clause type and total, counts only
  keyword_recovery.{csv,md}     experiment 1, two rows per type by same_meaning
  span_validation.{csv,md}      experiment 2, contrast groups by status and
                                contrast quotes by check, per clause type
  grounding.{csv,md}            experiment 2, prompt v4 grounding lists: per
                                clause type, outputs by grounding status, empty
                                lists per side, quotes per side, quote checks
  contrast_kinds.{csv,md}       contrast groups by same_meaning and kind, and
                                the consistency flags, per clause type

plus `report.manifest` (config, model, prompt version and hash, output files
with sizes, headline counts). All settings come from the YAML config.

Schema generation_v4 only (prompt v4, 0917): grounding is two lists of
quotes and there are no shared groups. Older outputs (v2, v3) are not read
by this version of the report; their tables are in the archived runs.

Usage (from the repo root):
    python3 -m src.tool.pipeline.report_stats [--config src/tool/runs/0917_final/0917_a_30b.yaml]
"""

import argparse
import csv
import hashlib
import json
import os
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import yaml

from src.data.paths import MNT_ROOT
from src.tool.pipeline.explain_differences import GROUNDING_STATUSES, SCHEMA

DEFAULT_CONFIG = Path(__file__).parents[1] / "runs" / "0917_final" / "0917_a_30b.yaml"
QUOTE_CHECKS = ("verbatim", "non_degenerate", "passes")


def resolve_output(path_str: str) -> Path:
    p = Path(path_str)
    return p if p.is_absolute() else MNT_ROOT / p


def pct(num, den):
    return round(100 * num / den, 1) if den else None


def fmt(v):
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:.1f}"
    if isinstance(v, int):
        return f"{v:,}"
    return str(v)


def write_table(path_stem: Path, header: list, rows: list, caption: str, notes: list = ()):
    with open(path_stem.with_suffix(".csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            w.writerow(["" if v is None else v for v in r])
    lines = [f"**{caption}**", "", "| " + " | ".join(header) + " |",
             "|" + "|".join("---" for _ in header) + "|"]
    lines += ["| " + " | ".join(fmt(v) for v in r) + " |" for r in rows]
    lines += [""] + [f"Note: {n}" for n in notes]
    path_stem.with_suffix(".md").write_text("\n".join(lines) + "\n")
    print(f"  wrote {path_stem.with_suffix('.csv').name}, {path_stem.with_suffix('.md').name}")


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------

def dataset_statistics(stage1: dict, gen: dict) -> tuple:
    header = ["clause type", "treaties", "articles", "multi-article treaties",
              "article pairs", "sentences", "identical", "matched", "near-identical",
              "unmatched", "unique matched pairs", "generated outputs", "keyword vocabulary"]
    generated = Counter(a["clause_type"] for a in gen["analyses"] if not a.get("parse_error"))
    n_generated = sum(generated.values())
    rows, tot = [], defaultdict(int)
    for ct, st in stage1["stats"]["per_clause_type"].items():
        # treaties/articles used equal the eligible pool on a full run and
        # differ only under `limit` (pilot).
        row = [ct, st.get("treaties_used", st["eligible_treaties"]), st["articles_used"],
               st["treaties_with_multiple_articles"], st["article_pairs"], st["sentences"],
               st["identical"], st["matched"], st.get("near_identical", 0), st["unmatched"],
               st["unique_matched"], generated[ct], st["keyword_vocabulary"]]
        rows.append(row)
        for k, v in zip(header[1:], row[1:]):
            tot[k] += v or 0
    totals = stage1["stats"]["totals"]
    n_treaties = len({a["treaty_id"] for a in stage1.get("articles", {}).values()}) or tot["treaties"]
    rows.append(["all", n_treaties, totals["articles"], tot["multi-article treaties"],
                 totals["article_pairs"], totals["sentences"], totals["identical"],
                 totals["matched"], totals.get("near_identical", 0), totals["unmatched"],
                 totals["unique_matched"], n_generated, ""])
    shared_arts = totals.get("articles_shared_with_other_types", 0)
    shared_pairs = gen["meta"].get("n_items", n_generated) - gen["meta"]["n_unique_sentence_pairs"]
    notes = []
    if shared_arts:
        notes.append(f"{shared_arts:,} articles carry two clause-type labels (National "
                     f"Treatment and MFN) and are counted under each type; the 'all' row "
                     f"counts every article once. The per-type treaty counts therefore do "
                     f"not add up to the 'all' row.")
    if totals.get("near_identical"):
        notes.append(f"'near-identical' counts matched pairs above the identical cosine "
                     f"threshold whose texts are not the same string; they are included in "
                     f"'matched' and were generated. 'identical' counts exact string matches.")
    if shared_pairs:
        notes.append(f"{shared_pairs:,} unique sentence pairs occur under two clause types "
                     f"and were generated once per type, since the prompt names the type; "
                     f"'unique matched pairs' counts each sentence pair once, 'generated "
                     f"outputs' counts each generation.")
    return header, rows, notes


def keyword_recovery(kr: dict) -> tuple:
    header = ["clause type", "same_meaning", "eligible", "evaluable", "missing",
              "any-keyword recovered", "any %", "all-keyword recovered", "all %",
              "keywords", "keywords recovered", "keyword %"]
    rows = []
    blocks = list(kr["per_clause_type"].items()) + [("all", kr["overall"])]
    for ct, per_sm in blocks:
        for sm in ("False", "True", "unparsed"):
            b = per_sm.get(sm)
            if not b or not b["eligible"]:
                continue
            rows.append([ct, sm, b["eligible"], b["evaluable"], b["missing"],
                         b["any"], b["any_pct_of_evaluable"], b["all"], b["all_pct_of_evaluable"],
                         b["keywords_total"], b["keywords_recovered"], b["keyword_pct"]])
    return header, rows


def _clause_types(gen: dict) -> list:
    return [ct for ct in gen["stats"]["same_meaning_by_clause_type"]] + ["all"]


def _count_quote(c: dict, sp: dict):
    c["quotes"] += 1
    for check in QUOTE_CHECKS:
        c[check] += bool(sp[check])


def span_validation(gen: dict) -> tuple:
    """Contrast groups by status and contrast quotes by check, per clause type.

    Groups are counted per group (a linked A/B pair); quotes per non-empty
    side. Percentages are over non-empty quotes.
    """
    header = ["clause type", "contrast groups", "valid", "allowed absence", "invalid",
              "quotes", "verbatim", "verbatim %", "non-degenerate", "non-degenerate %",
              "all checks", "all checks %"]
    agg = defaultdict(lambda: defaultdict(int))
    for a in gen["analyses"]:
        if a.get("parse_error"):
            continue
        for g in a["contrast_spans"]:
            for ct in (a["clause_type"], "all"):
                c = agg[ct]
                c["groups"] += 1
                c[g["status"]] += 1
                for side in ("a", "b"):
                    if not g[side]["empty"]:
                        _count_quote(c, g[side])
    rows = []
    for ct in _clause_types(gen):
        c = agg.get(ct)
        if not c:
            continue
        rows.append([ct, c["groups"], c["valid"], c["allowed_absence"], c["invalid"],
                     c["quotes"], c["verbatim"], pct(c["verbatim"], c["quotes"]),
                     c["non_degenerate"], pct(c["non_degenerate"], c["quotes"]),
                     c["passes"], pct(c["passes"], c["quotes"])])
    return header, rows


def grounding(gen: dict) -> tuple:
    """Prompt v4 grounding lists, per clause type, with explicit denominators.

    Output-level columns are over parsed outputs: status (empty: both lists
    empty; valid: every quote passes; partial: some pass; invalid: none
    passes), grounded (valid or partial), and how many outputs have an empty
    list on A, on B, on both. Quote-level columns are over non-empty
    grounding quotes on either side.
    """
    header = ["clause type", "parsed outputs", "empty", "valid", "partial", "invalid",
              "grounded", "grounded %", "empty list A", "empty list B", "both empty",
              "quotes A", "quotes B", "quotes", "verbatim", "verbatim %",
              "non-degenerate", "non-degenerate %", "all checks", "all checks %"]
    agg = defaultdict(lambda: defaultdict(int))
    for a in gen["analyses"]:
        if a.get("parse_error"):
            continue
        gr = a["grounding"]
        for ct in (a["clause_type"], "all"):
            c = agg[ct]
            c["outputs"] += 1
            c[gr["status"]] += 1
            c["grounded"] += bool(gr["grounded"])
            c["both_empty"] += gr["a"]["empty"] and gr["b"]["empty"]
            for side in ("a", "b"):
                c[f"empty_{side}"] += bool(gr[side]["empty"])
                c[f"quotes_{side}"] += gr[side]["n_quotes"]
                for sp in gr[side]["quotes"]:
                    _count_quote(c, sp)
    rows = []
    for ct in _clause_types(gen):
        c = agg.get(ct)
        if not c:
            continue
        rows.append([ct, c["outputs"]] + [c[s] for s in GROUNDING_STATUSES]
                    + [c["grounded"], pct(c["grounded"], c["outputs"]),
                       c["empty_a"], c["empty_b"], c["both_empty"],
                       c["quotes_a"], c["quotes_b"], c["quotes"],
                       c["verbatim"], pct(c["verbatim"], c["quotes"]),
                       c["non_degenerate"], pct(c["non_degenerate"], c["quotes"]),
                       c["passes"], pct(c["passes"], c["quotes"])])
    return header, rows


def contrast_kinds(gen: dict) -> tuple:
    """Prompt v3 only: contrast groups by (same_meaning, kind) and consistency flags."""
    header = ["clause type", "parsed outputs", "same_meaning true", "same_meaning false",
              "contrast groups", "stylistic in true", "meaning in true",
              "stylistic in false", "meaning in false", "kind missing",
              "explanation empty", "grounding malformed", "false without contrast",
              "false without meaning kind", "true with meaning kind",
              "contrast not in explanation", "any flag", "stylistic not in explanation"]
    agg = defaultdict(Counter)
    for a in gen["analyses"]:
        if a.get("parse_error") or "consistency" not in a:
            continue
        for ct in (a["clause_type"], "all"):
            c = agg[ct]
            c["parsed"] += 1
            c["true" if a["same_meaning"] else "false"] += 1
            for g in a["contrast_spans"]:
                c["groups"] += 1
                c[f"{g.get('kind') or 'missing'}_in_{'true' if a['same_meaning'] else 'false'}"] += 1
            f = a["consistency"]
            c["kind_missing"] += f["contrast_kind_missing"]
            c["expl_empty"] += bool(f["explanation_empty"])
            c["gr_malformed"] += bool(f.get("grounding_malformed"))
            c["false_no_contrast"] += bool(f["false_without_contrast"])
            c["false_no_meaning"] += bool(f["false_without_meaning_kind"])
            c["true_meaning"] += bool(f["true_with_meaning_kind"])
            c["not_discussed"] += f["contrast_not_in_explanation"]
            c["any"] += bool(f["any"])
            c["stylistic_not_discussed"] += f.get("stylistic_not_in_explanation", 0)
    if not agg:
        return header, []
    rows = []
    for ct in _clause_types(gen):
        c = agg.get(ct)
        if not c:
            continue
        rows.append([ct, c["parsed"], c["true"], c["false"], c["groups"],
                     c["stylistic_in_true"], c["meaning_in_true"],
                     c["stylistic_in_false"], c["meaning_in_false"],
                     c["kind_missing"],
                     c["expl_empty"], c["gr_malformed"], c["false_no_contrast"], c["false_no_meaning"],
                     c["true_meaning"], c["not_discussed"], c["any"], c["stylistic_not_discussed"]])
    return header, rows


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def file_entry(path: Path) -> dict:
    if not path.exists():
        return {"path": str(path), "exists": False}
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return {"path": str(path), "exists": True, "bytes": path.stat().st_size,
            "sha256": h.hexdigest(),
            "modified": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()}


def main():
    parser = argparse.ArgumentParser(description="Ch 7 pipeline tables and manifest")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    cfg = yaml.safe_load(open(args.config))

    dataset = cfg.get("dataset", "A")
    paths = {
        "sentence_pairs": resolve_output(cfg["sentence_pairs_output"]),
        "pair_differences": resolve_output(cfg["output"]),
        "keyword_recovery": resolve_output(cfg["keyword_recovery"]["output"]),
    }
    # Step 4 exists only where the NLS pool is on (dataset A).
    if cfg.get("nls_package"):
        paths["nls_package"] = resolve_output(cfg["nls_package"]["output"])
    if (cfg.get("pools") or {}).get("treaty_pairs"):
        manifest_extra = {"treaty_pairs": cfg["pools"]["treaty_pairs"]["pairs"]}
    else:
        manifest_extra = {}
    if cfg.get("ranking"):
        rk = resolve_output(cfg["ranking"]["dir"])
        paths["selected_pairs"] = rk / "selected_pairs.json"
        paths["ranking"] = rk / "ranking.json"
    stage1 = json.load(open(paths["sentence_pairs"]))
    gen = json.load(open(paths["pair_differences"]))
    kr = json.load(open(paths["keyword_recovery"]))
    if gen["meta"].get("schema") != SCHEMA:
        raise SystemExit(f"{paths['pair_differences']} has schema {gen['meta'].get('schema')!r}; "
                         f"this report reads {SCHEMA} only (prompt v4 grounding lists)")

    tables_dir = resolve_output(cfg["report"]["tables_dir"])
    tables_dir.mkdir(parents=True, exist_ok=True)
    print(f"Tables under {tables_dir}:")
    h, r, notes = dataset_statistics(stage1, gen)
    write_table(tables_dir / "dataset_statistics", h, r,
                f"Dataset statistics (dataset {dataset}, counts only)", notes)
    h, r = keyword_recovery(kr)
    write_table(tables_dir / "keyword_recovery", h, r,
                "Experiment 1: keyword recovery, by clause type and same_meaning")
    h, r = span_validation(gen)
    write_table(tables_dir / "span_validation", h, r,
                "Experiment 2: contrast quote validation, by clause type",
                ["Groups are linked A/B quote pairs; 'allowed absence' is a group with one "
                 "side empty (a model-proposed absence) whose other side passes. Quote "
                 "percentages are over non-empty quotes."])
    h, r = grounding(gen)
    write_table(tables_dir / "grounding", h, r,
                "Experiment 2: grounding lists (prompt v4), by clause type",
                ["Output columns are over parsed outputs: 'empty' = both lists empty, "
                 "'valid' = every quote passes, 'partial' = some pass, 'invalid' = none "
                 "passes; 'grounded' = valid or partial. Quote columns are over non-empty "
                 "grounding quotes on either side. Quotes are not paired across sides."])
    h, r = contrast_kinds(gen)
    if r:
        write_table(tables_dir / "contrast_kinds", h, r,
                    "Contrast groups by same_meaning and kind, with consistency flags",
                    ["Flags are mechanical checks of the prompt's own rules, not correctness. "
                     "'contrast not in explanation' is a lexical heuristic over meaning groups: "
                     "a meaning group none of whose content words occurs in the explanation. "
                     "'stylistic not in explanation' is the same count over stylistic groups, "
                     "reported but not a flag (stylistic groups may be covered collectively)."])

    manifest = {
        "dataset": dataset,
        "config": str(args.config),
        "config_sha256": hashlib.sha256(Path(args.config).read_bytes()).hexdigest(),
        "written": datetime.now(timezone.utc).isoformat(),
        "embedding_model": stage1["meta"]["embedding_model"],
        "generation_schema": gen["meta"].get("schema"),
        "generation_model": gen["meta"]["model"],
        "generation_dry_run": gen["meta"].get("dry_run", False),
        "prompt": gen["meta"]["prompt"],
        "prompt_version": gen["meta"].get("prompt_version"),
        "prompt_sha256": gen["meta"].get("prompt_sha256"),
        "temperature": gen["meta"]["temperature"],
        "max_tokens": gen["meta"]["max_tokens"],
        "evidence_model": (cfg.get("nls_package") or {}).get("evidence_model"),
        "ranking": (cfg.get("ranking") if cfg.get("ranking") else None),
        "lemmatizer": kr["meta"]["lemmatizer"],
        "counts": {
            **stage1["stats"]["totals"],
            "unique_pairs_generated": gen["meta"]["n_analysed"],
            "parse_errors": gen["stats"]["parse_errors"],
            "near_identical_items": gen["meta"].get("n_near_identical_items", 0),
            "consistency_flags": gen["stats"].get("consistency_flags"),
            "contrast_kind_by_same_meaning": gen["stats"].get("contrast_kind_by_same_meaning"),
            "grounding_status": gen["stats"].get("group_status", {}).get("grounding"),
            "grounding_lists": gen["stats"].get("grounding_lists"),
            "nls_unresolved": len(stage1["stats"]["selection"]
                                  .get("Non-lowering of Standards (NLS)", {})
                                  .get("unresolved_clauses", [])),
        },
        **manifest_extra,
        "files": {name: file_entry(p) for name, p in paths.items()},
        "tables": sorted(os.listdir(tables_dir)),
    }
    if manifest["generation_dry_run"]:
        print("  ! generation output is a DRY RUN (fabricated answers), not model output")
    m_path = resolve_output(cfg["report"]["manifest"])
    with open(m_path, "w") as f:
        json.dump(manifest, f, indent=1)
    print(f"Manifest: {m_path}")


if __name__ == "__main__":
    main()
