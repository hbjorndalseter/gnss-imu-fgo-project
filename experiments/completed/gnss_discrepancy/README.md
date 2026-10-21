# GNSS discrepancy investigation

**Status: completed bounded work.** Follow [current status](../../../docs/status.md) before running any real-data command.

Diagnostic only. No upstream source edits or new dependencies. Uses the existing locked NumPy/SciPy environment and pinned external checkouts from the feasibility exercise.

## Reproduce

Run from repository root after `uv sync --locked`, with local paths:

```sh
uv run python experiments/completed/gnss_discrepancy/run.py \
  --rtklib /path/to/RTKLIB-at-71db0ffa0d9735697c6adfd06fdf766d0e5ce807 \
  --component /path/to/RTKLIB-py-at-5d8968d85902b94e29e5b221e5f7ba35b22ca8a4 \
  --observations /path/to/raw/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs \
  --navigation /path/to/raw/gnss/BRDM00DLR_S_20211370000_01D_MN.rnx \
  --output results/gnss_discrepancy
uv run pytest
uv run ruff check .
```

Compiler/make required. The existing feasibility builder copies pinned C source into ignored output and applies the recorded POSIX/macOS build adaptation. The diagnostic harness includes upstream `pntpos.c` from that copy to access actual residual, variance and acceptance routines; it does not copy the source into Git or create a production API. Python revision is checked. Source checkouts must be otherwise pristine apart from the documented C POSIX feature-macro adaptation. Full output remains local and ignored.

## Fixed experiment

[selection.txt](selection.txt) was written before evaluation: discovery epochs 0–29, verification epochs 300–329, GPS L1 code, 10° mask, no C/N0 mask. GPS ionosphere coefficient correction from feasibility applies to all stages. Use the same observation-header position and zero clock for fixed-state comparisons. Cold-start each epoch at that header position so initialization/previous-epoch availability cannot explain ablation effects. No ground truth involved.

Stages: native Python; remove extra troposphere mapping only; explicit GPS model with native weights; reference variance composition with upstream satellite variance; reference variance with correctly interpreted RINEX GPS accuracy. Measurement and code-bias terms are compared against the real C functions. Tolerances: residual/range/corrections 0.1 m, variance 0.01 m², aligned accepted-epoch position 0.1 m. Thresholds are not relaxed when intermediate stages fail.

Convergence and quality acceptance are distinct. The diagnostic solver rejects insufficient/rank-deficient geometry and iteration-limit failures. Reference-equivalent acceptance uses residual chi-square at 0.999 and GDOP <=30, and reports per-epoch agreement with C (whose chi-square thresholds are tabulated/rounded). This matches observed reference behavior; it is not an integrity guarantee or a requirement to exclude these epochs in future fusion. A graph may use partial observations under an explicit separate policy.

Reversible in-memory troposphere callback replacement is an ablation only, restored immediately. Native Python's success flag is treated as a report, not trusted convergence; a forced one-iteration diagnostic exposes its status-overwrite behavior. The controlled solver is experimental and is not silently substituted into baseline execution.

Outputs: `c-measurements.csv` (satellite-level fixed-state terms), `c-solutions.csv` (coordinates, accept/reject and reasons), `report.json` (stage/epoch solutions and summary). Compact persistent metrics and hashes are in [evidence](../../../notes/evidence.md#gnss-reference-and-discrepancy). The optional production direction is low-level primitives plus a small explicit measurement/validity boundary; no patched fork, runtime C wrapper or complete GNSS framework was introduced.

Output preflight now rejects existing artifacts, input aliases and protected raw/component/source trees. Choose a new output file or build/result directory for each run; historical results are preserved. These historical checks do not certify the repaired runtime on new real windows.
