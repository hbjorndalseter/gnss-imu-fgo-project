"""Bounded raw-reference interpolation and point-qualified trajectory errors."""

import numpy as np
from pyproj import Transformer


def enu_frame(origin_ecef):
    lon, lat, _ = Transformer.from_crs(4978, 4979, always_xy=True).transform(*origin_ecef)
    lon, lat = np.deg2rad([lon, lat])
    return np.array(
        [
            [-np.sin(lon), -np.sin(lat) * np.cos(lon), np.cos(lat) * np.cos(lon)],
            [np.cos(lon), -np.sin(lat) * np.sin(lon), np.cos(lat) * np.sin(lon)],
            [0.0, np.cos(lat), np.sin(lat)],
        ]
    )


def interpolate_reference(truth, gps_times, *, max_gap_s):
    times = truth.gps_week.to_numpy() * 604800.0 + truth.gps_sow.to_numpy()
    if (
        len(times) < 2
        or not np.all(np.isfinite(times))
        or np.any(np.diff(times) <= 0)
        or not np.isfinite(max_gap_s)
        or max_gap_s <= 0
    ):
        raise ValueError("Invalid reference timestamps or gap policy")
    positions = np.column_stack(
        Transformer.from_crs(4979, 4978, always_xy=True).transform(
            truth.longitude_deg.to_numpy(), truth.latitude_deg.to_numpy(), truth.height_m.to_numpy()
        )
    )
    quality = truth.quality.to_numpy()
    if (
        not np.all(np.isfinite(positions))
        or not np.all(np.isfinite(quality))
        or np.any(quality != np.floor(quality))
    ):
        raise ValueError("Nonfinite reference position or quality")
    rows = []
    for stamp in gps_times:
        if not np.isfinite(stamp):
            raise ValueError("Nonfinite estimate time")
        right = int(np.searchsorted(times, stamp))
        if right < len(times) and times[right] == stamp:
            rows.append(
                {"ecef_m": positions[right], "quality": int(quality[right]), "reason": "matched"}
            )
        elif right == 0 or right == len(times):
            rows.append({"ecef_m": None, "quality": None, "reason": "outside_truth_support"})
        elif times[right] - times[right - 1] > max_gap_s:
            rows.append({"ecef_m": None, "quality": None, "reason": "truth_gap"})
        else:
            alpha = (stamp - times[right - 1]) / (times[right] - times[right - 1])
            rows.append(
                {
                    "ecef_m": positions[right - 1] * (1 - alpha) + positions[right] * alpha,
                    "quality": int(max(quality[right - 1], quality[right])),
                    "reason": "matched",
                }
            )
    return rows


def error_metrics(delta_enu):
    delta = np.asarray(delta_enu, dtype=float).reshape(-1, 3)
    if not len(delta):
        return {"epochs": 0, "horizontal_m": None, "vertical_abs_m": None, "three_d_m": None}
    if not np.all(np.isfinite(delta)):
        raise ValueError("Nonfinite position error")
    result = {"epochs": len(delta)}
    for key, values in (
        ("horizontal_m", np.linalg.norm(delta[:, :2], axis=1)),
        ("vertical_abs_m", np.abs(delta[:, 2])),
        ("three_d_m", np.linalg.norm(delta, axis=1)),
    ):
        result[key] = {
            "rmse": float(np.sqrt(np.mean(values**2))),
            "median": float(np.median(values)),
            "p95": float(np.percentile(values, 95)),
            "max": float(np.max(values)),
        }
    return result


def evaluate_fused(epochs, initialization, truth, rotation, *, max_gap_s, reference_policy):
    if not reference_policy.strip() or len(epochs) != len(initialization):
        raise ValueError("Explicit reference-point policy and aligned initialization required")
    reference = interpolate_reference(truth, [e["gps_s"] for e in epochs], max_gap_s=max_gap_s)
    rows, fused, gnss, common_fused, common_gnss, by_quality = [], [], [], [], [], {}
    for epoch, seed, ref in zip(epochs, initialization, reference, strict=True):
        row = {
            "gps_s": epoch["gps_s"],
            "reference_status": ref["reason"],
            "quality": ref["quality"],
            "fused_error_enu_m": None,
            "gnss_error_enu_m": None,
        }
        if ref["ecef_m"] is not None:
            delta = np.asarray(rotation).T @ (np.asarray(epoch["antenna_ecef_m"]) - ref["ecef_m"])
            row["fused_error_enu_m"] = delta.tolist()
            fused.append(delta)
            by_quality.setdefault(str(ref["quality"]), []).append(delta)
            if seed["converged"]:
                gd = np.asarray(rotation).T @ (np.asarray(seed["antenna_ecef_m"]) - ref["ecef_m"])
                row["gnss_error_enu_m"] = gd.tolist()
                gnss.append(gd)
                common_fused.append(delta)
                common_gnss.append(gd)
        rows.append(row)
    return {
        "reference_point_policy": reference_policy,
        "quality_policy": "All Q retained; interpolation uses worse bracketing Q; no covariance inferred",
        "selected_epochs": len(epochs),
        "matched_truth_epochs": len(fused),
        "truth_match_fraction": len(fused) / len(epochs) if epochs else 0.0,
        "fused_all_matched": error_metrics(fused),
        "gnss_all_matched": error_metrics(gnss),
        "common_epoch_fused": error_metrics(common_fused),
        "common_epoch_gnss": error_metrics(common_gnss),
        "fused_by_quality": {q: error_metrics(d) for q, d in by_quality.items()},
        "rows": rows,
    }
