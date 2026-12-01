#!/usr/bin/env bash
# Ch 6 evidence statistics — end-to-end runner.
#
# Usage (all settings come from the YAML config, no other arguments):
#     bash src/evidence/scripts/run_ch6_stats.sh [config.yaml]
#
# Default config: src/evidence/configs/0906_stats.yaml. Pure aggregation over
# the finished evidence runs: no server, no model, CPU-only. Prints the three
# Chapter 6 tables and writes the JSON named in the config under THESIS_MNT
# (default: <repo>/mnt).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
cd "$REPO_ROOT"
CONFIG="${1:-src/evidence/configs/0906_stats.yaml}"

python3 -m src.evidence.ch6_stats --config "$CONFIG"
