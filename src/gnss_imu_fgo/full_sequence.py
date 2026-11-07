"""Full-sequence tightly coupled GNSS/IMU run on UrbanNav Medium (Stage B, D28/D30).

One batch graph over the whole drive at 1 Hz: GPS, Galileo and (optionally) BeiDou
code factors, Doppler factors for the configured systems, IMU preintegration and
bias random walk, with the configured IMU-to-antenna lever arm. Epochs where the
receiver has no data (the ordinary F9P's ~2-minute gap) keep IMU-only states.
Truth is read only after optimization, for scoring. Diagnostic: noise, mounting
and seed assumptions are declared in the configuration, not calibrated.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
import re
import subprocess
import time
from collections import OrderedDict
from importlib.metadata import version
from itertools import pairwise
from pathlib import Path

import gtsam
import numpy as np
import yaml
from scipy.ndimage import median_filter
from scipy.spatial.transform import Rotation, Slerp

from gnss_imu_fgo.estimation.doppler import DopplerControls
from gnss_imu_fgo.estimation.fusion import Epoch, Frame, Seed, Settings, solve_batch
from gnss_imu_fgo.estimation.initialize import initialize_position
from gnss_imu_fgo.estimation.sandwich import Spec
from gnss_imu_fgo.estimation.vce import VceSpec
from gnss_imu_fgo.evaluation.fused import enu_frame
from gnss_imu_fgo.evaluation.rtklib_reference import load_rtklib_xyz, score
from gnss_imu_fgo.gnss.galileo import evaluate_mixed
from gnss_imu_fgo.gnss.load import load_gps_galileo, load_gps_galileo_beidou
from gnss_imu_fgo.gnss.provider import PIN
from gnss_imu_fgo.gnss.quality import shape_multiplier
from gnss_imu_fgo.gnss.range_rate import collect_multi_rates
from gnss_imu_fgo.io.imu import xsens_stream
from gnss_imu_fgo.io.medium import load_ground_truth, load_xsens
from gnss_imu_fgo.io.ros_imu import load_ros_imu_csv
from gnss_imu_fgo.time import GPS_EPOCH_UNIX_SECONDS

RECEIVER_FILES = {
    "ublox.f9p": "gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.obs",
    "ublox.f9p.splitter": "gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs",
}
NAVIGATION_FILE = "gnss/BRDM00DLR_S_20211370000_01D_MN.rnx"
IMU_FILE = "imu/xsense_imu_medium_urban1_update.txt"
TRUTH_FILE = "ground_truth/UrbanNav_TST_GT_raw.txt"
# Dataset layouts under --raw (D56). The config's optional `dataset` key selects one; absent
# means Medium, whose entries are the constants above, unchanged. `held_out` datasets run
# only truth-free (--max-epochs) until their evaluation is frozen (D56 G1).
DEFAULT_DATASET = "HK-Medium-Urban-1"
DATASETS = {
    "HK-Medium-Urban-1": {
        "receivers": RECEIVER_FILES,
        "navigation": NAVIGATION_FILE,
        "imu": IMU_FILE,
        "imu_format": "xsens_text",
        "truth": TRUTH_FILE,
        "held_out": False,
    },
    "HK-Deep-Urban-1": {
        "receivers": {"ublox.f9p": "gnss/UrbanNav-HK-Deep-Urban-1.ublox.f9p.obs"},
        "navigation": "gnss/BRDM00DLR_S_20211410000_01D_MN.rnx",
        "imu": "imu/xsense_imu_deep_urban1.csv",
        "imu_format": "ros_csv",
        # GPS-UTC on 21 May 2021 (18 leap seconds since 2017); the Deep reference export's
        # paired UTC/GPST columns agree (docs/deep-input-readiness.md).
        "gps_minus_utc_s": 18,
        "truth": "ground_truth/UrbanNav_whampoa_raw.txt",
        "held_out": True,
    },
}
EPOCH_SLOT_BOUND = 0.1  # fraction of a step; only for locating epochs without data (D56 T1)
CONFIG_KEYS = {
    "mode",
    "receiver",
    "constellations",
    "grid_step_s",
    "lever_imu_to_antenna_body_m",
    "lever_source",
    "doppler_sigma_mps",
    "velocity_median_window",
    "approximate_position_ecef_m",
    "seed_policy",
    "settings",
    "assumptions",
    "expected_input_sha256",
}
OPTIONAL_KEYS = {
    "doppler_constellations",  # default [GPS], the pre-D32 behaviour
    "code_weighting",  # Stage C classical models; absent = uniform frozen baseline
    "code_loss",  # Stage C robust losses; absent = L2 frozen baseline
    "dataset",  # D56; absent = HK-Medium-Urban-1
}
WEIGHTING_MODELS = {"uniform", "elevation", "cn0", "gogps"}
WEIGHTING_SCALES = {"base", "match_baseline_geometric_mean"}


def sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_sandwich_specs(path: Path) -> tuple[list[Spec], str]:
    """Sandwich-covariance cases (D40 probe A) from JSON and the file SHA-256.

    The file is a list of {"name", "code", "doppler", "lag"}; lag null means the lag rule.
    """
    data = json.loads(Path(path).read_text())
    if not isinstance(data, list) or not data:
        raise ValueError("Sandwich spec file must be a non-empty list")
    specs = []
    for item in data:
        if set(item) != {"name", "code", "doppler", "lag"}:
            raise ValueError(f"Sandwich spec needs exactly name, code, doppler, lag: {item}")
        specs.append(Spec(item["name"], item["code"], item["doppler"], item["lag"]))
    return specs, sha(path)


def load_code_variances(path: Path) -> tuple[list[dict[str, float]], str]:
    """Per-epoch code-variance maps from JSON (Stage C step 4, D39) and the file SHA-256.

    The file is a list with one object satellite -> variance (m^2) per graph epoch.
    """

    def reject_constant(name):
        raise ValueError(f"Non-finite value {name} in code-variance file")

    data = json.loads(Path(path).read_text(), parse_constant=reject_constant)
    if not isinstance(data, list) or not all(isinstance(row, dict) for row in data):
        raise ValueError("Code-variance file must be a list of satellite -> variance maps")
    for t, row in enumerate(data):
        for sat, v in row.items():
            if (
                isinstance(v, bool)
                or not isinstance(v, (int, float))
                or not (np.isfinite(v) and v > 0)
            ):
                raise ValueError(f"Code variance must be positive and finite: {sat} at epoch {t}")
    return [{sat: float(v) for sat, v in row.items()} for row in data], sha(path)


VCE_KEYS = {
    "block_epochs",
    "min_redundancy",
    "floor_m2",
    "ceiling_m2",
    "max_iterations",
    "tolerance",
    "scoring_switch",
    "precision",
    "status",
    "source",
}


def load_vce_spec(path: Path) -> tuple[VceSpec, str]:
    """VCE design (feasibility checkpoint) from JSON and the file SHA-256.

    Every numerical choice must be stated, with a status (e.g. "unresolved, smoke only") and
    a source/rationale; no defaults are filled in here.
    """
    data = json.loads(Path(path).read_text())
    if not isinstance(data, dict) or set(data) != VCE_KEYS:
        raise ValueError(f"VCE spec needs exactly {sorted(VCE_KEYS)}")
    if not str(data["status"]).strip() or not str(data["source"]).strip():
        raise ValueError("VCE spec needs a stated status and source")
    notes = {"status": data["status"], "source": data["source"]}
    values = {k: data[k] for k in VCE_KEYS - {"status", "source"}}
    return VceSpec(**values, notes=notes), sha(path)


VCE_NAME = re.compile(r"^[a-z0-9_]+$")


def parse_vce_args(values) -> tuple[list[tuple[str | None, Path]], bool]:
    """--vce values: one bare PATH (legacy single map) or one or more NAME=PATH.

    Named specs are all estimated on the same stage-1 linearization (D48 sensitivity without
    re-solving the graph). Returns ([(name | None, path)], named).
    """
    if not values:
        return [], False
    named = ["=" in v for v in values]
    if any(named) and not all(named):
        raise ValueError("--vce: give either one bare PATH or only NAME=PATH values")
    if not any(named):
        if len(values) != 1:
            raise ValueError("--vce: several specs need names (NAME=PATH)")
        return [(None, Path(values[0]))], False
    items = []
    for v in values:
        name, path = v.split("=", 1)
        if not VCE_NAME.match(name):
            raise ValueError(f"--vce name must match [a-z0-9_]+: {name!r}")
        items.append((name, Path(path)))
    if len({n for n, _ in items}) != len(items):
        raise ValueError("--vce names must be unique")
    return items, True


def check_map_support(maps, admitted) -> None:
    """Maps must name exactly the admitted satellites at every graph epoch."""
    if len(maps) != len(admitted):
        raise ValueError(f"Code-variance file has {len(maps)} epochs, graph has {len(admitted)}")
    for t, (row, support) in enumerate(zip(maps, admitted, strict=True)):
        missing, extra = set(support) - set(row), set(row) - set(support)
        if missing or extra:
            raise ValueError(
                f"Code-variance map differs from admission at epoch {t}: "
                f"missing {sorted(missing)}, extra {sorted(extra)}"
            )


def load_config(path: Path) -> tuple[dict, Settings]:
    config = yaml.safe_load(Path(path).read_text())
    if (
        not isinstance(config, dict)
        or not CONFIG_KEYS <= set(config) <= CONFIG_KEYS | OPTIONAL_KEYS
    ):
        raise ValueError(
            f"Configuration keys must be {sorted(CONFIG_KEYS)} plus optional {sorted(OPTIONAL_KEYS)}"
        )
    config.setdefault("doppler_constellations", ["GPS"])
    if not set(config["doppler_constellations"]) <= set(config["constellations"]) or (
        "GPS" not in config["doppler_constellations"]
    ):
        raise ValueError(
            "Doppler constellations must include GPS and be a subset of constellations"
        )
    if config["mode"] != "diagnostic":
        raise ValueError("Only diagnostic mode is supported; no calibrated baseline claimed")
    dataset = config.get("dataset", DEFAULT_DATASET)
    if dataset not in DATASETS:
        raise ValueError(f"Dataset must be one of {sorted(DATASETS)}")
    if config["receiver"] not in DATASETS[dataset]["receivers"]:
        raise ValueError(f"Receiver must be one of {sorted(DATASETS[dataset]['receivers'])}")
    if config["constellations"] not in (["GPS", "Galileo"], ["GPS", "Galileo", "BeiDou"]):
        raise ValueError("Constellations must be [GPS, Galileo] or [GPS, Galileo, BeiDou]")
    if not config["grid_step_s"] > 0:
        raise ValueError("Positive grid step required")
    lever = np.asarray(config["lever_imu_to_antenna_body_m"], dtype=float)
    if lever.shape != (3,) or not np.all(np.isfinite(lever)) or not str(config["lever_source"]):
        raise ValueError("Finite lever arm with stated source required")
    if not config["doppler_sigma_mps"] > 0:
        raise ValueError("Positive Doppler sigma required")
    window = config["velocity_median_window"]
    if not isinstance(window, int) or window < 1 or window % 2 == 0:
        raise ValueError("Velocity median window must be a positive odd integer")
    approx = np.asarray(config["approximate_position_ecef_m"], dtype=float)
    if approx.shape != (3,) or not np.all(np.isfinite(approx)) or np.linalg.norm(approx) < 6e6:
        raise ValueError("Coarse approximate ECEF position (norm > 6000 km) required")
    if not config["seed_policy"] or any(not str(v).strip() for v in config["seed_policy"].values()):
        raise ValueError("Explicit seed policy text required")
    weighting = config.get("code_weighting")
    if weighting is not None:
        if (
            not isinstance(weighting, dict)
            or set(weighting) - {"model", "scale", "params", "source"}
            or weighting.get("model") not in WEIGHTING_MODELS
            or weighting.get("scale") not in WEIGHTING_SCALES
            or not str(weighting.get("source", "")).strip()
        ):
            raise ValueError(
                f"code_weighting needs model {sorted(WEIGHTING_MODELS)}, "
                f"scale {sorted(WEIGHTING_SCALES)} and a stated source"
            )
        if weighting["model"] == "cn0" and "threshold_dbhz" not in weighting.get("params", {}):
            raise ValueError("cn0 weighting needs params.threshold_dbhz")
    loss = config.get("code_loss")
    if loss is not None and (
        not isinstance(loss, dict)
        or set(loss) != {"type", "k", "source"}
        or loss["type"] not in ("huber", "cauchy")
        or not float(loss["k"]) > 0
        or not str(loss["source"]).strip()
    ):
        raise ValueError("code_loss needs type huber|cauchy, positive k and a stated source")
    if set(config["expected_input_sha256"]) != {"observations", "navigation", "imu", "truth"}:
        raise ValueError("SHA-256 for observations, navigation, imu and truth required")
    return config, Settings(**config["settings"])


def epoch_grid(gnss_times, imu_start_s, imu_end_s, step_s, *, slot_bound=EPOCH_SLOT_BOUND):
    """Graph epochs at the recorded GNSS epoch times, inside IMU support (D56 T1).

    Returns (gps_s, gnss_index or None). Every GNSS epoch keeps its own timestamp; nothing
    is snapped, shifted or dropped. A slot index (offset from the first epoch, rounded to
    whole steps) only locates epochs without data, which get t0 + k * step. An epoch more
    than `slot_bound` steps from its slot, or two epochs in one slot, is an error.
    """
    gnss_times = np.asarray(gnss_times, dtype=float)
    inside = np.flatnonzero((gnss_times >= imu_start_s) & (gnss_times <= imu_end_s))
    if len(inside) < 2:
        raise ValueError("Fewer than two GNSS epochs inside IMU support")
    if not 0 < slot_bound < 0.5:
        raise ValueError("Slot bound must lie in (0, 0.5) steps")
    t0 = gnss_times[inside[0]]
    offsets = (gnss_times[inside] - t0) / step_s
    slots = np.round(offsets).astype(int)
    if np.any(np.abs(offsets - slots) > slot_bound) or len(set(slots)) != len(slots):
        raise ValueError(
            f"GNSS epochs are not on a regular grid (more than {slot_bound} step from a slot, "
            "or two epochs in one slot)"
        )
    lookup = dict(zip(slots.tolist(), inside.tolist(), strict=True))
    return [
        (gnss_times[lookup[k]] if k in lookup else t0 + k * step_s, lookup.get(k))
        for k in range(int(slots[-1]) + 1)
    ]


def epoch_time_report(grid, step_s, *, change_s=1e-5):
    """Offsets of the recorded epoch times from the first epoch's phase, and phase changes.

    Reported, not corrected (D56 T1). A change is a step of more than `change_s` in that
    offset between consecutive GNSS epochs.
    """
    t0 = grid[0][0]
    rows = [(i, t, t - (t0 + i * step_s)) for i, (t, j) in enumerate(grid) if j is not None]
    changes = [
        {"epoch": i, "gps_s": t, "offset_before_s": a, "offset_after_s": b}
        for (_, _, a), (i, t, b) in pairwise(rows)
        if abs(b - a) > change_s
    ]
    return {
        "policy": "recorded GNSS epoch times; epochs without data at t0 + k * step (D56 T1)",
        "max_abs_offset_from_first_phase_s": max(abs(d) for _, _, d in rows),
        "phase_changes": changes,
    }


class CachedRecords:
    """Exact memo of one epoch's records by antenna position.

    All code factors of an epoch share one pose, so they evaluate the provider at
    identical antenna positions during each linearization.
    """

    def __init__(self, fetch, *, drop_systems=(), size=64):
        self.fetch, self.drop_systems, self.size = fetch, tuple(drop_systems), size
        self.cache: OrderedDict = OrderedDict()
        self.misses = 0

    def __call__(self, antenna_ecef_m):
        key = tuple(float(x) for x in np.asarray(antenna_ecef_m, dtype=float))
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        self.misses += 1
        records = tuple(
            r for r in self.fetch(np.array(key)) if r.satellite[0] not in self.drop_systems
        )
        self.cache[key] = records
        if len(self.cache) > self.size:
            self.cache.popitem(last=False)
        return records


def no_records(_antenna_ecef_m):
    return ()


def attitude_at(imu, stamps):
    times = imu.gps_week.to_numpy() * 604800.0 + imu.gps_sow.to_numpy()
    quats = imu[["quat_x", "quat_y", "quat_z", "quat_w"]].to_numpy()
    if not np.all(np.isfinite(quats)) or np.any(abs(np.linalg.norm(quats, axis=1) - 1.0) > 0.01):
        raise ValueError("Invalid AHRS quaternion")
    stamps = np.asarray(stamps, dtype=float)
    if stamps.min() < times[0] or stamps.max() > times[-1]:
        raise ValueError("AHRS seed outside interpolation support")
    matrices = Slerp(times, Rotation.from_quat(quats))(stamps).as_matrix()
    return [gtsam.Rot3(m) for m in matrices]


def build_seeds(times, fixes, rotations, frame, velocity_window):
    """Seeds only: GNSS WLS positions, interpolated across missing fixes; AHRS
    attitude; median-filtered velocity from position differences; zero bias."""
    times = np.asarray(times, dtype=float)
    ok = np.array([f is not None and f.converged for f in fixes])
    if ok.sum() < 2:
        raise ValueError("At least two converged GNSS fixes required for seeds")
    enu = np.full((len(times), 3), np.nan)
    clock = np.full(len(times), np.nan)
    for i, fix in enumerate(fixes):
        if ok[i]:
            enu[i] = frame.enu_to_ecef.T @ (np.asarray(fix.antenna_ecef_m) - frame.origin_ecef_m)
            clock[i] = fix.clock_m
    for axis in range(3):
        enu[~ok, axis] = np.interp(times[~ok], times[ok], enu[ok, axis])
    clock[~ok] = np.interp(times[~ok], times[ok], clock[ok])
    velocity = np.gradient(enu, times, axis=0)
    velocity = median_filter(velocity, size=(velocity_window, 1), mode="nearest")
    lever = np.asarray(frame.lever_imu_to_antenna_body_m)
    seeds = [
        Seed(
            gtsam.Pose3(rotation, enu[i] - rotation.rotate(lever)),
            velocity[i],
            gtsam.imuBias.ConstantBias(np.zeros(3), np.zeros(3)),
            float(clock[i]),
        )
        for i, rotation in enumerate(rotations)
    ]
    return seeds, ok


def write_products(directory, rows, summary):
    os.environ.setdefault("MPLCONFIGDIR", str((directory / "plot_cache").resolve()))
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    with (directory / "trajectory.csv").open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    t = np.array([r["gps_s"] for r in rows])
    t = t - t[0]
    fig, axes = plt.subplots(2, 1, figsize=(12, 7), constrained_layout=True, sharex=True)
    for key, label in (
        ("fused_horizontal_m", "Fused GNSS/IMU"),
        ("rtklib_horizontal_m", "RTKLIB WLS"),
    ):
        values = np.array([np.nan if r[key] in ("", None) else r[key] for r in rows], float)
        axes[0].plot(t, values, lw=1, label=label)
    for key, label in (("fused_up_m", "Fused GNSS/IMU"), ("rtklib_up_m", "RTKLIB WLS")):
        values = np.array([np.nan if r[key] in ("", None) else r[key] for r in rows], float)
        axes[1].plot(t, values, lw=1, label=label)
    gap = np.array([r["gnss_epoch"] == 0 for r in rows])
    for ax in axes:
        ax.fill_between(
            t,
            0,
            1,
            where=gap,
            color="0.85",
            transform=ax.get_xaxis_transform(),
            label="No GNSS data",
        )
        ax.legend(loc="upper left")
    axes[0].set(ylabel="Horizontal error (m)", title=summary["title"])
    axes[1].set(xlabel="Seconds since first epoch", ylabel="Up error (m)")
    fig.savefig(directory / "errors.png", dpi=150)
    plt.close(fig)


def held_out_permission(dataset_name: str, protocol_path) -> dict:
    """The owner's freeze record that lets a held-out dataset read truth (D56 G1).

    The protocol must name the dataset, carry `freeze.status == "frozen"` with a decision,
    and be committed unmodified in its Git checkout (the commit is the proof of the freeze).
    """
    if protocol_path is None:
        raise ValueError(
            f"{dataset_name} is held out: only truth-free --max-epochs runs, or --protocol "
            "with a frozen protocol (D56 G1)"
        )
    path = Path(protocol_path).resolve()
    protocol = json.loads(path.read_text())
    if protocol.get("dataset") != dataset_name:
        raise ValueError(f"Protocol {path.name} is not for {dataset_name}")
    freeze = protocol.get("freeze") or {}
    if freeze.get("status") != "frozen" or not freeze.get("decision"):
        raise ValueError(f"Protocol {path.name} is not frozen: truth may not be read (D56 G1)")
    try:
        subprocess.check_output(
            ["git", "-C", str(path.parent), "ls-files", "--error-unmatch", path.name],
            stderr=subprocess.DEVNULL,
        )
        unchanged = (
            subprocess.run(
                ["git", "-C", str(path.parent), "diff", "--quiet", "HEAD", "--", path.name],
                check=False,
            ).returncode
            == 0
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        unchanged = False
    if not unchanged:
        raise ValueError(f"Protocol {path.name} is not committed unmodified (D56 G1)")
    return {"protocol": str(path), "sha256": sha(path), "freeze": freeze}


class _SmokeDone(Exception):
    """Truth-free smoke runs end after optimization; truth is never loaded."""


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/medium_full_sequence.yaml"))
    parser.add_argument("--raw", type=Path, required=True, help="HK-Medium-Urban-1/raw directory")
    parser.add_argument("--component", type=Path, required=True, help="Pinned RTKLIB-py checkout")
    parser.add_argument("--rtklib", type=Path, help="RTKLIB .pos for same-epoch comparison")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--code-variances",
        type=Path,
        help="JSON list of per-epoch satellite -> variance maps (Stage C step 4, D39)",
    )
    parser.add_argument("--case", help="case name recorded with --code-variances")
    parser.add_argument(
        "--sandwich",
        type=Path,
        help="JSON list of sandwich-covariance cases, output only (Stage C probe A, D40)",
    )
    parser.add_argument(
        "--vce",
        action="append",
        metavar="[NAME=]PATH",
        help="JSON VCE design: output-only stage-1 code variances from this (L2) solve (D42). "
        "Repeat as NAME=PATH to estimate several specs on the same linearization; each map is "
        "written to vce_code_variances_NAME.json",
    )
    parser.add_argument(
        "--save-linearization",
        action="store_true",
        help="with named --vce specs: also write the stage-1 linear system to "
        "vce_linearization.npz (solver check, D51)",
    )
    parser.add_argument(
        "--protocol",
        type=Path,
        help="frozen protocol of a held-out dataset; required for its runs that read truth (D56)",
    )
    parser.add_argument(
        "--max-epochs",
        type=int,
        help="Truth-free smoke: first N grid epochs only; truth is never read or scored",
    )
    args = parser.parse_args(argv)
    if args.max_epochs is not None and args.max_epochs < 2:
        parser.error("--max-epochs must be at least 2")
    if args.save_linearization and not (args.vce and all("=" in v for v in args.vce)):
        parser.error("--save-linearization needs named --vce NAME=PATH specs")
    out = args.output.resolve()
    if out.exists():
        parser.error("Output directory exists; choose a fresh one to preserve evidence")
    out.mkdir(parents=True)
    started = time.perf_counter()
    report: dict = {"classification": "diagnostic_only", "status": "started"}
    phase = "configuration"
    try:
        config, settings = load_config(args.config)
        external_variances = None
        if (args.code_variances is None) != (args.case is None):
            raise ValueError("--code-variances and --case must be given together")
        if args.code_variances is not None:
            if config.get("code_weighting") is not None:
                raise ValueError("--code-variances cannot be combined with a code_weighting block")
            external_variances, digest = load_code_variances(args.code_variances)
            report["code_variances_file"] = {
                "path": str(args.code_variances),
                "sha256": digest,
                "case": args.case,
            }
        vce_spec = None
        vce_items, vce_named = parse_vce_args(args.vce)
        if vce_named:
            vce_spec, report["vce_files"] = {}, {}
            for name, path in vce_items:
                vce_spec[name], digest = load_vce_spec(path)
                report["vce_files"][name] = {"path": str(path), "sha256": digest}
        elif vce_items:
            vce_spec, digest = load_vce_spec(vce_items[0][1])
            report["vce_file"] = {"path": str(vce_items[0][1]), "sha256": digest}
        if args.max_epochs is not None:
            report["classification"] = "smoke_truth_free"
            report["max_epochs"] = args.max_epochs
        sandwich_specs = None
        if args.sandwich is not None:
            sandwich_specs, digest = load_sandwich_specs(args.sandwich)
            report["sandwich_file"] = {"path": str(args.sandwich), "sha256": digest}
        dataset_name = config.get("dataset", DEFAULT_DATASET)
        dataset = DATASETS[dataset_name]
        if dataset["held_out"] and args.max_epochs is None:
            report["held_out_permission"] = held_out_permission(dataset_name, args.protocol)
        files = {
            "observations": args.raw / dataset["receivers"][config["receiver"]],
            "navigation": args.raw / dataset["navigation"],
            "imu": args.raw / dataset["imu"],
            "truth": args.raw / dataset["truth"],
        }
        phase = "input_integrity"
        hashes = {name: sha(path) for name, path in files.items()}
        if hashes != config["expected_input_sha256"]:
            raise ValueError(f"Input SHA-256 mismatch: {hashes}")
        report.update(
            config=config,
            config_sha256=sha(args.config),
            input_sha256=hashes,
            component_revision=PIN,
            environment={
                "python": platform.python_version(),
                "gtsam": version("gtsam"),
                "numpy": version("numpy"),
            },
        )
        try:
            report["code_revision"] = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip()
            report["working_tree_clean"] = not subprocess.check_output(
                ["git", "status", "--porcelain", "--untracked-files=no"], text=True
            ).strip()
        except (subprocess.CalledProcessError, FileNotFoundError):
            report["code_revision"] = "unavailable"

        phase = "input_loading"
        beidou = "BeiDou" in config["constellations"]
        loader = load_gps_galileo_beidou if beidou else load_gps_galileo
        provider, decoder = loader(
            args.component, files["observations"], files["navigation"], max_epochs=100000
        )
        doppler_prefixes = tuple(
            {"GPS": "G", "Galileo": "E", "BeiDou": "C"}[name]
            for name in config["doppler_constellations"]
        )
        if dataset["imu_format"] == "ros_csv":
            imu = load_ros_imu_csv(files["imu"], gps_minus_utc_s=dataset["gps_minus_utc_s"])
        else:
            imu = load_xsens(files["imu"])
        stream = xsens_stream(imu)
        gnss_times = [provider.absolute(obs.t) for obs in decoder.obslist]
        grid = epoch_grid(gnss_times, stream.times[0], stream.times[-1], config["grid_step_s"])
        if args.max_epochs is not None:
            grid = grid[: args.max_epochs]
        report["dataset"] = dataset_name
        report["epoch_times"] = epoch_time_report(grid, config["grid_step_s"])
        times = np.array([t for t, _ in grid])
        n = len(grid)
        phase = "seeds"
        fetchers = [
            (lambda p, obs=decoder.obslist[j]: provider.records(obs, p)) if j is not None else None
            for _, j in grid
        ]
        fixes, clock_seed = [], 0.0
        approx = np.asarray(config["approximate_position_ecef_m"], dtype=float)
        for fetch in fetchers:
            if fetch is None:
                fixes.append(None)
                continue
            fix = initialize_position(
                fetch,
                approx,
                seed_clock_m=clock_seed,
                constant_variance_m2=settings.code_variance_m2,
            )
            fixes.append(fix)
            if fix.converged:
                approx, clock_seed = np.asarray(fix.antenna_ecef_m), fix.clock_m
        origin = next(np.asarray(f.antenna_ecef_m) for f in fixes if f is not None and f.converged)
        frame = Frame(
            origin,
            enu_frame(origin),
            np.asarray(config["lever_imu_to_antenna_body_m"], dtype=float),
        )
        rotations = attitude_at(imu, times)
        seeds, fix_ok = build_seeds(
            times, fixes, rotations, frame, config["velocity_median_window"]
        )

        phase = "admission"
        weighting = config.get("code_weighting")
        multipliers, fallbacks = [], {}
        epochs, rates, anchorless_dropped, admitted_support = [], [], 0, []
        gps_admitted, galileo_admitted, beidou_admitted = [], [], []
        for i, (stamp, j) in enumerate(grid):
            if j is None:
                epochs.append(Epoch(stamp, no_records))
                rates.append(())
                multipliers.append({})
                admitted_support.append([])
                gps_admitted.append(0)
                galileo_admitted.append(0)
                beidou_admitted.append(0)
                continue
            antenna = frame.antenna(seeds[i].pose)
            records = provider.records(decoder.obslist[j], antenna)
            usable = [
                r.satellite
                for r in records
                if evaluate_mixed(
                    r, antenna, seeds[i].clock_m, constant_variance_m2=settings.code_variance_m2
                ).usable
            ]
            gps = [s for s in usable if s.startswith("G")]
            gal = [s for s in usable if s.startswith("E")]
            bds = [s for s in usable if s.startswith("C")]
            drop = bool(gal or bds) and not gps  # system offsets need a GPS clock anchor
            anchorless_dropped += int(drop)
            admitted_support.append(gps if drop else usable)
            epochs.append(
                Epoch(stamp, CachedRecords(fetchers[i], drop_systems=("E", "C") if drop else ()))
            )
            if weighting is not None:
                kept = set(gps if drop else usable)
                row = {}
                for r in records:
                    if r.satellite in kept:
                        m, fallback = shape_multiplier(
                            r, weighting["model"], weighting.get("params")
                        )
                        row[r.satellite] = m
                        if fallback:
                            fallbacks[fallback] = fallbacks.get(fallback, 0) + 1
                multipliers.append(row)
            gps_admitted.append(len(gps))
            galileo_admitted.append(0 if drop else len(gal))
            beidou_admitted.append(0 if drop else len(bds))
            support = [s for s in (gps if drop else usable) if s.startswith(doppler_prefixes)]
            epoch_rates, _ = collect_multi_rates(provider, decoder.obslist[j], antenna, support)
            rates.append(epoch_rates)
        # Measured gyro at each epoch (left-held sample) for the lever-arm velocity term.
        sample = np.searchsorted(stream.times, times, side="right") - 1
        doppler = DopplerControls(
            tuple(rates),
            float(config["doppler_sigma_mps"]),
            tuple(stream.gyro[k].copy() for k in sample),
        )

        code_variances, weighting_report = None, None
        if weighting is not None:
            values = np.array([m for row in multipliers for m in row.values()])
            scale = settings.code_variance_m2
            if weighting["scale"] == "match_baseline_geometric_mean":
                # Truth-free: same geometric-mean variance as the uniform baseline, so only
                # the relative per-satellite weighting changes, not the overall trust in GNSS.
                scale = settings.code_variance_m2 / float(np.exp(np.mean(np.log(values))))
            code_variances = [{sat: scale * m for sat, m in row.items()} for row in multipliers]
            sigmas = np.sqrt(scale * values)
            weighting_report = {
                "model": weighting["model"],
                "params": weighting.get("params", {}),
                "scale": weighting["scale"],
                "base_variance_m2": scale,
                "observations": len(values),
                "fallbacks": fallbacks,
                "sigma_m_percentiles_5_50_95": np.percentile(sigmas, [5, 50, 95]).tolist(),
            }

            print(f"Code weighting: {weighting_report}", flush=True)
        if external_variances is not None:
            check_map_support(external_variances, admitted_support)
            code_variances = external_variances

        phase = "imu_slicing"
        intervals = [
            stream.slice(a, b, max_gap_s=settings.max_imu_dt_s).samples for a, b in pairwise(times)
        ]

        phase = "optimization"
        print(
            f"Optimizing {n} epochs ({sum(j is not None for _, j in grid)} with GNSS)", flush=True
        )
        solve_started = time.perf_counter()
        graph = solve_batch(
            epochs,
            intervals,
            seeds,
            frame,
            settings,
            seed_provenance="; ".join(f"{k}: {v}" for k, v in config["seed_policy"].items()),
            doppler=doppler,
            galileo_offsets_m=np.zeros(n),
            beidou_offsets_m=np.zeros(n) if beidou else None,
            require_marginals=False,  # accuracy is the Stage B criterion; covariance is recorded
            code_variances_m2=code_variances,
            code_loss=(config["code_loss"]["type"], float(config["code_loss"]["k"]))
            if config.get("code_loss")
            else None,
            sandwich_specs=sandwich_specs,
            vce_spec=vce_spec,
            vce_linearization_path=out / "vce_linearization.npz"
            if args.save_linearization
            else None,
        )
        solve_runtime = time.perf_counter() - solve_started
        if vce_spec is not None:
            # Stage-1 map for the final solves (--code-variances), kept beside its report.
            vce = graph.pop("vce")
            if vce_named:
                report["vce"], report["vce_map_sha256"] = {}, {}
                for name, item in vce["specs"].items():
                    path = out / f"vce_code_variances_{name}.json"
                    path.write_text(json.dumps(item["code_variances_m2"], allow_nan=False) + "\n")
                    report["vce"][name] = item["report"]
                    report["vce_map_sha256"][name] = sha(path)
                fingerprints = {r["linearization_sha256"] for r in report["vce"].values()}
                if len(fingerprints) != 1:
                    raise RuntimeError("Named VCE specs did not share one linearization")
                report["vce_linearization_sha256"] = fingerprints.pop()
                report["vce_converged"] = {n: r["converged"] for n, r in report["vce"].items()}
                if args.save_linearization:
                    report["vce_linearization_file_sha256"] = sha(out / "vce_linearization.npz")
            else:
                (out / "vce_code_variances.json").write_text(
                    json.dumps(vce["code_variances_m2"], allow_nan=False) + "\n"
                )
                report["vce"] = vce["report"]
                report["vce_map_sha256"] = sha(out / "vce_code_variances.json")
        (out / "graph.json").write_text(json.dumps(graph, allow_nan=False) + "\n")
        if args.max_epochs is not None:
            report.update(
                status="iteration_limit" if graph["iteration_limit_reached"] else "optimized",
                epochs=n,
                gnss_epochs=sum(j is not None for _, j in grid),
                iterations=graph["iterations"],
                initial_cost=graph["initial_cost"],
                final_cost=graph["final_cost"],
                solve_runtime_s=solve_runtime,
                code_weighting=weighting_report,
                code_loss=config.get("code_loss"),
                graph_sha256=sha(out / "graph.json"),
                truth_read=False,
                # Truth-free admission counts (D56 readiness).
                epochs_without_gps_anchor=anchorless_dropped,
                code_factors_by_system={
                    "GPS": int(sum(gps_admitted)),
                    "Galileo": int(sum(galileo_admitted)),
                    "BeiDou": int(sum(beidou_admitted)),
                },
                doppler_factors=int(sum(len(r) for r in rates)),
            )
            report["raw_files_unchanged"] = hashes == {n: sha(p) for n, p in files.items()}
            raise _SmokeDone

        phase = "evaluation"  # truth is read only here, after optimization
        truth = load_ground_truth(files["truth"])
        stamps = times + GPS_EPOCH_UNIX_SECONDS  # scorer uses unix-like GPS seconds
        fused_ecef = np.array([e["antenna_ecef_m"] for e in graph["epochs"]])
        counts = np.array([len(e["admitted_satellites"]) for e in graph["epochs"]])
        has_gnss = np.array([j is not None for _, j in grid])
        metrics = {
            "fused_all_epochs": score(stamps, fused_ecef, counts, truth),
            "fused_gnss_epochs": score(
                stamps[has_gnss], fused_ecef[has_gnss], counts[has_gnss], truth
            ),
            "fused_no_gnss_epochs": score(
                stamps[~has_gnss], fused_ecef[~has_gnss], counts[~has_gnss], truth
            )
            if (~has_gnss).any()
            else None,
        }
        imu_ecef = np.array(
            [
                frame.origin_ecef_m + frame.enu_to_ecef @ np.asarray(e["imu_position_enu_m"])
                for e in graph["epochs"]
            ]
        )
        # Sensitivity only: the truth export point is unresolved (calibration contract);
        # the primary metric scores the antenna, as RTKLIB and the paper do.
        metrics["fused_imu_point_all_epochs"] = score(stamps, imu_ecef, counts, truth)
        seed_ecef = np.array([fix.antenna_ecef_m for fix, ok in zip(fixes, fix_ok) if ok])
        metrics["gnss_wls_seed_fixes"] = score(
            stamps[fix_ok],
            seed_ecef,
            np.array([f.usable for f in fixes if f and f.converged]),
            truth,
        )
        rtk_by_time = {}
        if args.rtklib:
            rtk_times, rtk_pos, _ = load_rtklib_xyz(args.rtklib)
            rtk_s = rtk_times.astype("datetime64[ns]").astype("int64") / 1e9
            for t, p in zip(rtk_s, rtk_pos, strict=True):
                k = round((t - stamps[0]) / config["grid_step_s"])
                if 0 <= k < n and abs(stamps[k] - t) <= 0.5:
                    rtk_by_time[k] = p
            common = np.array(sorted(rtk_by_time))
            metrics["common_epochs"] = len(common)
            metrics["fused_on_rtklib_epochs"] = score(
                stamps[common], fused_ecef[common], counts[common], truth
            )
            metrics["rtklib_on_common_epochs"] = score(
                stamps[common], np.array([rtk_by_time[k] for k in common]), counts[common], truth
            )
            report["rtklib_file"] = str(args.rtklib)
            report["rtklib_sha256"] = sha(args.rtklib)

        phase = "products"
        rows = []
        for i, e in enumerate(graph["epochs"]):
            row = {"gps_s": times[i], "gnss_epoch": int(has_gnss[i])}
            row.update(
                gps_admitted=gps_admitted[i],
                galileo_admitted=galileo_admitted[i],
                beidou_admitted=beidou_admitted[i],
                doppler=len(rates[i]),
                seed_fix_converged=int(fix_ok[i]),
            )
            single = score(stamps[i : i + 1], fused_ecef[i : i + 1], counts[i : i + 1], truth)
            row["fused_horizontal_m"] = single["horizontal_error_m"]["rmse"]
            row["fused_up_m"] = single["signed_up_mean_m"]
            if i in rtk_by_time:
                r = score(stamps[i : i + 1], rtk_by_time[i][None, :], counts[i : i + 1], truth)
                row["rtklib_horizontal_m"] = r["horizontal_error_m"]["rmse"]
                row["rtklib_up_m"] = r["signed_up_mean_m"]
            else:
                row["rtklib_horizontal_m"] = row["rtklib_up_m"] = ""
            row.update(
                antenna_x_m=e["antenna_ecef_m"][0],
                antenna_y_m=e["antenna_ecef_m"][1],
                antenna_z_m=e["antenna_ecef_m"][2],
            )
            rows.append(row)
        h = metrics["fused_all_epochs"]["horizontal_error_m"]
        summary_title = (
            f"{config['receiver']} {'+'.join(config['constellations'])}+Doppler+IMU, full sequence: "
            f"horizontal RMSE {h['rmse']:.1f} m"
        )
        write_products(out, rows, {"title": summary_title})
        report.update(
            status="iteration_limit" if graph["iteration_limit_reached"] else "optimized",
            epochs=n,
            gnss_epochs=int(has_gnss.sum()),
            seed_fixes_converged=int(fix_ok.sum()),
            epochs_without_gps_anchor=anchorless_dropped,
            code_factors_by_system={
                "GPS": int(sum(gps_admitted)),
                "Galileo": int(sum(galileo_admitted)),
                "BeiDou": int(sum(beidou_admitted)),
            },
            doppler_factors=int(sum(len(r) for r in rates)),
            doppler_factors_by_system={
                name: int(sum(r.satellite.startswith(p) for rs in rates for r in rs))
                for name, p in (("GPS", "G"), ("Galileo", "E"), ("BeiDou", "C"))
            },
            iterations=graph["iterations"],
            initial_cost=graph["initial_cost"],
            final_cost=graph["final_cost"],
            solve_runtime_s=solve_runtime,
            covariance_diagnostics=graph["covariance_diagnostics"],
            code_weighting=weighting_report,
            code_loss=config.get("code_loss"),
            metrics=metrics,
            graph_sha256=sha(out / "graph.json"),
        )
        report["raw_files_unchanged"] = hashes == {name: sha(p) for name, p in files.items()}
    except _SmokeDone:
        pass
    except Exception as error:  # noqa: BLE001 - CLI boundary keeps failed-run evidence
        report.update(
            status="failed", phase=phase, error_type=type(error).__name__, error=str(error)
        )
    report["runtime_s"] = time.perf_counter() - started
    (out / "summary.json").write_text(
        json.dumps(report, indent=2, allow_nan=False, default=str) + "\n"
    )
    print(
        json.dumps({k: report.get(k) for k in ("status", "phase", "error", "runtime_s")}, indent=2)
    )
    if report["status"] not in ("optimized", "iteration_limit"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
