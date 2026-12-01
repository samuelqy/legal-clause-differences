#!/usr/bin/env bash
# Ch 7 final run (0917_final): the whole session on the
# GPU server ("the box"). The box has ONE card, so
# everything is sequential: the preflight, then the three models one after
# another (30b, qwen36, qwen38; each one vLLM server on port 8000, GPU 0,
# and its three configs A, B, T), then the
# cross-model comparison. A model that fails stops at its first failing
# config; the next model still runs. Between models the script waits until
# port 8000 is silent, so the card is free before the next server loads.
# Exit status is non-zero if any model failed.
#
#     bash src/tool/runs/0917_final/run_all.sh
#
# Same environment as run.sh (THESIS_MNT, PYTHON, DRY_RUN, SKIP_*). Run it
# inside tmux; the per-model logs are under $THESIS_MNT/tool/final_0917/logs/.
# To rerun one model only:  bash src/tool/runs/0917_final/run_model.sh <tag>
set -uo pipefail
REPO_ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
cd "$REPO_ROOT"
RUN_DIR="src/tool/runs/0917_final"
PYTHON="${PYTHON:-python3}"
export THESIS_MNT="${THESIS_MNT:-$REPO_ROOT/mnt}"
LOG_DIR="$THESIS_MNT/tool/final_0917/logs"
PORT=8000
mkdir -p "$LOG_DIR"
exec > >(tee -a "$LOG_DIR/run_all.log") 2>&1
echo "##### run_all ($(date '+%F %T')) mnt=$THESIS_MNT python=$PYTHON #####"

echo; echo "##### preflight #####"
if ! bash "$RUN_DIR/preflight.sh"; then
    echo "preflight failed; nothing started" >&2
    exit 1
fi

wait_port_silent() {   # the previous model's server must be gone before the next one loads
    local i
    for i in $(seq 1 60); do
        curl -sf "http://localhost:${PORT}/v1/models" > /dev/null 2>&1 || return 0
        [ "$i" -eq 1 ] && echo "waiting for port $PORT to go silent"
        sleep 2
    done
    echo "port $PORT is still answering after 120 s; stop that server, then rerun the remaining models" >&2
    return 1
}

FAILED=0
for tag in 30b qwen36 qwen38; do
    echo; echo "##### model $tag ($(date '+%F %T')) log $LOG_DIR/$tag.log #####"
    if bash "$RUN_DIR/run_model.sh" "$tag" > "$LOG_DIR/${tag}.launcher.log" 2>&1; then
        echo "model $tag finished ($(date '+%F %T'))"
    else
        echo "model $tag FAILED ($(date '+%F %T')); see $LOG_DIR/$tag.log" >&2
        FAILED=1
    fi
    wait_port_silent || { FAILED=1; break; }
done

echo; echo "##### comparison #####"
"$PYTHON" -m src.tool.runs.0917_final.compare_models || FAILED=1
echo "##### run_all done ($(date '+%F %T')), failed=$FAILED #####"
exit "$FAILED"
