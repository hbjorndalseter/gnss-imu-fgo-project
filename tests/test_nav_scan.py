"""Check RINEX 3 navigation record indexing on a small fixture."""

from gnss_imu_fgo.io.rinex import scan_navigation_epochs


def test_scan_navigation_records(tmp_path):
    path = tmp_path / "sample.rnx"
    path.write_text(
        "     3.04           NAVIGATION DATA     M                   RINEX VERSION / TYPE\n"
        "                                                            END OF HEADER\n"
        "G01 2021 05 17 02 00 00 0.0\n"
        "     1.0\n"
        "E13 2021 05 17 02 10 00 0.0\n"
    )
    records = scan_navigation_epochs(path)
    assert set(records) == {"G01", "E13"}
    assert records["G01"][0].hour == 2
