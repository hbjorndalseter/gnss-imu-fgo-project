# Tightly coupled GNSS/IMU factor graph: pseudorange weighting and robust losses

Python code for the NTNU specialization project *Pseudorange Weighting and Robust Losses in Tightly Coupled GNSS/IMU Factor Graphs: Accuracy and Covariance Credibility in Urban Canyons* (TBA4560, 2026) by Hjalmar Bjørndalseter.

In city streets, reflected and blocked satellite signals cause large pseudorange errors. This project compares how different ways of weighting those measurements affect the position accuracy of a GNSS/IMU estimator, and whether the uncertainty it reports can be trusted.

## What it does

The estimator is one offline (batch) factor graph over a whole drive, built on [GTSAM](https://github.com/borglab/gtsam). It fuses:

- GPS, Galileo and BeiDou pseudorange and Doppler from a u-blox F9P
- preintegrated measurements from an Xsens IMU

Six configurations share the same measurements, factors and solver settings. They differ only in the pseudorange variance model and loss function:

| Variance model | L2 loss | Cauchy loss |
| --- | --- | --- |
| Uniform | U-L2 | U-C |
| goGPS (elevation and C/N0) | G-L2 | G-C |
| Adaptive, by variance component estimation (VCE) per satellite track | A-L2 | A-C |

The data are two drives from the public [UrbanNav dataset](https://github.com/IPNL-POLYU/UrbanNavDataset). The methods were developed on HK-Medium-Urban-1. All settings and scoring rules were then frozen before evaluation on HK-Deep-Urban-1.

## Results

Horizontal RMSE in metres:

| Configuration | Medium | Deep |
| --- | ---: | ---: |
| U-L2 | 13.50 | 14.14 |
| U-C | 7.55 | 9.45 |
| G-L2 | 8.67 | 7.79 |
| G-C | 6.48 | 7.33 |
| A-L2 | 5.04 | 8.92 |
| A-C | 4.83 | 8.09 |

- The Cauchy loss lowered the error on both drives, for both uniform and goGPS weighting.
- VCE weighting showed no demonstrated accuracy advantage over goGPS: its gain on Medium did not repeat on Deep.
- Every configuration was strongly overconfident. The nominal 95% covariance regions contained the true position in only 7–28% of epochs.

The full score tables, with confidence intervals, are in [notes/scores](notes/scores/README.md).

## Getting started

You need Python 3.12 and [uv](https://docs.astral.sh/uv/). From the repository root:

```sh
uv sync --locked
uv run pytest
uv run python tools/synthetic_fusion.py --output results/synthetic.json
```

The last command runs the estimator on a synthetic trajectory, so it needs no dataset. It checks that the code works, not how accurate it is on real data.

## Running on real data

1. Download HK-Medium-Urban-1 or HK-Deep-Urban-1 from [UrbanNav](https://github.com/IPNL-POLYU/UrbanNavDataset) and place the files under `data/UrbanNav/<drive>/raw/`. The [Medium](data/UrbanNav-HK-Medium-Urban-1.manifest.yaml) and [Deep](data/UrbanNav-HK-Deep-Urban-1.manifest.json) manifests list the input files.
2. Get the pinned revision of RTKLIB-py, which is used for GPS and Galileo orbits, clocks and atmospheric corrections:

   ```sh
   git clone https://github.com/rtklibexplorer/RTKLIB-py.git ../RTKLIB-py
   git -C ../RTKLIB-py checkout 5d8968d85902b94e29e5b221e5f7ba35b22ca8a4
   ```

3. Follow the [baseline guide](experiments/full_sequence_baseline/README.md) for a single solve, or the [comparison guide](experiments/uncertainty_model_comparison/README.md) for all six configurations. The full comparison on Deep took about 19 hours on a laptop.

## Repository layout

| Folder | Contents |
| --- | --- |
| `src/gnss_imu_fgo/` | The Python package: data readers (`io`), measurement models (`gnss`), factor graph and VCE (`estimation`), scoring (`evaluation`) |
| `experiments/` | One folder per experiment, with configurations and run instructions ([overview](experiments/README.md)) |
| `config/` | Baseline estimator settings and RTKLIB configuration |
| `data/` | Dataset manifests. The data itself is not included |
| `notes/scores/` | Final score tables |
| `tests/`, `tools/` | Automated tests and helper scripts |

The VCE method is derived in [experiments/vce_feasibility/derivation.md](experiments/vce_feasibility/derivation.md).

## Limitations

- The estimator is offline: it uses the whole drive at once and does not run in real time.
- The results cover two drives in one city, with one receiver and one IMU.

## Acknowledgements

This project uses the [UrbanNav dataset](https://github.com/IPNL-POLYU/UrbanNavDataset), [GTSAM](https://github.com/borglab/gtsam) and [RTKLIB-py](https://github.com/rtklibexplorer/RTKLIB-py). The BeiDou orbit and clock code follows [RTKLIB](https://github.com/tomojitakasu/RTKLIB).
