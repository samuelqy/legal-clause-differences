"""Ch 7 pipeline, step 3: LLM generation over matched sentence pairs.

For each matched, non-identical sentence pair from step 1, the model says
whether the two sentences mean the same (`same_meaning`), lists contrast
groups (linked A/B quotes, each with a kind), explains the difference or the
shared rule, and grounds the explanation in a list of quotes per side. Every
quote goes through the mechanical checks of Chapter 6: verbatim, non-empty,
not the whole sentence. A pair whose quotes fail is kept and marked, not
dropped.

Cost is bounded by the number of UNIQUE matched sentence pairs, not by the
number of article pairs: treaty boilerplate recurs across many treaties, so
the same sentence pair is analysed once and the result reused everywhere.
The unit is (sentence pair, clause type): the prompt names the clause type,
so a sentence pair that occurs under two types (National Treatment and MFN
share 35 Canadian articles) is generated once per type.

The keyword tags from step 1 are withheld from the prompt
(`include_keyword_hint: false`), which leaves them an independent check on
what the model says rather than an input to it.

Run safeguards: at most `concurrency` requests are open at once, and every
answer is appended to `<output>.partial.jsonl` as it arrives; a rerun skips
the pairs already answered. `reuse_checkpoints` (config, optional) lists
checkpoints of other runs with the same prompt version; their answers are
copied into this run's checkpoint before anything is requested.

Prompt v3 (0912) adds a `kind` ("meaning" / "stylistic") to every contrast
group and requires the explanation to discuss every contrast group. Each
analysis then carries `consistency`: mechanical flags (schema, empty
explanation, false without a meaning-kind group, true with one, contrast
groups whose words do not occur in the explanation). Near-identical sentence
pairs (cosine above `identical_min` but not the same string) reach this step
when step 1 ran with `pairing.near_identical_to_matched: true`; they carry
`near_identical: true`.

Prompt v4 (0917, schema `generation_v4`) drops the shared-span list and
makes `grounding` two lists of quotes, `{"a": [...], "b": [...]}`. Either
list may be empty, the lists need not have equal length, and positions do
not pair quotes across sides. Each grounding quote is checked on its own;
the output records per quote `verbatim`, `non_degenerate`, `passes`, per
side the number of quotes and whether the list is empty, and per output
`grounded` (at least one grounding quote on either side passes; two empty
lists never ground). A grounding side that is not a list is a schema
violation (`consistency.grounding_malformed`) and is read as an empty list.

Reads either step-1 schema: the compact 0907 shape (articles once, pairs by
index) or the 0819 shape (each pair carries both article records).

Usage (from the repo root):
    python3 -m src.tool.pipeline.explain_differences [--config src/tool/runs/0917_final/0917_a_30b.yaml]
    python3 -m src.tool.pipeline.explain_differences --config ... --dry-run   # no server; fabricated answers
    python3 -m src.tool.pipeline.explain_differences --config ... --plan      # no server; count done / to request
"""

import argparse
import asyncio
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import yaml

from src.data.paths import MNT_ROOT
from src.tool.pipeline.spans import MATCH_LEVELS, MATCH_EXACT, MATCH_NONE, MATCH_NORMALIZED, locate

PROMPTS_DIR = Path(__file__).parents[1] / "prompts"
DEFAULT_CONFIG = Path(__file__).parents[1] / "runs" / "0917_final" / "0917_a_30b.yaml"

# A span covering this fraction or more of its sentence is "the whole
# sentence" restated, which grounds nothing (mirrors Chapter 6).
DEGENERATE_COVERAGE = 0.9

# Quote types: grounding quotes (a list per side, checked one by one) and
# contrast groups (a linked A/B pair with a kind). Prompt v3's shared groups
# were dropped in v4.
SPAN_TYPES = ("grounding", "contrast")
SCHEMA = "generation_v4"


def resolve_output(path_str: str) -> Path:
    p = Path(path_str)
    return p if p.is_absolute() else MNT_ROOT / p


# ---------------------------------------------------------------------------
# Step-1 input, either schema
# ---------------------------------------------------------------------------

def iter_matched(stage1: dict):
    """Yield (record, matched_index, clause_type, treaty_a, treaty_b, sent_a, sent_b)."""
    compact = stage1["meta"].get("schema") == "compact_v1"
    articles = stage1.get("articles", {})
    for record in stage1["pairs"]:
        if compact:
            art_a, art_b = articles[record["a"]], articles[record["b"]]
            for k, m in enumerate(record["matched"]):
                yield (record, k, record["clause_type"],
                       art_a["treaty_name"] or art_a["treaty_id"],
                       art_b["treaty_name"] or art_b["treaty_id"],
                       art_a["sentences"][m["i"]], art_b["sentences"][m["j"]], m)
        else:
            for k, m in enumerate(record["matched"]):
                yield (record, k, record["clause_type"],
                       record["a"]["treaty_name"] or record["a"]["treaty_id"],
                       record["b"]["treaty_name"] or record["b"]["treaty_id"],
                       m["a"], m["b"], m)


def unique_pairs(stage1: dict) -> tuple:
    """One item per unique (sentence_a, sentence_b, clause_type); occurrences listed.

    `pair_key` hashes the two texts only, so the same sentence pair under two
    clause types shares a pair_key and differs in `clause_type`. Each item
    lists in `clause_types` every type its sentence pair occurs under.
    """
    unique, occurrences = {}, defaultdict(list)
    types_of = defaultdict(list)
    for record, k, clause_type, treaty_a, treaty_b, sa, sb, m in iter_matched(stage1):
        key = (sa["text"], sb["text"], clause_type)
        if key not in unique:
            types_of[key[:2]].append(clause_type)
            unique[key] = {
                "pair_key": pair_key(*key[:2]),
                "clause_type": clause_type,
                "treaty_a": treaty_a,
                "treaty_b": treaty_b,
                "sentence_a": key[0],
                "sentence_b": key[1],
                "score": m["score"],
                "l3_agreement": m["l3_agreement"],
                "l3_iou": m["l3_iou"],
                "keywords_a": _type_tags(sa, clause_type, "keywords"),
                "keywords_b": _type_tags(sb, clause_type, "keywords"),
                "l3_a": _type_tags(sa, clause_type, "l3"),
                "l3_b": _type_tags(sb, clause_type, "l3"),
                "l4_a": _type_tags(sa, clause_type, "l4"),
                "l4_b": _type_tags(sb, clause_type, "l4"),
                "near_identical": bool(m.get("near_identical")),
            }
        occurrences[key].append({"pair_id": record["pair_id"], "matched_index": k})
    for key, item in unique.items():
        item["clause_types"] = list(types_of[key[:2]])
    return unique, occurrences


def _type_tags(sentence: dict, clause_type: str, field: str) -> list:
    """Tags under one clause type's vocabulary (0819 files have no per-type tags)."""
    by_type = sentence.get("tags_by_type")
    if by_type and clause_type in by_type:
        return by_type[clause_type][field]
    return sentence.get(field, [])


def item_key(item: dict) -> tuple:
    return (item["pair_key"], item["clause_type"])


def pair_key(text_a: str, text_b: str) -> str:
    return hashlib.sha1((text_a + "\x1f" + text_b).encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

def build_prompt(item: dict, template: str) -> str:
    # str.replace, not str.format: the template contains literal JSON braces.
    out = template
    for key, value in (
        ("{clause_type}", item["clause_type"]),
        ("{treaty_a}", item["treaty_a"]),
        ("{treaty_b}", item["treaty_b"]),
        ("{sentence_a}", item["sentence_a"]),
        ("{sentence_b}", item["sentence_b"]),
    ):
        out = out.replace(key, value)
    return out


# ---------------------------------------------------------------------------
# Parsing and mechanical checks
# ---------------------------------------------------------------------------

def parse_response(raw: str) -> dict | None:
    if "</think>" in raw:
        raw = raw.split("</think>")[-1]
    json_match = re.search(r"\{[\s\S]*\}", raw.strip())
    if not json_match:
        return None
    try:
        result = json.loads(json_match.group())
    except json.JSONDecodeError:
        return None
    if not isinstance(result, dict) or "same_meaning" not in result:
        return None
    return result


def check_span(quote, sentence: str) -> dict:
    """Locate one quote and record the three mechanical checks."""
    quote = quote.strip() if isinstance(quote, str) else ""
    if not quote:
        return {"quote": "", "empty": True, "match": None, "char_start": None,
                "char_end": None, "verbatim": None, "non_degenerate": None,
                "passes": None}
    level, start, end = locate(quote, sentence)
    coverage = len(quote) / len(sentence) if sentence else 0.0
    non_degenerate = coverage < DEGENERATE_COVERAGE
    return {
        "quote": quote,
        "empty": False,
        "match": level,
        "char_start": start,
        "char_end": end,
        "verbatim": level == MATCH_EXACT,
        "verbatim_normalized": level in (MATCH_EXACT, MATCH_NORMALIZED),
        "verbatim_normalized_ci": level != MATCH_NONE,
        "non_degenerate": non_degenerate,
        "passes": level == MATCH_EXACT and non_degenerate,
    }


def check_group(group, sentence_a: str, sentence_b: str, kind: str = "contrast") -> dict:
    """One contrast group with its two checked sides.

    status:
      valid            both sides non-empty and both pass
      allowed_absence  one side "" (a model-proposed absence), other passes
      invalid          both sides empty, or any non-empty side failing its checks
    """
    if not isinstance(group, dict):
        group = {}
    a = check_span(group.get("a"), sentence_a)
    b = check_span(group.get("b"), sentence_b)
    if a["empty"] and b["empty"]:
        status = "invalid"
    elif a["empty"] or b["empty"]:
        present = b if a["empty"] else a
        status = "allowed_absence" if present["passes"] else "invalid"
    else:
        status = "valid" if (a["passes"] and b["passes"]) else "invalid"
    out = {"a": a, "b": b, "status": status}
    if kind == "contrast":
        k = group.get("kind")
        out["kind"] = k if k in CONTRAST_KINDS else None
    return out


GROUNDING_STATUSES = ("empty", "valid", "partial", "invalid")


def _quote_list(side) -> tuple:
    """Read one grounding side. Returns (quotes, malformed).

    A list of strings is the v4 contract. A bare string is tolerated (read as
    a one-element list; empty string as an empty list) but flagged. Anything
    else is read as empty and flagged. Blank entries inside a list are
    dropped and counted by the caller through the returned length difference.
    """
    if side is None:
        return [], False
    if isinstance(side, str):
        return ([side] if side.strip() else []), True
    if isinstance(side, list):
        return [q for q in side if isinstance(q, str)], any(not isinstance(q, str) for q in side)
    return [], True


def check_grounding(grounding, sentence_a: str, sentence_b: str) -> dict:
    """Grounding as two independent lists of checked quotes (prompt v4).

    Each non-blank quote is located and checked on its own. Per side:
    `quotes` (checked spans, blanks removed), `n_quotes`, `n_passing`,
    `empty` (no non-blank quote), `blank_entries` (empty strings the model
    put in the list). Per output: `n_quotes`, `n_passing`, `status`:
      empty     both lists empty: nothing grounds the explanation
      valid     at least one quote and every quote passes
      partial   some quotes pass and some fail
      invalid   at least one quote and none passes
    `grounded` is true for valid and partial (some passing quote exists on
    either side); two empty lists never ground.
    """
    if not isinstance(grounding, dict):
        grounding = {}
        malformed = True
    else:
        malformed = False
    out = {}
    for side, sentence in (("a", sentence_a), ("b", sentence_b)):
        raw, bad = _quote_list(grounding.get(side))
        malformed = malformed or bad
        quotes = [check_span(q, sentence) for q in raw if isinstance(q, str) and q.strip()]
        out[side] = {
            "quotes": quotes,
            "n_quotes": len(quotes),
            "n_passing": sum(1 for q in quotes if q["passes"]),
            "empty": not quotes,
            "blank_entries": len(raw) - len(quotes),
        }
    n_quotes = out["a"]["n_quotes"] + out["b"]["n_quotes"]
    n_passing = out["a"]["n_passing"] + out["b"]["n_passing"]
    if n_quotes == 0:
        status = "empty"
    elif n_passing == n_quotes:
        status = "valid"
    elif n_passing > 0:
        status = "partial"
    else:
        status = "invalid"
    out.update({"n_quotes": n_quotes, "n_passing": n_passing, "status": status,
                "grounded": n_passing > 0, "malformed": malformed})
    return out


CONTRAST_KINDS = ("meaning", "stylistic")
_WORD = re.compile(r"[a-z0-9]+")
_STOP = set("""a an the and or of to in on for by with as at from that this these those
is are be been was were shall may must not no any all each such its their which who
whom whose than then there where when what if into under over between within without
upon other same both either neither also only""".split())


def _content_words(text: str) -> set:
    return {w for w in _WORD.findall(text.lower()) if len(w) >= 4 and w not in _STOP}


def consistency(parsed: dict, out: dict) -> dict:
    """Mechanical flags on one parsed output (prompt v3 contract).

    None of these establishes correctness; they catch outputs that break
    the prompt's own rules. `contrast_not_in_explanation` is a lexical
    heuristic over the meaning groups only: a group of kind `meaning` none
    of whose content words (4+ letters, stop words removed, from either
    quote) occurs in the explanation. A meaning group is a claimed change
    of rule and the explanation must say what changed; stylistic groups
    may be covered collectively ("the remaining differences are stylistic"),
    so the same count over them, `stylistic_not_in_explanation`, is
    reported but does not raise `any`.
    """
    sm_raw = parsed.get("same_meaning")
    kinds = [g.get("kind") for g in out["contrast_spans"]]
    n_contrast = len(out["contrast_spans"])
    expl_words = _content_words(out["explanation"])
    not_discussed = Counter()
    for g in out["contrast_spans"]:
        words = _content_words(g["a"]["quote"]) | _content_words(g["b"]["quote"])
        if words and not (words & expl_words):
            not_discussed["meaning" if g.get("kind") == "meaning" else "stylistic"] += 1
    flags = {
        "same_meaning_not_boolean": not isinstance(sm_raw, bool),
        "explanation_empty": not out["explanation"].strip(),
        "grounding_malformed": bool(out["grounding"]["malformed"]),
        "contrast_kind_missing": sum(1 for k in kinds if k is None),
        "false_without_contrast": (not out["same_meaning"]) and n_contrast == 0,
        "false_without_meaning_kind": (not out["same_meaning"]) and n_contrast > 0
                                      and "meaning" not in kinds,
        "true_with_meaning_kind": out["same_meaning"] and "meaning" in kinds,
        "contrast_not_in_explanation": not_discussed["meaning"],
    }
    flags["any"] = any(bool(v) for v in flags.values())
    flags["stylistic_not_in_explanation"] = not_discussed["stylistic"]
    return flags


def validate(item: dict, parsed: dict) -> dict:
    out = {
        "same_meaning": bool(parsed.get("same_meaning")),
        "explanation": parsed.get("explanation") if isinstance(parsed.get("explanation"), str) else "",
        "grounding": check_grounding(parsed.get("grounding"), item["sentence_a"],
                                     item["sentence_b"]),
        "contrast_spans": [check_group(g, item["sentence_a"], item["sentence_b"], "contrast")
                           for g in (parsed.get("contrast_spans") or []) if g is not None],
    }
    out["grounded"] = out["grounding"]["grounded"]
    out["consistency"] = consistency(parsed, out)
    return out


# ---------------------------------------------------------------------------
# Async LLM calls with bounded concurrency and a checkpoint file
# ---------------------------------------------------------------------------

def load_partial(path: Path, legacy_type: dict) -> dict:
    """{(pair_key, clause_type): raw} from the checkpoint file.

    Rows written before the unit became (pair, clause type) carry no
    `clause_type`; they were prompted with the first clause type the pair
    occurs under in config order, which `legacy_type[pair_key]` supplies.
    """
    done = {}
    if path.exists():
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line:
                    rec = json.loads(line)
                    ct = rec.get("clause_type") or legacy_type.get(rec["pair_key"])
                    if ct is not None:
                        done[(rec["pair_key"], ct)] = rec["raw"]
    return done


def first_type_of(items: list) -> dict:
    """pair_key -> clause type of its first item (the type legacy rows were prompted with)."""
    first = {}
    for item in items:
        first.setdefault(item["pair_key"], item["clause_type"])
    return first


def fabricate(item: dict) -> str:
    """Dry-run answer: real substrings, so the checks have something to do."""
    wa, wb = item["sentence_a"].split(), item["sentence_b"].split()
    qa, qb = " ".join(wa[:3]), " ".join(wb[:3])
    same = item["l3_agreement"] == "equal"
    # Two quotes on A, one on B when the verdict is false; one on A and an
    # empty B list when it is true, so the dry run exercises both shapes.
    grounding = ({"a": [qa, " ".join(wa[-3:])], "b": [qb]} if not same
                 else {"a": [qa], "b": []})
    return json.dumps({
        "same_meaning": same,
        "contrast_spans": [{"a": " ".join(wa[-3:]), "b": "",
                            "kind": "stylistic" if same else "meaning"}],
        "explanation": f"A says '{qa}' where B says '{qb}'.",
        "grounding": grounding,
    })


def reuse_checkpoints(items: list, cfg: dict, partial_path: Path, done: dict,
                      dry_run: bool) -> dict:
    """Copy answers for this run's items from other runs' checkpoints.

    `reuse_checkpoints` in the config lists `.partial.jsonl` files of runs
    made with the same prompt version (the treaty-pair dataset reuses A's
    and B's answers). Copied rows are appended to this run's own checkpoint
    so the output directory stays self-contained. Skipped on a dry run.
    """
    sources = cfg.get("reuse_checkpoints") or []
    if dry_run or not sources:
        return done
    wanted = {item_key(it): it for it in items if item_key(it) not in done}
    copied = 0
    partial_path.parent.mkdir(parents=True, exist_ok=True)
    with open(partial_path, "a") as fh:
        for src in sources:
            src_path = resolve_output(src)
            if not src_path.exists():
                print(f"  reuse: {src_path} not found, skipped")
                continue
            n = 0
            with open(src_path) as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    rec = json.loads(line)
                    key = (rec["pair_key"], rec.get("clause_type"))
                    if key in wanted and key not in done:
                        done[key] = rec["raw"]
                        fh.write(json.dumps({"pair_key": key[0], "clause_type": key[1],
                                             "raw": rec["raw"], "reused_from": str(src)},
                                            ensure_ascii=False) + "\n")
                        n += 1
            copied += n
            print(f"  reuse: {n} answers from {src_path}")
    if copied:
        print(f"  reuse: {copied} answers copied into {partial_path.name}")
    return done


async def run_calls(items: list, prompts: list, cfg: dict, api_base: str,
                    partial_path: Path, dry_run: bool) -> dict:
    """Return {pair_key: raw}, reading and extending the checkpoint file."""
    from tqdm.asyncio import tqdm_asyncio

    done = load_partial(partial_path, first_type_of(items))
    done = reuse_checkpoints(items, cfg, partial_path, done, dry_run)
    todo = [(it, p) for it, p in zip(items, prompts) if item_key(it) not in done]
    print(f"{len(done)} answers already in {partial_path.name}, {len(todo)} to request")
    if not todo:
        return done

    client = None
    if not dry_run:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(base_url=api_base, api_key="not-needed", timeout=1800)
    sem = asyncio.Semaphore(int(cfg.get("concurrency", 64)))
    partial_path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(partial_path, "a")
    lock = asyncio.Lock()

    extra = {}
    if "enable_thinking" in cfg:
        extra["extra_body"] = {"chat_template_kwargs": {"enable_thinking": cfg["enable_thinking"]}}

    async def one(item, prompt):
        async with sem:
            if dry_run:
                raw = fabricate(item)
            else:
                response = await client.chat.completions.create(
                    model=cfg["model"],
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=cfg["max_tokens"],
                    temperature=cfg["temperature"],
                    **extra,
                )
                raw = (response.choices[0].message.content or "").strip()
            async with lock:
                fh.write(json.dumps({"pair_key": item["pair_key"],
                                     "clause_type": item["clause_type"], "raw": raw},
                                    ensure_ascii=False) + "\n")
                fh.flush()
            done[item_key(item)] = raw

    try:
        await tqdm_asyncio.gather(*[one(it, p) for it, p in todo],
                                  desc="Generating", unit="pair")
    finally:
        fh.close()
    return done


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def main():
    parser = argparse.ArgumentParser(description="Ch 7 LLM generation over matched pairs")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--input", help="Override config sentence_pairs_output")
    parser.add_argument("--output", help="Override config output")
    parser.add_argument("--api-base", help="Override derived api_base")
    parser.add_argument("--max-pairs", type=int,
                        help="Analyse only the first N unique sentence pairs")
    parser.add_argument("--dry-run", action="store_true",
                        help="No server: fabricate answers to exercise parsing and checks")
    parser.add_argument("--plan", action="store_true",
                        help="No server: report answered / to-request counts per clause type and exit")
    args = parser.parse_args()

    cfg = yaml.safe_load(open(args.config))
    if args.output:
        cfg["output"] = args.output
    api_base = args.api_base or cfg.get("api_base") or f"http://localhost:{cfg['port']}/v1"

    in_path = resolve_output(args.input or cfg["sentence_pairs_output"])
    stage1 = json.load(open(in_path))
    print(f"Loaded {stage1['meta']['n_article_pairs']} article pairs from {in_path}")

    unique, occurrences = unique_pairs(stage1)
    items = list(unique.values())
    keys = list(unique.keys())
    total_matched = sum(len(v) for v in occurrences.values())
    if args.max_pairs:
        items, keys = items[: args.max_pairs], keys[: args.max_pairs]
    n_text_pairs = len({k[:2] for k in unique})
    print(f"{total_matched} matched sentence pairs -> {n_text_pairs} unique "
          f"({100 * n_text_pairs / max(total_matched, 1):.1f}%), "
          f"{len(unique)} (pair, clause type) items; analysing {len(items)}")

    if cfg.get("include_keyword_hint") or cfg.get("include_l3_hint"):
        raise NotImplementedError(
            "The prompt variant that carries the keyword tags has not been written; "
            "the tags are withheld so they stay an independent check.")
    template_path = PROMPTS_DIR / cfg["prompt"]
    template = template_path.read_text()
    prompt_sha = hashlib.sha256(template.encode("utf-8")).hexdigest()
    prompts = [build_prompt(item, template) for item in items]

    out_path = resolve_output(cfg["output"])
    # A dry run keeps its own checkpoint so fabricated answers never seed a
    # real run.
    partial_path = out_path.with_suffix(".dryrun.partial.jsonl" if args.dry_run
                                        else ".partial.jsonl")
    if args.plan:
        done = load_partial(partial_path, first_type_of(items))
        by_type = defaultdict(Counter)
        for it in items:
            by_type[it["clause_type"]]["answered" if item_key(it) in done else "to_request"] += 1
        print(f"\ncheckpoint {partial_path}")
        print(f"{'clause type':<34}{'answered':>10}{'to request':>12}")
        for ct, c in by_type.items():
            print(f"{ct:<34}{c['answered']:>10}{c['to_request']:>12}")
        print(f"{'all':<34}{sum(c['answered'] for c in by_type.values()):>10}"
              f"{sum(c['to_request'] for c in by_type.values()):>12}")
        return
    raws = await run_calls(items, prompts, cfg, api_base, partial_path, args.dry_run)

    # --- Validate ----------------------------------------------------------
    analyses = []
    n_parse_errors = 0
    span_stats = {kind: Counter() for kind in SPAN_TYPES}
    group_status = {kind: Counter() for kind in SPAN_TYPES}
    grounding_lists = Counter()               # per-output and per-side list counts
    same_by_agreement = defaultdict(Counter)
    same_by_type = defaultdict(Counter)
    kind_by_same = defaultdict(Counter)      # same_meaning -> kind -> groups
    consistency_flags = Counter()
    n_near_identical = 0

    for item, key in zip(items, keys):
        raw = raws[item_key(item)]
        parsed = parse_response(raw)
        analysis = {**item, "occurrences": occurrences[key],
                    "n_occurrences": len(occurrences[key]),
                    "parse_error": parsed is None, "raw": raw}
        if parsed is None:
            n_parse_errors += 1
            analyses.append(analysis)
            continue
        analysis.update(validate(item, parsed))
        gr = analysis["grounding"]
        group_status["grounding"][gr["status"]] += 1
        grounding_lists["outputs"] += 1
        grounding_lists["grounded"] += bool(gr["grounded"])
        grounding_lists["both_empty"] += gr["a"]["empty"] and gr["b"]["empty"]
        for side in ("a", "b"):
            grounding_lists[f"empty_{side}"] += bool(gr[side]["empty"])
            grounding_lists[f"quotes_{side}"] += gr[side]["n_quotes"]
            grounding_lists[f"blank_entries_{side}"] += gr[side]["blank_entries"]
            for span in gr[side]["quotes"]:
                span_stats["grounding"]["spans"] += 1
                for check in ("verbatim", "verbatim_normalized",
                              "verbatim_normalized_ci", "non_degenerate", "passes"):
                    span_stats["grounding"][check] += bool(span[check])
        for g in analysis["contrast_spans"]:
            group_status["contrast"][g["status"]] += 1
            for side in ("a", "b"):
                span = g[side]
                if span["empty"]:
                    span_stats["contrast"]["empty"] += 1
                    continue
                span_stats["contrast"]["spans"] += 1
                for check in ("verbatim", "verbatim_normalized",
                              "verbatim_normalized_ci", "non_degenerate", "passes"):
                    span_stats["contrast"][check] += bool(span[check])
        same_by_agreement[item["l3_agreement"]][analysis["same_meaning"]] += 1
        same_by_type[item["clause_type"]][analysis["same_meaning"]] += 1
        for g in analysis["contrast_spans"]:
            kind_by_same[str(analysis["same_meaning"])][g.get("kind") or "missing"] += 1
        for flag, v in analysis["consistency"].items():
            # Two flags are group counts; the rest are per-output booleans.
            consistency_flags[flag] += int(v) if isinstance(v, int) and not isinstance(v, bool) \
                else int(bool(v))
        n_near_identical += item["near_identical"]
        analyses.append(analysis)

    # --- Report ------------------------------------------------------------
    print(f"\n{len(analyses)} unique pairs analysed, {n_parse_errors} parse errors")
    for kind in SPAN_TYPES:
        n = span_stats[kind]["spans"]
        st = group_status[kind]
        if kind == "grounding":
            gl = grounding_lists
            print(f"\ngrounding: {gl['outputs']} outputs (empty {st['empty']}, valid {st['valid']}, "
                  f"partial {st['partial']}, invalid {st['invalid']}); grounded {gl['grounded']}; "
                  f"empty list A {gl['empty_a']}, B {gl['empty_b']}, both {gl['both_empty']}; "
                  f"{gl['quotes_a']} quotes on A, {gl['quotes_b']} on B, "
                  f"{gl['blank_entries_a'] + gl['blank_entries_b']} blank entries dropped")
        else:
            print(f"\n{kind}: {sum(st.values())} groups "
                  f"(valid {st['valid']}, allowed_absence {st['allowed_absence']}, "
                  f"invalid {st['invalid']}); {n} non-empty spans, {span_stats[kind]['empty']} empty")
        if n:
            for check, label in (("verbatim", "verbatim (exact)"),
                                 ("verbatim_normalized", "  + whitespace/quotes"),
                                 ("verbatim_normalized_ci", "  + case"),
                                 ("non_degenerate", "non-degenerate"),
                                 ("passes", "all checks")):
                print(f"  {label:<22} {span_stats[kind][check]:>6}/{n} "
                      f"({100 * span_stats[kind][check] / n:.1f}%)")

    print("\ncontrast groups by same_meaning and kind:")
    for sm, kinds in kind_by_same.items():
        print(f"  same_meaning={sm:<6} " + ", ".join(f"{k} {n}" for k, n in kinds.items()))
    print("\nconsistency flags (outputs, or groups for the two *_missing/_not_in_* counts):")
    for flag, n in consistency_flags.items():
        print(f"  {flag:<32} {n}")
    if n_near_identical:
        print(f"\n{n_near_identical} items are near-identical pairs (cosine above the identical "
              f"threshold, texts not equal)")
    print("\nsame_meaning by clause type:")
    for ct, counts in same_by_type.items():
        total = sum(counts.values())
        print(f"  {ct:<34} {total:>6} pairs, same_meaning {100 * counts[True] / total:>5.1f}%")
    print("\nsame_meaning by withheld Level-3 agreement:")
    for label in sorted(same_by_agreement):
        counts = same_by_agreement[label]
        total = sum(counts.values())
        print(f"  {label:<12} {total:>6} pairs, same_meaning {100 * counts[True] / total:>5.1f}%")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        json.dump({
            "meta": {
                "task": "ch7_difference_generation",
                "schema": SCHEMA,
                "config": str(args.config),
                "sentence_pairs_input": str(in_path),
                "model": cfg["model"],
                "api_base": api_base,
                "dry_run": args.dry_run,
                "temperature": cfg["temperature"],
                "max_tokens": cfg["max_tokens"],
                "prompt": cfg["prompt"],
                "prompt_version": cfg.get("prompt_version"),
                "prompt_sha256": prompt_sha,
                "include_keyword_hint": False,
                "reuse_checkpoints": cfg.get("reuse_checkpoints") or [],
                "contrast_kinds": list(CONTRAST_KINDS),
                "degenerate_coverage": DEGENERATE_COVERAGE,
                "match_levels": list(MATCH_LEVELS),
                "n_matched_sentence_pairs": total_matched,
                "n_unique_sentence_pairs": n_text_pairs,
                "n_items": len(unique),
                "n_analysed": len(analyses),
                "n_near_identical_items": n_near_identical,
            },
            "stats": {
                "parse_errors": n_parse_errors,
                "contrast_kind_by_same_meaning": {k: dict(v) for k, v in kind_by_same.items()},
                "consistency_flags": dict(consistency_flags),
                "spans": {k: dict(v) for k, v in span_stats.items()},
                "group_status": {k: dict(v) for k, v in group_status.items()},
                "grounding_lists": dict(grounding_lists),
                "same_meaning_by_l3_agreement": {
                    k: {str(kk): vv for kk, vv in v.items()} for k, v in same_by_agreement.items()},
                "same_meaning_by_clause_type": {
                    k: {str(kk): vv for kk, vv in v.items()} for k, v in same_by_type.items()},
            },
            "analyses": analyses,
        }, f, indent=1, ensure_ascii=False)
    print(f"\nSaved to {out_path}")


if __name__ == "__main__":
    asyncio.run(main())
