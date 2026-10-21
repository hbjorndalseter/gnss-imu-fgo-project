"""Export the complete fixed-policy comparison; convergence remains visible."""

import argparse
import json
import math
import os
from pathlib import Path

from gnss_imu_fgo.baseline import sha
from gnss_imu_fgo.io.output import check_new_file, write_new_text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = check_new_file(args.output, inputs=[args.review], protected=[args.review.parent])
    output.mkdir(parents=True, exist_ok=False)
    os.environ.setdefault("MPLCONFIGDIR", str(output / "cache"))
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    report = json.loads(args.review.read_text())
    groups = report["groups"]
    labels = [
        g["case"].replace("_", " / ")
        + f" ({g['paired_policy']['epochs']}/{g['selected_epochs']})"
        + (" †" if g["status_counts"].get("iteration_limit", 0) else "")
        for g in groups
    ]
    colors = ["#315f8c" if g["loss"] == "l2" else "#b5672c" for g in groups]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), layout="constrained")
    for ax, key, title in zip(
        axes, ("horizontal_m", "vertical_abs_m"), ("Horizontal", "Vertical"), strict=True
    ):
        values = [
            g["paired_policy"][key]["rmse"] if g["paired_policy"]["epochs"] else 0 for g in groups
        ]
        bars = ax.barh(labels, values, color=colors)
        ax.invert_yaxis()
        ax.set_xlabel("Raw-reference RMSE discrepancy (m)")
        ax.set_title(title)
        ax.bar_label(
            bars,
            labels=[f"{v:.2f}" if math.isfinite(v) else "no paired estimate" for v in values],
            padding=3,
            fontsize=9,
        )
        ax.set_xlim(0, max((v for v in values if math.isfinite(v)), default=1) * 1.22)
        ax.grid(axis="x", alpha=0.2)
        ax.set_axisbelow(True)
    statuses = "; ".join(g["case"] + ": " + str(g["status_counts"]) for g in groups)
    fig.suptitle("Classical GNSS/IMU baseline comparison — frozen development windows", fontsize=13)
    fig.supxlabel(
        "† Includes iteration-limited trajectories. Labels show paired/selected epochs; physical reference point unresolved.",
        fontsize=9,
    )
    fig.savefig(output / "comparison.png", dpi=160)
    fig.savefig(output / "comparison.pdf")
    plt.close(fig)
    write_new_text(
        output / "plot.json",
        json.dumps(
            {
                "review_sha256": sha(args.review),
                "script_sha256": sha(Path(__file__)),
                "all_case_statuses": statuses,
                "groups": [
                    {k: g[k] for k in ("case", "selected_epochs", "fusion_epochs", "status_counts")}
                    for g in groups
                ],
                "limits": "Plot includes fixed-budget trajectories; consult review for convergence, paired support and failures.",
                "artifacts": {
                    name: sha(output / name) for name in ("comparison.png", "comparison.pdf")
                },
            },
            indent=2,
        )
        + "\n",
    )


if __name__ == "__main__":
    main()
