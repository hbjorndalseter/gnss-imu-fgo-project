#!/usr/bin/env bash
# Stage C check 1 and comparison step 2: classical code-noise models on the frozen D32 graph.
# Runs the declared cases (default: gogps elevation cn0) in parallel, then scores each for
# accuracy (in summary.json) and credibility against the frozen baseline (D35).
#
# Usage, from the repository root on the user's machine:
#   experiments/stage_c_classical/run.sh                 # all three cases in parallel
#   CASES="gogps" experiments/stage_c_classical/run.sh   # one case
#   PARALLEL=0 experiments/stage_c_classical/run.sh      # one after another
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"
RAW=${MEDIUM_RAW:-$ROOT/data/UrbanNav/HK-Medium-Urban-1/raw}
COMPONENT=${COMPONENT:-$ROOT/../RTKLIB-py}
RTKLIB_POS=${RTKLIB_POS:-results/full_sequence/rtklib_reference/no_chi2/f9p_all.pos}
TRUTH_SD=${TRUTH_SD:-results/legacy_windowed/medium_provenance/sources/UrbanNav_TST_GT_raw_with_std.txt}
BASELINE=${BASELINE:-results/full_sequence/fused_baseline/d32_baseline}
OUT=${OUT:-results/full_sequence/stage_c_classical}
CONFIG_DIR=${CONFIG_DIR:-experiments/stage_c_classical/configs}
CASES=${CASES:-gogps elevation cn0}
PARALLEL=${PARALLEL:-1}

for f in "$RAW/gnss" "$COMPONENT/src" "$RTKLIB_POS" "$TRUTH_SD" "$BASELINE/graph.json"; do
  [ -e "$f" ] || { echo "Missing: $f (set MEDIUM_RAW, COMPONENT, RTKLIB_POS, TRUTH_SD or BASELINE)"; exit 1; }
done
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "Working tree has uncommitted changes; commit or stash them so the run records a clean revision."
  exit 1
fi
mkdir -p "$OUT"
echo "Revision $(git rev-parse --short HEAD); cases: $CASES; outputs in $OUT"

run_case() {
  local name=$1
  uv run python -m gnss_imu_fgo.full_sequence \
    --config "$CONFIG_DIR/$name.yaml" \
    --raw "$RAW" --component "$COMPONENT" --rtklib "$RTKLIB_POS" \
    --output "$OUT/$name" > "$OUT/$name.log" 2>&1 \
  && uv run python -m gnss_imu_fgo.evaluation.credibility "$OUT/$name" \
    "$RAW/ground_truth/UrbanNav_TST_GT_raw.txt" "$TRUTH_SD" \
    --compare "$BASELINE" --output "$OUT/$name/credibility.json" > /dev/null \
  && echo "done: $name" || echo "FAILED: $name (see $OUT/$name.log)"
}

for name in $CASES; do
  if [ -e "$OUT/$name" ]; then echo "Exists, skipping: $OUT/$name"; continue; fi
  if [ "$PARALLEL" = 1 ]; then run_case "$name" & else run_case "$name"; fi
done
wait
uv run python experiments/stage_c_classical/report.py "$OUT" "$BASELINE" $CASES
