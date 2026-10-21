"""Opt-in BeiDou B1I code boundary, implemented here.

The pinned RTKLIB-py has BeiDou disabled (BDSMAX = 0): it neither decodes BeiDou
observations nor computes BeiDou orbits. This module reads B1I (RINEX 3 C2I/D2I/S2I)
and BeiDou D1/D2 broadcast ephemerides itself and follows C RTKLIB 2.4.3 b34
(180043ee) eph2pos/eph2clk/seleph and the single-frequency prange (code - c*TGD1):

- BDT = GPST - 14 s; BDT week 0 is GPS week 1356.
- CGCS2000 constants MU = 3.986004418e14, OMEGA_E = 7.292115e-5.
- GEO satellites (PRN 1-5 and 59-63) use the -5 deg inclined-frame rotation.
- Ionosphere: GPS Klobuchar (GPSA/GPSB) scaled to B1I by (f_L1 / f_B1I)^2, as in
  RTKLIB's broadcast option. Troposphere: same Saastamoinen model as GPS.

Satellite positions are in the BeiDou frame (CGCS2000), treated as WGS84 as RTKLIB does.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from gnss_imu_fgo.gnss.code_measurement import (
    GpsCode,
    _evaluate_code,
    gps_accuracy_variance,
)

C = 299792458.0
MU_BDS = 3.986004418e14
OMEGA_BDS = 7.292115e-5
SIN_5 = -0.0871557427476582  # sin(-5 deg), as in RTKLIB
COS_5 = 0.9961946980917456
F_L1 = 1575.42e6
F_B1I = 1561.098e6
IONO_SCALE_B1I = (F_L1 / F_B1I) ** 2
BDT_MINUS_GPST_S = -14.0
BDT_WEEK_OFFSET = 1356
MAX_DTOE_S = 21600.0  # RTKLIB MAXDTOE_CMP
GPS_EPOCH = datetime(1980, 1, 6, tzinfo=UTC)  # calendar arithmetic only; no UTC meaning
SIGNAL = "C2I"


def calendar_gps_seconds(year, month, day, hour, minute, second):
    """Continuous seconds since the GPS epoch for a calendar date in the same scale."""
    whole = int(np.floor(second))
    stamp = datetime(int(year), int(month), int(day), int(hour), int(minute), whole, tzinfo=UTC)
    return (stamp - GPS_EPOCH).total_seconds() + (float(second) - whole)


def is_geo(prn):
    return prn <= 5 or prn >= 59


@dataclass(frozen=True)
class BeidouEphemeris:
    prn: int
    toc_gps_s: float
    af0: float
    af1: float
    af2: float
    aode: float
    crs: float
    deln: float
    m0: float
    cuc: float
    e: float
    cus: float
    sqrt_a: float
    toes_bdt_s: float
    cic: float
    omg0: float
    cis: float
    i0: float
    crc: float
    omg: float
    omgd: float
    idot: float
    bdt_week: int
    accuracy_m: float
    health: int
    tgd1_s: float
    tgd2_s: float

    @property
    def toe_gps_s(self):
        return (self.bdt_week + BDT_WEEK_OFFSET) * 604800.0 + self.toes_bdt_s - BDT_MINUS_GPST_S


def _floats(line, start, count):
    values = []
    for k in range(count):
        text = line[start + 19 * k : start + 19 * (k + 1)].strip().replace("D", "E")
        values.append(float(text) if text else 0.0)
    return values


def parse_navigation(path):
    """BeiDou records of a RINEX 3 mixed navigation file, in file order."""
    lines = Path(path).read_text().splitlines()
    start = next(i for i, line in enumerate(lines) if "END OF HEADER" in line) + 1
    records = []
    i = start
    while i < len(lines):
        line = lines[i]
        if not line.startswith("C") or len(line) < 23:
            i += 1
            continue
        prn = int(line[1:3])
        year, month, day, hour, minute, second = (int(v) for v in line[4:23].split())
        toc_bdt = calendar_gps_seconds(year, month, day, hour, minute, second)
        af0, af1, af2 = _floats(line, 23, 3)
        orbit = [_floats(lines[i + k], 4, 4) for k in range(1, 8)]
        (aode, crs, deln, m0), (cuc, e, cus, sqrt_a), (toes, cic, omg0, cis) = orbit[:3]
        (i0, crc, omg, omgd), (idot, _, week, _), (accuracy, health, tgd1, tgd2) = orbit[3:6]
        records.append(
            BeidouEphemeris(
                prn,
                toc_bdt - BDT_MINUS_GPST_S,
                af0,
                af1,
                af2,
                aode,
                crs,
                deln,
                m0,
                cuc,
                e,
                cus,
                sqrt_a,
                toes,
                cic,
                omg0,
                cis,
                i0,
                crc,
                omg,
                omgd,
                idot,
                int(week),
                accuracy,
                int(health),
                tgd1,
                tgd2,
            )
        )
        i += 8
    return records


def parse_observations(path):
    """B1I code/Doppler/C/N0 per epoch: {gps_s: {prn: (code_m, doppler_hz, cn0)}}."""
    lines = Path(path).read_text().splitlines()
    header_end = next(i for i, line in enumerate(lines) if "END OF HEADER" in line)
    types = None
    for line in lines[:header_end]:
        if line[60:].strip() == "SYS / # / OBS TYPES" and line.startswith("C"):
            types = line[7:60].split()
    if types is None or SIGNAL not in types:
        raise ValueError("Observation file has no BeiDou C2I signal")
    code_i, doppler_i, cn0_i = types.index("C2I"), types.index("D2I"), types.index("S2I")
    epochs, current = {}, None
    for line in lines[header_end + 1 :]:
        if line.startswith(">"):
            # RINEX 3 epoch: year 2-5, month 7-8, day 10-11, hour 13-14, min 16-17, sec 18-28
            year, month, day, hour, minute = (int(v) for v in line[2:18].split())
            current = {}
            stamp = calendar_gps_seconds(year, month, day, hour, minute, float(line[18:29]))
            epochs[round(stamp, 3)] = current
            continue
        if current is None or not line.startswith("C"):
            continue
        prn = int(line[1:3])

        current[prn] = tuple(_obs_field(line, k) for k in (code_i, doppler_i, cn0_i))
    return epochs


def _obs_field(line, index):
    text = line[3 + 16 * index : 3 + 16 * index + 14].strip()
    return float(text) if text else np.nan


def satellite_clock_polynomial(eph, time_gps_s):
    """RTKLIB eph2clk: polynomial clock with the two-step time iteration."""
    ts = time_gps_s - eph.toc_gps_s
    t = ts
    for _ in range(2):
        t = ts - (eph.af0 + eph.af1 * t + eph.af2 * t * t)
    return eph.af0 + eph.af1 * t + eph.af2 * t * t


def satellite_position_clock(eph, time_gps_s):
    """RTKLIB eph2pos for BeiDou: ECEF position (m) and clock incl. relativity (s)."""
    a = eph.sqrt_a**2
    if a <= 0:
        raise ValueError("Invalid semi-major axis")
    tk = time_gps_s - eph.toe_gps_s
    mean = eph.m0 + (np.sqrt(MU_BDS / a**3) + eph.deln) * tk
    big_e, previous = mean, 0.0
    for _ in range(30):
        if abs(big_e - previous) <= 1e-13:
            break
        previous = big_e
        big_e -= (big_e - eph.e * np.sin(big_e) - mean) / (1.0 - eph.e * np.cos(big_e))
    else:
        raise ValueError("Kepler iteration did not converge")
    sin_e, cos_e = np.sin(big_e), np.cos(big_e)
    u = np.arctan2(np.sqrt(1.0 - eph.e**2) * sin_e, cos_e - eph.e) + eph.omg
    r = a * (1.0 - eph.e * cos_e)
    i = eph.i0 + eph.idot * tk
    sin2u, cos2u = np.sin(2 * u), np.cos(2 * u)
    u += eph.cus * sin2u + eph.cuc * cos2u
    r += eph.crs * sin2u + eph.crc * cos2u
    i += eph.cis * sin2u + eph.cic * cos2u
    x, y, cos_i = r * np.cos(u), r * np.sin(u), np.cos(i)
    if is_geo(eph.prn):
        omega = eph.omg0 + eph.omgd * tk - OMEGA_BDS * eph.toes_bdt_s
        sin_o, cos_o = np.sin(omega), np.cos(omega)
        xg = x * cos_o - y * cos_i * sin_o
        yg = x * sin_o + y * cos_i * cos_o
        zg = y * np.sin(i)
        sino, coso = np.sin(OMEGA_BDS * tk), np.cos(OMEGA_BDS * tk)
        position = np.array(
            [
                xg * coso + yg * sino * COS_5 + zg * sino * SIN_5,
                -xg * sino + yg * coso * COS_5 + zg * coso * SIN_5,
                -yg * SIN_5 + zg * COS_5,
            ]
        )
    else:
        omega = eph.omg0 + (eph.omgd - OMEGA_BDS) * tk - OMEGA_BDS * eph.toes_bdt_s
        sin_o, cos_o = np.sin(omega), np.cos(omega)
        position = np.array(
            [x * cos_o - y * cos_i * sin_o, x * sin_o + y * cos_i * cos_o, y * np.sin(i)]
        )
    tc = time_gps_s - eph.toc_gps_s
    clock = eph.af0 + eph.af1 * tc + eph.af2 * tc * tc
    clock -= 2.0 * np.sqrt(MU_BDS * a) * eph.e * sin_e / C**2
    return position, clock


def select_ephemeris(ephemerides, prn, time_gps_s):
    """RTKLIB seleph: closest toe within MAXDTOE_CMP + 1 s; later record wins ties."""
    best, best_age = None, MAX_DTOE_S + 2.0
    for eph in ephemerides:
        if eph.prn != prn:
            continue
        age = abs(eph.toe_gps_s - time_gps_s)
        if age > MAX_DTOE_S + 1.0:
            continue
        if age <= best_age:
            best, best_age = eph, age
    return best


class BeidouSource:
    """B1I records for one receiver, aligned to its GPS-time epochs."""

    def __init__(self, observations_path, navigation_path, gn, nav, *, provenance):
        self.epochs = parse_observations(observations_path)
        self.ephemerides = parse_navigation(navigation_path)
        self.gn, self.nav = gn, nav  # pinned RTKLIB-py geometry/atmosphere helpers
        self.provenance = (
            provenance
            + "; BeiDou B1I C2I/S2I, in-repo D1/D2 orbits (RTKLIB 2.4.3 equations), GPS Klobuchar x (fL1/fB1I)^2"
        )
        self._state_cache = {}

    def satellite_state(self, receive_gps_s, prn, code_m):
        key = (receive_gps_s, prn, code_m)
        if key in self._state_cache:
            return self._state_cache[key]
        result = (receive_gps_s, None, None, 0.0)
        if np.isfinite(code_m) and code_m > 0:
            transmit = receive_gps_s - code_m / C
            eph = select_ephemeris(self.ephemerides, prn, transmit)
            if eph is not None:
                transmit -= satellite_clock_polynomial(eph, transmit)
                position, clock = satellite_position_clock(eph, transmit)
                result = (transmit, eph, position, clock)
        self._state_cache[key] = result
        return result

    def records(self, receive_gps_s, receiver_ecef_m):
        observations = self.epochs.get(round(receive_gps_s, 3), {})
        receiver = np.asarray(receiver_ecef_m, dtype=float)
        gn = self.gn
        position = gn.ecef2pos(receiver)
        out = []
        for prn, (code, _doppler, cn0) in sorted(observations.items()):
            transmit, eph, state, clock = self.satellite_state(receive_gps_s, prn, code)
            elevation, ion, trop = 0.0, 0.0, 0.0
            if state is not None:
                _, direction = gn.geodist(state, receiver)
                azimuth, elevation = gn.satazel(position, direction)
                if elevation > 0:
                    gps_time = gn.gpst2time(int(receive_gps_s // 604800), receive_gps_s % 604800)
                    ion = IONO_SCALE_B1I * gn.ionmodel(
                        gps_time, position, azimuth, elevation, self.nav.ion
                    )
                    trop = sum(gn.tropmodel(gps_time, position, elevation, 0.7)[:2])
            out.append(
                GpsCode(
                    f"C{prn:02}",
                    receive_gps_s,
                    transmit,
                    eph.toe_gps_s if eph is not None else receive_gps_s,
                    float(code) if np.isfinite(code) else np.nan,
                    float(cn0) if np.isfinite(cn0) else None,
                    tuple(state) if state is not None else None,
                    float(clock),
                    float(eph.tgd1_s) if eph is not None else 0.0,
                    float(eph.accuracy_m) if eph is not None else 0.0,
                    int(eph.health) if eph is not None else 0,
                    float(ion),
                    float(trop),
                    float(elevation),
                    self.provenance,
                )
            )
        return out


def evaluate_beidou(record, receiver, clock, **policy):
    return _evaluate_code(
        record,
        receiver,
        clock,
        system="C",
        max_prn=63,
        accuracy_variance=gps_accuracy_variance,
        **policy,
    )


class GpsGalileoBeidouProvider:
    """GPS+Galileo records from the pinned component plus in-repo BeiDou B1I records.

    GPS/Galileo come first in decoder row order (GPS Doppler collection relies on it);
    BeiDou records are appended.
    """

    def __init__(self, gps_galileo, beidou):
        self.gps_galileo, self.beidou = gps_galileo, beidou
        self.gn, self.eph, self.nav = gps_galileo.gn, gps_galileo.eph, gps_galileo.nav
        self.provenance = beidou.provenance

    def absolute(self, time):
        return self.gps_galileo.absolute(time)

    def satellite_state(self, obs, index):
        return self.gps_galileo.satellite_state(obs, index)

    def records(self, obs, receiver_ecef_m):
        return [
            *self.gps_galileo.records(obs, receiver_ecef_m),
            *self.beidou.records(self.absolute(obs.t), receiver_ecef_m),
        ]
