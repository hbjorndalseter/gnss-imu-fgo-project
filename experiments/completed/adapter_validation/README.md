# Public adapter reference check

**Status: completed bounded work.** Follow [current status](../../../docs/status.md) before running any real-data command.

First reproduce the C measurements with [GNSS discrepancy runner](../gnss_discrepancy/README.md), then from repository root:

```sh
uv run python experiments/completed/adapter_validation/check.py \
 --component /path/to/RTKLIB-py-at-5d8968d85902b94e29e5b221e5f7ba35b22ca8a4 \
 --observations /path/to/raw/gnss/UrbanNav-HK-Medium-Urban-1.ublox.f9p.splitter.obs \
 --navigation /path/to/raw/gnss/BRDM00DLR_S_20211370000_01D_MN.rnx \
 --reference results/gnss_discrepancy/c-measurements.csv \
 --output results/adapter_validation/report.json
```

Provider is pinned, external and unmodified. GPSA/B selection/TGD/accuracy semantics are explicit. The public adapter receives independent provider calculations, with C CSV used only as expected values at the shared RINEX-header receiver position. Complete C-record matching, residual <0.1 m and variance <0.01 m² are required; constant variance must leave residual unchanged. Results are implementation agreement, not ground-truth accuracy. No new dependency or raw-data change is needed.

Output preflight now rejects existing artifacts, input aliases and protected raw/component/source trees. Choose a new output file or build/result directory for each run; historical results are preserved. These historical checks do not certify the repaired runtime on new real windows.
