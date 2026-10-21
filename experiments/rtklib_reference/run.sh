#!/usr/bin/env bash
# Exit criterion 2: RTKLIB single-point (WLS) on the full Medium sequence, scored against truth.
# Usage: RNX2RTKP=/path/to/rnx2rtkp MEDIUM_RAW=/path/to/HK-Medium-Urban-1/raw \
#        experiments/rtklib_reference/run.sh results/full_sequence/rtklib_reference
set -euo pipefail
OUT=${1:?output directory}
: "${RNX2RTKP:?set RNX2RTKP to the rnx2rtkp binary (RTKLIB 2.4.3 b34, 180043ee)}"
: "${MEDIUM_RAW:?set MEDIUM_RAW to the HK-Medium-Urban-1/raw directory}"
if [ -e "$OUT" ]; then echo "refusing to overwrite $OUT" >&2; exit 1; fi
mkdir -p "$OUT"
NAV="$MEDIUM_RAW/gnss/BRDM00DLR_S_20211370000_01D_MN.rnx"
TRUTH="$MEDIUM_RAW/ground_truth/UrbanNav_TST_GT_raw.txt"
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
for receiver in f9p f9p.splitter; do
  OBS="$MEDIUM_RAW/gnss/UrbanNav-HK-Medium-Urban-1.ublox.$receiver.obs"
  for systems in gps all; do
    case_name="${receiver}_${systems}"
    "$RNX2RTKP" -k "$ROOT/config/medium_rtklib_${systems}_single.conf" \
      -o "$OUT/$case_name.pos" "$OBS" "$NAV"
    uv run --project "$ROOT" python -m gnss_imu_fgo.evaluation.rtklib_reference \
      "$OUT/$case_name.pos" --truth "$TRUTH" --output "$OUT/$case_name.json" >/dev/null
  done
done
sha256sum "$NAV" "$TRUTH" "$MEDIUM_RAW"/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p*.obs \
  "$ROOT"/config/medium_rtklib_*_single.conf > "$OUT/inputs.sha256" 2>/dev/null \
  || shasum -a 256 "$NAV" "$TRUTH" "$MEDIUM_RAW"/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p*.obs \
  "$ROOT"/config/medium_rtklib_*_single.conf > "$OUT/inputs.sha256"
echo "done: $OUT"
