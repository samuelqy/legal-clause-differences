#!/usr/bin/env bash
# Ch 6 rule/lexicon evidence baseline — end-to-end runner.
#
# Usage (all settings come from the YAML config, no other arguments):
#     bash src/evidence/scripts/run_evidence_rule.sh [config.yaml]
#
# Default config: src/evidence/configs/0822_rule.yaml. Fully deterministic and
# CPU-only: no server, no model. Output lands under THESIS_MNT
# (default: <repo>/mnt) at the path named in the config.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
cd "$REPO_ROOT"
CONFIG="${1:-src/evidence/configs/0822_rule.yaml}"

python3 -m src.evidence.rule_evidence --config "$CONFIG"
