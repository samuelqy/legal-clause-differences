"""Print the vLLM server settings of a run config as shell assignments.

Used by src/tool/scripts/lib_vllm.sh (read_server_config):
    eval "$(python src/tool/scripts/server_config.py <config.yaml>)"
"""
import pathlib
import sys

import yaml

cfg = yaml.safe_load(open(sys.argv[1]))
srv = cfg["server"]
print(f'MODEL="{cfg["model"]}"')
print(f'PORT={cfg["port"]}')
print(f'CUDA_DEVICES="{srv["cuda_visible_devices"]}"')
print(f'MAX_MODEL_LEN={srv["max_model_len"]}')
print(f'TENSOR_PARALLEL={srv["tensor_parallel_size"]}')
print(f'GPU_UTIL={srv["gpu_memory_utilization"]}')
# Optional. Hybrid Mamba/attention models (Qwen3.8) need a max_num_seqs cap.
print(f'MAX_NUM_SEQS={srv.get("max_num_seqs", "")}')
# Optional. vLLM's MoE kernel; "triton" avoids the FlashInfer CUTLASS JIT,
# which needs nvcc >= 12.9 and fails on Blackwell boxes shipping CUDA 12.8.
print(f'MOE_BACKEND={srv.get("moe_backend", "")}')
# Optional. Extra environment for the server process only.
print("SERVER_ENV=(" + " ".join(f'"{k}={v}"' for k, v in (srv.get("env") or {}).items()) + ")")
# Run-level facts the runners need (kept here so the shell never parses YAML
# or embeds a heredoc inside a command substitution, which bash 3.2 mishandles).
print(f'OUT_DIR="{pathlib.Path(cfg["output"]).parent}"')
print(f'HAS_NLS={1 if cfg.get("nls_package") else 0}')
print(f'PROMPT_VERSION="{cfg.get("prompt_version") or ""}"')
