"""Small independent RINEX fixtures for the development-only inventory."""

import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "constellation_inventory",
    Path(__file__).resolve().parents[1] / "experiments/completed/height_diagnosis/constellation_inventory.py",
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_fixed_fields_preserve_signal_identity_and_ignore_lli_ssi():
    line = "E 1" + f"{24000000.125:14.3f}89" + " " * 16 + f"{-123.5:14.3f}12"
    satellite, fields = module.observation_fields(line, ["C1C", "L1C", "D1C"])
    assert satellite == "E01"
    assert fields == {"C1C": 24000000.125, "D1C": -123.5}


def test_selected_epoch_index_is_not_renumbered(tmp_path):
    path = tmp_path / "test.obs"
    path.write_text(
        "E    1 C1C".ljust(60)
        + "SYS / # / OBS TYPES\n"
        + "".ljust(60)
        + "END OF HEADER\n"
        + "".join(
            f"> 2021 5 17 2 33 {13 + i}.0060000 0 1\nE01{value:14.3f}  \n"
            for i, value in enumerate([20000001, 20000002, 20000003])
        )
    )
    types, rows = module.observation_inventory(path, [1])
    assert types == {"E": ["C1C"]}
    assert list(rows) == [1]
    assert rows[1]["satellites"]["E01"]["C1C"] == 20000002


def test_galileo_navigation_keeps_clock_source_health_and_both_bgds(tmp_path):
    def body(values):
        return "    " + "".join(f"{v:19.12E}" for v in values) + "\n"

    path = tmp_path / "test.nav"
    path.write_text(
        "".ljust(60)
        + "END OF HEADER\n"
        + "E01 2021 05 17 02 00 00\n"
        + body([1, 0, 0, 0])
        + body([0, 0, 0, 5153])
        + body([95000, 0, 0, 0])
        + body([0, 0, 0, 0])
        + body([0, 517, 2158, 0])
        + body([1, 130, 1e-9, 2e-9])
        + body([95000, 0, 0, 0])
    )
    counts, gal = module.navigation_inventory(path)
    assert counts == {"E": 1}
    assert gal["E01"][0] == {
        "toe_gps_s": 2158 * 604800 + 95000,
        "data_source_bits": 517,
        "health_bits": 130,
        "bgd_e5a_e1_s": 1e-9,
        "bgd_e5b_e1_s": 2e-9,
    }


def test_nonfinite_and_wrapped_observations_fail_explicitly():
    with pytest.raises(ValueError, match="Nonfinite"):
        module.observation_fields("E01" + "nan".rjust(14), ["C1C"])
    with pytest.raises(ValueError, match="continuation"):
        module.observation_fields("   " + "1".rjust(14), ["C1C"])
