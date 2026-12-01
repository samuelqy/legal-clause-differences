#!/usr/bin/env bash
# Shared shell functions for the Ch 7 runners under src/tool/runs/<date>/run.sh.
# Source it after CONFIG, PYTHON and THESIS_MNT are set:
#     . src/tool/scripts/lib_vllm.sh
#
#   read_server_config      export MODEL PORT CUDA_DEVICES MAX_MODEL_LEN TENSOR_PARALLEL OUT_DIR HAS_NLS PROMPT_VERSION
#                           GPU_UTIL MAX_NUM_SEQS MOE_BACKEND SERVER_ENV from $CONFIG
#   timed <stage> <cmd...>  run a command, append one row to $TIMING_FILE
#   served_model            print the model id a server on $PORT reports (empty: no server)
#   start_vllm_server       reuse the server on $PORT when it serves $MODEL, exit when it
#                           serves another model, else start one (log: $SERVER_LOG);
#                           waits up to 30 min; a server started here is killed on exit
#                           and, when $TIMING_FILE is set, its start-up time is recorded
#   stop_vllm_server        kill the server started here and wait until the process
#                           has exited and $PORT is silent (the card must be free
#                           before the next model loads: one server at a time)

read_server_config() {
    eval "$("$PYTHON" src/tool/scripts/server_config.py "$CONFIG")"
}

timed() {   # timed <stage> <command...>: run, then append one line to the timing file
    local stage="$1"; shift
    local t0 t1
    t0=$(date +%s)
    echo; echo "=== $stage ($(date '+%T')) ==="
    "$@"
    t1=$(date +%s)
    [ -n "${TIMING_FILE:-}" ] && printf '%s\t%s\t%s\t%s\n' "$stage" "$t0" "$t1" "$((t1 - t0))" >> "$TIMING_FILE"
    echo "--- $stage: $((t1 - t0)) s"
}

served_model() {   # model id reported by the server on $PORT; prints nothing when none answers
    curl -sf "http://localhost:${PORT}/v1/models" 2>/dev/null \
        | "$PYTHON" -c 'import sys, json; print(json.load(sys.stdin)["data"][0]["id"])' 2>/dev/null || true
}

start_vllm_server() {
    SERVER_PID=""
    local live
    live="$(served_model)"
    if [ -n "$live" ]; then
        if [ "$live" = "$MODEL" ]; then
            echo "Reusing vLLM server already listening on port ${PORT} (${MODEL})"
            return 0
        fi
        echo "port ${PORT} is serving ${live}, not ${MODEL}; stop it first (one server at a time)" >&2
        exit 1
    fi
    local t0 t1 i
    t0=$(date +%s)
    echo "Starting vLLM server (${MODEL}) on port ${PORT}, log: ${SERVER_LOG}"
    local extra=()
    [ -n "$MAX_NUM_SEQS" ] && extra+=(--max-num-seqs "$MAX_NUM_SEQS")
    [ -n "$MOE_BACKEND" ] && extra+=(--moe-backend "$MOE_BACKEND")
    env CUDA_VISIBLE_DEVICES="$CUDA_DEVICES" "${SERVER_ENV[@]}" \
        "$PYTHON" -m vllm.entrypoints.openai.api_server \
        --model "$MODEL" --port "$PORT" --max-model-len "$MAX_MODEL_LEN" \
        --tensor-parallel-size "$TENSOR_PARALLEL" --gpu-memory-utilization "$GPU_UTIL" \
        "${extra[@]}" > "$SERVER_LOG" 2>&1 &
    SERVER_PID=$!
    trap '[ -n "$SERVER_PID" ] && kill "$SERVER_PID" 2>/dev/null || true' EXIT
    # Up to 30 min: a first load also downloads the weights.
    for i in $(seq 1 180); do
        if curl -sf "http://localhost:${PORT}/v1/models" > /dev/null 2>&1; then
            t1=$(date +%s)
            [ -n "${TIMING_FILE:-}" ] && printf 'server_ready\t%s\t%s\t%s\n' "$t0" "$t1" "$((t1 - t0))" >> "$TIMING_FILE"
            echo "vLLM server is ready after $((t1 - t0)) s"
            return 0
        fi
        if ! kill -0 "$SERVER_PID" 2>/dev/null; then
            echo "vLLM server died, see ${SERVER_LOG}" >&2; exit 1
        fi
        sleep 10
    done
    echo "Timed out waiting for vLLM server" >&2; exit 1
}

stop_vllm_server() {   # stop the server started by start_vllm_server in this shell; wait until the port is silent
    [ -n "${SERVER_PID:-}" ] || return 0
    local i
    echo "Stopping vLLM server (pid ${SERVER_PID}, port ${PORT})"
    kill "$SERVER_PID" 2>/dev/null || true
    for i in $(seq 1 60); do
        if ! kill -0 "$SERVER_PID" 2>/dev/null && ! curl -sf "http://localhost:${PORT}/v1/models" > /dev/null 2>&1; then
            wait "$SERVER_PID" 2>/dev/null || true
            SERVER_PID=""
            trap - EXIT
            sleep 5   # let the driver release the card before the next model loads
            echo "vLLM server stopped"
            return 0
        fi
        sleep 2
    done
    echo "vLLM server (pid ${SERVER_PID}) did not stop within 120 s; killing it" >&2
    kill -9 "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" 2>/dev/null || true
    SERVER_PID=""
    trap - EXIT
    sleep 5
}
