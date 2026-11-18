# RTKLIB single-point reference (exit criterion 2)

**Historical experiment (21 Oct 2026), completed Stage B evidence.** Commands and interpretations below describe that experiment. Current graph capabilities are in the [implementation map](../../docs/architecture.md); current report work is in [status](../../docs/status.md#now).

**Goal:** check our data handling by reproducing the published GNSS-only WLS result for UrbanNav Medium (paper Table 4: u-blox F9P, RMSE 16.67 m, availability 83.61%), and measure how much using all constellations changes GNSS-only accuracy. **Step:** 1, baseline (Stage B).

## What runs

`run.sh` runs `rnx2rtkp` single-point positioning on the full sequence for two receivers (`ublox.f9p` and `ublox.f9p.splitter`) × two constellation sets (GPS-only, and GPS+GLONASS+Galileo+QZSS+BeiDou), then scores each against truth with `gnss_imu_fgo.evaluation.rtklib_reference`.

- RTKLIB: C RTKLIB 2.4.3 b34, commit `180043ee` (already pinned in this project for Galileo E33 support). Built from `app/consapp/rnx2rtkp/gcc` and linked without the IERS library and `-lgfortran`; IERS is only used for PPP tide models.
- Configurations: `config/medium_rtklib_gps_single.conf` and `config/medium_rtklib_all_single.conf`. L1/E1/B1 code, 10° elevation mask, broadcast ionosphere, Saastamoinen troposphere.
- Two builds:
  - **strict:** unmodified RTKLIB, which discards epochs failing its chi-square residual test.
  - **no-chi2:** the same source with only that test disabled (`disable-chisquare.patch`). The GDOP check stays. This variant returns a solution at every epoch that has one, matching the paper's availability definition.

```sh
RNX2RTKP=/path/to/rnx2rtkp MEDIUM_RAW=/path/to/HK-Medium-Urban-1/raw \
  experiments/rtklib_reference/run.sh results/full_sequence/rtklib_reference/<build>
```

Outputs per case: `<receiver>_<systems>.pos` (RTKLIB solution) and `.json` (metrics), plus `inputs.sha256`.

## Results (21 Oct 2026)

Horizontal errors in metres; availability is matched solutions / 787 truth epochs.

| Build | Receiver | Systems | Avail. | Sats | H RMSE | H mean | H STD | H max | V RMSE | Up mean | 3D RMSE |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| strict | f9p | GPS | 39.8% | 5 | 36.86 | 14.42 | 33.92 | 436.1 | 74.87 | +13.76 | 83.45 |
| strict | f9p | all | 23.1% | 24 | 4.61 | 3.97 | 2.34 | 13.6 | 7.94 | +4.03 | 9.18 |
| strict | splitter | GPS | 51.6% | 5 | 18.19 | 11.48 | 14.10 | 125.3 | 52.14 | +24.33 | 55.22 |
| strict | splitter | all | 25.5% | 23 | 4.91 | 4.17 | 2.60 | 16.7 | 13.49 | +7.28 | 14.36 |
| no-chi2 | f9p | GPS | 79.4% | 6 | 36.94 | 22.60 | 29.22 | 436.1 | 116.93 | +54.98 | 122.63 |
| **no-chi2** | **f9p** | **all** | **83.5%** | 21 | **17.39** | **13.01** | **11.54** | **76.4** | 63.24 | +39.55 | 65.59 |
| no-chi2 | splitter | GPS | 94.0% | 6 | 35.42 | 23.82 | 26.22 | 152.4 | 75.07 | +45.93 | 83.01 |
| no-chi2 | splitter | all | 99.9% | 23 | 20.54 | 14.86 | 14.18 | 91.5 | 55.81 | +38.51 | 59.46 |

**Paper, Table 4 (F9P, WLS):** availability 83.61%, RMSE 16.67, mean 10.86, STD 12.65, max 75.59.

### Constellation contribution (no-chi2, ordinary F9P)

Same build and settings, varying only `pos1-navsys`:

| Systems | Median sats | H RMSE | H mean | V RMSE | Up mean |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPS | 6 | 36.94 | 22.60 | 116.93 | +55.0 |
| GPS+Galileo | 10 | 26.65 | 18.50 | 81.86 | +42.1 |
| GPS+Galileo+QZSS | 12 | 23.91 | 17.16 | 82.19 | +44.8 |
| GPS+Galileo+BeiDou | 16 | 19.63 | 14.27 | 67.20 | +39.6 |
| GPS+Galileo+QZSS+BeiDou | 18 | 19.13 | 13.98 | 68.91 | +41.5 |
| GPS+GLONASS+Galileo | 13 | 23.26 | 16.76 | 72.27 | +38.6 |
| All five | 21 | 17.39 | 13.01 | 63.24 | +39.5 |

**Interpretation at the time (historical; retained verbatim):**

> After Galileo, BeiDou gives the largest single gain. Our graph supports GPS and Galileo only; adding BeiDou is the highest-value extension, GLONASS the next.

The graph subsequently gained BeiDou support; see the [current GNSS boundary](../../docs/gnss-adapter.md). The quoted extension recommendation is not current work.

## Interpretation

1. **Criterion 2 is met.** All-constellation no-chi2 RTKLIB on the ordinary F9P reproduces the paper within about 4% in RMSE, with matching availability (657 of 787 epochs, the same gap documented in UrbanNav issue 11) and maximum error. Our data reading, time alignment and truth conversion are consistent with the published processing.
2. **The paper's errors are horizontal.** Our 3D RMSE for the same case is 65.6 m, far from 16.67 m.
3. **The paper used the ordinary F9P file**, not the splitter: its availability equals that file's epoch coverage.
4. **All constellations roughly halve GNSS-only horizontal error** (F9P 36.9 → 17.4 m; splitter 35.4 → 20.5 m) at equal or better availability.
5. **Large positive height bias exists in plain WLS** (mean Up +39 to +55 m without chi-square rejection). The windowed fused baseline showed a similar +52.6 m mean Up error. That bias is a property of the urban GNSS measurements, not something introduced by the factor graph.
6. **Measurement screening matters a lot.** Unmodified RTKLIB rejects about three quarters of epochs, and the survivors are accurate (4.6 m). That is a direct, simple illustration of the project's question about measurement reliability.

## Limits

- No reference-point correction (antenna vs truth point, about 0.56 m for the splitter); negligible at this error scale.
- One configuration (10° mask); the paper's mask and settings are not stated.
- Strict RTKLIB statistics cover different epochs from no-chi2 statistics; compare within a build.
