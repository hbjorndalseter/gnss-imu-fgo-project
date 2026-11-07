"""Variance-component estimation (VCE) of pseudorange variances on a linearized graph.

Stage 1 of the two-stage offline design (D42): linearize the converged preliminary
quadratic-loss solve once, estimate one code variance per satellite component, and return
a fixed per-epoch variance map for the final L2/Cauchy solves. No truth is read here.

Model (Teunissen & Amiri-Simkooei 2008, J Geod 82:65-82, Eqs. 1-2): Q_y = Q_0 + sum_k θ_k Q_k,
with Q_0 the fixed IMU/Doppler/prior covariance and Q_k = diag(1 on the code rows of group k).
Groups are disjoint, so the minimum-variance LS-VCE (= BIQUE = REML under normality, §7) is
the fixed point of Förstner's iteration θ_k <- e_kᵀ e_k / r_k with r_k the group redundancy
(Kusche 2003, J Geod 76:641-652, Eqs. 22-24). In whitened form: θ_k <- θ_k Σ_k z_i² / Σ_k r_i,
z the whitened residual and r_i = 1 - h_i the redundancy number of row i. Within the fixed
linearization each iteration is a linear weighted least-squares re-solve (no graph re-solve).
Precision: Cov(θ̂) = N⁻¹ with N_kl = ½ tr(Q_k W P⊥ Q_l W P⊥) (Eq. 42), i.e. for disjoint
groups N_kl = Σ_{i∈k, j∈l} R_ij² / (2 θ_k θ_l), R = I - Ā(ĀᵀĀ)⁻¹Āᵀ.

Derivation, assumptions and limits: experiments/vce_feasibility/derivation.md.
"""

from dataclasses import dataclass, field

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu

from gnss_imu_fgo.estimation.sandwich import linearized_rows, tracks


@dataclass(frozen=True)
class VceSpec:
    """Declared VCE design. All numerical choices are explicit; none has a default value.

    block_epochs: split each satellite track into blocks of at most this many epochs
        (None = one component per track). min_redundancy: components whose redundancy at the
        start weights is below it are pooled per constellation. floor/ceiling: bounds on θ (m²).
    """

    block_epochs: int | None
    min_redundancy: float
    floor_m2: float
    ceiling_m2: float
    max_iterations: int
    tolerance: float  # max |Δ log θ| at convergence
    precision: bool = True  # exact N (component covariance) at convergence
    scoring_switch: float | None = 1e-2  # Förstner steps until max |Δ log θ| < this, then
    # Fisher scoring (Δ log θ = Ñ⁻¹ (Σz² - Σr)/2); same fixed point, fewer iterations.
    chunk: int = 512
    notes: dict = field(default_factory=dict)
    # D51 repair: a scoring step larger than the previous scoring step of the pass is replaced
    # by a Förstner step and the pass continues with Förstner steps. (The first scoring step is
    # not compared with the last Förstner step: scoring legitimately takes a larger first step.) False reproduces the solver frozen in D49
    # (used only by the solver check). Not a spec-file key: the frozen specs are unchanged.
    safeguard: bool = True

    def __post_init__(self):
        if self.block_epochs is not None and (
            int(self.block_epochs) != self.block_epochs or self.block_epochs < 2
        ):
            raise ValueError("block_epochs must be None or an integer >= 2")
        if not (np.isfinite(self.min_redundancy) and self.min_redundancy > 0):
            raise ValueError("min_redundancy must be positive")
        if not (0 < self.floor_m2 < self.ceiling_m2 and np.isfinite(self.ceiling_m2)):
            raise ValueError("Need 0 < floor_m2 < ceiling_m2 < inf")
        if int(self.max_iterations) != self.max_iterations or self.max_iterations < 1:
            raise ValueError("max_iterations must be a positive integer")
        if not (np.isfinite(self.tolerance) and self.tolerance > 0):
            raise ValueError("tolerance must be positive")
        if self.scoring_switch is not None and not self.scoring_switch > self.tolerance:
            raise ValueError("scoring_switch must exceed tolerance (or be None)")


def constellation(satellite):
    return satellite[0]


def initial_groups(row_tags, block_epochs):
    """{name: row indices} for code rows: satellite tracks, optionally split into blocks.

    A trailing block shorter than half the block length joins the previous block.
    """
    groups = {}
    for track in tracks(row_tags, "code"):
        sat = row_tags[track[0]].satellite
        pieces = [track]
        if block_epochs is not None and len(track) > block_epochs:
            pieces = [track[i : i + block_epochs] for i in range(0, len(track), block_epochs)]
            if len(pieces) > 1 and len(pieces[-1]) < block_epochs / 2:
                tail = pieces.pop()
                pieces[-1] = np.concatenate([pieces[-1], tail])
        for piece in pieces:
            groups[f"{sat}@{row_tags[piece[0]].epoch}-{row_tags[piece[-1]].epoch}"] = piece
    return groups


class _Linear:
    """Whitened linear system with rescalable code rows (fixed rows keep their weights)."""

    def __init__(self, a, b, code_rows, sigma0_m2, row_epochs, chunk):
        self.a0 = sparse.csr_matrix(a)
        self.b0 = np.asarray(b, dtype=float)
        self.code = np.asarray(code_rows, dtype=int)
        self.sigma0 = np.sqrt(np.asarray(sigma0_m2, dtype=float))
        self.row_epochs = np.asarray(row_epochs)
        self.chunk = chunk
        if self.code.size != self.sigma0.size or not np.all(np.isfinite(self.sigma0)):
            raise ValueError("One finite start variance per code row required")

    def system(self, variances_m2):
        scale = np.ones(self.a0.shape[0])
        scale[self.code] = self.sigma0 / np.sqrt(variances_m2)
        d = sparse.diags(scale)
        return (d @ self.a0).tocsr(), scale * self.b0

    def solve(self, variances_m2, scalar_rows):
        """Linear re-solve; returns whitened residuals, redundancy numbers of scalar_rows, LU."""
        a, b = self.system(variances_m2)
        h = (a.T @ a).tocsc()
        lu = splu(h, permc_spec="MMD_AT_PLUS_A")
        delta = lu.solve(a.T @ b)
        residual = a @ delta - b
        leverage = self._leverages(a, lu, scalar_rows)
        return residual, 1.0 - leverage, a, lu

    def _leverages(self, a, lu, rows):
        """h_i = ā_iᵀ H⁻¹ ā_i from per-epoch blocks of H⁻¹ (selected inverse by unit solves)."""
        rows = np.asarray(rows, dtype=int)
        cols_by_epoch = {}
        row_cols = []
        for i in rows:
            cols = a.indices[a.indptr[i] : a.indptr[i + 1]]
            row_cols.append(cols)
            cols_by_epoch.setdefault(int(self.row_epochs[i]), set()).update(cols.tolist())
        union = {e: np.array(sorted(c)) for e, c in cols_by_epoch.items()}
        owner = {}
        for e, cols in union.items():
            for c in cols:
                if c in owner:
                    raise ValueError("A state column is shared by two epochs' scalar rows")
                owner[c] = e
        blocks = {e: np.zeros((len(c), len(c))) for e, c in union.items()}
        position = {e: {c: k for k, c in enumerate(cols)} for e, cols in union.items()}
        needed = np.array(sorted(owner))
        n = a.shape[1]
        for start in range(0, needed.size, self.chunk):
            cols = needed[start : start + self.chunk]
            rhs = np.zeros((n, cols.size))
            rhs[cols, np.arange(cols.size)] = 1.0
            x = lu.solve(rhs)
            for k, c in enumerate(cols):
                e = owner[c]
                blocks[e][:, position[e][c]] = x[union[e], k]
        out = np.empty(rows.size)
        for k, (i, cols) in enumerate(zip(rows, row_cols, strict=True)):
            e = int(self.row_epochs[i])
            local = [position[e][c] for c in cols]
            values = a.data[a.indptr[i] : a.indptr[i + 1]]
            out[k] = float(values @ blocks[e][np.ix_(local, local)] @ values)
        return out


def _precision(a, lu, code_rows, labels, chunk):
    """Ñ_kl = ½ Σ_{i∈k, j∈l} R_ij² over code rows (θ-free form; Cov(log θ̂) ≈ Ñ⁻¹)."""
    p = int(labels.max()) + 1
    ac = a[code_rows]
    indicator = sparse.csr_matrix(
        (np.ones(code_rows.size), (np.arange(code_rows.size), labels)), shape=(code_rows.size, p)
    )
    n_tilde = np.zeros((p, p))
    for start in range(0, code_rows.size, chunk):
        sl = slice(start, min(start + chunk, code_rows.size))
        x = lu.solve(ac[sl].T.toarray())
        r = -(ac @ x)  # columns of R restricted to code rows: R = I - Ā H⁻¹ Āᵀ
        r[np.arange(sl.start, sl.stop), np.arange(sl.stop - sl.start)] += 1.0
        n_tilde += 0.5 * (indicator.T @ (r**2) @ indicator[sl].toarray())
    return 0.5 * (n_tilde + n_tilde.T)


MAX_POOL_PASSES = 50  # re-pooling passes; each pass merges >= 1 component, so it terminates


def _pool(names, labels, redundancy_by_row, threshold):
    """Merge components whose redundancy is below threshold: satellite components into their
    constellation pool, then constellation pools into one all-GNSS pool. Returns new
    (names, labels, merged) where merged lists the names that were absorbed."""
    p = len(names)
    red = np.bincount(labels, weights=redundancy_by_row, minlength=p)
    target = {}
    for k, name in enumerate(names):
        if red[k] < threshold and name != "pool:all":
            target[k] = "pool:all" if name.startswith("pool:") else f"pool:{constellation(name)}"
    # Second level: a constellation pool (existing or new) still weak joins pool:all.
    grouped = {}
    for k, name in enumerate(names):
        grouped.setdefault(target.get(k, name), []).append(k)
    for name, members in grouped.items():
        if name.startswith("pool:") and name != "pool:all" and red[members].sum() < threshold:
            for k in members:
                target[k] = "pool:all"
    new_names = list(dict.fromkeys(target.get(k, nm) for k, nm in enumerate(names)))
    index = {nm: j for j, nm in enumerate(new_names)}
    mapping = np.array([index[target.get(k, nm)] for k, nm in enumerate(names)])
    merged = [names[k] for k in sorted(target) if target[k] != names[k]]
    return new_names, mapping[labels], merged


def _merge_confounded(names, labels, weak, n_tilde):
    """Merge the weakest component with the one it is most coupled to in Ñ (normalized
    Ñ_kl / sqrt(Ñ_kk Ñ_ll)): the variance combination the data actually identify."""
    d = np.sqrt(np.diag(n_tilde))
    coupling = np.abs(n_tilde) / np.outer(d, d)
    np.fill_diagonal(coupling, -np.inf)
    k = weak[0]
    partner = int(np.argmax(coupling[k]))
    merged_name = f"{names[partner]}+{names[k]}"
    keep = [j for j in range(len(names)) if j not in (k, partner)]
    new_names = [names[j] for j in keep] + [merged_name]
    mapping = np.empty(len(names), dtype=int)
    for new, j in enumerate(keep):
        mapping[j] = new
    mapping[k] = mapping[partner] = len(keep)
    return new_names, mapping[labels], [names[k], names[partner]], float(coupling[k, partner])


def start_value(theta_start: dict, name: str) -> float | None:
    """Report-only start variance of a component; None for a component formed by a merge.

    A confounded-partner merge (D51) creates a component name that had no start value. The
    report wrote NaN there, which a strict JSON writer refuses (found on a truth-free HK-Deep
    smoke, D56); the estimate itself never uses this value.
    """
    return float(theta_start[name]) if name in theta_start else None


def estimate(a, b, row_tags, code_rows, sigma0_m2, spec, *, start_m2=None):
    """Iterate VCE on one fixed linearization. Returns (per-code-row variances, report).

    a, b: whitened Jacobian and right-hand side at the linearization point (as GTSAM);
    code_rows: indices of scalar code rows; sigma0_m2: their whitening variances;
    start_m2: optional {component name: starting θ} (default: geometric mean of sigma0).

    Estimability is enforced at the start weights and again at convergence: components whose
    redundancy Σ r_i falls below spec.min_redundancy are pooled and the iteration continues
    (redundancy depends on the weights, so a component can lose it while others change).
    """
    code_rows = np.asarray(code_rows, dtype=int)
    sigma0_m2 = np.asarray(sigma0_m2, dtype=float)
    position = {int(r): k for k, r in enumerate(code_rows)}
    row_epochs = [-1 if t.epoch is None else t.epoch for t in row_tags]
    scalar_rows = np.array(
        [i for i, t in enumerate(row_tags) if t.kind in ("code", "doppler")], dtype=int
    )
    code_pos = np.searchsorted(scalar_rows, code_rows)
    linear = _Linear(a, b, code_rows, sigma0_m2, row_epochs, spec.chunk)
    raw = initial_groups(row_tags, spec.block_epochs)
    if set(position) != {int(r) for g in raw.values() for r in g}:
        raise ValueError("Code rows and grouped code rows differ")
    names = list(raw)
    labels = np.empty(code_rows.size, dtype=int)
    for k, name in enumerate(names):
        labels[[position[int(r)] for r in raw[name]]] = k
    initial_count = len(names)

    def geometric(values, lab, p):
        return np.exp(np.bincount(lab, np.log(values), p) / np.bincount(lab, None, p))

    _, red0, _, _ = linear.solve(sigma0_m2, scalar_rows)
    names, labels, merged_start = _pool(names, labels, red0[code_pos], spec.min_redundancy)
    p = len(names)
    if start_m2 is None:
        theta = geometric(sigma0_m2, labels, p)
    else:
        theta = np.asarray([start_m2[nm] for nm in names], dtype=float)
    theta = np.clip(theta, spec.floor_m2, spec.ceiling_m2)
    theta_start = dict(zip(names, theta, strict=True))
    history, steps, passes, merged_later, confounded = [], [], [], [], []
    converged = False
    for _pass in range(MAX_POOL_PASSES):
        p = len(names)
        scoring, converged, weak_now, blocked = False, False, False, False
        previous_scoring = np.inf
        for _iteration in range(spec.max_iterations):
            residual, red_code, a_k, lu = linear.solve(theta[labels], code_rows)
            sum_z2 = np.bincount(labels, residual[code_rows] ** 2, p)
            sum_r = np.bincount(labels, red_code, p)
            if np.any(sum_r <= 0):
                raise ValueError("Nonpositive component redundancy: not estimable")
            if np.any(sum_r < spec.min_redundancy):
                weak_now = True  # estimability is required at every iterate: pool now
                break
            kind = "forstner"
            if scoring and not blocked:
                n_tilde = _precision(a_k, lu, code_rows, labels, spec.chunk)
                log_step = np.clip(np.linalg.solve(n_tilde, 0.5 * (sum_z2 - sum_r)), -1.0, 1.0)
                new = np.clip(theta * np.exp(log_step), spec.floor_m2, spec.ceiling_m2)
                kind = "scoring"
                proposed = float(np.max(np.abs(np.log(new / theta))))
                if spec.safeguard and proposed > previous_scoring:
                    blocked, kind = True, "forstner_after_rejected_scoring"  # D51
                previous_scoring = proposed
            if kind != "scoring":
                new = np.clip(theta * sum_z2 / sum_r, spec.floor_m2, spec.ceiling_m2)
            step = float(np.max(np.abs(np.log(new / theta))))
            history.append(step)
            steps.append(kind)
            theta = new
            if step < spec.tolerance:
                converged = True
                break
            if spec.scoring_switch is not None and step < spec.scoring_switch:
                scoring = True
        _, red_code, a_k, lu = linear.solve(theta[labels], code_rows)
        old_names, old_labels = names, labels
        names, labels, merged = _pool(names, labels, red_code, spec.min_redundancy)
        record = {
            "components": len(old_names),
            "converged": converged,
            "stopped_on_weak_component": weak_now,
            "merged": merged,
        }
        if not merged:
            red = np.bincount(labels, red_code, len(names))
            weak = [int(k) for k in np.argsort(red) if red[k] < spec.min_redundancy]
            if weak:  # only pool:all can remain weak: merge with its confounded partner
                n_tilde = _precision(a_k, lu, code_rows, labels, spec.chunk)
                names, labels, merged, coupling = _merge_confounded(names, labels, weak, n_tilde)
                record.update(merged=merged, rule="confounded_partner", coupling=coupling)
        passes.append(record)
        if not merged:
            break
        if record.get("rule") == "confounded_partner":
            confounded.append({"members": merged, "coupling": record["coupling"]})
        else:
            merged_later += merged
        # Merged components restart at the geometric mean of their members' current θ.
        row_theta = theta[old_labels]
        theta = np.clip(geometric(row_theta, labels, len(names)), spec.floor_m2, spec.ceiling_m2)
    else:
        converged = False  # still merging after the bounded number of passes
    p = len(names)
    # Final state at the converged θ (residuals, redundancy, diagnostics).
    residual, redundancy, a_k, lu = linear.solve(theta[labels], scalar_rows)
    kinds = np.array([t.kind for t in row_tags])
    z2_all = residual**2
    total_red = a_k.shape[0] - a_k.shape[1]
    red_by_row = np.zeros(a_k.shape[0])
    red_by_row[scalar_rows] = redundancy
    kind_ratio = {}
    for kind in ("code", "doppler"):
        mask = kinds == kind
        if mask.any():
            kind_ratio[kind] = {
                "rows": int(mask.sum()),
                "redundancy": float(red_by_row[mask].sum()),
                "variance_factor": float(z2_all[mask].sum() / red_by_row[mask].sum()),
            }
    model_mask = kinds == "model"
    model_red = total_red - float(redundancy.sum())
    kind_ratio["model"] = {
        "rows": int(model_mask.sum()),
        "redundancy": model_red,
        "variance_factor": float(z2_all[model_mask].sum() / model_red) if model_red > 0 else None,
    }
    sum_r = np.bincount(labels, redundancy[code_pos], p)
    counts = np.bincount(labels, None, p)
    pooled = sorted(nm for nm in names if nm.startswith("pool:"))
    report = {
        "schema": 2,
        "method": "iterated Förstner/REML fixed point of minimum-variance LS-VCE, disjoint groups",
        "solver": "safeguarded scoring (D51)" if spec.safeguard else "frozen D49 solver",
        "spec": {k: v for k, v in spec.__dict__.items()},
        "iterations": len(history),
        "converged": converged,
        "max_log_step_history": history,
        "step_types": steps,
        "pool_passes": passes,
        "components": p,
        "initial_groups": initial_count,
        "pooled_components": pooled,
        "pooled_initial_groups": len(merged_start) + len(merged_later),
        "pooled_at_start": merged_start,
        "pooled_after_convergence": merged_later,
        "confounded_merges": confounded,
        "pooled_code_rows": int(sum(counts[k] for k, nm in enumerate(names) if nm in pooled)),
        "code_rows": int(code_rows.size),
        "floor_occupancy": int(np.sum(theta <= spec.floor_m2 * (1 + 1e-12))),
        "ceiling_occupancy": int(np.sum(theta >= spec.ceiling_m2 * (1 - 1e-12))),
        "total_redundancy": float(total_red),
        "variance_factors_by_kind": kind_ratio,
        "theta_percentiles_m2_5_50_95": np.percentile(theta, [5, 50, 95]).tolist(),
        "row_sigma_percentiles_m_5_50_95": np.percentile(
            np.sqrt(theta[labels]), [5, 50, 95]
        ).tolist(),
        "table": [
            {
                "name": names[k],
                "rows": int(counts[k]),
                "redundancy": float(sum_r[k]),
                "theta_start_m2": start_value(theta_start, names[k]),
                "theta_m2": float(theta[k]),
            }
            for k in range(p)
        ],
    }
    if spec.precision:
        n_tilde = _precision(a_k, lu, code_rows, labels, spec.chunk)
        eig = np.linalg.eigvalsh(n_tilde)
        report["precision"] = {"min_eigenvalue": float(eig[0]), "max_eigenvalue": float(eig[-1])}
        if eig[0] > 0:
            cov = np.linalg.inv(n_tilde)  # covariance of log θ̂ (delta method, normal errors)
            sd = np.sqrt(np.diag(cov))
            corr = cov / np.outer(sd, sd)
            np.fill_diagonal(corr, 0.0)
            report["precision"].update(
                condition_number=float(eig[-1] / eig[0]),
                max_abs_correlation=float(np.max(np.abs(corr))) if p > 1 else 0.0,
                relative_sd_percentiles_5_50_95=np.percentile(sd, [5, 50, 95]).tolist(),
            )
            for k in range(p):
                report["table"][k]["relative_sd"] = float(sd[k])
        else:
            report["precision"]["error"] = "Singular component normal matrix: not estimable"
    return theta[labels], report


def linearization_fingerprint(a, b, code_rows, sigma0_m2):
    """SHA-256 of the linearized system VCE works on (A, b, code rows, start variances).

    Two VCE estimates with the same fingerprint used the identical stage-1 linearization,
    so a second spec (e.g. the r = 10 sensitivity, D48) did not re-solve the graph.
    """
    import hashlib

    a = sparse.csr_matrix(a, dtype=float, copy=True)
    a.sum_duplicates()
    a.sort_indices()
    digest = hashlib.sha256()
    digest.update(np.asarray(a.shape, dtype=np.int64).tobytes())
    for array, dtype in (
        (a.indptr, np.int64),
        (a.indices, np.int64),
        (a.data, np.float64),
        (b, np.float64),
        (code_rows, np.int64),
        (sigma0_m2, np.float64),
    ):
        digest.update(np.ascontiguousarray(array, dtype=dtype).tobytes())
    return digest.hexdigest()


def _linearize(graph, values, tags):
    """Linearized rows plus the scalar code rows and their (unwhitened) start variances."""
    import gtsam

    a, b, row_tags, _columns, starts = linearized_rows(graph, values, tags)
    code_rows, sigma0 = [], []
    for index, tag in enumerate(tags):
        if tag.kind != "code":
            continue
        model = graph.at(index).noiseModel()
        if isinstance(model, gtsam.noiseModel.Robust):
            raise TypeError("VCE requires the quadratic-loss preliminary solve (D42)")
        code_rows.append(starts[index])
        sigma0.append(float(model.sigmas()[0]) ** 2)
    return a, b, row_tags, code_rows, sigma0


def _maps(row_tags, code_rows, variances, n_epochs):
    maps = [{} for _ in range(n_epochs)]
    for row, v in zip(code_rows, variances, strict=True):
        tag = row_tags[row]
        maps[tag.epoch][tag.satellite] = float(v)
    return maps


def from_graph(graph, values, tags, spec, *, start_m2=None, n_epochs=None):
    """VCE on a converged quadratic-loss GTSAM graph. Returns (per-epoch maps, report).

    Maps are one {satellite: variance m²} per graph epoch (n_epochs, default the last code
    epoch + 1); epochs without code rows get an empty map.
    """
    a, b, row_tags, code_rows, sigma0 = _linearize(graph, values, tags)
    variances, report = estimate(a, b, row_tags, code_rows, sigma0, spec, start_m2=start_m2)
    report["linearization_sha256"] = linearization_fingerprint(a, b, code_rows, sigma0)
    if n_epochs is None:
        n_epochs = 1 + max(t.epoch for t in tags if t.epoch is not None)
    return _maps(row_tags, code_rows, variances, n_epochs), report


def save_linearization(path, a, b, row_tags, code_rows, sigma0_m2, n_epochs):
    """Write the stage-1 linear system VCE works on (npz) and return its fingerprint.

    Lets the solver check (D51) re-run VCE on the identical system without re-solving the graph.
    """
    a = sparse.csr_matrix(a, dtype=float, copy=True)
    a.sum_duplicates()
    a.sort_indices()
    fingerprint = linearization_fingerprint(a, b, code_rows, sigma0_m2)
    with open(path, "xb") as handle:  # never overwrite
        np.savez_compressed(
            handle,
            data=a.data,
            indices=a.indices,
            indptr=a.indptr,
            shape=np.asarray(a.shape),
            b=np.asarray(b, dtype=float),
            code_rows=np.asarray(code_rows, dtype=np.int64),
            sigma0_m2=np.asarray(sigma0_m2, dtype=float),
            kinds=np.asarray([t.kind for t in row_tags]),
            satellites=np.asarray(["" if t.satellite is None else t.satellite for t in row_tags]),
            epochs=np.asarray([-1 if t.epoch is None else t.epoch for t in row_tags]),
            n_epochs=np.asarray(n_epochs),
            fingerprint=np.asarray(fingerprint),
        )
    return fingerprint


def load_linearization(path):
    """Inverse of save_linearization; the stored fingerprint must match the loaded arrays."""
    from gnss_imu_fgo.estimation.sandwich import RowTag

    with np.load(path, allow_pickle=False) as z:
        a = sparse.csr_matrix((z["data"], z["indices"], z["indptr"]), shape=tuple(z["shape"]))
        b, code_rows, sigma0 = z["b"], z["code_rows"], z["sigma0_m2"]
        row_tags = [
            RowTag(str(k), None if s == "" else str(s), None if e < 0 else int(e))
            for k, s, e in zip(z["kinds"], z["satellites"], z["epochs"], strict=True)
        ]
        n_epochs, stored = int(z["n_epochs"]), str(z["fingerprint"])
    fingerprint = linearization_fingerprint(a, b, code_rows, sigma0)
    if fingerprint != stored:
        raise ValueError("Saved linearization does not match its fingerprint")
    return a, b, row_tags, code_rows, sigma0, n_epochs, fingerprint


def estimate_specs(a, b, row_tags, code_rows, sigma0, n_epochs, specs, fingerprint):
    """Each named spec on one given linear system: {name: (maps, report)}."""
    import time

    out = {}
    for name, spec in specs.items():
        started = time.perf_counter()
        variances, report = estimate(a, b, row_tags, code_rows, sigma0, spec)
        report["runtime_s"] = time.perf_counter() - started
        report["linearization_sha256"] = fingerprint
        out[name] = (_maps(row_tags, code_rows, variances, n_epochs), report)
    return out


def from_graph_specs(graph, values, tags, specs, *, n_epochs=None, save_path=None):
    """Several declared VCE specs on ONE linearization of the converged graph.

    specs: {name: VceSpec}. The graph is linearized once; each spec is estimated on that same
    system (no graph re-solve, no relinearization), so their reports carry the same
    linearization_sha256. Returns {name: (maps, report)} in the order given. save_path writes
    that system (save_linearization) before estimating, for the solver check (D51).
    """
    if not specs:
        raise ValueError("At least one VCE spec required")
    a, b, row_tags, code_rows, sigma0 = _linearize(graph, values, tags)
    fingerprint = linearization_fingerprint(a, b, code_rows, sigma0)
    if n_epochs is None:
        n_epochs = 1 + max(t.epoch for t in tags if t.epoch is not None)
    if save_path is not None:
        save_linearization(save_path, a, b, row_tags, code_rows, sigma0, n_epochs)
    return estimate_specs(a, b, row_tags, code_rows, sigma0, n_epochs, specs, fingerprint)
