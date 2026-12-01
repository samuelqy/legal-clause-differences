#!/usr/bin/env bash
# Ch 7 site (0917): build the comparison-tool site from the FINAL run
# outputs. Run it
# after the nine tool/{a,b,t}_0917_final_<tag>/ directories exist locally.
#
# Usage (all settings come from the YAML config, no other arguments):
#     bash src/tool/runs/0917_ui/run.sh [config.yaml]
#
# Default config: src/tool/runs/0917_ui/0917_ui.yaml. Output: <THESIS_MNT>/tool/ui_0917/
# (index.html + data/). CPU only, about a minute. Open the result with a
# double-click on index.html, or serve it:
#     python3 -m http.server -d "$THESIS_MNT/tool/ui_0917" 8080
# Verdicts by cosine bin:  cd "$THESIS_MNT/tool/ui_0917/data" && node ../cosine_bins.js a
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
cd "$REPO_ROOT"
CONFIG="${1:-src/tool/runs/0917_ui/0917_ui.yaml}"
PYTHON="${PYTHON:-python3}"
export THESIS_MNT="${THESIS_MNT:-$REPO_ROOT/mnt}"

echo "=== Build UI: $CONFIG (THESIS_MNT=$THESIS_MNT) ==="
"$PYTHON" -m src.tool.ui.build_ui --config "$CONFIG"
echo "done"
