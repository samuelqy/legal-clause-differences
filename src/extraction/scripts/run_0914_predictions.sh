#!/usr/bin/env bash
# NLS 5-shot rerun with per-article predictions (0914): confusion matrix and
# misclassified clauses for Chapter 5 error analysis.
#
# Usage (all settings come from the YAML config, no other arguments):
#     bash src/extraction/scripts/run_0914_predictions.sh <config.yaml>
#
# Configs: src/extraction/configs/0914_pilot.yaml (5 clauses, results/pilot_0914/)
# then src/extraction/configs/0914.yaml (117 clauses, results/).
# Run the pilot first; start the full run only when its raw responses look right.
#
# Environment:
#     PYTHON        interpreter carrying vllm, transformers, pyyaml (default python3)
#     HF_HOME       weight cache (optional)
#
# The model runs in-process through vLLM (LLM class, tensor parallel from the
# config's `server:` block); no OpenAI-compatible server is started or reused.
# Outputs are written under src/extraction/results/ (small JSON + txt; kept in
# the repo like the earlier result files). Everything is logged to
# <output dir>/run_<config stem>.log; wall-clock to timing.tsv there.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
EXTRACTION_DIR="$REPO_ROOT/src/extraction"
CONFIG="${1:?usage: run_0914_predictions.sh <config.yaml>}"
CONFIG="$(cd "$(dirname "$CONFIG")" && pwd)/$(basename "$CONFIG")"
PYTHON="${PYTHON:-python3}"
PATH="$(cd "$(dirname "$(command -v "$PYTHON")")" && pwd):$PATH"
export PATH
cd "$EXTRACTION_DIR"

eval "$("$PYTHON" - "$CONFIG" <<'PY'
import sys, yaml, pathlib
cfg = yaml.safe_load(open(sys.argv[1]))
print(f'MODEL="{cfg["model"]}"')
print(f'NUM_SHOTS={cfg["num_shots"]}')
print(f'OUT_DIR="{pathlib.Path(cfg["output"]["predictions"]).parent}"')
print(f'PRED_FILE="{cfg["output"]["predictions"]}"')
print(f'CONF_FILE="{cfg["output"]["confusion"]}"')
PY
)"

mkdir -p "$OUT_DIR"
CONFIG_STEM="$(basename "$CONFIG" .yaml)"
LOG="$OUT_DIR/run_${CONFIG_STEM}.log"
TIMING_FILE="$OUT_DIR/timing.tsv"
exec > >(tee -a "$LOG") 2>&1
echo "[$(date '+%F %T')] run_0914_predictions.sh config=$CONFIG python=$PYTHON model=$MODEL shots=$NUM_SHOTS"
[ -f "$TIMING_FILE" ] || printf 'stage\tstart\tend\tseconds\n' > "$TIMING_FILE"

T0=$(date +%s)
"$PYTHON" predict_fewshot.py --config "$CONFIG"
T1=$(date +%s)
printf '%s\t%s\t%s\t%s\n' "predict_${CONFIG_STEM}" "$T0" "$T1" "$((T1 - T0))" >> "$TIMING_FILE"
echo "--- predict: $((T1 - T0)) s"

echo; echo "=== Verify ==="
"$PYTHON" - "$PRED_FILE" "$CONF_FILE" <<'PY'
import json, sys, pathlib
pred, conf = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
recs = json.load(open(pred))
need = ["document_name", "article_num", "article_text", "gold_scope", "pred_scope",
        "gold_bindingness", "pred_bindingness", "raw_scope_response", "raw_bindingness_response"]
missing = [k for r in recs for k in need if k not in r]
empty_raw = sum(1 for r in recs if not r["raw_bindingness_response"] or not r["raw_scope_response"])
print(f"{pred}: {len(recs)} records, missing fields: {len(missing)}, empty raw responses: {empty_raw}")
print(f"{conf}: exists={conf.exists()}, {len(conf.read_text().splitlines()) if conf.exists() else 0} lines")
sys.exit(1 if missing else 0)
PY
echo "[$(date '+%F %T')] done"
