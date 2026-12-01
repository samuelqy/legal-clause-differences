"""Cross-model comparison of the final Chapter 7 run (0917_final).

Reads the manifests, tables and timing of the nine full runs (three models
x A, B, T) under $THESIS_MNT/tool/{a,b,t}_0917_final_{30b,qwen36,qwen38}/
and writes $THESIS_MNT/tool/final_0917/comparison.md (+ comparison.json):
one table per dataset with the three models side by side, and a failures
section listing parse errors per run with their likely cause (truncation at
max_tokens versus malformed JSON) so they stay visible. A run whose files
are missing is reported as missing, not skipped silently. Nothing is
recomputed from raw answers; every number comes from the run's own tables
and manifest.

    python3 -m src.tool.runs.0917_final.compare_models
"""

import csv
import json
import os
from pathlib import Path

from src.data.paths import MNT_ROOT

MODELS = [("30b", "Qwen3-30B-A3B-Instruct-2507"), ("qwen36", "Qwen3.6-35B-A3B"), ("qwen38", "Qwen3.8-27B")]
DATASETS = [("a", "A: Canadian pool + NLS, seeded sample"), ("b", "B: corpus-wide ranked, 500 pairs"),
            ("t", "T: five treaty pairs")]
OUT_DIR = MNT_ROOT / "tool" / "final_0917"


def read_csv(path: Path) -> list:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def row_all(rows: list, key: str = "clause type", extra: dict = None) -> dict:
    for r in rows:
        if r[key] == "all" and all(r.get(k) == v for k, v in (extra or {}).items()):
            return r
    return {}


def fmt(v, pct=False):
    if v in (None, ""):
        return "n/a"
    try:
        x = float(v)
    except (TypeError, ValueError):
        return str(v)
    if pct:
        return f"{x:.1f}%"
    return f"{int(x):,}" if x == int(x) else f"{x:.1f}"


def timing(run: Path) -> dict:
    out = {}
    p = run / "timing.tsv"
    if p.exists():
        for r in csv.DictReader(open(p), delimiter="\t"):
            out[r["stage"]] = int(r["seconds"])
    return out


def summarize(run: Path) -> dict:
    m_path = run / "manifest.json"
    if not m_path.exists():
        return {"missing": True, "path": str(run)}
    m = json.load(open(m_path))
    t = run / "tables"
    kr = read_csv(t / "keyword_recovery.csv")
    sv = row_all(read_csv(t / "span_validation.csv"))
    gr = row_all(read_csv(t / "grounding.csv"))
    ck = row_all(read_csv(t / "contrast_kinds.csv"))
    tm = timing(run)
    c = m["counts"]
    kinds = c.get("contrast_kind_by_same_meaning") or {}
    items = c.get("unique_pairs_generated")
    parsed = int(ck.get("parsed outputs") or 0)
    gen_s = tm.get("generation")
    out = {
        "missing": False, "path": str(run), "model": m.get("generation_model"),
        "dry_run": m.get("generation_dry_run"), "prompt_version": m.get("prompt_version"),
        "prompt_sha256": m.get("prompt_sha256"), "schema": m.get("generation_schema"),
        "article_pairs": c.get("article_pairs"), "matched": c.get("matched"),
        "near_identical": c.get("near_identical"), "unique_matched": c.get("unique_matched"),
        "items": items, "parsed": parsed, "parse_errors": c.get("parse_errors"),
        "same_true": ck.get("same_meaning true"), "same_false": ck.get("same_meaning false"),
        "contrast_groups": ck.get("contrast groups"),
        "stylistic_in_true": (kinds.get("True") or {}).get("stylistic", 0),
        "meaning_in_true": (kinds.get("True") or {}).get("meaning", 0),
        "stylistic_in_false": (kinds.get("False") or {}).get("stylistic", 0),
        "meaning_in_false": (kinds.get("False") or {}).get("meaning", 0),
        "flag_false_no_meaning": ck.get("false without meaning kind"),
        "flag_true_meaning": ck.get("true with meaning kind"),
        "flag_kind_missing": ck.get("kind missing"),
        "flag_grounding_malformed": ck.get("grounding malformed"),
        "flag_not_named": ck.get("contrast not in explanation"),
        "stylistic_not_named": ck.get("stylistic not in explanation"),
        "flag_any": ck.get("any flag"),
        "flag_any_pct": (100 * float(ck["any flag"]) / parsed) if parsed and ck.get("any flag") else None,
        "contrast_quotes": sv.get("quotes"), "contrast_pass_pct": sv.get("all checks %"),
        "contrast_verbatim_pct": sv.get("verbatim %"),
        "contrast_valid": sv.get("valid"), "contrast_absence": sv.get("allowed absence"),
        "contrast_invalid": sv.get("invalid"),
        "grounded": gr.get("grounded"), "grounded_pct": gr.get("grounded %"),
        "grounding_empty": gr.get("empty"), "grounding_partial": gr.get("partial"),
        "grounding_invalid": gr.get("invalid"), "grounding_empty_a": gr.get("empty list A"),
        "grounding_empty_b": gr.get("empty list B"), "grounding_quotes": gr.get("quotes"),
        "grounding_quotes_a": gr.get("quotes A"), "grounding_quotes_b": gr.get("quotes B"),
        "grounding_pass_pct": gr.get("all checks %"),
        "generation_seconds": gen_s,
        "calls_per_s": (items / gen_s) if items and gen_s else None,
    }
    for sm in ("False", "True"):
        r = row_all(kr, extra={"same_meaning": sm})
        out[f"kw_{sm.lower()}_eligible"] = r.get("eligible")
        out[f"kw_{sm.lower()}_any_pct"] = r.get("any %")
        out[f"kw_{sm.lower()}_all_pct"] = r.get("all %")
    return out


def failures(run: Path, max_tokens: int = 1200) -> list:
    """Parse errors with a coarse cause, read from the generation file."""
    m_path = run / "manifest.json"
    if not m_path.exists():
        return []
    m = json.load(open(m_path))
    gen_path = Path(m["files"]["pair_differences"]["path"])
    if not gen_path.exists():
        return []
    gen = json.load(open(gen_path))
    out = []
    for a in gen["analyses"]:
        if not a.get("parse_error"):
            continue
        raw = a.get("raw") or ""
        if not raw.strip():
            cause = "empty answer"
        elif raw.rstrip().endswith("}"):
            cause = "malformed JSON (complete braces)"
        else:
            cause = f"truncated (no closing brace; likely max_tokens={max_tokens})"
        out.append({"pair_key": a["pair_key"], "clause_type": a["clause_type"],
                    "raw_chars": len(raw), "cause": cause})
    return out


ROWS = [
    ("Article pairs", "article_pairs", False), ("Matched sentence pairs", "matched", False),
    ("Generation items", "items", False), ("Parsed outputs", "parsed", False),
    ("Parse errors", "parse_errors", False),
    ("Verdict same meaning", "same_true", False), ("Verdict different meaning", "same_false", False),
    ("Contrast groups", "contrast_groups", False),
    ("  stylistic in same-meaning", "stylistic_in_true", False),
    ("  meaning in same-meaning (flag)", "meaning_in_true", False),
    ("  stylistic in different-meaning", "stylistic_in_false", False),
    ("  meaning in different-meaning", "meaning_in_false", False),
    ("Keyword recovery, different row: eligible", "kw_false_eligible", False),
    ("  any keyword", "kw_false_any_pct", True), ("  all keywords", "kw_false_all_pct", True),
    ("Keyword recovery, same row: eligible", "kw_true_eligible", False),
    ("  any keyword", "kw_true_any_pct", True), ("  all keywords", "kw_true_all_pct", True),
    ("Contrast quotes", "contrast_quotes", False), ("  verbatim", "contrast_verbatim_pct", True),
    ("  all checks", "contrast_pass_pct", True),
    ("  groups valid / absence / invalid", None, None),
    ("Grounded outputs", "grounded", False), ("  grounded %", "grounded_pct", True),
    ("  both lists empty", "grounding_empty", False), ("  partial", "grounding_partial", False),
    ("  invalid", "grounding_invalid", False),
    ("  empty list A / B", None, None),
    ("Grounding quotes (A + B)", "grounding_quotes", False), ("  all checks", "grounding_pass_pct", True),
    ("Flags: different without meaning kind", "flag_false_no_meaning", False),
    ("Flags: same with meaning kind", "flag_true_meaning", False),
    ("Flags: kind missing", "flag_kind_missing", False),
    ("Flags: grounding malformed", "flag_grounding_malformed", False),
    ("Flags: meaning contrast not named in explanation", "flag_not_named", False),
    ("  stylistic contrast not named (not a flag)", "stylistic_not_named", False),
    ("Flags: any (outputs)", "flag_any", False), ("  any %", "flag_any_pct", True),
    ("Generation wall clock (s)", "generation_seconds", False), ("  calls / s", "calls_per_s", False),
]


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    summary, lines = {}, ["# Final run (0917_final): three models on prompt v4", ""]
    lines += ["Every number is read from the run's own `manifest.json`, `tables/*.csv` and "
              "`timing.tsv`; nothing is recomputed. Keyword recovery rows are by the model's "
              "own verdict, so the two models' rows are not the same input subset. Dry runs "
              "are marked. Percentages: keyword rows over evaluable pairs; quote rows over "
              "non-empty quotes; grounded and flag rows over parsed outputs.", ""]
    for ds, ds_label in DATASETS:
        lines += [f"## {ds_label}", ""]
        runs = {tag: summarize(MNT_ROOT / "tool" / f"{ds}_0917_final_{tag}") for tag, _ in MODELS}
        summary[ds] = runs
        head = "| | " + " | ".join(name for _, name in MODELS) + " |"
        lines += [head, "|---|" + "---:|" * len(MODELS)]
        lines.append("| Status | " + " | ".join(
            "missing" if r["missing"] else ("DRY RUN" if r["dry_run"] else f"ok, {r['prompt_version']}")
            for r in runs.values()) + " |")
        for label, key, pct in ROWS:
            cells = []
            for r in runs.values():
                if r["missing"]:
                    cells.append("n/a")
                elif key is None and label.strip().startswith("groups valid"):
                    cells.append(f"{fmt(r['contrast_valid'])} / {fmt(r['contrast_absence'])} / {fmt(r['contrast_invalid'])}")
                elif key is None:
                    cells.append(f"{fmt(r['grounding_empty_a'])} / {fmt(r['grounding_empty_b'])}")
                else:
                    cells.append(fmt(r.get(key), pct))
            lines.append(f"| {label} | " + " | ".join(cells) + " |")
        lines.append("")
        # step 1 must agree across the three models
        pairing = {tag: (r.get("article_pairs"), r.get("matched"), r.get("unique_matched"), r.get("items"))
                   for tag, r in runs.items() if not r["missing"]}
        if len(set(pairing.values())) > 1:
            lines.append(f"! step 1 differs between models: {pairing}")
        shas = {r.get("prompt_sha256") for r in runs.values() if not r["missing"]}
        if len(shas) > 1:
            lines.append(f"! prompt hashes differ between models: {shas}")
        lines.append("")
    lines += ["## Failures (parse errors)", ""]
    any_fail = False
    for ds, _ in DATASETS:
        for tag, name in MODELS:
            run = MNT_ROOT / "tool" / f"{ds}_0917_final_{tag}"
            fs = failures(run)
            if not fs:
                continue
            any_fail = True
            lines.append(f"- {ds.upper()} / {name}: {len(fs)} parse errors")
            for f in fs:
                lines.append(f"  - `{f['pair_key']}` ({f['clause_type']}), {f['raw_chars']} chars: {f['cause']}")
    if not any_fail:
        lines.append("none recorded (or runs missing)")
    lines.append("")
    (OUT_DIR / "comparison.md").write_text("\n".join(lines))
    (OUT_DIR / "comparison.json").write_text(json.dumps(summary, indent=1))
    print("\n".join(lines))
    print(f"\nwritten: {OUT_DIR / 'comparison.md'}")


if __name__ == "__main__":
    main()
