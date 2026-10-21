"""Exercise timestamp slicing -> explicit initialization -> runtime graph."""

import argparse
import json
import runpy
from pathlib import Path

import numpy as np

from gnss_imu_fgo.estimation.prepare import InitialConditions, prepare_batch, solve_prepared
from gnss_imu_fgo.io.imu import ImuStream
from gnss_imu_fgo.io.output import check_new_file, write_new_text


def build_inputs():
    build = runpy.run_path(str(Path(__file__).parents[1] / "synthetic_fusion/run.py"))[
        "build_scenario"
    ]
    epochs, intervals, known, frame, settings, truth, _, _, _ = build()
    # Off-grid IMU timestamps force boundary splitting; constant body readings
    # are independently valid for this fixed-attitude accelerating scenario.
    times = epochs[0].gps_s + np.arange(-0.003, 3.017, 0.01)
    sample = intervals[0][0]
    stream = ImuStream(
        times,
        np.tile(sample.acceleration_body_mps2, (len(times), 1)),
        np.tile(sample.angular_rate_body_radps, (len(times), 1)),
    )
    initial = InitialConditions(
        frame.antenna(known[0].pose) + [100.0, -50.0, 30.0],
        known[0].pose.rotation(),
        known[0].velocity_enu_mps,
        known[0].bias,
        0.0,
        "analytic synthetic attitude",
        "analytic synthetic velocity",
        "known synthetic bias",
        "perturbed synthetic antenna; no real truth",
    )
    return epochs, stream, frame, settings, initial, truth


def run():
    epochs, stream, frame, settings, initial, truth = build_inputs()
    prepared = prepare_batch(epochs, stream, frame, settings, initial)
    report = solve_prepared(epochs, prepared, frame, settings)
    report["max_position_error_m"] = max(
        np.linalg.norm(np.asarray(e["imu_position_enu_m"]) - p)
        for e, p in zip(report["epochs"], truth, strict=True)
    )
    assert report["max_position_error_m"] < 0.001
    assert prepared.initialization[2]["mode"] == "inertial_prediction_clock_seed_carried"
    assert report["epochs"][2]["clock_m"] is None
    assert not report["iteration_limit_reached"]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output = check_new_file(args.output, inputs=[], protected=[])
    result = run()
    assert result == run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_new_text(args.output, json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                "status": result["status"],
                "iterations": result["iterations"],
                "max_position_error_m": result["max_position_error_m"],
                "initialization_modes": [e["mode"] for e in result["initialization"]],
                "repeat_identical": True,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
