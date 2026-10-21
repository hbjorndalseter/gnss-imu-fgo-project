"""Provider correction refresh, timestamp rollover and missing ephemeris."""

from types import SimpleNamespace

import numpy as np
import pytest

from gnss_imu_fgo.gnss.provider import PIN, GpsProvider


def test_provider_refresh_and_continuous_week_rollover():
    calls = []
    selected = SimpleNamespace(toe=604700.0, tgd=[2e-9], sva=2.4, svh=0)
    gn = SimpleNamespace(
        rCST=SimpleNamespace(CLIGHT=299792458.0),
        time2gpst=lambda t: (2200 + int(t // 604800), t % 604800),
        timeadd=lambda t, dt: t + dt,
        ecef2pos=lambda p: p,
        geodist=lambda s, p: (1.0, s - p),
        satazel=lambda p, d: (0.0, 0.7),
        ionmodel=lambda t, p, az, el, ion: float(p[0] / 1e6),
        tropmodel=lambda t, p, el, rh: (2.0, 1.0, 0.0),
    )

    def select(nav, t, sat):
        calls.append(t)
        return selected if sat == 1 else None

    eph = SimpleNamespace(
        seleph=select,
        ephclk=lambda t, e: 1e-5,
        satpos=lambda t, e: (np.array([2e7, 1e7, 2e7, 0, 0, 0]), 0.0, 1e-5),
    )
    provider = GpsProvider(
        gn,
        eph,
        SimpleNamespace(ion=np.zeros((2, 4)), eph_index=np.zeros(200, dtype=int)),
        revision=PIN,
    )
    obs = SimpleNamespace(
        t=604800.01, sat=[1, 2], P=np.array([[2.4e7], [2.4e7]]), S=np.array([[35.0], [35.0]])
    )
    a = provider.records(obs, [6378137.0, 0.0, 0.0])
    b = provider.records(obs, [6378237.0, 0.0, 0.0])
    assert a[0].receive_gps_s > a[0].transmit_gps_s
    assert a[0].receive_gps_s - a[0].transmit_gps_s == pytest.approx(
        2.4e7 / 299792458.0 + 1e-5, abs=2 * np.spacing(a[0].receive_gps_s)
    )
    assert a[0].ionosphere_m != b[0].ionosphere_m
    results = provider.evaluate(obs, [6378137.0, 0.0, 0.0], 0.0)
    assert results[0].usable and results[1].reason == "missing_ephemeris"
    # Satellite state is receiver-independent and cached per (time, satellite, code):
    # one ephemeris selection per satellite, while position-dependent terms refresh.
    assert len(calls) == 2
    fresh = GpsProvider(
        gn,
        eph,
        SimpleNamespace(ion=np.zeros((2, 4)), eph_index=np.zeros(200, dtype=int)),
        revision=PIN,
    )
    assert fresh.records(obs, [6378237.0, 0.0, 0.0]) == b
    changed = SimpleNamespace(
        t=604800.01, sat=[1, 2], P=np.array([[2.5e7], [2.4e7]]), S=np.array([[35.0], [35.0]])
    )
    assert provider.records(changed, [6378137.0, 0.0, 0.0])[0].transmit_gps_s != a[0].transmit_gps_s
    with pytest.raises(ValueError):
        GpsProvider(gn, eph, None, revision="different")


def test_runtime_loader_preserves_gps_coefficients(tmp_path):
    from gnss_imu_fgo.gnss.load import gps_ionosphere

    path = tmp_path / "mixed.nav"
    path.write_text(
        "\n".join(
            name + " " + "".join(f"{value:12.4E}" for _ in range(4))
            for name, value in [
                ("GPSA", 1e-8),
                ("GPSB", 80000.0),
                ("QZSA", 9e-8),
                ("QZSB", 90000.0),
            ]
        )
        + "\nEND OF HEADER\n"
    )
    np.testing.assert_allclose(gps_ionosphere(path), [[1e-8] * 4, [80000.0] * 4])
    path.write_text("END OF HEADER\n")
    with pytest.raises(ValueError, match="GPSA and GPSB"):
        gps_ionosphere(path)
