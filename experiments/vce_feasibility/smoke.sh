#!/usr/bin/env bash
# VCE feasibility smoke (truth-free): stage 1 L2 solve -> VCE map -> stage 2 L2 and Cauchy solves
# on the first N Medium epochs, for the uniform and the goGPS start. Truth is never read
# (--max-epochs). Compare the outputs with compare_smoke.py.
#
# Usage, from the repository root:
#   experiments/vce_feasibility/smoke.sh            # N=120, outputs in results/full_sequence/vce_feasibility/smoke_N120
#   N=60 OUT=/tmp/vce experiments/vce_feasibility/smoke.sh
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"
RAW=${MEDIUM_RAW:-$ROOT/data/UrbanNav/HK-Medium-Urban-1/raw}
COMPONENT=${COMPONENT:-$ROOT/../RTKLIB-py}
N=${N:-120}
OUT=${OUT:-results/full_sequence/vce_feasibility/smoke_N$N}
SPEC=${SPEC:-experiments/vce_feasibility/configs/vce_smoke.json}
CFG=experiments/vce_feasibility/configs
PY=${PY:-uv run python}
mkdir -p "$OUT"
echo "Revision $(git rev-parse --short HEAD); N=$N; spec $SPEC; outputs in $OUT"
for start in uniform gogps; do
  $PY -m gnss_imu_fgo.full_sequence --config "$CFG/prelim_$start.yaml" --raw "$RAW" \
    --component "$COMPONENT" --vce "$SPEC" --max-epochs "$N" \
    --output "$OUT/${start}_stage1" > "$OUT/${start}_stage1.log" 2>&1
  for loss in l2 cauchy; do
    $PY -m gnss_imu_fgo.full_sequence --config "$CFG/final_$loss.yaml" --raw "$RAW" \
      --component "$COMPONENT" --max-epochs "$N" \
      --code-variances "$OUT/${start}_stage1/vce_code_variances.json" --case "vce_${start}_$loss" \
      --output "$OUT/${start}_$loss" > "$OUT/${start}_$loss.log" 2>&1
  done
done
# Matched references on the same segment: uniform and goGPS with L2 (stage 1 of each start is
# exactly that solve) and with Cauchy.
for ref in uniform_cauchy gogps_cauchy; do
  $PY -m gnss_imu_fgo.full_sequence --config "experiments/stage_c_robust/configs/$ref.yaml" \
    --raw "$RAW" --component "$COMPONENT" --max-epochs "$N" \
    --output "$OUT/ref_$ref" > "$OUT/ref_$ref.log" 2>&1
done
echo "Done: $OUT"
