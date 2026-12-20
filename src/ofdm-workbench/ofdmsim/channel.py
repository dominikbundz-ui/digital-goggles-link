# SPDX-License-Identifier: AGPL-3.0-or-later
"""Per-antenna radio channel: tapped delay line with Jakes Doppler, AWGN, an optional tone.

SNR convention: with orthonormal FFTs a time-domain noise variance s2 gives the same s2 per
carrier, and data cells have power 1, so `snr_db` is the per-carrier Es/N0 of a data cell at
unit channel gain.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import phy

PROFILES = {
    # name: (delays in samples at 27 MS/s, powers in dB)
    "flat": ([0], [0.0]),
    "two_ray": ([0, 9], [0.0, -3.0]),           # ~333 ns echo, notch every ~3 MHz
    "tdl_short": ([0, 2, 5, 9], [0.0, -3.0, -6.0, -10.0]),
    "tdl_long": ([0, 4, 11, 20, 28], [0.0, -2.0, -5.0, -8.0, -12.0]),  # echo ~1 us (< CP 1.19 us)
}


@dataclass
class ChannelCfg:
    profile: str = "flat"
    doppler_hz: float = 0.0
    n_ant: int = 1
    ant_offset_db: list = field(default_factory=list)   # per-antenna SNR offsets (default 0)
    fading: bool = False             # True: Rayleigh taps with Jakes Doppler; False: fixed taps
    k_factor_db: float | None = None # with fading: total Rician K (LOS ray added on tap 0)
    tone_db: float | None = None     # tone power relative to one data cell, at the antenna
    tone_bin: float = 0.0            # tone frequency in FFT bins (may be fractional)


def _tap_gains(cfg: ChannelCfg, n_sym: int, fs: float, rng: np.random.Generator) -> np.ndarray:
    """(n_ant, n_taps, n_sym) complex tap gains, constant within a symbol."""
    delays, pdb = PROFILES[cfg.profile]
    p = 10 ** (np.asarray(pdb) / 10)
    p = p / p.sum()
    nt = len(delays)
    if not cfg.fading:
        ph = np.exp(1j * np.linspace(0, np.pi, nt, endpoint=False))   # fixed, repeatable notch
        g = np.sqrt(p) * ph
        return np.broadcast_to(g[None, :, None], (cfg.n_ant, nt, n_sym)).copy()
    t = (np.arange(n_sym) * phy.N_SYM + phy.N_SYM / 2) / fs
    M = 16                                            # sinusoids per tap (Jakes sum-of-sinusoids)
    alpha = rng.uniform(0, 2 * np.pi, (cfg.n_ant, nt, M))
    phi = rng.uniform(0, 2 * np.pi, (cfg.n_ant, nt, M))
    arg = 2 * np.pi * cfg.doppler_hz * np.cos(alpha)[..., None] * t + phi[..., None]
    g = np.exp(1j * arg).sum(axis=2) / np.sqrt(M)
    g = np.sqrt(p)[None, :, None] * g
    if cfg.k_factor_db is not None:
        # K is the TOTAL Rician factor: a LOS ray on tap 0 carrying K/(K+1) of the power, all
        # diffuse taps scaled to 1/(K+1). The LOS ray has its own Doppler (one arrival angle per
        # run, a random phase per antenna), so it is not static.
        kf = 10 ** (cfg.k_factor_db / 10)
        th0 = rng.uniform(0, 2 * np.pi)
        ph = rng.uniform(0, 2 * np.pi, cfg.n_ant)
        los = np.exp(1j * (2 * np.pi * cfg.doppler_hz * np.cos(th0) * t[None, :] + ph[:, None]))
        g = g / np.sqrt(kf + 1)
        g[:, 0, :] += np.sqrt(kf / (kf + 1)) * los
    return g


def apply(x: np.ndarray, snr_db: float, cfg: ChannelCfg, rng: np.random.Generator,
          fs: float = phy.FS_WIDE) -> tuple[np.ndarray, np.ndarray]:
    """x: (n,) transmitted samples. Returns (y (n_ant, n), noise variance per antenna)."""
    n = x.size
    n_sym = n // phy.N_SYM
    delays, _ = PROFILES[cfg.profile]
    g = _tap_gains(cfg, n_sym, fs, rng)
    y = np.zeros((cfg.n_ant, n), complex)
    sym_of = np.minimum(np.arange(n) // phy.N_SYM, n_sym - 1)
    for li, d in enumerate(delays):
        xs = np.concatenate([np.zeros(d, complex), x[: n - d]]) if d else x
        y += g[:, li, :][:, sym_of] * xs[None, :]
    if cfg.tone_db is not None:
        a = 10 ** (cfg.tone_db / 20) / np.sqrt(phy.N_FFT)
        y += a * np.exp(2j * np.pi * cfg.tone_bin * np.arange(n) / phy.N_FFT)[None, :]
    off = np.zeros(cfg.n_ant)
    if cfg.ant_offset_db:
        off[: len(cfg.ant_offset_db)] = cfg.ant_offset_db
    nvar = 10 ** (-(snr_db + off) / 10)
    w = (rng.standard_normal((cfg.n_ant, n)) + 1j * rng.standard_normal((cfg.n_ant, n))) / np.sqrt(2)
    y += np.sqrt(nvar)[:, None] * w
    return y, nvar
