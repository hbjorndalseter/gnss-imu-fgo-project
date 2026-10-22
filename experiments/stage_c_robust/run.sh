#!/usr/bin/env bash
# Stage C comparison step 3: robust losses on the uniform and goGPS models (frozen D32 graph).
# Same runner as stage_c_classical; see its run.sh for options (CASES, PARALLEL, paths).
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
export CONFIG_DIR=experiments/stage_c_robust/configs
export OUT=${OUT:-results/full_sequence/stage_c_robust}
export CASES=${CASES:-uniform_huber uniform_cauchy gogps_huber gogps_cauchy}
exec "$ROOT/experiments/stage_c_classical/run.sh"
