# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic OpenOFDM-like transmitter: carrier grid -> time-domain samples (unit-power cells)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import phy

# Gray-coded 16-QAM: per axis, bits (b0, b1) 00 -> -3, 01 -> -1, 11 -> +1, 10 -> +3.
_LEVELS = np.array([-3.0, -1.0, 3.0, 1.0])       # indexed by 2*b0 + b1
QAM_NORM = np.sqrt(10.0)                          # average power 1


def qam16_map(bits: np.ndarray) -> np.ndarray:
    """bits (..., 4) uint8 -> complex symbols (...), unit average power."""
    i = _LEVELS[2 * bits[..., 0] + bits[..., 1]]
    q = _LEVELS[2 * bits[..., 2] + bits[..., 3]]
    return (i + 1j * q) / QAM_NORM


def qam16_demap(z: np.ndarray) -> np.ndarray:
    """Hard decisions with FIXED thresholds (0 and +-2 in the unnormalised grid) -> bits (..., 4)."""
    s = z * QAM_NORM
    out = np.empty(z.shape + (4,), dtype=np.uint8)
    out[..., 0] = s.real > 0
    out[..., 1] = np.abs(s.real) < 2
    out[..., 2] = s.imag > 0
    out[..., 3] = np.abs(s.imag) < 2
    return out


@dataclass
class Burst:
    x: np.ndarray          # (n_sym * N_SYM,) complex time samples at the waveform rate
    grid: np.ndarray       # (n_sym, 889) transmitted carrier values
    bits: np.ndarray       # (n_sym, 889, 4) data bits (valid where a cell carries 16-QAM)
    sym0: int              # index of the first symbol (sets the scattered-pilot phase)

    @property
    def n_sym(self) -> int:
        return self.grid.shape[0]


def make_burst(n_sym: int, rng: np.random.Generator, sym0: int = 0) -> Burst:
    """n_sym symbols: scattered + continual pilots with known PRBS signs, 16-QAM everywhere else
    except the hole. The data link and the non-video carriers near DC also carry 16-QAM here
    (only their power matters; they are not scored)."""
    bits = rng.integers(0, 2, size=(n_sym, phy.N_CARRIERS, 4), dtype=np.uint8)
    grid = qam16_map(bits)
    grid[:, phy.HOLE] = 0.0
    grid[:, phy.CP_MASK] = phy.CP_AMPL * phy.PILOT_SIGN[phy.CP_MASK]
    for m in range(n_sym):
        sp = phy.SP_MASKS[(sym0 + m) % phy.SP_CYCLE]
        grid[m, sp] = phy.SP_BOOST * phy.PILOT_SIGN[sp]
    full = np.zeros((n_sym, phy.N_FFT), complex)
    full[:, phy.FFT_BIN] = grid
    t = np.fft.ifft(full, axis=1, norm="ortho")
    t = np.concatenate([t[:, -phy.N_CP:], t], axis=1)
    return Burst(x=t.reshape(-1), grid=grid, bits=bits, sym0=sym0)
