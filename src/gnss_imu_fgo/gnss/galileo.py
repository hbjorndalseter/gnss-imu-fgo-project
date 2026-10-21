"""Opt-in Galileo E1/I-NAV code boundary; GPS behavior is delegated unchanged."""

from copy import copy
from dataclasses import dataclass

import numpy as np

from gnss_imu_fgo.gnss.code_measurement import CodeResult, GpsCode, _evaluate_code, evaluate_code


@dataclass(frozen=True)
class GalileoCode(GpsCode):
    data_source_bits: int


def sisa_variance(value):
    if not np.isfinite(value) or not 0 <= value <= 6:
        raise ValueError("Unavailable/unsupported Galileo SISA")
    return float(value**2)


def inav_clock(bits):
    return isinstance(bits, (int, np.integer)) and bits & 0x5 != 0 and bits & 0x300 == 0x200


def evaluate_galileo(record, receiver, clock, **policy):
    if not isinstance(record, GalileoCode) or not inav_clock(record.data_source_bits):
        return CodeResult(record.satellite, False, "unsupported_galileo_clock_source", {})
    return _evaluate_code(
        record,
        receiver,
        clock,
        system="E",
        max_prn=36,
        accuracy_variance=sisa_variance,
        **policy,
    )


def evaluate_mixed(record, receiver, clock, **policy):
    if record.satellite.startswith("E"):
        return evaluate_galileo(record, receiver, clock, **policy)
    if record.satellite.startswith("C"):
        from gnss_imu_fgo.gnss.beidou import evaluate_beidou

        return evaluate_beidou(record, receiver, clock, **policy)
    return evaluate_code(record, receiver, clock, **policy)


def subset_obs(obs, mask):
    result = copy(obs)
    for name in ("sat", "P", "L", "S", "D", "lli", "Lstd", "Pstd"):
        value = np.asarray(getattr(obs, name))
        if len(value) == len(obs.sat):
            setattr(result, name, value[mask])
    return result


class GpsGalileoProvider:
    def __init__(self, gps):
        self.gps = gps
        self.gn, self.eph, self.nav = gps.gn, gps.eph, gps.nav
        self._state_cache = {}
        self.provenance = (
            gps.provenance + "; Galileo E1 C1C/S1C I/NAV E1/E5b BGD; GPS Klobuchar approximation"
        )

    def absolute(self, time):
        return self.gps.absolute(time)

    def satellite_state(self, obs, index):
        """Existing GPS Doppler collector may use the mixed decoder's indices."""
        if self.gn.sat2prn(int(obs.sat[index]))[0] != self.gn.uGNSS.GPS:
            raise ValueError("Only GPS Doppler is supported; filter rate support to GPS")
        return self.gps.satellite_state(obs, index)

    def select_galileo(self, time, satellite):
        # Scan the immutable full array, not the upstream shared cursor. Apply
        # message family before nearest-TOE selection; unhealthy nearest messages
        # remain explicit rejections, never silently replaced by older healthy ones.
        candidates = [e for e in self.nav.eph if e.sat == satellite and inav_clock(e.code)]
        if not candidates:
            return None
        return min(reversed(candidates), key=lambda e: abs(self.gn.timediff(time, e.toe)))

    def galileo_state(self, obs, satellite, code):
        """Receiver-independent Galileo state; cached exactly like the GPS state."""
        key = (self.absolute(obs.t), satellite, code)
        if key in self._state_cache:
            return self._state_cache[key]
        gn = self.gn
        tx, selected, state, clock = obs.t, None, None, 0.0
        if np.isfinite(code) and code > 0:
            tx = gn.timeadd(obs.t, -code / gn.rCST.CLIGHT)
            selected = self.select_galileo(tx, satellite)
            if selected is not None:
                tx = gn.timeadd(tx, -self.eph.ephclk(tx, selected))
                state, _, clock = self.eph.satpos(tx, selected)
        self._state_cache[key] = (tx, selected, state, clock)
        return self._state_cache[key]

    def records(self, obs, receiver_ecef_m):
        receiver = np.asarray(receiver_ecef_m, dtype=float)
        if receiver.shape != (3,) or not np.isfinite(receiver).all():
            raise ValueError("Finite receiver ECEF vector required")
        gps_mask = np.asarray([1 <= int(s) <= 32 for s in obs.sat])
        records = self.gps.records(subset_obs(obs, gps_mask), receiver)
        gn = self.gn
        position = gn.ecef2pos(receiver)
        for i, satellite in enumerate(obs.sat):
            system, prn = gn.sat2prn(int(satellite))
            if system == gn.uGNSS.GPS:
                continue
            if system != gn.uGNSS.GAL:
                raise ValueError("GPS+Galileo provider rejects other systems")
            code = float(obs.P[i, 0])
            tx, selected, state, clock = self.galileo_state(obs, int(satellite), code)
            elevation, ion, trop = 0.0, 0.0, 0.0
            if state is not None:
                _, direction = gn.geodist(state[:3], receiver)
                azimuth, elevation = gn.satazel(position, direction)
                if elevation > 0:
                    ion = gn.ionmodel(obs.t, position, azimuth, elevation, self.nav.ion)
                    trop = sum(gn.tropmodel(obs.t, position, elevation, 0.7)[:2])
            records.append(
                GalileoCode(
                    f"E{prn:02}",
                    self.absolute(obs.t),
                    self.absolute(tx),
                    self.absolute(selected.toe) if selected is not None else self.absolute(obs.t),
                    code,
                    float(obs.S[i, 0]),
                    tuple(state[:3]) if state is not None else None,
                    float(clock),
                    float(selected.tgd[1]) if selected is not None else 0.0,
                    float(selected.sva) if selected is not None else -1.0,
                    int(selected.svh) if selected is not None else 0,
                    float(ion),
                    float(trop),
                    float(elevation),
                    self.provenance,
                    int(selected.code) if selected is not None else 0,
                )
            )
        by_id = {r.satellite: r for r in records}
        # collect_rates relies on record order matching raw obs.D row order.
        ordered = []
        for satellite in obs.sat:
            system, prn = gn.sat2prn(int(satellite))
            ordered.append(by_id[("G" if system == gn.uGNSS.GPS else "E") + f"{prn:02}"])
        return ordered

    def evaluate(self, obs, receiver, clock, *, galileo_offset_m=0.0, **policy):
        return [
            evaluate_mixed(
                r,
                receiver,
                clock + (galileo_offset_m if r.satellite.startswith("E") else 0),
                **policy,
            )
            for r in self.records(obs, receiver)
        ]
