#!/usr/bin/env bash
# NLS 5-shot rerun with per-article predictions (0914): the whole box session
# in order. Pilot first, then the full
# 117-clause run; stops at the first failure.
#
#     bash src/extraction/scripts/run_0914_all.sh
#
# Same environment as run_0914_predictions.sh (PYTHON, HF_HOME). No vLLM
# server to start: the model loads in-process from the config's server block.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
cd "$REPO_ROOT"
for cfg in 0914_pilot 0914; do
    echo; echo "##### $cfg ($(date '+%F %T')) #####"
    bash src/extraction/scripts/run_0914_predictions.sh "src/extraction/configs/${cfg}.yaml"
done
echo "##### both runs done ($(date '+%F %T')) #####"
