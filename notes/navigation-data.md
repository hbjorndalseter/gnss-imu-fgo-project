# HK-Medium-Urban-1 broadcast navigation data

- **Local file:** `data/UrbanNav/HK-Medium-Urban-1/raw/gnss/BRDM00DLR_S_20211370000_01D_MN.rnx`
- **Source:** [IGS/BKG archive, 2021 day 137](https://igs.bkg.bund.de/root_ftp/IGS/BRDC/2021/137/BRDM00DLR_S_20211370000_01D_MN.rnx.gz)
- **Product:** DLR merged daily multi-GNSS broadcast ephemerides; RINEX 3.04 navigation data.
- **Downloaded:** 2026-09-25; extracted to the local `.rnx` file.
- **Extracted file SHA-256:** `5bb4e5ee76b4b8b014ab35aa578c7bb0ce64639366ecd24410cf1ac522c6e915`
- **Source archive SHA-256:** `904e70cc2b0fe61e2751f216196b7a6f9769d932e8d7868ebffcc3789b012955`

The F9P observation file spans 2021-05-17 02:33:13.005–02:46:19.005 GPS time (657 observed epochs). A record scan found nearby navigation messages within four hours of this interval for all 39 observed satellite IDs across GPS, GLONASS, Galileo, BeiDou, QZSS, and SBAS. The extracted file was compared byte-for-byte with a freshly downloaded copy of the verified source archive. GeoRINEX successfully loaded its GPS subset from 00:00–06:00 on that day.

These checks establish file availability and broad coverage. The processing pipeline must still select valid ephemerides at each transmit time and check satellite health, message age, clocks, and constellation-specific corrections. The dataset manifest and the experiment config both point to the extracted navigation file.
