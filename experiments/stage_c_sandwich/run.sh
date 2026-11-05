#!/usr/bin/env bash
# Stage C probe A (D40): sandwich covariance on the unchanged goGPS + Cauchy estimate.
# One re-solve of goGPS + Cauchy with the sandwich output -> null and identity checks ->
# one scorer-compatible folder per case -> D35 scoring against goGPS + Cauchy (raw) and
# uniform + Cauchy (residual-scaled) -> report. Specification: experiments/stage_c_sandwich/.
#
# Usage, from the repository root on the user's machine:
#   experiments/stage_c_sandwich/run.sh
# If OUT holds a finished re-solve (base/ with sandwich output) and no scored case yet, the
# re-solve is reused and only the checks, case folders, scoring and report are redone; an
# earlier checks.log is kept as checks_<time>.log.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"
RAW=${MEDIUM_RAW:-$ROOT/data/UrbanNav/HK-Medium-Urban-1/raw}
COMPONENT=${COMPONENT:-$ROOT/../RTKLIB-py}
RTKLIB_POS=${RTKLIB_POS:-results/full_sequence/rtklib_reference/no_chi2/f9p_all.pos}
TRUTH_SD=${TRUTH_SD:-results/legacy_windowed/medium_provenance/sources/UrbanNav_TST_GT_raw_with_std.txt}
PASS0=${PASS0:-results/full_sequence/stage_c_robust/gogps_cauchy}
UNIFORM=${UNIFORM:-results/full_sequence/stage_c_robust/uniform_cauchy}
OUT=${OUT:-results/full_sequence/stage_c_sandwich}
CONFIG=experiments/stage_c_robust/configs/gogps_cauchy.yaml
SPECS=experiments/stage_c_sandwich/specs.json
CASES=$(uv run python -c "import json; print(' '.join(s['name'] for s in json.load(open('$SPECS'))))")

for f in "$RAW/gnss" "$COMPONENT/src" "$RTKLIB_POS" "$TRUTH_SD" \
         "$PASS0/graph.json" "$PASS0/summary.json" "$UNIFORM/graph.json" "$UNIFORM/summary.json"; do
  [ -e "$f" ] || { echo "Missing: $f (set MEDIUM_RAW, COMPONENT, RTKLIB_POS, TRUTH_SD, PASS0 or UNIFORM)"; exit 1; }
done
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "Working tree has uncommitted changes; commit or stash them so the run records a clean revision."
  exit 1
fi
REUSE=0
if [ -e "$OUT" ]; then
  for name in $CASES uniform_cauchy_scaled; do
    [ -e "$OUT/$name" ] && { echo "Exists: $OUT/$name (move $OUT aside to rerun)"; exit 1; }
  done
  if grep -q '"sandwich"' "$OUT/base/graph.json" 2>/dev/null \
     && grep -q '"status": "optimized"' "$OUT/base.log"; then
    REUSE=1
  else
    echo "Exists without a finished re-solve: $OUT (move it aside to rerun)"; exit 1
  fi
fi
mkdir -p "$OUT"
echo "Revision $(git rev-parse --short HEAD); cases: $CASES; outputs in $OUT"

if [ "$REUSE" = 1 ]; then
  echo "Reusing the finished re-solve in $OUT/base (recorded revision in its summary.json)"
  [ -e "$OUT/checks.log" ] && mv "$OUT/checks.log" "$OUT/checks_$(date +%Y%m%dT%H%M%S).log"
else
  echo "Re-solving goGPS + Cauchy with sandwich output (about 15 minutes)"
  uv run python -m gnss_imu_fgo.full_sequence --config "$CONFIG" \
    --raw "$RAW" --component "$COMPONENT" --rtklib "$RTKLIB_POS" \
    --sandwich "$SPECS" --output "$OUT/base" > "$OUT/base.log" 2>&1 \
    || { echo "FAILED: base re-solve (see $OUT/base.log)"; exit 1; }
fi

uv run python experiments/stage_c_sandwich/make_cases.py "$OUT/base" "$PASS0" "$UNIFORM" \
  --out "$OUT" > "$OUT/checks.log" 2>&1 \
  || { echo "FAILED: checks (see $OUT/checks.log); nothing is scored"; exit 1; }

for name in $CASES; do
  for comp in gogps_cauchy uniform_cauchy_scaled; do
    ref=$PASS0; [ "$comp" = uniform_cauchy_scaled ] && ref=$OUT/uniform_cauchy_scaled
    uv run python -m gnss_imu_fgo.evaluation.credibility "$OUT/$name" \
      "$RAW/ground_truth/UrbanNav_TST_GT_raw.txt" "$TRUTH_SD" \
      --compare "$ref" --output "$OUT/$name/credibility_vs_$comp.json" > /dev/null
  done
  echo "scored: $name"
done
uv run python experiments/stage_c_sandwich/report.py "$OUT" $CASES | tee "$OUT/report_$(date +%Y%m%dT%H%M%S).txt"
