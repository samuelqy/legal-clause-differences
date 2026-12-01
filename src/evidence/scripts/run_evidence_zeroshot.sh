#!/usr/bin/env bash
# Ch 6 zero-shot evidence extraction — end-to-end runner.
#
# Usage (all settings come from the YAML config, no other arguments):
#     bash src/evidence/scripts/run_evidence_zeroshot.sh [config.yaml]
#
# Default config: src/evidence/configs/0816.yaml. For a pilot run, copy the
# config, set `limit: 10` and a distinct `output`, and pass it as $1.
#
# Stages:
#   1. Read server settings from the config.
#   2. Start the vLLM OpenAI-compatible server in the background (reused if
#      one is already listening on the configured port).
#   3. Wait until the server answers /v1/models.
#   4. Run the extraction client (src.evidence.extract_evidence), which
#      writes the output JSON under THESIS_MNT (default: <repo>/mnt).
#   5. Stop the server on exit (only if this script started it).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
cd "$REPO_ROOT"
CONFIG="${1:-src/evidence/configs/0816.yaml}"

# --- 1. Read server settings from the config -------------------------------
eval "$(python3 - "$CONFIG" <<'PY'
import sys, yaml
cfg = yaml.safe_load(open(sys.argv[1]))
srv = cfg["server"]
print(f'MODEL="{cfg["model"]}"')
print(f'PORT={cfg["port"]}')
print(f'CUDA_DEVICES="{srv["cuda_visible_devices"]}"')
print(f'MAX_MODEL_LEN={srv["max_model_len"]}')
print(f'TENSOR_PARALLEL={srv["tensor_parallel_size"]}')
print(f'GPU_UTIL={srv["gpu_memory_utilization"]}')
# Optional. Hybrid Mamba/attention models (Qwen3.8) allocate one Mamba cache
# block per decode sequence and fail CUDA graph capture if the vLLM default
# max_num_seqs exceeds the number of blocks that fit.
print(f'MAX_NUM_SEQS={srv.get("max_num_seqs", "")}')
PY
)"

LOG_DIR="${THESIS_MNT:-$REPO_ROOT/mnt}/evidence"
mkdir -p "$LOG_DIR"

# --- 2. Start (or reuse) the vLLM server -----------------------------------
SERVER_PID=""
if curl -sf "http://localhost:${PORT}/v1/models" > /dev/null 2>&1; then
    echo "Reusing vLLM server already listening on port ${PORT}"
else
    echo "Starting vLLM server (${MODEL}) on port ${PORT}, log: ${LOG_DIR}/vllm_server.log"
    EXTRA_ARGS=()
    [ -n "$MAX_NUM_SEQS" ] && EXTRA_ARGS+=(--max-num-seqs "$MAX_NUM_SEQS")
    CUDA_VISIBLE_DEVICES="$CUDA_DEVICES" \
        python3 -m vllm.entrypoints.openai.api_server \
        --model "$MODEL" \
        --port "$PORT" \
        --max-model-len "$MAX_MODEL_LEN" \
        --tensor-parallel-size "$TENSOR_PARALLEL" \
        --gpu-memory-utilization "$GPU_UTIL" \
        "${EXTRA_ARGS[@]}" \
        > "${LOG_DIR}/vllm_server.log" 2>&1 &
    SERVER_PID=$!
    trap '[ -n "$SERVER_PID" ] && kill "$SERVER_PID" 2>/dev/null || true' EXIT
fi

# --- 3. Wait for the server to be ready (up to 15 min for model load) ------
for i in $(seq 1 90); do
    if curl -sf "http://localhost:${PORT}/v1/models" > /dev/null 2>&1; then
        echo "vLLM server is ready"
        break
    fi
    if [ -n "$SERVER_PID" ] && ! kill -0 "$SERVER_PID" 2>/dev/null; then
        echo "vLLM server died — see ${LOG_DIR}/vllm_server.log" >&2
        exit 1
    fi
    [ "$i" -eq 90 ] && { echo "Timed out waiting for vLLM server" >&2; exit 1; }
    sleep 10
done

# --- 4. Run the extraction client ------------------------------------------
python3 -m src.evidence.extract_evidence --config "$CONFIG"

# --- 5. Server is stopped by the EXIT trap (if we started it) --------------
