#!/usr/bin/env bash
# Ch 7 final run (0917_final): one model. Starts that model's vLLM
# server once (port 8000, the only card), then runs its three configs in
# order, A, B, T, and stops at the first failure. T runs
# last so it reuses this model's A and B answers. The server is stopped, and
# the script waits until the port is silent, before it exits, so the next
# model can load on the same card.
#
#     bash src/tool/runs/0917_final/run_model.sh <tag>      # tag: 30b | qwen36 | qwen38
#
# Same environment as run.sh (THESIS_MNT, PYTHON, DRY_RUN, SKIP_*). With
# DRY_RUN=1 no server is started. A server already answering on the port is
# reused when it serves this model (and then not stopped here); one serving
# another model stops the script. Log:
# $THESIS_MNT/tool/final_0917/logs/<tag>.log (each run also logs to its own
# run.log). run_all.sh runs the three models one after another.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
cd "$REPO_ROOT"
TAG="${1:?usage: run_model.sh <30b|qwen36|qwen38>}"
case "$TAG" in 30b|qwen36|qwen38) ;; *) echo "unknown model tag: $TAG" >&2; exit 1 ;; esac
RUN_DIR="src/tool/runs/0917_final"
PYTHON="${PYTHON:-python3}"
export THESIS_MNT="${THESIS_MNT:-$REPO_ROOT/mnt}"
LOG_DIR="$THESIS_MNT/tool/final_0917/logs"
mkdir -p "$LOG_DIR"
exec > >(tee -a "$LOG_DIR/$TAG.log") 2>&1

# One server for the three configs: read the full A config's server block.
CONFIG="$RUN_DIR/0917_a_$TAG.yaml"
. src/tool/scripts/lib_vllm.sh
read_server_config
TIMING_FILE="$LOG_DIR/${TAG}_server.tsv"
SERVER_LOG="$LOG_DIR/vllm_server_$TAG.log"
[ -f "$TIMING_FILE" ] || printf 'stage\tstart\tend\tseconds\n' > "$TIMING_FILE"
echo "##### model $TAG: $MODEL on port $PORT, CUDA_VISIBLE_DEVICES=$CUDA_DEVICES ($(date '+%F %T')) #####"
if [ "${DRY_RUN:-0}" -ne 1 ] && [ "${SKIP_STEP3:-0}" -ne 1 ]; then
    start_vllm_server
fi

for ds in a b t; do
    cfg="0917_${ds}_${TAG}"
    echo; echo "##### $TAG: $cfg ($(date '+%F %T')) #####"
    bash "$RUN_DIR/run.sh" "$RUN_DIR/${cfg}.yaml"
done
stop_vllm_server
echo "##### model $TAG: A, B, T done ($(date '+%F %T')) #####"
