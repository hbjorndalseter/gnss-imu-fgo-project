# Results log (full sequence)

One short entry per meaningful result: date, tested commit, command, inputs, outcome, limits, and output location under `results/full_sequence/`. Newest first.

## 2026-10-21 · RTKLIB single-point reference (exit criterion 2): met

- **Code:** branch `claude/rtklib-all-constellation` (scorer extended with RMSE/mean/STD, vertical and availability; 5 new tests).
- **Command:** `experiments/rtklib_reference/run.sh` with C RTKLIB 2.4.3 b34 (`180043ee`), strict and chi-square-disabled builds. Details and full table: [experiment README](../experiments/rtklib_reference/README.md).
- **Inputs (SHA-256):** nav `5bb4e5ee…e915`, truth `9d48bb49…92bf`, `ublox.f9p.obs` `49712e51…31eb`, `ublox.f9p.splitter.obs` `919e7bbf…a40f`. Binaries: strict `6caae827…233c`, no-chi2 `c935db1a…bb224`.
- **Outcome:** all-constellation WLS on the ordinary F9P, without chi-square rejection, gives availability 83.5%, horizontal RMSE 17.39 m, mean 13.01 m, max 76.4 m. The paper reports 83.61%, 16.67 m, 10.86 m, 75.59 m. GPS-only gives 36.9 m. Mean Up error is +39.6 m even in plain WLS. By constellation (F9P, horizontal RMSE): GPS 36.9, +Galileo 26.7, +BeiDou 19.6, all five 17.4 m.
- **Limits:** no reference-point correction; one elevation mask; run by Claude in the cloud session on files staged from the user's checkout.
- **Outputs:** `results/full_sequence/rtklib_reference/strict/` and `.../no_chi2/` in the user's checkout.
