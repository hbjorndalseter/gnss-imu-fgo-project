"""Adaptive per-satellite code variances from residual history (Stage C step 4, D39).

Pure functions implementing experiments/stage_c_adaptive/README.md section 2. For each
admitted satellite s and epoch t, from the latest pass's post-fit code residuals r and the
fixed prior variance v0 (the pass-0 goGPS map):

    z = r / sqrt(v0)                         always relative to the prior, never compounded
    m_raw = (median|z_window| / 0.6745)^2    robust scale of the window
    m = m_raw / G, clipped to M_BOUNDS       G = geometric mean of m_raw over the pass's
                                             long-track codes (amendment 8: relative only)
    rho = rho_hat + (1 + 4 rho_hat) / N      Marriott & Pope (1954), unknown mean
    f = (1 + rho) / (1 - rho)                AR(1) inflation, rho in RHO_BOUNDS, f in F_BOUNDS

over a W-sample window inside the satellite's track (maximal run of consecutive graph
epochs at which it is admitted). Codes on tracks shorter than MIN_TRACK get the pooled
short-track m (robust scale of all short-track z in the pass, normalized by G) and the
median f of the long-track codes (amendment 9). Truth-free: only residuals and prior
variances are read. No file I/O. Synthetic tests check the arithmetic, not physical
calibration.
"""

from __future__ import annotations

import math

import numpy as np

MAD_CONSISTENCY = 0.6745
M_BOUNDS = (0.5, 100.0)
F_BOUNDS = (1.0, 30.0)
RHO_BOUNDS = (0.0, 0.99)
MIN_TRACK = 10  # tracks shorter than this fall back to m = f = 1
MIN_WINDOW = 31
ACF_MIN_TRACK = 60
ACF_MAX_LAG = 40
MODES = ("m", "f", "mf")
PERCENTILES = (5, 25, 50, 75, 95)


def reliability_factor(z):
    """Raw m = (median|z| / 0.6745)^2 (not normalized, not clipped; may be non-finite)."""
    z = np.asarray(z, dtype=float)
    return (float(np.median(np.abs(z))) / MAD_CONSISTENCY) ** 2


def geometric_mean(values):
    values = np.asarray(values, dtype=float)
    return float(np.exp(np.mean(np.log(values))))


def correlation_factor(z):
    """f from the bias-corrected lag-1 autocorrelation of the mean-removed window.

    Returns (f, detail) with detail keys rho_hat, rho and flag (None, 'zero_variance' or
    'nonfinite'). Zero variance or a non-finite result gives f = 1.
    """
    x = np.asarray(z, dtype=float)
    x = x - x.mean()
    n = len(x)
    denominator = float(np.sum(x * x))
    if denominator == 0.0:
        return 1.0, {"rho_hat": None, "rho": None, "flag": "zero_variance"}
    rho_hat = float(np.sum(x[:-1] * x[1:])) / denominator
    rho = float(np.clip(rho_hat + (1.0 + 4.0 * rho_hat) / n, *RHO_BOUNDS))
    f = (1.0 + rho) / (1.0 - rho)
    if not (math.isfinite(rho_hat) and math.isfinite(f)):
        return 1.0, {"rho_hat": None, "rho": None, "flag": "nonfinite"}
    return float(np.clip(f, *F_BOUNDS)), {"rho_hat": rho_hat, "rho": rho, "flag": None}


def window_slice(length, index, window):
    """W samples centred on index, shifted to stay inside [0, length); whole track if
    length < W."""
    if length < window:
        return slice(0, length)
    start = min(max(index - window // 2, 0), length - window)
    return slice(start, start + window)


def window_rule(l_e):
    """W = max(31, 2 * L_e rounded up to the next odd number)."""
    doubled = 2 * int(l_e)
    return max(MIN_WINDOW, doubled if doubled % 2 else doubled + 1)


def _validated(graph, prior_maps):
    """Per-epoch residual maps after checking admission against the prior run."""
    epochs = graph["epochs"]
    if len(prior_maps) != len(epochs):
        raise ValueError(
            f"Prior has {len(prior_maps)} epochs, the run has {len(epochs)}; same graph required"
        )
    rows = []
    for t, (epoch, prior) in enumerate(zip(epochs, prior_maps, strict=True)):
        admitted = epoch["admitted_satellites"]
        residuals = epoch["code_residuals_m"]
        if len(set(admitted)) != len(admitted):
            raise ValueError(f"Duplicate admitted satellite at epoch {t}")
        if set(residuals) != set(admitted):
            raise ValueError(f"Residual set differs from admission at epoch {t}")
        if set(prior) != set(admitted):
            raise ValueError(
                f"Satellite admission differs from the prior run at epoch {t}: "
                f"only prior {sorted(set(prior) - set(admitted))}, "
                f"only this run {sorted(set(admitted) - set(prior))}"
            )
        for s in admitted:
            r, v = residuals[s], prior[s]
            if not (isinstance(r, (int, float)) and math.isfinite(r)):
                raise ValueError(f"Residual must be finite: {s} at epoch {t}")
            if not (isinstance(v, (int, float)) and math.isfinite(v) and v > 0):
                raise ValueError(f"Prior variance must be finite and positive: {s} at epoch {t}")
        rows.append({s: residuals[s] / math.sqrt(prior[s]) for s in admitted})
    return rows


def satellite_tracks(graph):
    """satellite -> list of tracks (lists of consecutive epoch indices where admitted)."""
    tracks = {}
    last = {}
    for t, epoch in enumerate(graph["epochs"]):
        for s in epoch["admitted_satellites"]:
            if last.get(s) == t - 1:
                tracks[s][-1].append(t)
            else:
                tracks.setdefault(s, []).append([t])
            last[s] = t
    return tracks


def window_from_residuals(graph, prior_maps):
    """(W, L_e) from the median autocorrelation of mean-removed z over tracks >= 60."""
    z = _validated(graph, prior_maps)
    curves = []
    for s, runs in satellite_tracks(graph).items():
        for run in runs:
            if len(run) < ACF_MIN_TRACK:
                continue
            x = np.array([z[t][s] for t in run])
            x = x - x.mean()
            denominator = float(x @ x)
            if denominator == 0.0:
                continue
            curves.append(
                [float(x[: len(x) - k] @ x[k:]) / denominator for k in range(ACF_MAX_LAG + 1)]
            )
    if not curves:
        raise ValueError(f"No track of at least {ACF_MIN_TRACK} epochs for the window rule")
    median = np.median(np.array(curves), axis=0)
    below = np.flatnonzero(median < 1.0 / math.e)
    if below.size == 0:
        raise ValueError(
            f"Median autocorrelation stays above 1/e up to lag {ACF_MAX_LAG}; "
            "window rule undefined (user decision needed)"
        )
    l_e = int(below[0])
    return window_rule(l_e), l_e


def variance_maps(graph, prior_maps, *, mode, window, l_e=None):
    """Per-epoch maps satellite -> v0 * factor, and a report (section 2 and 4).

    graph: the previous pass's graph.json (epochs with code_residuals_m and
    admitted_satellites); any variances it holds are ignored. prior_maps: the pass-0
    code_variances_m2. mode: 'm', 'f' or 'mf'. window: odd integer >= 3. l_e: recorded only.
    """
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    if not isinstance(window, int) or isinstance(window, bool) or window < 3 or window % 2 == 0:
        raise ValueError("window must be an odd integer >= 3")
    z = _validated(graph, prior_maps)
    fallbacks = {"short_track": 0, "zero_variance": 0, "nonfinite": 0}

    # First sweep: raw factors per code on long tracks; short-track codes collected.
    raw = {}  # (s, t) -> (m_raw, f) for long-track codes; None marks a non-finite fallback
    short = []
    for s, runs in satellite_tracks(graph).items():
        for run in runs:
            if len(run) < MIN_TRACK:
                short += [(s, t) for t in run]
                continue
            series = np.array([z[t][s] for t in run])
            for i, t in enumerate(run):
                w = series[window_slice(len(run), i, window)]
                m_raw = reliability_factor(w)
                f, detail = correlation_factor(w)
                if not (math.isfinite(m_raw) and m_raw > 0) or detail["flag"] == "nonfinite":
                    raw[(s, t)] = None
                    fallbacks["nonfinite"] += 1
                    continue
                if detail["flag"] == "zero_variance":
                    fallbacks["zero_variance"] += 1
                raw[(s, t)] = (m_raw, f)
    usable = [v for v in raw.values() if v is not None]
    if not usable:
        raise ValueError("No long track with usable residual history; m cannot be normalized")
    normalizer = geometric_mean([m for m, _ in usable])
    median_f = float(np.median([f for _, f in usable]))
    pooled_raw = None
    m_short = f_short = None
    if short:
        pooled_raw = reliability_factor([z[t][s] for s, t in short])
        m_short = float(np.clip(pooled_raw / normalizer, *M_BOUNDS))
        f_short = median_f
        fallbacks["short_track"] = len(short)

    # Second sweep: apply mode, prior and bounds.
    factors = {}
    for key, value in raw.items():
        factors[key] = (
            (1.0, 1.0)
            if value is None
            else (
                float(np.clip(value[0] / normalizer, *M_BOUNDS)),
                value[1],
            )
        )
    for key in short:
        factors[key] = (m_short, f_short)
    maps = []
    applied_m, applied_f, sigmas = [], [], []
    for t, epoch in enumerate(graph["epochs"]):
        row = {}
        for s in epoch["admitted_satellites"]:
            m, f = factors[(s, t)]
            if mode == "m":
                f = 1.0
            elif mode == "f":
                m = 1.0
            variance = prior_maps[t][s] * m * f
            if not (math.isfinite(variance) and variance > 0):
                raise ValueError(f"Non-finite or non-positive variance: {s} at epoch {t}")
            row[s] = variance
            applied_m.append(m)
            applied_f.append(f)
            sigmas.append(math.sqrt(variance))
        maps.append(row)
    m_arr, f_arr = np.array(applied_m), np.array(applied_f)
    observations = len(applied_m)

    def pct(a):
        return np.percentile(a, PERCENTILES).tolist() if a.size else [None] * 5

    def share(mask):
        return float(np.mean(mask)) if observations else None

    report = {
        "method": "D39 adaptive reliability (experiments/stage_c_adaptive/README.md)",
        "mode": mode,
        "window": window,
        "l_e": l_e,
        "observations": observations,
        "m_normalizer": normalizer,
        "short_track": {
            "codes": len(short),
            "pooled_raw_m": pooled_raw,
            "m": m_short,
            "f": f_short,
        },
        "fallbacks": fallbacks,
        "m_percentiles": pct(m_arr),
        "f_percentiles": pct(f_arr),
        "sigma_m_percentiles": pct(np.array(sigmas)),
        "share_at_bounds": {
            "m_lower": share(m_arr <= M_BOUNDS[0]),
            "m_upper": share(m_arr >= M_BOUNDS[1]),
            "f_lower": share(f_arr <= F_BOUNDS[0]),
            "f_upper": share(f_arr >= F_BOUNDS[1]),
        },
        "percentiles": list(PERCENTILES),
    }
    return maps, report
