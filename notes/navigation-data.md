# HK-Medium-Urban-1 broadcast navigation data

- **File:** `data/UrbanNav/HK-Medium-Urban-1/raw/gnss/BRDM00DLR_S_20211370000_01D_MN.rnx.gz`
- **Source:** [IGS/BKG archive, 2021 day 137](https://igs.bkg.bund.de/root_ftp/IGS/BRDC/2021/137/BRDM00DLR_S_20211370000_01D_MN.rnx.gz)
- **Product:** DLR merged daily multi-GNSS broadcast ephemerides; RINEX 3.04 navigation data.
- **Downloaded:** 2026-09-25. The compressed source file is kept unchanged in `raw/`.
- **SHA-256:** `904e70cc2b0fe61e2751f216196b7a6f9769d932e8d7868ebffcc3789b012955`

The F9P observation file spans 2021-05-17 02:33:13.005–02:46:19.005 GPS time (657 observed epochs). A record scan found nearby navigation messages within four hours of this interval for all 39 observed satellite IDs across GPS, GLONASS, Galileo, BeiDou, QZSS, and SBAS. The gzip integrity check passed. GeoRINEX successfully loaded the GPS subset from 00:00–06:00 on that day.

These checks establish file availability and broad coverage. The processing pipeline must still select valid ephemerides at each transmit time and check satellite health, message age, clocks, and constellation-specific corrections. The dataset manifest currently lists `navigation_file: null`; the experiment config points to this subsequently acquired file.
