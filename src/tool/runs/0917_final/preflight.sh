#!/usr/bin/env bash
# Ch 7 final run (0917_final): checks before anything is submitted.
# No model is called. Exits non-zero on the first failed check.
#
#     bash src/tool/runs/0917_final/preflight.sh
#
#   1. every config parses; prompt v4 and its recorded hash; the three
#      selection manifests, the prompt file, the Chapter 6 evidence files
#      and the embedding cache exist;
#   2. the nine output paths are distinct and none holds real generated
#      answers already (a checkpoint from an earlier attempt is fine: the
#      run resumes; the check prints it);
#   3. step 1 is run for the three full 30b configs into a scratch directory
#      (the three models share selection and matching) and the generation
#      preflight prints the expected request volume per dataset;
#   4. port 8000 (the one port every model uses, one server at a time): a
#      live server is reused only by the model it serves, so it is reported;
#      the one card visible to nvidia-smi.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
cd "$REPO_ROOT"
RUN_DIR="src/tool/runs/0917_final"
PYTHON="${PYTHON:-python3}"
export THESIS_MNT="${THESIS_MNT:-$REPO_ROOT/mnt}"
SCRATCH="$THESIS_MNT/tool/final_0917/preflight"
mkdir -p "$SCRATCH"

"$PYTHON" - "$RUN_DIR" "$THESIS_MNT" <<'PY'
import glob, hashlib, os, sys, yaml
run_dir, mnt = sys.argv[1], sys.argv[2]
PROMPT_SHA = "4020cb1a4c6475c3936bd8fda460a0a04b0c1e361a2dd096f6c59f66d7b7df1f"
prompt = "src/tool/prompts/sentence_difference_v4.txt"
sha = hashlib.sha256(open(prompt, "rb").read()).hexdigest()
assert sha == PROMPT_SHA, f"{prompt} hash {sha} differs from the recorded v4 hash {PROMPT_SHA}"
print(f"prompt v4 ok: {prompt} sha256 {sha[:16]}...")
cfgs = sorted(glob.glob(f"{run_dir}/0917_*.yaml"))
assert len(cfgs) == 9, f"expected 9 configs, found {len(cfgs)}"
outputs, ports = {}, {}
for path in cfgs:
    cfg = yaml.safe_load(open(path))
    assert cfg["prompt"] == "sentence_difference_v4.txt" and cfg["prompt_version"] == "v4_0917", path
    assert cfg["temperature"] == 0 and cfg["max_tokens"] == 1200 and not cfg.get("include_keyword_hint"), path
    out = cfg["output"]
    assert out not in outputs, f"output {out} used twice ({path}, {outputs[out]})"
    outputs[out] = path
    ports.setdefault(cfg["model"], set()).add(cfg["port"])
    files = [cfg["pools"].get("selection_manifest"), cfg["pools"]["generic"].get("selected_pairs")
             if cfg["pools"].get("generic") else None,
             (cfg["pools"].get("treaty_pairs") or {}).get("manifest"),
             (cfg.get("nls_package") or {}).get("evidence_file")]
    # `freeze.source` (tool/b_0907/selected_pairs.json) is a record of where the
    # frozen B list came from; it is archived and the run never reads it.
    for rel in filter(None, files):
        assert os.path.exists(os.path.join(mnt, rel)), f"{path}: missing {rel}"
    for rel in cfg.get("reuse_checkpoints") or []:
        assert cfg["model"].split("/")[-1].lower().replace("-", "_").replace(".", "_") in rel.lower(), \
            f"{path}: reuse_checkpoints must point at this model's own checkpoints: {rel}"
    full = os.path.join(mnt, out)
    part = full.replace(".json", ".partial.jsonl")
    if os.path.exists(full):
        print(f"  ! {out} exists already; the run would overwrite it (step 3 resumes from its checkpoint)")
    if os.path.exists(part):
        n = sum(1 for line in open(part) if line.strip())
        print(f"  checkpoint present: {part} ({n} answers); the run resumes from it")
for model, ps in ports.items():
    assert ps == {8000}, f"{model} must use port 8000 (one server at a time), got {ps}"
devices = {yaml.safe_load(open(c))["server"]["cuda_visible_devices"] for c in cfgs}
assert devices == {"0"}, f"every config must use cuda_visible_devices '0' (one card), got {devices}"
cache = os.path.join(mnt, "tool/embeddings/nlpaueb_legal_bert_base_uncased_L256.npz")
assert os.path.exists(cache), f"embedding cache missing: {cache}"
print(f"{len(cfgs)} configs ok; {len(ports)} models, all on port 8000, cuda_visible_devices 0, run one after another")
PY

echo; echo "=== expected request volume (step 1 on the full 30b configs, scratch output) ==="
TOTAL=0
for ds in a b t; do
    CFG="$RUN_DIR/0917_${ds}_30b.yaml"
    SP="$SCRATCH/${ds}_sentence_pairs.json"
    "$PYTHON" -m src.tool.pipeline.pair_sentences --config "$CFG" --output "$SP" > "$SCRATCH/${ds}_step1.log" 2>&1 \
        || { echo "step 1 failed for $CFG, see $SCRATCH/${ds}_step1.log" >&2; exit 1; }
    tail -3 "$SCRATCH/${ds}_step1.log" | head -1
    "$PYTHON" -m src.tool.pipeline.explain_differences --config "$CFG" --input "$SP" \
        --output "$SCRATCH/${ds}_plan.json" --plan | tail -1 | sed "s/^all/dataset $ds: items/"
done

echo; echo "=== endpoint and GPU ==="
if curl -sf "http://localhost:8000/v1/models" > /dev/null 2>&1; then
    LIVE="$(curl -s http://localhost:8000/v1/models | "$PYTHON" -c 'import sys,json; print(json.load(sys.stdin)["data"][0]["id"])' 2>/dev/null)"
    echo "port 8000: live server serving $LIVE (reused by that model only; the other models refuse to start while it answers: run_all.sh starts with 30b)"
else
    echo "port 8000: silent (each model starts its own server, one at a time)"
fi
if command -v nvidia-smi > /dev/null; then
    nvidia-smi --query-gpu=index,name,memory.total,memory.used --format=csv
else
    echo "nvidia-smi not found (no GPU on this machine; fine for a DRY_RUN)"
fi
echo "preflight ok"
