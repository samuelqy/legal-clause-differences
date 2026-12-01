"""Fixture checks for the prompt v4 output contract (schema generation_v4).

No server, no data files: hand-written model answers are parsed and
validated with the real code of `explain_differences.py`, then slimmed with
`build_ui.slim_analysis`, and the report aggregations of `report_stats.py`
are run over the resulting analyses. Covers: several grounding quotes per
side, empty grounding lists (one side, both sides), one-sided contrast
groups, conflicting verdict / kind outputs, a bare-string grounding side, a
failing (paraphrased) quote and a degenerate quote.

Run from the repository root:
    python3 src/tool/scripts/check_v4_fixtures.py
Exit status is non-zero on the first failed assertion.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from src.tool.pipeline import report_stats  # noqa: E402
from src.tool.pipeline.explain_differences import (  # noqa: E402
    SCHEMA, fabricate, parse_response, validate,
)
from src.tool.ui.build_ui import slim_analysis  # noqa: E402

A = ("Each Contracting Party shall accord to investments of investors of the other "
     "Contracting Party treatment no less favourable than that which it accords to "
     "investments of its own investors.")
B = ("Each Contracting Party shall accord to investments of investors of the other "
     "Contracting Party treatment no less favourable than that accorded to investments "
     "of investors of any third State.")

ITEM = {"pair_key": "k1", "clause_type": "National Treatment", "treaty_a": "T1",
        "treaty_b": "T2", "sentence_a": A, "sentence_b": B, "l3_agreement": "partial"}


def answer(**fields) -> str:
    base = {"same_meaning": False,
            "contrast_spans": [{"a": "its own investors", "b": "investors of any third State",
                                "kind": "meaning"}],
            "explanation": "A compares with its own investors, B with investors of any third State.",
            "grounding": {"a": ["its own investors"], "b": ["any third State"]}}
    base.update(fields)
    return json.dumps(base)


def check(name: str, raw: str) -> dict:
    parsed = parse_response(raw)
    assert parsed is not None, f"{name}: parse failed"
    out = validate(ITEM, parsed)
    slim = slim_analysis({**ITEM, "parse_error": False, **out}, None)
    assert "sh" not in slim and "shared_spans" not in out, f"{name}: shared groups still present"
    return {"out": out, "slim": slim}


def main():
    cases = {}

    # 1. several quotes per side, unequal lengths, all verbatim
    r = check("multi", answer(grounding={"a": ["its own investors", "no less favourable"],
                                         "b": ["any third State"]}))
    g = r["out"]["grounding"]
    assert (g["a"]["n_quotes"], g["b"]["n_quotes"]) == (2, 1)
    assert g["status"] == "valid" and g["grounded"] and r["out"]["grounded"]
    assert len(r["slim"]["g"]["a"]) == 2 and r["slim"]["g"]["gr"] == 1
    cases["multi"] = r["out"]

    # 2. one empty list: still grounded through the other side
    r = check("one_empty", answer(grounding={"a": [], "b": ["any third State"]}))
    g = r["out"]["grounding"]
    assert g["a"]["empty"] and not g["b"]["empty"] and g["status"] == "valid" and g["grounded"]
    cases["one_empty"] = r["out"]

    # 3. both lists empty: never grounded, status empty, no consistency flag
    r = check("both_empty", answer(grounding={"a": [], "b": []}))
    g = r["out"]["grounding"]
    assert g["status"] == "empty" and not g["grounded"] and g["n_quotes"] == 0
    assert not r["out"]["consistency"]["grounding_malformed"]
    assert r["slim"]["g"]["st"] == "empty" and r["slim"]["g"]["gr"] == 0
    cases["both_empty"] = r["out"]

    # 4. one quote fails (paraphrase), one passes: partial, still grounded
    r = check("partial", answer(grounding={"a": ["its own investors", "own domestic investors"],
                                           "b": []}))
    g = r["out"]["grounding"]
    assert g["status"] == "partial" and g["grounded"] and g["a"]["n_passing"] == 1
    assert [sp["passes"] for sp in g["a"]["quotes"]] == [True, False]
    cases["partial"] = r["out"]

    # 5. every quote fails (a whole-sentence quote is degenerate): invalid, not grounded
    r = check("invalid", answer(grounding={"a": [A], "b": ["third-country investors"]}))
    g = r["out"]["grounding"]
    assert g["status"] == "invalid" and not g["grounded"]
    assert g["a"]["quotes"][0]["verbatim"] and not g["a"]["quotes"][0]["non_degenerate"]
    cases["invalid"] = r["out"]

    # 6. blank entries inside a list are dropped and counted
    r = check("blank", answer(grounding={"a": ["", "its own investors", "  "], "b": [""]}))
    g = r["out"]["grounding"]
    assert g["a"]["n_quotes"] == 1 and g["a"]["blank_entries"] == 2
    assert g["b"]["empty"] and g["b"]["blank_entries"] == 1 and g["status"] == "valid"

    # 7. v3-style bare strings: read as one-element lists, flagged malformed
    r = check("bare_string", answer(grounding={"a": "its own investors", "b": ""}))
    g = r["out"]["grounding"]
    assert g["a"]["n_quotes"] == 1 and g["b"]["empty"] and g["malformed"]
    assert r["out"]["consistency"]["grounding_malformed"] and r["out"]["consistency"]["any"]
    assert "grounding_malformed" in r["slim"]["cf"]
    cases["bare_string"] = r["out"]

    # 8. grounding missing altogether: empty, malformed
    r = check("missing", answer(grounding=None))
    assert r["out"]["grounding"]["status"] == "empty" and r["out"]["grounding"]["malformed"]

    # 9. one-sided contrast group (absence), verdict false with a meaning kind
    r = check("one_sided", answer(contrast_spans=[{"a": "", "b": "of any third State", "kind": "meaning"}]))
    c = r["out"]["contrast_spans"][0]
    assert c["status"] == "allowed_absence" and c["a"]["empty"] and c["kind"] == "meaning"
    assert not r["out"]["consistency"]["false_without_meaning_kind"]
    cases["one_sided"] = r["out"]

    # 10. conflicting verdict / kind: true with a meaning group, false with only stylistic
    r = check("true_meaning", answer(same_meaning=True))
    assert r["out"]["consistency"]["true_with_meaning_kind"] and r["out"]["consistency"]["any"]
    cases["true_meaning"] = r["out"]
    r = check("false_stylistic", answer(contrast_spans=[{"a": "its own investors",
                                                         "b": "investors of any third State",
                                                         "kind": "stylistic"}]))
    assert r["out"]["consistency"]["false_without_meaning_kind"]
    r = check("false_no_contrast", answer(contrast_spans=[]))
    assert r["out"]["consistency"]["false_without_contrast"]
    r = check("kind_missing", answer(contrast_spans=[{"a": "its own investors", "b": "any third State"}]))
    assert r["out"]["consistency"]["contrast_kind_missing"] == 1
    assert r["out"]["contrast_spans"][0]["kind"] is None
    cases["kind_missing"] = r["out"]

    # 11. both contrast sides empty: invalid group
    r = check("both_sides_empty", answer(contrast_spans=[{"a": "", "b": "", "kind": "meaning"}]))
    assert r["out"]["contrast_spans"][0]["status"] == "invalid"

    # 12. the dry-run fabrication obeys the v4 shape
    fake = parse_response(fabricate({**ITEM, "l3_agreement": "equal"}))
    assert "shared_spans" not in fake and isinstance(fake["grounding"]["a"], list)
    fake = parse_response(fabricate(ITEM))
    assert len(fake["grounding"]["a"]) == 2 and len(fake["grounding"]["b"]) == 1

    # 13. report aggregations over the fixture analyses
    analyses = [{**ITEM, "parse_error": False, **out} for out in cases.values()]
    gen = {"meta": {"schema": SCHEMA}, "stats": {"same_meaning_by_clause_type": {ITEM["clause_type"]: {}}},
           "analyses": analyses}
    h, rows = report_stats.grounding(gen)
    row = dict(zip(h, rows[-1]))
    assert row["clause type"] == "all" and row["parsed outputs"] == len(analyses)
    assert row["empty"] == 1 and row["partial"] == 1 and row["invalid"] == 1
    assert row["grounded"] == len(analyses) - 2          # both_empty and invalid
    assert row["both empty"] == 1 and row["empty list B"] == 3   # both_empty, partial, bare_string
    assert row["quotes"] == sum(a["grounding"]["n_quotes"] for a in analyses)
    h, rows = report_stats.span_validation(gen)
    row = dict(zip(h, rows[-1]))
    assert row["contrast groups"] == len(analyses) and row["allowed absence"] == 1
    assert row["quotes"] == 2 * len(analyses) - 1
    h, rows = report_stats.contrast_kinds(gen)
    row = dict(zip(h, rows[-1]))
    assert row["grounding malformed"] == 1 and row["true with meaning kind"] == 1
    assert row["kind missing"] == 1

    print(f"all fixture checks passed ({len(cases)} analyses aggregated)")


if __name__ == "__main__":
    main()
