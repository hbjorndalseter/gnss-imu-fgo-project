"""Bounded legacy/canonical provider comparison on the original frozen windows.

No fitting, fusion, truth/IMU loading, new selection or historical replay claim.
The verified legacy provider comes from repository history, not a reimplementation.
"""

import argparse
import hashlib
import json
import platform
import subprocess
from copy import copy
from pathlib import Path

import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.gnss.code_measurement import C, evaluate_code
from gnss_imu_fgo.gnss.load import load_gps
from gnss_imu_fgo.gnss.provider import PIN, GpsProvider
from gnss_imu_fgo.io.output import check_new_file, write_new_text
from gnss_imu_fgo.workflow import source_hashes

LEGACY_REVISION = "bfe202cdf0d8676f02e4fe4fa778abcff4fdaf1c"
LEGACY_PROVIDER_SHA256 = "35fe79cca934c9b30dc4c726afcabb11fa6dc012dc2b3efe2d95d8599e7b6382"
SHARED_SOURCES = ("gnss/load.py", "gnss/code_measurement.py")
SCENARIOS = ("forward_repeat", "reverse_then_forward", "shuffle_then_forward", "plan_order_repeat")
SEED = 20261020
NUMERIC = (
    "position_delta_m",
    "velocity_delta_mps",
    "satellite_clock_delta_m",
    "prediction_delta_m",
)
FLAGS = ("selection_changed", "state_presence_changed", "status_changed", "numerical_changed")


def verify_plan(plan, batch, plan_hash, input_hashes, current_sources):
    if (
        plan.get("stage") != "plan"
        or plan.get("truth_used_for_selection") is not False
        or batch.get("reserved_evaluated") is not False
        or batch.get("plan_sha256") != plan_hash
        or plan["input_sha256"] != batch["input_sha256"]
        or plan["source_sha256"] != batch["source_sha256"]
    ):
        raise ValueError("Original plan/batch selection or provenance mismatch")
    if set(input_hashes) != {"observations", "navigation"} or any(
        plan["input_sha256"].get(k) != v for k, v in input_hashes.items()
    ):
        raise ValueError("Observation/navigation hashes differ from the frozen workflow")
    if plan["source_sha256"].get("gnss/provider.py") != LEGACY_PROVIDER_SHA256:
        raise ValueError("Unknown historical provider; explicit model review required")
    if any(current_sources.get(k) != plan["source_sha256"].get(k) for k in SHARED_SOURCES):
        raise ValueError("Shared loader/code model changed; cannot isolate provider selection")
    windows, seen, names = plan["selected"], set(), set()
    count = plan["policy"]["window_epochs"]
    if (
        not 1 <= len(windows) <= 6
        or type(count) is not int
        or not 1 <= count <= 16
        or not np.isfinite([plan["split_gps_s"], plan["policy"]["split_guard_s"]]).all()
        or plan["policy"]["split_guard_s"] < 0
    ):
        raise ValueError("Invalid or unbounded frozen development selection")
    for w in windows:
        indices = w["source_indices"]
        if (
            w["pool"] != "development"
            or not isinstance(w["id"], str)
            or not w["id"]
            or w["id"] in names
            or w["end_gps_s"] > plan["split_gps_s"] - plan["policy"]["split_guard_s"]
            or len(indices) != count
            or any(type(i) is not int or i < 0 for i in indices)
            or indices != list(range(indices[0], indices[0] + len(indices)))
            or seen.intersection(indices)
            or not np.isfinite([w["start_gps_s"], w["end_gps_s"]]).all()
            or abs(w["end_gps_s"] - w["start_gps_s"] - (len(indices) - 1)) > 1e-6
        ):
            raise ValueError("Invalid, duplicate, overlapping or reserved frozen window")
        names.add(w["id"])
        seen.update(indices)
    return windows


def legacy_provider_class(repo):
    try:
        source = subprocess.check_output(
            ["git", "-C", str(repo), "show", f"{LEGACY_REVISION}:src/gnss_imu_fgo/gnss/provider.py"]
        )
    except subprocess.CalledProcessError as error:
        raise ValueError(
            "Legacy source unavailable locally; fetch repository history, not data"
        ) from error
    if hashlib.sha256(source).hexdigest() != LEGACY_PROVIDER_SHA256:
        raise ValueError("Historical provider source fingerprint mismatch")
    namespace = {"__name__": "verified_historical_provider"}
    # Exact reviewed source bytes are fingerprint-checked above before execution.
    exec(compile(source, f"provider@{LEGACY_REVISION}", "exec"), namespace)  # noqa: S102
    return namespace["GpsProvider"]


class TrackedEphemeris:
    """Observe original primitive calls without changing selection or state math."""

    def __init__(self, provider):
        self.module, self.gn = provider.eph, provider.gn
        self.record_ids = {id(e): i for i, e in enumerate(provider.nav.eph)}
        self.reset()

    def reset(self):
        self.selected, self.states = {}, {}

    def __getattr__(self, name):
        return getattr(self.module, name)

    def seleph(self, nav, t, sat):
        selected = self.module.seleph(nav, t, sat)
        if selected is not None:
            week, sow = self.gn.time2gpst(selected.toe)
            self.selected[f"G{sat:02}"] = {
                "navigation_record_index": self.record_ids[id(selected)],
                "toe_gps_s": week * 604800.0 + sow,
            }
        return selected

    def satpos(self, t, eph):
        result = self.module.satpos(t, eph)
        state = np.asarray(result[0], dtype=float)
        if state.shape != (6,) or not np.isfinite(state).all():
            raise ValueError("Invalid component state; do not classify it as selection agreement")
        self.states[f"G{int(eph.sat):02}"] = state.tolist()
        return result


def make_provider(template, cls):
    nav = copy(template.nav)
    nav.eph_index = np.zeros_like(template.nav.eph_index)
    tracker = TrackedEphemeris(template)
    return cls(template.gn, tracker, nav, revision=PIN)


def snapshot(provider, obs, position):
    provider.eph.reset()
    rows = {}
    for record in provider.records(obs, position):
        if record.satellite in rows:
            raise ValueError("Duplicate satellite in observation snapshot")
        result = evaluate_code(record, position, 0.0)
        rows[record.satellite] = {
            "selection": provider.eph.selected.get(record.satellite),
            "state_ecef_m_mps": provider.eph.states.get(record.satellite),
            "satellite_clock_s": float(record.satellite_clock_s),
            "reason": result.reason,
            "prediction_m": result.terms.get("predicted_code_m"),
        }
    return rows


def difference(before, after):
    if before.keys() != after.keys():
        raise ValueError("Snapshot satellite coverage changed; cannot silently drop records")
    rows = []
    for sat, a in before.items():
        b = after[sat]
        sa, sb = a["state_ecef_m_mps"], b["state_ecef_m_mps"]
        both = sa is not None and sb is not None
        row = {
            "satellite": sat,
            "selection_changed": a["selection"] != b["selection"],
            "state_presence_changed": (sa is None) != (sb is None),
            "status_changed": a["reason"] != b["reason"],
            "position_delta_m": float(np.linalg.norm(np.array(sa[:3]) - sb[:3])) if both else None,
            "velocity_delta_mps": float(np.linalg.norm(np.array(sa[3:]) - sb[3:]))
            if both
            else None,
            "satellite_clock_delta_m": C * abs(a["satellite_clock_s"] - b["satellite_clock_s"]),
            "prediction_delta_m": abs(a["prediction_m"] - b["prediction_m"])
            if a["prediction_m"] is not None and b["prediction_m"] is not None
            else None,
        }
        row["numerical_changed"] = any(row[k] is not None and row[k] != 0 for k in NUMERIC)
        rows.append(row)
    return rows


def summarize(rows):
    return {
        "satellite_comparisons": len(rows),
        **{k: sum(bool(r[k]) for r in rows) for k in FLAGS},
        **{
            "max_" + k: max((r[k] for r in rows if r[k] is not None), default=None) for k in NUMERIC
        },
    }


def probe(template, legacy_cls, observations, position, indices, first_order):
    if sorted(first_order) != sorted(indices) or len(set(indices)) != len(indices):
        raise ValueError("Scenario must visit every selected epoch exactly once per pass")
    models = {
        "legacy": make_provider(template, legacy_cls),
        "canonical": make_provider(template, GpsProvider),
    }
    first, rows = {}, []
    for call, index in enumerate([*first_order, *indices]):
        current = {k: snapshot(p, observations[index], position) for k, p in models.items()}
        row = {
            "source_index": index,
            "pass": int(call >= len(indices)),
            **current,
            "legacy_vs_canonical": difference(current["legacy"], current["canonical"]),
        }
        if call < len(indices):
            first[index] = current
        else:
            for model in models:
                row[model + "_revisit"] = difference(first[index][model], current[model])
        rows.append(row)
    return rows


def compare(template, legacy_cls, observations, windows, position):
    details, summaries = [], []
    for scenario in SCENARIOS:
        groups = [windows] if scenario == "plan_order_repeat" else [[w] for w in windows]
        for group in groups:
            indices = [i for w in group for i in w["source_indices"]]
            order = list(indices)
            if scenario == "reverse_then_forward":
                order.reverse()
            elif scenario == "shuffle_then_forward":
                order = np.random.default_rng(SEED).permutation(order).tolist()
            rows = probe(template, legacy_cls, observations, position, indices, order)
            for window in group:
                selected = [r for r in rows if r["source_index"] in window["source_indices"]]
                if len(selected) != 2 * len(window["source_indices"]):
                    raise ValueError("Scenario coverage incomplete")
                summaries.append(
                    {
                        "window": window["id"],
                        "scenario": scenario,
                        "epochs": len(window["source_indices"]),
                        **{
                            name: summarize([v for r in selected for v in r.get(name, [])])
                            for name in (
                                "legacy_vs_canonical",
                                "legacy_revisit",
                                "canonical_revisit",
                            )
                        },
                    }
                )
                details.append({"window": window["id"], "scenario": scenario, "calls": selected})
    return summaries, details


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("workflow", "observations", "navigation", "component", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument(
        "--smoke", action="store_true", help="First frozen window, first two epochs"
    )
    args = parser.parse_args()
    plan_path, batch_path = args.workflow / "plan/plan.json", args.workflow / "batch/batch.json"
    files = {
        "plan": plan_path,
        "batch": batch_path,
        "observations": args.observations,
        "navigation": args.navigation,
    }
    output = check_new_file(
        args.output,
        inputs=files.values(),
        protected=[args.workflow, args.component, args.observations.parent, args.navigation.parent],
    )
    output.mkdir(parents=True, exist_ok=False)
    try:
        hashes = {k: sha(p) for k, p in files.items()}
        plan, batch = json.loads(plan_path.read_text()), json.loads(batch_path.read_text())
        sources = source_hashes()
        windows = verify_plan(
            plan,
            batch,
            hashes["plan"],
            {k: hashes[k] for k in ("observations", "navigation")},
            sources,
        )
        frozen_epochs = sum(len(w["source_indices"]) for w in windows)
        if args.smoke:
            windows = [{**windows[0], "source_indices": windows[0]["source_indices"][:2]}]
        indices = [i for w in windows for i in w["source_indices"]]
        repo = Path(__file__).resolve().parents[3]
        legacy = legacy_provider_class(repo)
        provider, decoder = load_gps(
            args.component, args.observations, args.navigation, max_epochs=max(indices) + 1
        )
        position = np.asarray(decoder.pos, dtype=float)
        for window in windows:
            for n, index in enumerate(window["source_indices"]):
                stamp = float(provider.absolute(decoder.obslist[index].t))
                if not np.isfinite(stamp) or abs(stamp - window["start_gps_s"] - n) > 1e-6:
                    raise ValueError("Decoded source index/time differs from frozen plan")
        summaries, details = compare(provider, legacy, decoder.obslist, windows, position)
        if hashes != {k: sha(p) for k, p in files.items()}:
            raise ValueError("Comparison inputs changed during execution")
        canonical_ok = all(not w["canonical_revisit"][k] for w in summaries for k in FLAGS)
        metadata = {
            "schema_version": 1,
            "complete": not args.smoke and canonical_ok,
            "canonical_invariants_pass": canonical_ok,
            "truth_used": False,
            "imu_loaded": False,
            "fusion_run": False,
            "position_fit": False,
            "seed_changed": False,
            "frozen_epochs": frozen_epochs,
            "inspected_epochs": len(indices),
            "reserved_inspected": False,
            "input_sha256": hashes,
            "input_files_unchanged": True,
            "legacy_revision": LEGACY_REVISION,
            "legacy_provider_sha256": LEGACY_PROVIDER_SHA256,
            "current_source_sha256": sources,
            "frozen_source_sha256": plan["source_sha256"],
            "shared_sources_verified": list(SHARED_SOURCES),
            "component_revision": PIN,
            "environment": {"python": platform.python_version(), "numpy": np.__version__},
            "policy": {
                "position": "Fixed RINEX header antenna ECEF; no truth or fitted position",
                "position_ecef_m": position.tolist(),
                "receiver_clock_m": 0,
                "scenarios": list(SCENARIOS),
                "shuffle_seed": SEED,
                "cursor_reset": "Each model/scenario/window starts at zero; plan_order_repeat retains cursor across selected windows",
                "numerical_comparison": "Exact differences, no tuned acceptance threshold",
            },
            "limits": "Controlled selection sensitivity, not exact reconstruction of past optimizer "
            "call order or physical accuracy. Original Doppler's extra reselection is not replayed. "
            "Agreement does not validate noise, reference geometry, velocity seeds or covariance.",
        }
        epochs_path = output / "calls.json"
        write_new_text(
            epochs_path,
            json.dumps({**metadata, "details": details}, indent=2, allow_nan=False) + "\n",
        )
        overall = {
            name: summarize(
                [v for group in details for r in group["calls"] for v in r.get(name, [])]
            )
            for name in ("legacy_vs_canonical", "legacy_revisit", "canonical_revisit")
        }
        review = {
            **metadata,
            "windows": summaries,
            "overall": overall,
            "calls_sha256": sha(epochs_path),
        }
        write_new_text(output / "review.json", json.dumps(review, indent=2, allow_nan=False) + "\n")
        print(
            json.dumps(
                {
                    "complete": review["complete"],
                    "inspected_epochs": len(indices),
                    "canonical_invariants_pass": canonical_ok,
                }
            )
        )
        if not canonical_ok:
            raise ValueError("Canonical provider changed on revisit; inspect saved comparison")
    except Exception as error:
        write_new_text(
            output / "failure.json", json.dumps({"status": "failed", "error": str(error)}) + "\n"
        )
        raise


if __name__ == "__main__":
    main()
