"""
Rerun the few-shot LLM method on the NLS test set and save per-article
predictions with raw model text, then a bindingness confusion matrix and the
list of misclassified clauses (Chapter 5 error analysis, section 5.4.5).

All settings come from a YAML config (configs/0914.yaml); nothing else.

Run (from src/extraction/, as run_evaluation.py):
    python predict_fewshot.py --config configs/0914_pilot.yaml
    python predict_fewshot.py --config configs/0914.yaml

Reproduction notes:
  - Prompts, few-shot pool order, chat template call and SamplingParams are
    those of method_llm/extract_fewshot.py (imported, not copied). Only the
    generation call is done here so the raw response text can be kept.
  - One prompt per llm.generate call, as in the original run; batching can
    change greedy outputs at the margin, so it is deliberately not used.
  - Metrics are computed with run_evaluation.scope_metrics /
    bindingness_metrics, the functions behind the reported numbers.
"""

import argparse
import json
import os
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from method_llm import extract_fewshot as fs  # noqa: E402
from run_evaluation import bindingness_metrics, parse_scope, scope_metrics  # noqa: E402

CLASSES = ["mandatory", "hortatory", "aspirational"]


def resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else HERE / p


def build_llm(cfg: dict):
    srv = cfg["server"]
    os.environ["CUDA_VISIBLE_DEVICES"] = str(srv["cuda_visible_devices"])
    from transformers import AutoTokenizer
    from vllm import LLM

    model_id = cfg["model"]
    print(f"Loading LLM: {model_id} with TP={srv['tensor_parallel_size']}", flush=True)
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    llm = LLM(
        model=model_id,
        max_model_len=srv["max_model_len"],
        gpu_memory_utilization=srv["gpu_memory_utilization"],
        tensor_parallel_size=srv["tensor_parallel_size"],
    )
    return llm, tokenizer


def chat_prompt(tokenizer, content: str) -> str:
    """Same chat-template call as extract_fewshot.extract_*."""
    messages = [{"role": "user", "content": content}]
    enable_thinking = os.environ.get("ENABLE_THINKING", "").lower() != "false"
    try:
        return tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True, enable_thinking=enable_thinking)
    except TypeError:
        return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)


def generate(llm, tokenizer, template: str, text: str, sp: dict) -> str:
    from vllm import SamplingParams

    prompt = chat_prompt(tokenizer, template.format(article_text=text))
    params = SamplingParams(temperature=sp["temperature"], max_tokens=sp["max_tokens"], stop=list(sp["stop"]))
    outputs = llm.generate([prompt], params, use_tqdm=False)
    return outputs[0].outputs[0].text.strip()


def confusion(gold: list[str], pred: list[str]) -> list[list[int]]:
    m = [[0] * len(CLASSES) for _ in CLASSES]
    for g, p in zip(gold, pred):
        m[CLASSES.index(g)][CLASSES.index(p)] += 1
    return m


def format_report(cfg: dict, records: list[dict], scope_m: dict, bind_m: dict) -> str:
    lines = []
    n = len(records)
    lines.append(f"Few-shot LLM, model={cfg['model']}, num_shots={cfg['num_shots']}, n={n} clauses")
    lines.append(f"test={cfg['data']['test']}  fewshot={cfg['data']['fewshot']}")
    lines.append("")
    lines.append("Metrics (percent)")
    lines.append(f"  Scope:       F1={scope_m['f1']:.2%}  Exact={scope_m['exact_match']:.2%}  "
                 f"P={scope_m['precision']:.2%}  R={scope_m['recall']:.2%}")
    lines.append(f"  Bindingness: Acc={bind_m['accuracy']:.2%}  MacroF1={bind_m['macro_f1']:.2%}")
    exp = cfg.get("expected")
    if exp:
        got = {"scope_f1": scope_m["f1"] * 100, "scope_exact": scope_m["exact_match"] * 100,
               "bind_accuracy": bind_m["accuracy"] * 100, "bind_macro_f1": bind_m["macro_f1"] * 100}
        ok = all(abs(got[k] - float(exp[k])) < 0.005 for k in exp)
        lines.append(f"  Reproduction check vs expected {exp}: {'PASS' if ok else 'MISMATCH'}")
        if not ok:
            lines.append("  got: " + ", ".join(f"{k}={v:.2f}" for k, v in got.items()))
    lines.append("")

    gold_b = [r["gold_bindingness"] for r in records]
    pred_b = [r["pred_bindingness"] for r in records]
    m = confusion(gold_b, pred_b)
    w = 13
    lines.append("Bindingness confusion matrix (rows = gold, cols = predicted)")
    lines.append(" " * w + "".join(f"{c:>{w}}" for c in CLASSES) + f"{'total':>{w}}")
    for g, row in zip(CLASSES, m):
        lines.append(f"{g:<{w}}" + "".join(f"{v:>{w}}" for v in row) + f"{sum(row):>{w}}")
    cols = [sum(m[i][j] for i in range(len(CLASSES))) for j in range(len(CLASSES))]
    lines.append(f"{'total':<{w}}" + "".join(f"{v:>{w}}" for v in cols) + f"{n:>{w}}")
    lines.append("")

    def snippet(t: str) -> str:
        return " ".join(t.split())[:300]

    bind_err = [r for r in records if r["gold_bindingness"] != r["pred_bindingness"]]
    lines.append(f"Misclassified bindingness ({len(bind_err)})")
    for r in bind_err:
        lines.append(f"- {r['document_name']} | art. {r['article_num']} | gold={r['gold_bindingness']} "
                     f"pred={r['pred_bindingness']} | raw={r['raw_bindingness_response']!r}")
        lines.append(f"    {snippet(r['article_text'])}")
    lines.append("")

    scope_err = [r for r in records if set(r["gold_scope"]) != set(r["pred_scope"])]
    lines.append(f"Misclassified scope ({len(scope_err)})")
    for r in scope_err:
        lines.append(f"- {r['document_name']} | art. {r['article_num']} | gold={r['gold_scope']} "
                     f"pred={r['pred_scope']} | raw={r['raw_scope_response']!r}")
        lines.append(f"    {snippet(r['article_text'])}")
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    args = ap.parse_args()
    cfg = yaml.safe_load(open(args.config))

    # Few-shot pool: override the module path from the config (the module's
    # default was stale), and let the module load it so build_*_prompt are untouched.
    fs.FEWSHOT_FILE = resolve(cfg["data"]["fewshot"])
    fs._fewshot_examples = None
    num_shots = int(cfg["num_shots"])
    scope_tpl = fs.build_scope_prompt(num_shots)
    bind_tpl = fs.build_bindingness_prompt(num_shots)

    test = json.load(open(resolve(cfg["data"]["test"])))
    limit = cfg["data"].get("limit")
    if limit:
        test = test[: int(limit)]
    print(f"Loaded {len(test)} test clauses", flush=True)

    llm, tokenizer = build_llm(cfg)
    sp = cfg["sampling"]

    records = []
    for i, a in enumerate(test):
        raw_b = generate(llm, tokenizer, bind_tpl, a["article_text"], sp["bindingness"])
        raw_s = generate(llm, tokenizer, scope_tpl, a["article_text"], sp["scope"])
        rec = {
            "document_name": a["document_name"],
            "article_num": a["article_num"],
            "article_text": a["article_text"],
            "gold_scope": parse_scope(a["scope"]),
            "pred_scope": fs.parse_scope(raw_s),
            "gold_bindingness": a["bindingness"],
            "pred_bindingness": fs.parse_bindingness(raw_b),
            "raw_scope_response": raw_s,
            "raw_bindingness_response": raw_b,
        }
        records.append(rec)
        flag = "" if rec["gold_bindingness"] == rec["pred_bindingness"] else "  <-- bind miss"
        print(f"[{i + 1}/{len(test)}] {a['document_name']} art.{a['article_num']}: "
              f"bind {rec['pred_bindingness']}/{rec['gold_bindingness']} scope {rec['pred_scope']}{flag}", flush=True)

    pred_path = resolve(cfg["output"]["predictions"])
    pred_path.parent.mkdir(parents=True, exist_ok=True)
    with open(pred_path, "w") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(records)} records to {pred_path}")

    scope_m = scope_metrics([r["pred_scope"] for r in records], [r["gold_scope"] for r in records])
    bind_m = bindingness_metrics([r["pred_bindingness"] for r in records], [r["gold_bindingness"] for r in records])
    report = format_report(cfg, records, scope_m, bind_m)
    conf_path = resolve(cfg["output"]["confusion"])
    conf_path.parent.mkdir(parents=True, exist_ok=True)
    conf_path.write_text(report)
    print()
    print(report)
    print(f"Saved report to {conf_path}")
    print("done")


if __name__ == "__main__":
    main()
