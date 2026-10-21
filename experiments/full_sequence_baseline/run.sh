#!/usr/bin/env bash
# Stage B: full-sequence tightly coupled GNSS/IMU run on the ordinary F9P (D28/D30).
# Usage: MEDIUM_RAW=/path/to/HK-Medium-Urban-1/raw COMPONENT=/path/to/RTKLIB-py \
#        RTKLIB_POS=results/full_sequence/rtklib_reference/no_chi2/f9p_all.pos \
#        experiments/full_sequence_baseline/run.sh results/full_sequence/fused_baseline/<run>
set -euo pipefail
OUT=${1:?output directory}
: "${MEDIUM_RAW:?set MEDIUM_RAW to the HK-Medium-Urban-1/raw directory}"
: "${COMPONENT:?set COMPONENT to the RTKLIB-py checkout at 5d8968d}"
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
uv run --project "$ROOT" python -m gnss_imu_fgo.full_sequence \
  --config "$ROOT/config/medium_full_sequence.yaml" \
  --raw "$MEDIUM_RAW" --component "$COMPONENT" \
  ${RTKLIB_POS:+--rtklib "$RTKLIB_POS"} \
  --output "$OUT"
