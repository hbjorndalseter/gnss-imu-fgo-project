# Bounded foundation feasibility

**Status: completed bounded work.** Follow [current status](../../../docs/status.md) before running any real-data command.

Experimental diagnostics only; not a production adapter or baseline. Data inputs remain read-only. External source is not vendored or added to dependencies.

Pins: RTKLIB-py `5d8968d85902b94e29e5b221e5f7ba35b22ca8a4`; official C RTKLIB `71db0ffa0d9735697c6adfd06fdf766d0e5ce807`; installed locked GTSAM 4.3.0. Upstream license notices remain in their checkouts; future incorporation requires recording licenses/attribution.

Predeclared comparison: first 30 observation epochs; GPS C1C/S1C; receiver RINEX-header approximate ECEF solely for comparing geometry/correction functions (no ground truth). GPS health must be zero, ephemeris age <=7200 s. Matched records must preserve code within 1e-5 m and C/N0 within 0.01 dB-Hz. Position tolerance 0.1 m; clock tolerance 1e-9 s; corrected geometric range, ionosphere and troposphere tolerance 0.1 m. Report rejected/unmatched observations. These tolerances test integration agreement, not absolute accuracy or calibration. Standalone position comparisons are secondary diagnostics: models/options must be aligned before asserting a solution tolerance.

Synthetic graph requirements: two epochs, raw satellite ranges, Pose3 antenna offset [0.3,0.8,-0.2] m, nonzero rotation, preintegrated IMU and explicit clock/bias/prior states. Verify factor derivatives by finite differences, optimize known noiseless truth to <1e-4 m, require finite positive position covariance, and demonstrate GNSS noise changes affect covariance with the same measurements/graph. This does not establish real sensor calibration or credible covariance.

## Reproduce

From repository root, use `uv sync --locked`. Clone/check out the two pinned upstream revisions into a separate temporary folder. Set these local shell variables to the actual paths (do not commit machine paths):

```sh
RTKLIB_PY=/path/to/RTKLIB-py
RTKLIB_C=/path/to/official-RTKLIB
MEDIUM=/path/to/HK-Medium-Urban-1/raw
OUT=results/feasibility
uv run python experiments/completed/feasibility/build_reference.py --rtklib "$RTKLIB_C" --output "$OUT/build"
"$OUT/build/rtklib-probe" "$MEDIUM/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs" "$MEDIUM/gnss/BRDM00DLR_S_20211370000_01D_MN.rnx" > "$OUT/c-reference.csv"
"$OUT/build/rtklib/app/rnx2rtkp/gcc/rnx2rtkp" -k config/medium_rtklib_gps_single.conf -ts 2021/05/17 02:33:13 -te 2021/05/17 02:33:42.1 -o "$OUT/c-spp.pos" "$MEDIUM/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs" "$MEDIUM/gnss/BRDM00DLR_S_20211370000_01D_MN.rnx"
uv run python experiments/completed/feasibility/gnss_probe.py --component "$RTKLIB_PY" --observations "$MEDIUM/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs" --navigation "$MEDIUM/gnss/BRDM00DLR_S_20211370000_01D_MN.rnx" --reference "$OUT/c-reference.csv" --spp-reference "$OUT/c-spp.pos" --output "$OUT/gnss.json"
uv run python experiments/completed/feasibility/synthetic_graph.py --output "$OUT/synthetic.json"
```

Compiler and make are required. Builder verifies C revision, copies source into ignored output, changes only the copied POSIX feature macro for modern strtok_r declarations, and uses macOS-compatible linking. GNSS probe verifies Python revision and handles GPS-only ionosphere coefficients explicitly; it never modifies upstream source or sensor inputs. Ionosphere below horizon is zero to match C behavior. Troposphere comparison sums upstream slant dry/wet returns, without a second mapping. Native pntpos is diagnostic only and not approved for baseline use; the primitive comparison's `passed` field does not accept its standalone solutions.

The probe assumes this named dataset, first 30 epochs and GPS week 2158 for the optional standalone time matching (within 0.02 s; C output timestamps differ from raw by 0.006 s). It is deliberately not a general parser or estimator. Component checks also require every C reference record to match; excluded or missing records are reported. Future adapter tests must exercise missing/stale/unhealthy inputs, other geometries and datasets before production use.

Output preflight now rejects existing artifacts, input aliases and protected raw/component/source trees. Choose a new output file or build/result directory for each run; historical results are preserved. These historical checks do not certify the repaired runtime on new real windows.
