"""Small checks for scientific conversions used by the data audit."""

import numpy as np

from gnss_imu_fgo.io.medium import dms_to_decimal
from gnss_imu_fgo.time import gps_minus_utc_seconds, rinex_gps_sow


def test_gps_utc_offset_for_dataset_epoch():
    offset = gps_minus_utc_seconds(np.array([2158]), np.array([95593.0]), np.array([1621218775.0]))
    np.testing.assert_allclose(offset, [18.0])


def test_rinex_calendar_to_gps_sow():
    times = np.array(["2021-05-17T02:33:13.005"], dtype="datetime64[ms]")
    np.testing.assert_allclose(rinex_gps_sow(times, 2158), [95593.005])


def test_dms_conversion_preserves_sign():
    value = dms_to_decimal(np.array([22.0, -22.0]), [18.0, 18.0], [4.32, 4.32])
    np.testing.assert_allclose(value, [22.3012, -22.3012])
