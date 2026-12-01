#!/usr/bin/env bash
# Ch 7 final run (0917_final): one runner for one config of datasets
# A, B or T with any of the three models.
# The configs carry prompt v4, the frozen
# selection manifests; every model uses port 8000 and GPU 0 (one card, one
# server at a time).
#
# Usage (all settings come from the YAML config, no other arguments):
#     bash src/tool/runs/0917_final/run.sh <config.yaml>
#
# Configs: src/tool/runs/0917_final/0917_{a,b,t}_{30b,qwen36,qwen38}.yaml.
# Order per model: A, B, T (T reuses that model's A and B answers). run_model.sh <tag> runs that sequence for one model;
# run_all.sh runs the three models one after another.
#
# Environment:
#     THESIS_MNT    mount root (default: <repo>/mnt); outputs under the
#                   directory of the config's `output`
#     PYTHON        interpreter carrying transformers, vllm, openai, spacy (default python3)
#     SKIP_STEP1=1  reuse the existing sentence_pairs.json
#     SKIP_STEP3=1  reuse the existing pair_differences json (no vLLM server)
#     DRY_RUN=1     no server; generation fabricates answers (code path test only)
#
# Steps:
#   1. sentence pairing + keyword tags        src.tool.pipeline.pair_sentences
#      (A: frozen seeded sample of the Canadian pool + NLS pool; B: the frozen
#       500 ranked pairs; T: aligned articles of the five treaty pairs, checked
#       against the frozen manifest)
#   3. LLM generation, prompt v4              src.tool.pipeline.explain_differences
#      (vLLM server started here unless one already answers on the config's
#       port; resumes from <output>.partial.jsonl; copies answers listed under
#       `reuse_checkpoints` first)
#   4. NLS packaging, only when the config has `nls_package` (A)
#                                             src.tool.pipeline.package_nls
#   5. keyword recovery + tables + manifest   src.tool.pipeline.eval_keyword_recovery,
#                                             src.tool.pipeline.report_stats
# Everything is logged to <output dir>/run.log; stage wall-clock to timing.tsv.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
cd "$REPO_ROOT"
CONFIG="${1:?usage: run.sh <config.yaml>}"
PYTHON="${PYTHON:-python3}"
PATH="$(cd "$(dirname "$(command -v "$PYTHON")")" && pwd):$PATH"
export PATH
export THESIS_MNT="${THESIS_MNT:-$REPO_ROOT/mnt}"
. src/tool/scripts/lib_vllm.sh
read_server_config      # also sets OUT_DIR, HAS_NLS, PROMPT_VERSION (server_config.py)
if [ "$PROMPT_VERSION" != "v4_0917" ]; then
    echo "config $CONFIG has prompt_version '$PROMPT_VERSION'; the final run uses v4_0917" >&2
    exit 1
fi

OUT_ROOT="$THESIS_MNT/$OUT_DIR"
mkdir -p "$OUT_ROOT"
LOG="$OUT_ROOT/run.log"
TIMING_FILE="$OUT_ROOT/timing.tsv"
SERVER_LOG="$OUT_ROOT/vllm_server_$(basename "$CONFIG" .yaml).log"
exec > >(tee -a "$LOG") 2>&1
echo "[$(date '+%F %T')] runs/0917_final/run.sh config=$CONFIG mnt=$THESIS_MNT python=$PYTHON model=$MODEL port=$PORT"
[ -f "$TIMING_FILE" ] || printf 'stage\tstart\tend\tseconds\n' > "$TIMING_FILE"

# --- 1. Sentence pairing + keyword tagging ---------------------------------
if [ "${SKIP_STEP1:-0}" -eq 1 ]; then
    echo "=== Step 1: skipped (SKIP_STEP1=1) ==="
else
    timed pairing "$PYTHON" -m src.tool.pipeline.pair_sentences --config "$CONFIG"
fi

# --- 3. LLM generation (vLLM server) ---------------------------------------
if [ "${SKIP_STEP3:-0}" -eq 1 ]; then
    echo "=== Step 3: skipped (SKIP_STEP3=1) ==="
elif [ "${DRY_RUN:-0}" -eq 1 ]; then
    echo "DRY_RUN=1: no server, generation fabricates answers"
    timed generation "$PYTHON" -m src.tool.pipeline.explain_differences --config "$CONFIG" --dry-run
else
    echo; echo "=== Step 3: preflight (answered / to request per clause type) ==="
    "$PYTHON" -m src.tool.pipeline.explain_differences --config "$CONFIG" --plan
    start_vllm_server
    timed generation "$PYTHON" -m src.tool.pipeline.explain_differences --config "$CONFIG"
fi

# --- 4. NLS packaging (dataset A only) -------------------------------------
if [ "$HAS_NLS" -eq 1 ]; then
    timed nls_package "$PYTHON" -m src.tool.pipeline.package_nls --config "$CONFIG"
else
    echo; echo "=== Step 4: none (config has no nls_package) ==="
fi

# --- 5. Keyword recovery, tables, manifest ---------------------------------
timed keyword_recovery "$PYTHON" -m src.tool.pipeline.eval_keyword_recovery --config "$CONFIG"
timed report "$PYTHON" -m src.tool.pipeline.report_stats --config "$CONFIG"
echo "[$(date '+%F %T')] done"
