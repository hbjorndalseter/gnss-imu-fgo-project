"""Explicit opt-in loader for an external, pinned RTKLIB-py source checkout.

Upstream uses process-global flat imports: use one component per process.
No component is downloaded, installed, vendored or modified here.
"""

import importlib
import subprocess
import sys
from pathlib import Path

import numpy as np

from gnss_imu_fgo.gnss.provider import PIN, GpsProvider


def gps_ionosphere(path):
    values, found = np.zeros((2, 4)), set()
    with Path(path).open() as stream:
        for line in stream:
            if "END OF HEADER" in line:
                break
            if line[:4] in ("GPSA", "GPSB"):
                index = 0 if line[:4] == "GPSA" else 1
                values[index] = [
                    float(line[5 + 12 * k : 17 + 12 * k].replace("D", "E")) for k in range(4)
                ]
                found.add(index)
    if found != {0, 1} or not np.all(np.isfinite(values)):
        raise ValueError("Finite GPSA and GPSB coefficients are required")
    return values


def load_gps(component, observations, navigation, *, max_epochs):
    return _load(component, observations, navigation, max_epochs=max_epochs, galileo=False)


def load_gps_galileo(component, observations, navigation, *, max_epochs):
    """Opt-in E1 C1C/S1C, conservative I/NAV, GPS Klobuchar approximation."""
    return _load(component, observations, navigation, max_epochs=max_epochs, galileo=True)


def load_gps_galileo_beidou(component, observations, navigation, *, max_epochs):
    """Opt-in GPS+Galileo (pinned component) plus in-repo BeiDou B1I records."""
    from gnss_imu_fgo.gnss.beidou import BeidouSource, GpsGalileoBeidouProvider

    provider, decoder = load_gps_galileo(component, observations, navigation, max_epochs=max_epochs)
    beidou = BeidouSource(
        observations, navigation, provider.gn, provider.nav, provenance=provider.provenance
    )
    return GpsGalileoBeidouProvider(provider, beidou), decoder


def _load(component, observations, navigation, *, max_epochs, galileo):
    component = Path(component).resolve()
    if not isinstance(max_epochs, int) or max_epochs < 1:
        raise ValueError("max_epochs must be a positive integer")
    revision = subprocess.check_output(
        ["git", "-C", str(component), "rev-parse", "HEAD"], text=True
    ).strip()
    if revision != PIN:
        raise ValueError("Unverified GNSS component revision")
    if subprocess.check_output(
        ["git", "-C", str(component), "status", "--porcelain", "--untracked-files=no"], text=True
    ).strip():
        raise ValueError("GNSS component has modified tracked files")
    for name in ("rtkcmn", "ephemeris", "rinex", "rtkpos", "config_f9p", "__ppk_config"):
        if name in sys.modules:
            raise RuntimeError("Use a fresh process for the external GNSS loader")
    ion = gps_ionosphere(navigation)
    sys.path.insert(0, str(component / "src"))
    cfg = importlib.import_module("config_f9p")
    sys.modules["__ppk_config"] = cfg
    gn = importlib.import_module("rtkcmn")
    gn.tracelevel(0)
    cfg.gnss_t = [gn.uGNSS.GPS, gn.uGNSS.GAL] if galileo else [gn.uGNSS.GPS]
    # Restrict accepted signals rather than silently using another L1 code.
    cfg.sig_tbl = {"1C": gn.rSIG.L1C}
    nav = importlib.import_module("rtkpos").rtkinit(cfg)
    decoder = importlib.import_module("rinex").rnx_decode(cfg)
    decoder.decode_obsfile(nav, str(observations), max_epochs)
    decoder.decode_nav(str(navigation), nav)
    nav.ion = ion  # prevent QZSS header coefficients overwriting GPSA/B
    provider = GpsProvider(gn, importlib.import_module("ephemeris"), nav, revision=revision)
    if galileo:
        from gnss_imu_fgo.gnss.galileo import GpsGalileoProvider

        provider = GpsGalileoProvider(provider)
    return provider, decoder
