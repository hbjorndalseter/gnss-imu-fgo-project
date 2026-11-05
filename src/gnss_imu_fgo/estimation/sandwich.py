"""Sandwich (robust, correlation-aware) position covariance of a converged graph (D40, probe A).

The estimate is not changed. At the converged values the graph is linearized exactly as for
the GTSAM marginals: robust rows carry sqrt(w), so the bread is H = AᵀA (Gauss-Newton / IRLS
information) and each GNSS row's score is g_i = A_iᵀ b_i = -psi(z_i) a_i. The covariance is
H⁻¹ M H⁻¹, where M keeps the model information A_fᵀA_f for every "model" row and replaces it,
for the GNSS rows selected by a spec, with Bartlett-weighted score cross-products (Newey & West
1987) within satellite tracks ("track") or over epoch-aggregated scores (Driscoll & Kraay 1998,
"epoch"). With M = AᵀA the result is H⁻¹ exactly (the identity check).

Derivation, assumptions and sources: experiments/stage_c_sandwich/method.md. Truth-free; no
truth is read here. Numerical covariance only: not a calibration certificate.
"""

from dataclasses import dataclass
from itertools import pairwise

import gtsam
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu

MODES = ("model", "track", "epoch")
GNSS_KINDS = ("code", "doppler")
E_MINUS_2 = float(np.exp(-2.0))


@dataclass(frozen=True)
class RowTag:
    """What one graph factor is: kind in ("code", "doppler", "model"), satellite, epoch."""

    kind: str
    satellite: str | None = None
    epoch: int | None = None


@dataclass(frozen=True)
class Spec:
    """One sandwich case. lag=None means the truth-free lag rule."""

    name: str
    code: str
    doppler: str
    lag: int | None = None

    def __post_init__(self):
        if self.code not in MODES or self.doppler not in MODES:
            raise ValueError(f"Unknown sandwich mode in {self}")
        if "epoch" in (self.code, self.doppler) and {self.code, self.doppler} - {"epoch", "model"}:
            raise ValueError("Epoch aggregation cannot be mixed with per-track HAC in one spec")
        if self.lag is not None and (int(self.lag) != self.lag or self.lag < 0):
            raise ValueError("Lag must be a non-negative integer")


def linearized_rows(graph, values, tags):
    """Sparse whitened Jacobian A, right-hand side b, row tags, state columns, factor first rows."""
    if len(tags) != graph.size():
        raise ValueError("One tag per graph factor required")
    columns, start, dims = {}, 0, values.dims()
    state_keys = list(values.keys())  # gtsam KeyVector, insertion order
    for key in state_keys:
        dim = dims[key]
        columns[key] = (start, dim)
        start += dim
    linear = graph.linearize(values)
    rows, cols, data, rhs, row_tags, starts = [], [], [], [], [], []
    row = 0
    for index in range(linear.size()):
        factor = linear.at(index)
        starts.append(row)
        a, b = factor.jacobian()
        offset = 0
        factor_keys = list(factor.keys())
        for key in factor_keys:
            first, dim = columns[key]
            block = a[:, offset : offset + dim]
            r, c = np.nonzero(block)
            rows.extend(row + r)
            cols.extend(first + c)
            data.extend(block[r, c])
            offset += dim
        if offset != a.shape[1]:
            raise ValueError("Linearized factor columns do not match its keys")
        tag = tags[index]
        if tag.kind in GNSS_KINDS and a.shape[0] != 1:
            raise ValueError("GNSS factors must be scalar")
        rhs.extend(b)
        row_tags.extend([tag] * a.shape[0])
        row += a.shape[0]
    jacobian = sparse.csr_matrix((data, (rows, cols)), shape=(row, start))
    return jacobian, np.asarray(rhs, dtype=float), row_tags, columns, starts


def tracks(row_tags, kind):
    """Row indices of `kind` grouped into satellite tracks of consecutive epochs, time-ordered."""
    by_satellite = {}
    for i, tag in enumerate(row_tags):
        if tag.kind == kind:
            by_satellite.setdefault(tag.satellite, []).append((tag.epoch, i))
    out = []
    for items in by_satellite.values():
        items.sort()
        current = [items[0]]
        for previous, item in pairwise(items):
            if item[0] == previous[0]:
                raise ValueError("Duplicate satellite at one epoch")
            if item[0] == previous[0] + 1:
                current.append(item)
            else:
                out.append(np.array([i for _, i in current]))
                current = [item]
        out.append(np.array([i for _, i in current]))
    return out


def pooled_autocorrelation(series, max_lag):
    """Pair-normalized pooled autocorrelation of scalar series at lags 1..max_lag.

    rho(l) = sum x_t x_{t+l} / sqrt(sum x_t^2 * sum x_{t+l}^2), all sums over the pairs that
    exist at lag l in any series; no mean removal (scores, not a stationary signal).
    """
    out = np.full(max_lag, np.nan)
    pairs = np.zeros(max_lag, dtype=int)
    for lag in range(1, max_lag + 1):
        num = left = right = 0.0
        for x in series:
            if len(x) > lag:
                num += float(np.dot(x[:-lag], x[lag:]))
                left += float(np.dot(x[:-lag], x[:-lag]))
                right += float(np.dot(x[lag:], x[lag:]))
                pairs[lag - 1] += len(x) - lag
        if left > 0 and right > 0:
            out[lag - 1] = num / np.sqrt(left * right)
    return out, pairs


def lag_rule(series, *, threshold=E_MINUS_2, max_lag=120):
    """Smallest lag whose pooled pair-normalized autocorrelation is <= threshold (D40)."""
    rho, pairs = pooled_autocorrelation(series, max_lag)
    below = np.flatnonzero(rho <= threshold)
    if below.size == 0:
        raise ValueError(f"Score autocorrelation does not fall to {threshold:.3f} by lag {max_lag}")
    return int(below[0] + 1), rho, pairs


def code_scores(graph, values, tags):
    """psi(z) = w(z) z for each code factor, as {graph index: value} (sign as GTSAM error)."""
    out = {}
    for index, tag in enumerate(tags):
        if tag.kind != "code":
            continue
        factor = graph.at(index)
        model = factor.noiseModel()
        error = np.asarray(factor.unwhitenedError(values), dtype=float)
        if isinstance(model, gtsam.noiseModel.Robust):
            z = float(model.noise().whiten(error)[0])
            out[index] = model.robust().weight(abs(z)) * z
        else:
            out[index] = float(model.whiten(error)[0])
    return out


def _pairs(series, lag):
    left = [x[:-lag] for x in series if len(x) > lag]
    right = [x[lag:] for x in series if len(x) > lag]
    if not left:
        return np.empty(0, dtype=int), np.empty(0, dtype=int)
    return np.concatenate(left), np.concatenate(right)


def _hac_blocks(q, series, lag):
    """sum over series of Bartlett HAC of the projected scores q (rows, poses, 3) -> (poses,3,3)."""
    flat = np.concatenate(series) if series else np.empty(0, dtype=int)
    out = np.einsum("rca,rcb->cab", q[flat], q[flat])
    for l in range(1, lag + 1):
        i, j = _pairs(series, l)
        if i.size == 0:
            break
        cross = np.einsum("rca,rcb->cab", q[i], q[j])
        out += (1.0 - l / (lag + 1.0)) * (cross + np.transpose(cross, (0, 2, 1)))
    return out


def sandwich_position_covariances(graph, values, pose_keys, tags, specs, *, chunk=64):
    """IMU-position covariances (pose-tangent translation block) per spec, plus diagnostics.

    Returns ({name: array (n_poses, 3, 3)}, report). Always includes the identity case
    "model" (M = AᵀA, i.e. H⁻¹), used to check against the GTSAM marginals.
    """
    names = [s.name for s in specs]
    if len(set(names)) != len(names) or "model" in names:
        raise ValueError("Spec names must be unique and not 'model'")
    a, b, row_tags, columns, starts = linearized_rows(graph, values, tags)
    kinds = np.array([t.kind for t in row_tags])
    epochs = np.array([-1 if t.epoch is None else t.epoch for t in row_tags])
    bread = (a.T @ a).tocsc()
    factor = splu(bread, permc_spec="MMD_AT_PLUS_A")

    scores = code_scores(graph, values, tags)
    code_tracks = tracks(row_tags, "code")
    psi_by_row = {starts[i]: v for i, v in scores.items()}
    needs_rule = any(s.lag is None for s in specs)
    try:
        rule_lag, rho, pairs = lag_rule([np.array([psi_by_row[r] for r in t]) for t in code_tracks])
        rule_error = None
    except ValueError as error:
        if needs_rule:
            raise
        rule_lag, rho, pairs, rule_error = None, np.full(0, np.nan), np.zeros(0, int), str(error)
    resolved = [
        Spec(s.name, s.code, s.doppler, rule_lag if s.lag is None else s.lag) for s in specs
    ]
    all_specs = [Spec("model", "model", "model", 0), *resolved]

    series = {"code": code_tracks, "doppler": tracks(row_tags, "doppler")}
    epoch_rows = {}
    for kind in GNSS_KINDS:
        for r in np.flatnonzero(kinds == kind):
            epoch_rows.setdefault((kind, int(epochs[r])), []).append(r)

    n_poses = len(pose_keys)
    out = {s.name: np.zeros((n_poses, 3, 3)) for s in all_specs}
    model_mask = kinds == "model"
    for begin in range(0, n_poses, chunk):
        keys = pose_keys[begin : begin + chunk]
        nc = len(keys)
        rhs = np.zeros((a.shape[1], 3 * nc))
        for c, key in enumerate(keys):
            first, dim = columns[key]
            if dim != 6:
                raise ValueError("Pose keys must be Pose3")
            rhs[first + 3 : first + 6, 3 * c : 3 * c + 3] = np.eye(3)
        x = factor.solve(rhs)
        projected = (a @ x).reshape(a.shape[0], nc, 3)  # rows of A X
        scores_projected = projected * b[:, None, None]  # rows of diag(b) A X = g_iᵀ X
        for spec in all_specs:
            use_model = model_mask.copy()
            for kind, mode in (("code", spec.code), ("doppler", spec.doppler)):
                if mode == "model":
                    use_model |= kinds == kind
            p = projected[use_model]
            block = np.einsum("rca,rcb->cab", p, p)
            if "track" in (spec.code, spec.doppler):
                for kind, mode in (("code", spec.code), ("doppler", spec.doppler)):
                    if mode == "track":
                        block += _hac_blocks(scores_projected, series[kind], spec.lag)
            if "epoch" in (spec.code, spec.doppler):
                selected = [
                    k for k, m in (("code", spec.code), ("doppler", spec.doppler)) if m == "epoch"
                ]
                n_epochs = int(epochs.max()) + 1
                aggregated = np.zeros((n_epochs, nc, 3))
                for (kind, epoch), rows_at in epoch_rows.items():
                    if kind in selected:
                        aggregated[epoch] += scores_projected[rows_at].sum(axis=0)
                block += _hac_blocks(aggregated, [np.arange(n_epochs)], spec.lag)
            out[spec.name][begin : begin + nc] = block
    report = {
        "schema": 1,
        "method": "sandwich H^-1 M H^-1, Gauss-Newton/IRLS bread, Bartlett HAC meat (D40)",
        "rows": {k: int((kinds == k).sum()) for k in ("code", "doppler", "model")},
        "state_dimension": int(a.shape[1]),
        "code_tracks": len(code_tracks),
        "doppler_tracks": len(series["doppler"]),
        "lag_rule": {
            "lag": rule_lag,
            "error": rule_error,
            "threshold": E_MINUS_2,
            "statistic": "pooled pair-normalized autocorrelation of code scores psi = w z",
            "autocorrelation": [None if not np.isfinite(v) else float(v) for v in rho],
            "pairs": pairs.tolist(),
        },
        "specs": [s.__dict__ for s in resolved],
    }
    return out, report
