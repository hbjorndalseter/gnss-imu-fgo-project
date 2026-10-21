"""BeiDou B1I boundary: parsing, time scale, orbits against C RTKLIB, graph offset."""

import numpy as np
import pytest

from gnss_imu_fgo.estimation.fusion import Frame, code_factor
from gnss_imu_fgo.gnss.beidou import (
    BDT_MINUS_GPST_S,
    IONO_SCALE_B1I,
    evaluate_beidou,
    is_geo,
    parse_navigation,
    parse_observations,
    satellite_position_clock,
    select_ephemeris,
)
from gnss_imu_fgo.gnss.code_measurement import GpsCode
from gnss_imu_fgo.gnss.galileo import evaluate_mixed

HEADER = "     3.04           NAVIGATION DATA     M                   RINEX VERSION / TYPE\n"
HEADER += " " * 60 + "END OF HEADER\n"
# Records from BRDM00DLR_S_20211370000_01D_MN.rnx (UrbanNav Medium navigation file).
C01 = """C01 2021 05 17 03 00 00-4.601081600413e-04 3.611866361553e-11 0.000000000000e+00
     1.000000000000e+00-1.769375000000e+02-2.185805333280e-10-2.253201742440e+00
    -5.679205060005e-06 5.476592341438e-04 1.252489164472e-05 6.493477901459e+03
     9.720000000000e+04-1.797452569008e-07-2.391411299560e+00 3.911554813385e-08
     8.423044887915e-02-3.811093750000e+02 1.688822041211e+00 1.299339837005e-09
     8.850368653379e-10 0.000000000000e+00 8.020000000000e+02 0.000000000000e+00
     2.000000000000e+00 0.000000000000e+00-5.500000000000e-09-1.030000000000e-08
     9.720000000000e+04 0.000000000000e+00
"""
C27 = """C27 2021 05 17 03 00 00 5.328756524250e-04 6.170175481657e-12 0.000000000000e+00
     1.000000000000e+00 2.821875000000e+01 3.765871149364e-09-3.134161837278e-02
     1.284293830395e-06 7.483445806429e-04 1.449137926102e-06 5.282622571945e+03
     9.720000000000e+04-2.561137080193e-08 2.309043165876e+00-1.955777406693e-08
     9.665423282990e-01 3.356406250000e+02 1.026392900676e+00-7.090652496995e-09
     1.396486740707e-10 0.000000000000e+00 8.020000000000e+02 0.000000000000e+00
     2.000000000000e+00 0.000000000000e+00-4.500000000000e-09-4.500000000000e-09
     9.720000000000e+04 1.000000000000e+00
"""
# C RTKLIB 2.4.3 b34 (180043ee) eph2pos at GPS week 2158, 95600 s (GPST).
RTKLIB = {
    1: ([-34342101.828866, 24492457.312313, 232972.141205], -4.601653553380961e-04),
    27: ([-12102152.907710, 19306917.664674, 16074960.782935], 5.328661284908444e-04),
}
T = 2158 * 604800.0 + 95600.0


@pytest.fixture
def navigation(tmp_path):
    path = tmp_path / "nav.rnx"
    path.write_text(HEADER + "G01 dummy line that is not BeiDou\n" + C01 + C27)
    return parse_navigation(path)


def test_navigation_parses_fields_and_bdt_to_gpst(navigation):
    c01, c27 = navigation
    assert (c01.prn, c27.prn) == (1, 27) and is_geo(1) and not is_geo(27)
    assert c01.bdt_week == 802 and c01.toes_bdt_s == 97200.0
    # BDT = GPST - 14 s, BDT week 0 = GPS week 1356
    assert c01.toe_gps_s == (802 + 1356) * 604800.0 + 97200.0 - BDT_MINUS_GPST_S
    assert c01.toc_gps_s % 604800.0 == pytest.approx(97214.0)
    assert c01.tgd1_s == -5.5e-9 and c01.accuracy_m == 2.0 and c01.health == 0


@pytest.mark.parametrize("prn", [1, 27])
def test_orbit_and_clock_match_c_rtklib_for_geo_and_igso(navigation, prn):
    eph = select_ephemeris(navigation, prn, T)
    position, clock = satellite_position_clock(eph, T)
    expected_position, expected_clock = RTKLIB[prn]
    assert np.linalg.norm(position - np.array(expected_position)) < 1e-5
    assert clock == pytest.approx(expected_clock, abs=1e-15)


def test_selection_respects_max_age(navigation):
    assert select_ephemeris(navigation, 1, T) is not None
    assert select_ephemeris(navigation, 1, T + 30000.0) is None
    assert select_ephemeris(navigation, 2, T) is None


def test_observations_read_b1i_fields_and_mark_missing_code(tmp_path):
    header = (
        "     3.03           OBSERVATION DATA    M: Mixed            RINEX VERSION / TYPE\n"
        "C    8 C2I L2I D2I S2I C7I L7I D7I S7I                      SYS / # / OBS TYPES \n"
        + " " * 60
        + "END OF HEADER\n"
    )
    body = (
        "> 2021  5 17  2 39 52.0050000  0  2\n"
        "C 9  38270543.210 2                     -1879.451          28.000"
        "    38270531.846 4                     -1453.412          26.000\n"
        "C 8                                                                  "
        "39920493.351 4                       931.706          29.000\n"
    )
    path = tmp_path / "obs.rnx"
    path.write_text(header + body)
    epochs = parse_observations(path)
    ((stamp, epoch),) = epochs.items()
    # GPS week 2158 starts Sunday 2021-05-16, so 17 May 02:39:52.005 is 86400 + 9592.005 s
    assert stamp == pytest.approx(2158 * 604800.0 + 95992.005, abs=1e-6)
    assert epoch[9] == (38270543.21, -1879.451, 28.0)
    assert np.isnan(epoch[8][0])


def record(satellite="C09"):
    return GpsCode(
        satellite,
        1000.07,
        1000.0,
        1000.0,
        2.2e7,
        40.0,
        (1.5e7, 1.5e7, 1.5e7),
        0.0,
        -5.5e-9,
        2.0,
        0,
        3.0,
        2.5,
        0.8,
        "test",
    )


def test_evaluation_routes_beidou_and_applies_tgd1():
    result = evaluate_mixed(record(), [6378137.0, 0.0, 0.0], 0.0, constant_variance_m2=100.0)
    assert result.usable
    assert result.terms["group_delay_correction_m"] == pytest.approx(299792458.0 * 5.5e-9)
    assert evaluate_beidou(record("G09"), [6378137.0, 0.0, 0.0], 0.0).reason == (
        "unsupported_satellite"
    )
    assert IONO_SCALE_B1I == pytest.approx((1575.42 / 1561.098) ** 2)


def test_beidou_offset_key_is_restricted_to_beidou_factors():
    frame = Frame(np.array([6378137.0, 0.0, 0.0]), np.eye(3), np.zeros(3))
    with pytest.raises(ValueError, match="BeiDou clock offset"):
        code_factor(None, "G01", 1, 2, frame, 100.0, beidou_offset_key=3)
    factor = code_factor(None, "C09", 1, 2, frame, 100.0, beidou_offset_key=3)
    assert list(factor.keys()) == [1, 2, 3]
