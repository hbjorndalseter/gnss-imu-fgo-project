"""Frozen-window C RTKLIB comparison and analytic rotating IMU check.

Standalone diagnostics; runtime initialization and fusion policy are unchanged.
"""

import argparse
import csv
import json
import platform
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

import gtsam
import numpy as np

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.estimation.fusion import ImuSample, Settings, preintegrate
from gnss_imu_fgo.estimation.initialize import initialize_position
from gnss_imu_fgo.evaluation.doppler import solve_epoch, solve_velocity
from gnss_imu_fgo.evaluation.selection_impact import verify_plan
from gnss_imu_fgo.gnss.code_measurement import OMEGA_E, C, evaluate_code
from gnss_imu_fgo.gnss.load import load_gps
from gnss_imu_fgo.gnss.provider import PIN
from gnss_imu_fgo.io.output import check_new_file, write_new_text
from gnss_imu_fgo.workflow import source_hashes

C_PIN = "71db0ffa0d9735697c6adfd06fdf766d0e5ce807"


def imu_check():
    """Closed-form simultaneous yaw/acceleration oracle; no graph-generated truth."""
    policy = Settings(
        9.81,
        0.01,
        0.001,
        1e-8,
        np.ones(6) * 1e-5,
        np.ones(6),
        np.ones(3),
        np.ones(6),
        1.0,
        0.02,
        20,
    )
    bias = gtsam.imuBias.ConstantBias(
        np.array([0.02, -0.01, 0.03]), np.array([0.001, -0.002, 0.003])
    )
    duration, omega, accel, yaw = 2.0, 0.4, 1.7, 0.3
    rotation = gtsam.Rot3.Yaw(yaw)
    initial_velocity = np.array([2.0, -1.0, 0.2])
    expected_velocity = initial_velocity + rotation.rotate(
        np.array(
            [
                accel * np.sin(omega * duration) / omega,
                accel * (1 - np.cos(omega * duration)) / omega,
                0.0,
            ]
        )
    )
    expected_position = initial_velocity * duration + rotation.rotate(
        np.array(
            [
                accel * (1 - np.cos(omega * duration)) / omega**2,
                accel * (duration / omega - np.sin(omega * duration) / omega**2),
                0.0,
            ]
        )
    )
    rows = []
    for dt in (0.01, 0.005, 0.0025):
        samples = [
            ImuSample(
                dt,
                np.array([accel, 0, 9.81]) + bias.accelerometer(),
                np.array([0, 0, omega]) + bias.gyroscope(),
            )
        ] * round(duration / dt)
        pim = preintegrate(samples, duration, bias, policy)
        state = pim.predict(
            gtsam.NavState(gtsam.Pose3(rotation, np.zeros(3)), initial_velocity), bias
        )
        rows.append(
            {
                "dt_s": dt,
                "position_error_m": float(np.linalg.norm(state.position() - expected_position)),
                "velocity_error_mps": float(np.linalg.norm(state.velocity() - expected_velocity)),
                "rotation_error_rad": float(
                    np.linalg.norm(
                        gtsam.Rot3.Logmap(
                            state.attitude().between(gtsam.Rot3.Yaw(yaw + omega * duration))
                        )
                    )
                ),
            }
        )
    return {
        "scenario": "constant body forward force with simultaneous yaw and known sensor biases",
        "duration_s": duration,
        "omega_radps": omega,
        "body_forward_acceleration_mps2": accel,
        "expected_position_m": expected_position.tolist(),
        "expected_velocity_mps": expected_velocity.tolist(),
        "refinements": rows,
        "pass": all(
            rows[i + 1][key] < 0.51 * rows[i][key]
            for i in range(2)
            for key in ("position_error_m", "velocity_error_mps")
        )
        and max(row["rotation_error_rad"] for row in rows) < 1e-10,
    }


def exact_rotation_rate_check():
    """Numerically differentiate exact Earth rotation with implicit travel time.

    This checks the fixed-transmit-state approximation against geometric rotation,
    rather than synthesizing data with evaluate_code or its first-order formula.
    Satellite states evolve linearly; atmosphere/orbit/light-time dynamics are not
    independently validated by this small geometric oracle.
    """
    receiver = np.array([-2.4e6, 5.4e6, 2.4e6])
    rng = np.random.default_rng(761)
    directions = rng.normal(size=(8, 3))
    directions /= np.linalg.norm(directions, axis=1)[:, None]
    satellites = receiver + directions * 2.1e7
    velocities = rng.normal(size=(8, 3)) * 1800
    velocity, clock = np.array([12.0, -7.0, 2.0]), 50.0
    drift = np.linspace(-3e-11, 5e-11, 8)

    def observed(t):
        sat, rec = satellites + velocities * t, receiver + velocity * t
        distance = np.linalg.norm(sat - rec, axis=1)
        for _ in range(8):
            angle = OMEGA_E * distance / C
            rotated = np.column_stack(
                (
                    np.cos(angle) * sat[:, 0] + np.sin(angle) * sat[:, 1],
                    -np.sin(angle) * sat[:, 0] + np.cos(angle) * sat[:, 1],
                    sat[:, 2],
                )
            )
            distance = np.linalg.norm(rotated - rec, axis=1)
        return distance + (clock - C * drift) * t

    rate = (observed(0.05) - observed(-0.05)) / 0.1
    solution = solve_velocity(
        receiver, satellites, velocities, drift, -rate * 1575.42e6 / C, max_condition=1e6
    )
    error = norm_delta(solution["velocity_ecef_mps"], velocity)
    clock_error = abs(solution["receiver_clock_rate_mps"] - clock)
    return {
        "velocity_error_mps": error,
        "clock_rate_error_mps": clock_error,
        "pass": solution["solved"] and error < 1e-4 and clock_error < 1e-4,
        "limits": "Exact rotation of linearly evolving transmit states; not full orbital/atmosphere-rate validation.",
    }


def read_csv(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def norm_delta(left, right):
    return float(np.linalg.norm(np.asarray(left) - np.asarray(right)))


def compare(provider, decoder, windows, measurements, solutions):
    """Keep all planned epochs, mismatched masks and native rejections visible."""
    c_epochs = {int(row["epoch"]): row for row in solutions}
    wanted = [i for w in windows for i in w["source_indices"]]
    if len(c_epochs) != len(solutions) or set(c_epochs) != set(wanted):
        raise ValueError("C reference epoch coverage/uniqueness mismatch")
    details = []
    for window in windows:
        for offset, index in enumerate(window["source_indices"]):
            obs, c = decoder.obslist[index], c_epochs[index]
            stamp = provider.absolute(obs.t)
            if (
                abs(stamp - window["start_gps_s"] - offset) > 1e-6
                or abs(stamp % 604800 - float(c["sow"])) > 1e-6
            ):
                raise ValueError("C/Python epoch times differ from frozen selection")
            position = np.asarray(decoder.pos)
            records = provider.records(obs, position)
            active = {r.satellite: (r, evaluate_code(r, position, 0)) for r in records}
            cm = [m for m in measurements if int(m["epoch"]) == index]
            if len({m["sat"] for m in cm}) != len(cm):
                raise ValueError("Duplicate C satellite")
            c_used = {f"G{int(m['sat']):02}" for m in cm if int(m["used"])}
            py_used = {sat for sat, (_, result) in active.items() if result.usable}
            pairs = []
            for m in cm:
                sat = f"G{int(m['sat']):02}"
                if sat not in c_used & py_used:
                    continue
                record, result = active[sat]
                terms = result.terms
                pairs.append(
                    {
                        "satellite": sat,
                        "satellite_position_delta_m": norm_delta(
                            record.satellite_ecef_m, [float(m[k]) for k in ("x", "y", "z")]
                        ),
                        "satellite_clock_delta_m": C
                        * abs(record.satellite_clock_s - float(m["clock"])),
                        "raw_code_delta_m": abs(record.pseudorange_m - float(m["raw_code"])),
                        "corrected_code_delta_m": abs(
                            terms["corrected_code_m"] - float(m["corrected_code"])
                        ),
                        "range_delta_m": abs(
                            terms["geometric_range_m"]
                            + terms["earth_rotation_m"]
                            - float(m["range"])
                        ),
                        "ionosphere_delta_m": abs(record.ionosphere_m - float(m["iono"])),
                        "troposphere_delta_m": abs(record.troposphere_m - float(m["trop"])),
                        "residual_delta_m": abs(terms["residual_m"] - float(m["residual"])),
                    }
                )
            fix = initialize_position(
                lambda p, obs=obs: provider.records(obs, p), position, constant_variance_m2=1.0
            )
            velocity = solve_epoch(provider, obs, position, max_condition=1e8)
            row = {
                "window": window["id"],
                "source_index": index,
                "gps_s": stamp,
                "c_mask": sorted(c_used),
                "active_mask": sorted(py_used),
                "masks_equal": c_used == py_used,
                "measurements": pairs,
                "active_position": asdict(fix),
                "active_header_velocity": velocity,
                "c_solution": c,
                "controlled_position_delta_m": None,
                "native_weighted_position_delta_m": None,
                "header_velocity_delta_mps": None,
                "c_inputs_current_rate_velocity_delta_mps": None,
                "same_rate_model_input_velocity_delta_mps": None,
            }
            if fix.converged and int(c["controlled_solved"]):
                row["controlled_position_delta_m"] = norm_delta(
                    fix.antenna_ecef_m, [float(c[k]) for k in ("cx", "cy", "cz")]
                )
            if fix.converged and int(c["accepted"]):
                row["native_weighted_position_delta_m"] = norm_delta(
                    fix.antenna_ecef_m, [float(c[k]) for k in ("x", "y", "z")]
                )
            if velocity["solved"] and int(c["velocity_solved"]):
                row["header_velocity_delta_mps"] = norm_delta(
                    velocity["velocity_ecef_mps"], [float(c[k]) for k in ("vx", "vy", "vz")]
                )
            used = [m for m in cm if int(m["used"]) and float(m["doppler"]) != 0]
            c_fit = solve_velocity(
                position,
                np.array([[float(m[k]) for k in ("x", "y", "z")] for m in used]).reshape(-1, 3),
                np.array([[float(m[k]) for k in ("vx", "vy", "vz")] for m in used]).reshape(-1, 3),
                [float(m["drift"]) for m in used],
                [float(m["doppler"]) for m in used],
                max_condition=1e8,
            )
            row["c_inputs_current_rate_solution"] = c_fit
            if velocity["solved"] and c_fit["solved"]:
                row["same_rate_model_input_velocity_delta_mps"] = norm_delta(
                    velocity["velocity_ecef_mps"], c_fit["velocity_ecef_mps"]
                )
            if c_fit["solved"] and int(c["velocity_solved"]):
                row["c_inputs_current_rate_velocity_delta_mps"] = norm_delta(
                    c_fit["velocity_ecef_mps"], [float(c[k]) for k in ("vx", "vy", "vz")]
                )
            # C resdop at zero receiver rate versus this model, same C inputs.
            row["rate_equation_deltas_mps"] = []
            for m in used:
                s = np.array([float(m[k]) for k in ("x", "y", "z")])
                v = np.array([float(m[k]) for k in ("vx", "vy", "vz")])
                target = (
                    -C / 1575.42e6 * float(m["doppler"])
                    + C * float(m["drift"])
                    - np.dot((s - position) / np.linalg.norm(s - position), v)
                    - OMEGA_E / C * (v[0] * position[1] - v[1] * position[0])
                )
                row["rate_equation_deltas_mps"].append(target - float(m["rate_residual_zero"]))
            details.append(row)
    return details


def summarize(details):
    def extrema(values):
        values = [v for v in values if v is not None]
        return {
            "count": len(values),
            "maximum": max(values, default=None),
            "median": float(np.median(values)) if values else None,
        }

    return {
        "epochs": len(details),
        "mask_mismatch_epochs": sum(not d["masks_equal"] for d in details),
        "active_position_solves": sum(d["active_position"]["converged"] for d in details),
        "c_controlled_position_solves": sum(
            int(d["c_solution"]["controlled_solved"]) for d in details
        ),
        "c_native_rejection_reasons": {
            reason: sum(
                not int(d["c_solution"]["accepted"])
                and d["c_solution"]["reason"].startswith(reason)
                for d in details
            )
            for reason in (
                "chi-square error",
                "gdop error",
                "lack of valid sats",
                "iteration divergent",
                "lsq error",
            )
        },
        "c_native_accepted": sum(int(d["c_solution"]["accepted"]) for d in details),
        "active_header_velocity_solves": sum(
            d["active_header_velocity"]["solved"] for d in details
        ),
        "c_header_velocity_solves": sum(int(d["c_solution"]["velocity_solved"]) for d in details),
        "measurement_deltas": {
            k: extrema([m[k] for d in details for m in d["measurements"]])
            for k in (
                details[0]["measurements"][0] if details and details[0]["measurements"] else {}
            )
            if k != "satellite"
        },
        **{
            key: extrema([d[key] for d in details])
            for key in (
                "controlled_position_delta_m",
                "native_weighted_position_delta_m",
                "header_velocity_delta_mps",
                "c_inputs_current_rate_velocity_delta_mps",
                "same_rate_model_input_velocity_delta_mps",
            )
        },
        "absolute_rate_equation_delta_mps": extrema(
            [abs(v) for d in details for v in d["rate_equation_deltas_mps"]]
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("workflow", "component", "rtklib", "observations", "navigation", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[3]
    files = {
        "plan": args.workflow / "plan/plan.json",
        "batch": args.workflow / "batch/batch.json",
        "observations": args.observations,
        "navigation": args.navigation,
    }
    output = check_new_file(
        args.output,
        inputs=files.values(),
        protected=[
            args.workflow,
            args.component,
            args.rtklib,
            args.observations.parent,
            args.navigation.parent,
        ],
    )
    output.mkdir(parents=True, exist_ok=False)
    commands = []

    def run(command):
        commands.append([str(x) for x in command])
        write_new_text(
            output / f"command-{len(commands):02}.json", json.dumps(commands[-1], indent=2) + "\n"
        )
        with (output / f"command-{len(commands):02}.log").open("x") as stream:
            subprocess.run(commands[-1], stdout=stream, stderr=subprocess.STDOUT, check=True)

    try:
        hashes = {k: sha(p) for k, p in files.items()}
        plan, batch = (json.loads(files[k].read_text()) for k in ("plan", "batch"))
        sources = source_hashes()
        windows = verify_plan(
            plan,
            batch,
            hashes["plan"],
            {k: hashes[k] for k in ("observations", "navigation")},
            sources,
        )
        revision = subprocess.check_output(
            ["git", "-C", str(args.rtklib), "rev-parse", "HEAD"], text=True
        ).strip()
        if (
            revision != C_PIN
            or subprocess.check_output(
                ["git", "-C", str(args.rtklib), "status", "--porcelain", "--untracked-files=no"],
                text=True,
            ).strip()
        ):
            raise ValueError("Clean pinned C reference required")
        selection = output / "selection.txt"
        write_new_text(selection, "".join(f"{i}\n" for w in windows for i in w["source_indices"]))
        run(
            [
                sys.executable,
                repo / "experiments/completed/feasibility/build_reference.py",
                "--rtklib",
                args.rtklib,
                "--output",
                output / "build",
            ]
        )
        build = output / "build/rtklib"
        objects = sorted(
            p
            for p in (build / "app/rnx2rtkp/gcc").glob("*.o")
            if p.name not in ("rnx2rtkp.o", "postpos.o", "pntpos.o")
        )
        executable = output / "reference-probe"
        run(
            [
                "cc",
                "-O2",
                "-DENAGLO",
                "-DENAQZS",
                "-DENAGAL",
                "-DNFREQ=3",
                "-I" + str(build / "src"),
                repo / "experiments/completed/reference_comparison/c_probe.c",
                *objects,
                "-lm",
                "-o",
                executable,
            ]
        )
        run(
            [
                executable,
                args.observations,
                args.navigation,
                selection,
                output / "c-measurements.csv",
                output / "c-solutions.csv",
            ]
        )
        provider, decoder = load_gps(
            args.component,
            args.observations,
            args.navigation,
            max_epochs=max(i for w in windows for i in w["source_indices"]) + 1,
        )
        details = compare(
            provider,
            decoder,
            windows,
            read_csv(output / "c-measurements.csv"),
            read_csv(output / "c-solutions.csv"),
        )
        write_new_text(
            output / "epochs.json", json.dumps(details, indent=2, allow_nan=False) + "\n"
        )
        imu = imu_check()
        rate_check = exact_rotation_rate_check()
        write_new_text(output / "rate-oracle.json", json.dumps(rate_check, indent=2) + "\n")
        write_new_text(output / "imu.json", json.dumps(imu, indent=2, allow_nan=False) + "\n")
        if hashes != {k: sha(p) for k, p in files.items()}:
            raise ValueError("Inputs changed")
        review = {
            "complete": bool(imu["pass"] and rate_check["pass"]),
            "accepted_real_baseline": False,
            "truth_used": False,
            "reserved_inspected": False,
            "runtime_policy_changed": False,
            "input_files_unchanged": True,
            "input_sha256": hashes,
            "source_sha256": sources,
            "c_revision": revision,
            "python_component_revision": PIN,
            "environment": {"python": platform.python_version(), "numpy": np.__version__},
            "command": sys.argv,
            "build_commands": commands,
            "artifact_sha256": {
                name: sha(output / name)
                for name in (
                    "epochs.json",
                    "imu.json",
                    "rate-oracle.json",
                    "c-measurements.csv",
                    "c-solutions.csv",
                    "selection.txt",
                    "reference-probe",
                )
            },
            "harness_sha256": sha(repo / "experiments/completed/reference_comparison/c_probe.c"),
            "overall": summarize(details),
            "windows": {
                w["id"]: summarize([d for d in details if d["window"] == w["id"]]) for w in windows
            },
            "imu_pass": imu["pass"],
            "exact_rotation_rate_pass": rate_check["pass"],
            "limits": "C/Python implementations share RTKLIB ancestry. Equal-weight controlled C solve differs from native weighted/quality-gated C solve. Header-position Doppler only; no velocity truth. GVINS agrees with our rate Sagnac sign; pinned RTKLIB resdop uses opposite sign. No full stack or trajectory accuracy acceptance.",
        }
        write_new_text(output / "review.json", json.dumps(review, indent=2, allow_nan=False) + "\n")
        if not imu["pass"] or not rate_check["pass"]:
            raise ValueError("Analytic IMU refinement failed; inspect imu.json")
        print(json.dumps({"complete": True, "epochs": len(details), "imu_pass": imu["pass"]}))
    except Exception as error:
        write_new_text(
            output / "failure.json", json.dumps({"error": str(error), "complete": False}) + "\n"
        )
        raise


if __name__ == "__main__":
    main()
