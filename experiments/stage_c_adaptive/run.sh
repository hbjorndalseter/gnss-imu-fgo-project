#!/usr/bin/env bash
# Stage C step 4 (D39): adaptive per-satellite reliability on the frozen D32 graph.
# Per case: pass-1 maps from pass 0 (goGPS + Cauchy) -> run pass 1 -> pass-2 maps from
# pass 1 -> run pass 2 -> score pass 2 (D35) against both comparators -> report.
# Specification: experiments/stage_c_adaptive/README.md (amended before any run, section 8).
#
# Usage, from the repository root on the user's machine:
#   experiments/stage_c_adaptive/run.sh                       # all four cases in parallel
#   CASES="adaptive_mf" experiments/stage_c_adaptive/run.sh   # one case
#   PARALLEL=0 experiments/stage_c_adaptive/run.sh            # one after another
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"
RAW=${MEDIUM_RAW:-$ROOT/data/UrbanNav/HK-Medium-Urban-1/raw}
COMPONENT=${COMPONENT:-$ROOT/../RTKLIB-py}
RTKLIB_POS=${RTKLIB_POS:-results/full_sequence/rtklib_reference/no_chi2/f9p_all.pos}
TRUTH_SD=${TRUTH_SD:-results/legacy_windowed/medium_provenance/sources/UrbanNav_TST_GT_raw_with_std.txt}
PASS0=${PASS0:-results/full_sequence/stage_c_robust/gogps_cauchy}
UNIFORM=${UNIFORM:-results/full_sequence/stage_c_robust/uniform_cauchy}
OUT=${OUT:-results/full_sequence/stage_c_adaptive}
CONFIG=${CONFIG:-experiments/stage_c_adaptive/configs/adaptive.yaml}
CASES=${CASES:-adaptive_m adaptive_f adaptive_mf adaptive_mf_w61}
PARALLEL=${PARALLEL:-1}

for f in "$RAW/gnss" "$COMPONENT/src" "$RTKLIB_POS" "$TRUTH_SD" \
         "$PASS0/graph.json" "$PASS0/summary.json" "$UNIFORM/graph.json"; do
  [ -e "$f" ] || { echo "Missing: $f (set MEDIUM_RAW, COMPONENT, RTKLIB_POS, TRUTH_SD, PASS0 or UNIFORM)"; exit 1; }
done
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "Working tree has uncommitted changes; commit or stash them so the run records a clean revision."
  exit 1
fi
for name in $CASES; do
  case $name in
    adaptive_m|adaptive_f|adaptive_mf|adaptive_mf_w61) ;;
    *) echo "Unknown case: $name (declared: adaptive_m adaptive_f adaptive_mf adaptive_mf_w61)"; exit 1 ;;
  esac
done
mkdir -p "$OUT"
echo "Revision $(git rev-parse --short HEAD); cases: $CASES; outputs in $OUT"

run_case() {
  local name=$1 dir=$OUT/$1 mode window
  case $name in
    adaptive_m) mode=m; window=rule ;;
    adaptive_f) mode=f; window=rule ;;
    adaptive_mf) mode=mf; window=rule ;;
    adaptive_mf_w61) mode=mf; window=61 ;;
  esac
  mkdir "$dir"
  local log=$dir/run.log
  {
    uv run python experiments/stage_c_adaptive/compute_maps.py "$PASS0" "$PASS0" \
      --mode "$mode" --window "$window" --output "$dir/pass1_maps.json" \
    && uv run python -m gnss_imu_fgo.full_sequence --config "$CONFIG" \
      --raw "$RAW" --component "$COMPONENT" --rtklib "$RTKLIB_POS" \
      --code-variances "$dir/pass1_maps.json" --case "$name" --output "$dir/pass1" \
    && uv run python experiments/stage_c_adaptive/compute_maps.py "$dir/pass1" "$PASS0" \
      --mode "$mode" --window "$window" --output "$dir/pass2_maps.json" \
    && uv run python -m gnss_imu_fgo.full_sequence --config "$CONFIG" \
      --raw "$RAW" --component "$COMPONENT" --rtklib "$RTKLIB_POS" \
      --code-variances "$dir/pass2_maps.json" --case "$name" --output "$dir/pass2" \
    && uv run python -m gnss_imu_fgo.evaluation.credibility "$dir/pass2" \
      "$RAW/ground_truth/UrbanNav_TST_GT_raw.txt" "$TRUTH_SD" \
      --compare "$PASS0" --output "$dir/pass2/credibility_vs_gogps_cauchy.json" > /dev/null \
    && uv run python -m gnss_imu_fgo.evaluation.credibility "$dir/pass2" \
      "$RAW/ground_truth/UrbanNav_TST_GT_raw.txt" "$TRUTH_SD" \
      --compare "$UNIFORM" --output "$dir/pass2/credibility_vs_uniform_cauchy.json" > /dev/null
  } > "$log" 2>&1 \
  && echo "done: $name" || echo "FAILED: $name (see $log)"
}

for name in $CASES; do
  if [ -e "$OUT/$name" ]; then
    echo "Exists, skipping: $OUT/$name (move it aside to rerun this case)"
    continue
  fi
  if [ "$PARALLEL" = 1 ]; then run_case "$name" & else run_case "$name"; fi
done
wait
uv run python experiments/stage_c_adaptive/report.py "$OUT" $CASES | tee "$OUT/report_$(date +%Y%m%dT%H%M%S).txt"
