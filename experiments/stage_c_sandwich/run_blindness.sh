#!/usr/bin/env bash
# Stage C diagnostic F (D40): are post-fit code residuals blind to the slow errors?
# Truth-labelled, diagnostic only. Reads the saved goGPS + Cauchy run, the probe A base run,
# the raw observations and the truth; first checks (truth-free) that the code model reproduces
# the saved post-fit residuals, then computes the comparison. About a minute.
#
# Usage, from the repository root on the user's machine:
#   experiments/stage_c_sandwich/run_blindness.sh
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"
RAW=${MEDIUM_RAW:-$ROOT/data/UrbanNav/HK-Medium-Urban-1/raw}
COMPONENT=${COMPONENT:-$ROOT/../RTKLIB-py}
RUN=${RUN:-results/full_sequence/stage_c_robust/gogps_cauchy}
BASE=${BASE:-results/full_sequence/stage_c_sandwich/base}
OUT=${OUT:-results/full_sequence/stage_c_sandwich/blindness}
CONFIG=experiments/stage_c_robust/configs/gogps_cauchy.yaml

for f in "$RAW/gnss" "$COMPONENT/src" "$RUN/graph.json" "$BASE/graph.json"; do
  [ -e "$f" ] || { echo "Missing: $f (set MEDIUM_RAW, COMPONENT, RUN or BASE)"; exit 1; }
done
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "Working tree has uncommitted changes; commit or stash them so the run records a clean revision."
  exit 1
fi
if [ -e "$OUT" ]; then echo "Exists: $OUT (move it aside to rerun)"; exit 1; fi
echo "Revision $(git rev-parse --short HEAD); output in $OUT"
uv run python -m gnss_imu_fgo.evaluation.blindness --config "$CONFIG" --raw "$RAW" \
  --component "$COMPONENT" --run "$RUN" --sandwich-base "$BASE" --output "$OUT" \
  | tee "$OUT.txt"
mv "$OUT.txt" "$OUT/report_$(date +%Y%m%dT%H%M%S).txt"
