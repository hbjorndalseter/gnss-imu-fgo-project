"""Bounded square-root covariance recovery for short, full-rank batch graphs.

No damping, pseudoinverse, factor changes or sensor-noise floors are applied.
This is numerical local covariance, not a calibration/observability certificate.
"""

import gtsam
import numpy as np
from scipy.linalg import solve_triangular


def qr_covariance(jacobian):
    a = np.asarray(jacobian, dtype=float)
    if a.ndim != 2 or not 0 < a.shape[1] <= 256 or not a.shape[1] <= a.shape[0] <= 8192:
        raise ValueError("Dense QR requires a bounded overdetermined short graph (<=256 columns)")
    if not np.all(np.isfinite(a)):
        raise ValueError("Nonfinite whitened Jacobian")
    singular = np.linalg.svd(a, compute_uv=False)
    tolerance = np.finfo(float).eps * max(a.shape) * singular[0]
    rank = int(np.count_nonzero(singular > tolerance))
    if rank != a.shape[1]:
        raise ValueError(f"Rank-deficient whitened Jacobian: rank {rank}/{a.shape[1]}")
    _, r = np.linalg.qr(a, mode="reduced")
    inverse = solve_triangular(r, np.eye(r.shape[0]))
    inverse_residual = float(np.linalg.norm(r @ inverse - np.eye(r.shape[0]), ord=np.inf))
    if not np.isfinite(inverse_residual) or inverse_residual > 1e-8:
        raise ValueError("Unreliable triangular inverse in dense QR covariance")
    covariance = inverse @ inverse.T
    if not np.all(np.isfinite(covariance)) or np.linalg.eigvalsh(covariance)[0] <= 0:
        raise ValueError("Nonpositive or nonfinite dense QR covariance")
    return covariance, {
        "method": "dense_qr_after_gtsam_indeterminate",
        "rows": a.shape[0],
        "columns": a.shape[1],
        "numerical_rank": rank,
        "rank_tolerance": float(tolerance),
        "singular_max": float(singular[0]),
        "singular_min": float(singular[-1]),
        "condition_number": float(singular[0] / singular[-1]),
        "triangular_inverse_residual_inf": inverse_residual,
    }


def pose_covariances(graph, values, pose_keys):
    try:
        marginals = gtsam.Marginals(graph, values)
        return [marginals.marginalCovariance(key) for key in pose_keys], {"method": "gtsam"}
    except RuntimeError as error:
        if "Indeterminate linear system" not in str(error):
            raise
        original_error = str(error)
    # Bound allocation before asking GTSAM for a dense Jacobian.
    if values.dim() > 256 or graph.size() > 1024:
        raise ValueError("Dense QR fallback is limited to short graphs")
    linear = graph.linearize(values)
    dimensions = values.dims()
    ordering = gtsam.Ordering()
    starts, column = {}, 0
    for key, dimension in dimensions.items():
        ordering.push_back(key)
        starts[key] = (column, dimension)
        column += dimension
    a, _ = linear.jacobian(ordering)
    if a.shape[1] != column:
        raise ValueError("Jacobian and state dimensions disagree")
    covariance, diagnostics = qr_covariance(a)
    diagnostics["gtsam_error"] = original_error
    blocks = []
    for key in pose_keys:
        start, dimension = starts[key]
        if dimension != 6:
            raise ValueError("Pose marginal must have six tangent dimensions")
        blocks.append(covariance[start : start + dimension, start : start + dimension])
    return blocks, diagnostics
