# BeiDou verification against C RTKLIB 2.4.3 b34 (180043ee)

1. **Orbit/clock at fixed times (`geo.c`)**: links RTKLIB's own `eph2pos` from the pinned C build and prints positions/clocks for GEO and IGSO/MEO satellites. Build from `app/consapp/rnx2rtkp/gcc` objects plus `stubs.c`:
   `gcc -O2 -I<rtklib>/src -DTRACE -DENAGLO -DENAQZS -DENAGAL -DENACMP -DENAIRN -DNFREQ=5 geo.c stubs.c <objects> -lm -lrt -o geo && ./geo <nav.rnx>`
   Reference values for C01 (GEO) and C27 are embedded in `tests/test_beidou.py`. Result on 21 Oct: 40 states (28 GEO), max difference 7.5e-7 m and 5e-20 s.
2. **Transmit-time states on real data (`compare_trace.py`)**: run `rnx2rtkp -x 4` with `pos1-navsys =32` (BeiDou only) on the ordinary F9P file, then `python compare_trace.py <nav.rnx> <f9p.obs> <file.pos.trace>`. Result on 21 Oct: 54 states, max 1.3 mm and 0.5 ps (trace prints 1 mm, 1 ps and 1 microsecond); 9 states skipped where RTKLIB used B2I because B1I was missing.
