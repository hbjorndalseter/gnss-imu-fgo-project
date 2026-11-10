"""Report figures from the scored Medium and frozen Deep roots (after D59).

Reads only scored outputs: `scores/score.json` and the cells' `graph.json`. Per-epoch errors
come from the frozen scorer's own loader (`credibility.load_run`, antenna point, the scored
epochs), so every plotted error is the error the tables summarize. Nothing is fitted.

Figures (PNG at 300 dpi and PDF), written to a new directory:

- fig1_error_cdf: horizontal error CDF of the six primary cells, Medium | Deep;
- fig2_contrasts: P1-P5 with 30 s and 60 s intervals, Medium | Deep, claim class marked;
- fig3_timeseries_{medium,deep}: horizontal error over time, goGPS vs VCE (L2 and Cauchy),
  with the VCE top-satellite weight share in its own panel (no second y-axis);
- fig4_concentration: effective satellites per epoch (1/sum w^2), U | G | A, Medium | Deep;
- fig5_coverage: 95% coverage at the IMU point, raw and residual-scaled, nominal 0.95 and the
  D35 T1 floor 0.85;
- fig6_trajectories_{medium,deep}: horizontal trajectory (antenna point) of each of the six
  primary cells at the scored epochs, over the full reference trajectory, in a local
  East/North frame at the first reference epoch;
- fig7_{medium,deep}_{cell}: one map per cell and drive (twelve): one dot per scored epoch
  coloured by its horizontal error on one fixed scale for all twelve (0-20 m, darker =
  larger, clipped above), joined by a thin line, over the reference. Medium is driven twice
  (two laps of the same loop), so its laps overlap where the errors are small.

Encoding (dataviz reference palette, validated all-pairs for three slots): colour = variance
family (uniform blue, goGPS orange, VCE aqua), line style or marker fill = loss (L2 solid or
filled, Cauchy dashed or hollow). Legends on every multi-series panel.

    python experiments/uncertainty_model_comparison/report_figures.py \\
        --medium-root results/.../medium/vce-medium-v1-939b71a \\
        --medium-truth data/UrbanNav/HK-Medium-Urban-1/raw/ground_truth/UrbanNav_TST_GT_raw.txt \\
        --deep-root results/.../deep/vce-deep-v1-d19e05d \\
        --deep-truth data/UrbanNav/HK-Deep-Urban-1/raw/ground_truth/UrbanNav_whampoa_raw.txt \\
        --output results/figures/report-<commit7>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from gnss_imu_fgo.evaluation import credibility as cred
from gnss_imu_fgo.evaluation.fused import enu_frame, interpolate_reference
from gnss_imu_fgo.io.medium import load_ground_truth

PRIMARY = ("U-L2", "U-C", "G-L2", "G-C", "A-L2", "A-C")
FAMILY = {"U": "Uniform", "G": "goGPS", "A": "VCE-adaptive"}
COLOR = {"U": "#2a78d6", "G": "#eb6834", "A": "#1baf7a"}  # validated slots 1-3, all pairs
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e2e1dd", "#ffffff"
REFERENCE = "#9a9994"  # neutral: the reference is not a series of the comparison
# Sequential blue ramp of the reference palette, steps 250-700 (lightest still visible as a line).
ERROR_RAMP = ("#86b6ef", "#6da7ec", "#5598e7", "#3987e5", "#2a78d6", "#256abf", "#1c5cab",
              "#184f95", "#104281", "#0d366b")  # fmt: skip
ERROR_MAX_M = 20.0
CONTRASTS = ("P1", "P2", "P3", "P4", "P5")
LABEL = {
    "P1": "P1  A-L2 − G-L2",
    "P2": "P2  A-C − G-C",
    "P3": "P3  U-C − U-L2",
    "P4": "P4  G-C − G-L2",
    "P5": "P5  A-C − A-L2",
}
T1_FLOOR = 0.85  # D35 option B, c95 minimum (legacy diagnostic)
UNIFORM_M2 = 100.0


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def style(plt):
    plt.rcParams.update(
        {
            "font.size": 9,
            "axes.titlesize": 10,
            "axes.labelsize": 9,
            "axes.edgecolor": INK2,
            "axes.labelcolor": INK,
            "axes.titlecolor": INK,
            "xtick.color": INK2,
            "ytick.color": INK2,
            "axes.grid": True,
            "grid.color": GRID,
            "grid.linewidth": 0.6,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "legend.frameon": False,
            "lines.linewidth": 1.5,
            "figure.facecolor": SURFACE,
            "savefig.facecolor": SURFACE,
            "pdf.fonttype": 42,
        }
    )


def line_style(cell):
    return {"color": COLOR[cell[0]], "linestyle": "-" if cell.endswith("L2") else "--"}


def cell_label(cell):
    return f"{FAMILY[cell[0]]}, {'L2' if cell.endswith('L2') else 'Cauchy'}"


def load_drive(root: Path, truth_path: Path, canyons):
    truth = load_ground_truth(truth_path)
    score = json.loads((root / "scores" / "score.json").read_text())
    runs = {c: cred.load_run(root / c, truth, None, canyons=canyons) for c in PRIMARY}
    graphs = {c: json.loads((root / c / "graph.json").read_text()) for c in PRIMARY}
    return {"score": score, "runs": runs, "graphs": graphs, "truth": truth}


def horizontal(run):
    return np.linalg.norm(run["err"]["antenna_point"], axis=1)


def maps_of(graph):
    if graph.get("code_variances_m2"):
        return graph["code_variances_m2"]
    return [{s: UNIFORM_M2 for s in (e.get("admitted_satellites") or [])} for e in graph["epochs"]]


def weights(row):
    if not row:
        return np.nan, np.nan
    w = np.array([1 / v for v in row.values()])
    share = w / w.sum()
    return 1 / np.sum(share**2), share.max()


def with_gaps(t, y, max_step=1.5):
    """Insert NaN where time jumps, so lines do not bridge the excluded receiver gap."""
    t, y = np.asarray(t, float), np.asarray(y, float)
    cut = np.flatnonzero(np.diff(t) > max_step) + 1
    return np.insert(t, cut, np.nan), np.insert(y, cut, np.nan)


def bottom_legend(fig, handles, labels, ncols):
    """One legend under the panels, never on top of data."""
    fig.legend(handles, labels, loc="lower center", ncols=ncols, fontsize=7.5,
               bbox_to_anchor=(0.5, -0.02))  # fmt: skip
    fig.tight_layout(rect=(0, min(0.1, 0.45 / fig.get_figheight()), 1, 1))


def gaps(t, max_step=1.5):
    """(start, end) of time jumps longer than max_step (the excluded receiver gap)."""
    t = np.asarray(t, float)
    k = np.flatnonzero(np.diff(t) > max_step)
    return [(t[i], t[i + 1]) for i in k]


def save(fig, out: Path, name: str, written: list):
    for ext in ("png", "pdf"):
        path = out / f"{name}.{ext}"
        fig.savefig(path, dpi=300, bbox_inches="tight")
        written.append(path.name)


def fig_cdf(plt, drives, out, written):
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.0), sharey=True)
    for ax, (name, d) in zip(axes, drives.items(), strict=True):
        for cell in PRIMARY:
            e = np.sort(horizontal(d["runs"][cell]))
            ax.plot(
                e, np.arange(1, len(e) + 1) / len(e), label=cell_label(cell), **line_style(cell)
            )
        ax.set(title=f"{name} ({len(e)} epochs)", xlabel="Horizontal error (m)", xlim=(0, 30))
    axes[0].set_ylabel("Fraction of epochs ≤ error")
    bottom_legend(fig, *axes[0].get_legend_handles_labels(), ncols=3)
    save(fig, out, "fig1_error_cdf", written)
    plt.close(fig)


def fig_contrasts(plt, drives, out, written):
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.8), sharey=True, sharex=True)
    y = np.arange(len(CONTRASTS))[::-1]
    for ax, (name, d) in zip(axes, drives.items(), strict=True):
        ax.axvline(0, color=INK2, linewidth=0.8)
        for yi, key in zip(y, CONTRASTS, strict=True):
            acc = d["score"]["contrasts"][key]["accuracy"]
            ci = {b["block_s"]: b["ci95"] for b in acc["intervals"]}
            ax.plot(ci[60], [yi, yi], color=INK2, linewidth=1.0)
            ax.plot(ci[30], [yi, yi], color=INK, linewidth=3.0, solid_capstyle="round")
            resolved = acc["class"] != "not_resolved"
            ax.plot(
                acc["rmse_difference_m"], yi, "o", markersize=6, color=INK,
                markerfacecolor=INK if resolved else SURFACE, markeredgewidth=1.5,
            )  # fmt: skip
            ax.annotate(
                acc["class"].replace("_", " "), (1.02, yi), xycoords=("axes fraction", "data"),
                va="center", fontsize=7, color=INK2, annotation_clip=False,
            )  # fmt: skip
        ax.set(title=name, xlabel="Δ horizontal RMSE (m), first − second")
        ax.grid(axis="y", visible=False)
    axes[0].set_yticks(y, [LABEL[k] for k in CONTRASTS])
    fig.text(
        0.01, -0.04,
        "Dot: estimate (filled = interval excludes zero at both block lengths). "
        "Thick bar: 95% interval, 30 s blocks; thin: 60 s blocks.",
        fontsize=7, color=INK2,
    )  # fmt: skip
    fig.tight_layout(w_pad=4)
    save(fig, out, "fig2_contrasts", written)
    plt.close(fig)


def fig_timeseries(plt, name, d, out, written):
    fig, axes = plt.subplots(
        2, 1, figsize=(7.2, 3.8), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]}
    )
    t0 = d["runs"]["G-L2"]["times"][0]
    for cell in ("G-L2", "A-L2", "G-C", "A-C"):
        run = d["runs"][cell]
        t, e = with_gaps(run["times"] - t0, horizontal(run))
        axes[0].plot(t, e, label=cell_label(cell), linewidth=1.0, **line_style(cell))
    axes[0].set(ylabel="Horizontal error (m)", title=f"{name}: goGPS and VCE-adaptive cells")
    for a, b in gaps(d["runs"]["G-L2"]["times"] - t0):
        for ax in axes:
            ax.axvspan(a, b, color=GRID, alpha=0.6, linewidth=0)
        axes[0].text((a + b) / 2, 0.97, "receiver gap\n(excluded)", transform=axes[0].get_xaxis_transform(),
                     ha="center", va="top", fontsize=7, color=INK2)  # fmt: skip
    graph = d["graphs"]["A-L2"]
    times = np.array([e["gps_s"] for e in graph["epochs"]])
    top = np.array([weights(row)[1] for row in maps_of(graph)])
    t, s = with_gaps(times - t0, top)
    axes[1].plot(t, s, color=COLOR["A"], linewidth=1.0)
    axes[1].set(ylabel="Top-satellite\nweight share", xlabel="Time since first scored epoch (s)")
    axes[1].set_ylim(0, 1)
    bottom_legend(fig, *axes[0].get_legend_handles_labels(), ncols=4)
    save(fig, out, f"fig3_timeseries_{name.lower()}", written)
    plt.close(fig)


def fig_concentration(plt, drives, out, written):
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.8), sharey=True)
    for ax, (name, d) in zip(axes, drives.items(), strict=True):
        for cell in ("U-L2", "G-L2", "A-L2"):
            n_eff = np.array([weights(r)[0] for r in maps_of(d["graphs"][cell])])
            n_eff = np.sort(n_eff[np.isfinite(n_eff)])
            ax.plot(
                n_eff, np.arange(1, len(n_eff) + 1) / len(n_eff),
                color=COLOR[cell[0]], label=FAMILY[cell[0]],
            )  # fmt: skip
        ax.set(title=name, xlabel="Effective satellites per epoch (1/Σw²)", xlim=(0, None))
    axes[0].set_ylabel("Fraction of epochs ≤ value")
    bottom_legend(fig, *axes[0].get_legend_handles_labels(), ncols=3)
    save(fig, out, "fig4_concentration", written)
    plt.close(fig)


def reference_enu(truth):
    """Full reference trajectory in ECEF and the local East/North frame at its first row."""
    times = truth.gps_week.to_numpy() * 604800.0 + truth.gps_sow.to_numpy()
    ecef = np.array([r["ecef_m"] for r in interpolate_reference(truth, times, max_gap_s=1.5)])
    origin = ecef[0]
    frame = enu_frame(origin)
    return times, (ecef - origin) @ frame, origin, frame


def fig_trajectories(plt, name, d, out, written):
    _, ref_enu, origin, frame = reference_enu(d["truth"])
    span = np.ptp(ref_enu[:, :2], axis=0) * 1.08
    panel_w = 7.2 / 3
    panel_h = min(panel_w * span[1] / span[0], 3.6)  # equal aspect; tall drives get taller panels
    fig, axes = plt.subplots(2, 3, figsize=(7.2, 2 * panel_h + 1.6), sharex=True, sharey=True)
    for col, family in enumerate("UGA"):
        for row, loss in enumerate(("L2", "C")):
            cell, ax = f"{family}-{loss}", axes[row, col]
            graph = d["graphs"][cell]
            times = np.array([e["gps_s"] for e in graph["epochs"]])
            ant = np.array([e["antenna_ecef_m"] for e in graph["epochs"]])
            scored = np.isin(times, d["runs"][cell]["times"])
            enu = (ant - origin) @ frame
            ax.plot(ref_enu[:, 0], ref_enu[:, 1], color=REFERENCE, linewidth=2.2, zorder=1)
            e, n = enu[:, 0].copy(), enu[:, 1].copy()
            e[~scored], n[~scored] = np.nan, np.nan  # excluded epochs (Medium receiver gap)
            ax.plot(e, n, linewidth=0.9, zorder=2, **line_style(cell))
            ax.plot(*ref_enu[0, :2], "o", color=INK, markersize=4, zorder=3)
            rmse = d["score"]["cells"][cell]["accuracy"]["frozen"]["rmse_m"]
            ax.set_title(f"{cell_label(cell)}: RMSE {rmse:.2f} m", fontsize=8)
            ax.set_aspect("equal", adjustable="box")
    for ax in axes[1]:
        ax.set_xlabel("East (m)")
    for ax in axes[:, 0]:
        ax.set_ylabel("North (m)")
    handles = [
        plt.Line2D(
            [], [], color=REFERENCE, linewidth=2.2, label="Reference (SPAN, post-processed)"
        ),
        plt.Line2D([], [], color=INK2, linewidth=0.9, label="Estimate, L2"),
        plt.Line2D([], [], color=INK2, linewidth=0.9, linestyle="--", label="Estimate, Cauchy"),
        plt.Line2D([], [], marker="o", linestyle="", color=INK, markersize=4, label="Start"),
    ]
    fig.suptitle(f"{name}: horizontal trajectories, antenna point, scored epochs", fontsize=10)
    bottom_legend(fig, handles, [h.get_label() for h in handles], ncols=4)
    save(fig, out, f"fig6_trajectories_{name.lower()}", written)
    plt.close(fig)


def fig_cell_maps(plt, name, d, out, written):
    """One map per cell: estimate coloured by horizontal error, over the reference."""
    from matplotlib.collections import LineCollection
    from matplotlib.colors import LinearSegmentedColormap, Normalize

    cmap = LinearSegmentedColormap.from_list("error", ERROR_RAMP)
    norm = Normalize(0.0, ERROR_MAX_M, clip=True)
    _, ref_enu, origin, frame = reference_enu(d["truth"])
    span = np.ptp(ref_enu[:, :2], axis=0) * 1.08
    width = 7.2
    height = min(width * 0.86 * span[1] / span[0], 8.5) + 1.0
    for cell in PRIMARY:
        run, graph = d["runs"][cell], d["graphs"][cell]
        by_time = {e["gps_s"]: e for e in graph["epochs"]}
        ant = np.array([by_time[t]["antenna_ecef_m"] for t in run["times"]])
        enu = ((ant - origin) @ frame)[:, :2]
        err = horizontal(run)
        fig, ax = plt.subplots(figsize=(width, height))
        ax.plot(ref_enu[:, 0], ref_enu[:, 1], color=REFERENCE, linewidth=3.0, zorder=1,
                label="Reference (SPAN, post-processed)")  # fmt: skip
        # Thin neutral line joining consecutive estimates (never across the excluded gap),
        # one dot per scored epoch coloured by its own horizontal error.
        joined = np.diff(run["times"]) <= 1.5
        segments = np.stack([enu[:-1], enu[1:]], axis=1)[joined]
        ax.add_collection(LineCollection(segments, colors=INK2, linewidths=0.5, zorder=2))
        dots = ax.scatter(enu[:, 0], enu[:, 1], c=err, cmap=cmap, norm=norm, s=7,
                          linewidths=0, zorder=3, label="Estimate (one dot per epoch)")  # fmt: skip
        ax.plot(*ref_enu[0, :2], "o", color=INK, markersize=5, zorder=4, label="Start")
        acc = d["score"]["cells"][cell]["accuracy"]["frozen"]
        ax.set_title(
            f"{name}, {cell} ({cell_label(cell)}): RMSE {acc['rmse_m']:.2f} m, "
            f"median {acc['median_m']:.2f} m, p95 {acc['p95_m']:.2f} m",
            fontsize=9,
        )
        ax.set(xlabel="East (m)", ylabel="North (m)")
        ax.set_aspect("equal", adjustable="datalim")
        ax.autoscale_view()
        bar = fig.colorbar(dots, ax=ax, extend="max", shrink=0.8, pad=0.02)
        bar.set_label("Horizontal error, antenna point (m)")
        bar.outline.set_visible(False)
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncols=3, fontsize=7.5,
                  markerscale=2)  # fmt: skip
        fig.tight_layout()
        save(fig, out, f"fig7_{name.lower()}_{cell}", written)
        plt.close(fig)


def fig_coverage(plt, drives, out, written):
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.8), sharey=True)
    x = np.arange(len(PRIMARY))
    for ax, (name, d) in zip(axes, drives.items(), strict=True):
        ax.axhline(0.95, color=INK2, linewidth=0.8)
        ax.axhline(T1_FLOOR, color=INK2, linewidth=0.8, linestyle=":")
        for xi, cell in zip(x, PRIMARY, strict=True):
            point = d["score"]["cells"][cell]["credibility"]["points"]["imu_point"]
            for dx, variant, filled in (
                (-0.12, "plus_truth_sd", True),
                (0.12, "residual_scaled_plus_truth_sd", False),
            ):
                c = COLOR[cell[0]]
                ax.plot(
                    xi + dx, point[variant]["coverage95"], "o", markersize=6, color=c,
                    markerfacecolor=c if filled else SURFACE, markeredgewidth=1.5,
                )  # fmt: skip
        ax.set_xticks(x, PRIMARY)
        ax.set(title=name, ylim=(0, 1))
        ax.text(len(PRIMARY) - 0.5, 0.955, "nominal 0.95", fontsize=7, color=INK2, ha="right")
        ax.text(len(PRIMARY) - 0.5, T1_FLOOR + 0.005, "T1 floor 0.85", fontsize=7,
                color=INK2, ha="right")  # fmt: skip
    axes[0].set_ylabel("95% coverage, IMU point")
    handles = [
        plt.Line2D([], [], marker="o", linestyle="", color=INK2, label="raw covariance"),
        plt.Line2D([], [], marker="o", linestyle="", color=INK2, markerfacecolor=SURFACE,
                   markeredgewidth=1.5, label="residual-scaled"),
    ] + [plt.Line2D([], [], color=COLOR[k], label=v) for k, v in FAMILY.items()]  # fmt: skip
    bottom_legend(fig, handles, [h.get_label() for h in handles], ncols=5)
    save(fig, out, "fig5_coverage", written)
    plt.close(fig)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for drive in ("medium", "deep"):
        parser.add_argument(f"--{drive}-root", type=Path, required=True)
        parser.add_argument(f"--{drive}-truth", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.output.exists():
        raise SystemExit(f"Exists, not overwritten: {args.output}")
    args.output.mkdir(parents=True)
    os.environ.setdefault("MPLCONFIGDIR", tempfile.mkdtemp(prefix="mpl-"))
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    style(plt)
    drives = {
        "Medium": load_drive(args.medium_root, args.medium_truth, cred.CANYONS_S),
        "Deep": load_drive(args.deep_root, args.deep_truth, ()),
    }
    written: list[str] = []
    fig_cdf(plt, drives, args.output, written)
    fig_contrasts(plt, drives, args.output, written)
    for name, d in drives.items():
        fig_timeseries(plt, name, d, args.output, written)
    fig_concentration(plt, drives, args.output, written)
    fig_coverage(plt, drives, args.output, written)
    for name, d in drives.items():
        fig_trajectories(plt, name, d, args.output, written)
        fig_cell_maps(plt, name, d, args.output, written)
    try:
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        revision = "unavailable"
    manifest = {
        "code_revision": revision,
        "inputs": {
            name: {
                "root": str(getattr(args, f"{name.lower()}_root")),
                "score_sha256": sha(getattr(args, f"{name.lower()}_root") / "scores/score.json"),
                "truth_sha256": sha(getattr(args, f"{name.lower()}_truth")),
                "epochs": len(drives[name]["runs"]["G-L2"]["times"]),
            }
            for name in drives
        },
        "figures": written,
    }
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print(f"Wrote {len(written)} files to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
