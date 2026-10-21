"""Known clock/bias/correction identities and independent fixed-field parsing."""

import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "experiments/active/baseline_foundations"
M = runpy.run_path(str(ROOT / "code_doppler.py"))
R = runpy.run_path(str(ROOT / "verify_raw.py"))


def point(end, clock=0.0, bias=0.0):
    t = {
        "geometric_range_m": 100 + 12 * end,
        "earth_rotation_m": 0.0,
        "satellite_clock_correction_m": 5 - 2 * end,
        "ionosphere_m": 2 + 0.1 * end,
        "troposphere_m": 1.0,
        "group_delay_correction_m": -0.5,
    }
    predicted = sum(
        t[k]
        for k in (
            "geometric_range_m",
            "earth_rotation_m",
            "satellite_clock_correction_m",
            "ionosphere_m",
            "troposphere_m",
        )
    )
    t["raw_code_m"] = predicted - t["group_delay_correction_m"] + clock + bias
    t["residual_m"] = clock + bias
    return {
        "terms": t,
        "observed_rate_mps": 17.0,
        "predicted_rate_mps": 10.0,
        "geometric_rate_mps": 12.0,
        "satellite_clock_rate_mps": -2.0,
    }


def test_known_code_bias_change_survives_model_corrections():
    result = M["closure"](point(0), point(1, clock=7, bias=-90), 1.0)
    assert result["raw_code_minus_doppler_m"] == pytest.approx(-89.9)
    assert result["model_closure_m"] == pytest.approx(0.1)
    assert result["model_adjusted_closure_m"] == pytest.approx(-90)
    assert result["identity_error_m"] == pytest.approx(0, abs=1e-12)
    with pytest.raises(ValueError, match="Positive"):
        M["closure"](point(0), point(1), 0)


def test_pair_cancels_arbitrary_common_code_clock_increment():
    anchor = M["closure"](point(0), point(1, clock=500), 1)
    sat = M["closure"](point(0, bias=13), point(1, clock=500, bias=10), 1)
    result = M["pair_difference"](sat, anchor)
    assert result["raw_code_minus_doppler_m"] == pytest.approx(-3)
    assert result["model_adjusted_closure_m"] == pytest.approx(-3)


def test_independent_rinex_signal_fields_and_selected_epoch(tmp_path):
    header = "G    4 C1C L1C D1C S1C".ljust(60) + "SYS / # / OBS TYPES\n"
    body = ""
    for i in range(2):
        body += f"> 2021  5 17  2 33 {13 + i}.0060000  0  1\n"
        body += (
            "G 9"
            + "".join(f"{x:14.3f}  " for x in [24000000.0 + i, 100.0, -1234.0 + i, 28.0])
            + "\n"
        )
    path = tmp_path / "fixture.obs"
    path.write_text(header + "END OF HEADER\n" + body)
    result = R["parse_selected"](path, {1})
    assert set(result) == {1}
    assert result[1]["satellites"]["G09"] == {"C1C": 24000001.0, "D1C": -1233.0, "S1C": 28.0}
    assert result[1]["gps_s"] == pytest.approx(1305253994.006, abs=1e-6)
