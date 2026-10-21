"""GPS C1C provider over the previously checked RTKLIB-py primitives.

The caller supplies decoded epochs, navigation and pinned component modules.
No native pntpos acceptance logic or mounting/noise defaults are imported.
"""

from copy import copy

import numpy as np

from gnss_imu_fgo.gnss.code_measurement import GpsCode, evaluate_code

PIN = "5d8968d85902b94e29e5b221e5f7ba35b22ca8a4"


class GpsProvider:
    def __init__(self, gn, ephemeris, navigation, *, revision):
        if revision != PIN:
            raise ValueError("Unverified GNSS component revision")
        self.gn, self.eph, self.nav = gn, ephemeris, navigation
        self.provenance = f"RTKLIB-py@{revision}; GPS C1C/S1C; broadcast; GPSA/B"
        # Satellite state depends only on the observation (receive time, satellite,
        # raw code) and the fixed navigation data, never on the receiver position,
        # so caching it is exact. Position-dependent terms are still refreshed.
        self._state_cache = {}

    def absolute(self, time):
        week, sow = self.gn.time2gpst(time)
        return week * 604800.0 + sow

    def select_ephemeris(self, time, satellite):
        """Canonical zero-cursor upstream search on a private navigation view.

        Preserve the pinned selector's nearest-TOE/tie behavior, without its
        forward-only cursor leaking across epochs or optimizer evaluations.
        Broadcast arrays are shared read-only; only the cursor array is copied.
        """
        navigation = copy(self.nav)
        navigation.eph_index = np.zeros_like(self.nav.eph_index)
        return self.eph.seleph(navigation, time, satellite)

    def satellite_state(self, obs, index):
        """Return corrected transmit time, selected ephemeris, state and clock.

        Code and Doppler must select on the same raw-code transmit-time estimate,
        then retain that ephemeris through clock correction and differencing.
        """
        satellite = int(obs.sat[index])
        if not 1 <= satellite <= 32:
            raise ValueError("Provider requires GPS-only decoded epochs")
        code = float(obs.P[index, 0])
        key = (self.absolute(obs.t), satellite, code)
        if key not in self._state_cache:
            self._state_cache[key] = self._satellite_state(obs, satellite, code)
        return self._state_cache[key]

    def _satellite_state(self, obs, satellite, code):
        if not np.isfinite(code) or code <= 0:
            return obs.t, None, None, 0.0
        tx = self.gn.timeadd(obs.t, -code / self.gn.rCST.CLIGHT)
        selected = self.select_ephemeris(tx, satellite)
        if selected is None:
            return tx, None, None, 0.0
        tx = self.gn.timeadd(tx, -self.eph.ephclk(tx, selected))
        state, _, clock = self.eph.satpos(tx, selected)
        return tx, selected, state, clock

    def records(self, obs, receiver_ecef_m):
        """Refresh satellite state and position-dependent corrections each call.

        Missing ephemeris is represented explicitly; unexpected component errors
        propagate to the caller instead of becoming apparently usable records.
        GPS-only decoded epochs with C1C in column zero are required.
        """
        gn = self.gn
        receiver = np.asarray(receiver_ecef_m, dtype=float)
        if receiver.shape != (3,) or not np.all(np.isfinite(receiver)):
            raise ValueError("Receiver must be a finite ECEF vector")
        position = gn.ecef2pos(receiver)
        records = []
        for i, sat in enumerate(obs.sat):
            satellite = int(sat)
            if not 1 <= satellite <= 32:
                raise ValueError("Provider requires GPS-only decoded epochs")
            code = float(obs.P[i, 0])
            tx, selected, satellite_state, clock = self.satellite_state(obs, i)
            available = satellite_state is not None and np.any(satellite_state[:3])
            elevation, ion, trop = 0.0, 0.0, 0.0
            if available:
                _, direction = gn.geodist(satellite_state[:3], receiver)
                azimuth, elevation = gn.satazel(position, direction)
                if elevation > 0:
                    ion = gn.ionmodel(obs.t, position, azimuth, elevation, self.nav.ion)
                    trop = sum(gn.tropmodel(obs.t, position, elevation, 0.7)[:2])
            records.append(
                GpsCode(
                    f"G{satellite:02}",
                    self.absolute(obs.t),
                    self.absolute(tx),
                    self.absolute(selected.toe) if selected is not None else self.absolute(obs.t),
                    code,
                    float(obs.S[i, 0]),
                    tuple(satellite_state[:3]) if available else None,
                    float(clock),
                    float(selected.tgd[0]) if selected is not None else 0.0,
                    float(selected.sva) if selected is not None else 0.0,
                    int(selected.svh) if selected is not None else 0,
                    float(ion),
                    float(trop),
                    float(elevation),
                    self.provenance,
                )
            )
        return records

    def evaluate(self, obs, receiver_ecef_m, receiver_clock_m, **policy):
        return [
            evaluate_code(r, receiver_ecef_m, receiver_clock_m, **policy)
            for r in self.records(obs, receiver_ecef_m)
        ]
