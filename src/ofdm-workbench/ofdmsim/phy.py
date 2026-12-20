# SPDX-License-Identifier: AGPL-3.0-or-later
"""OpenOFDM physical-layer constants and carrier map, written from docs/OPENOFDM-PHY.md.

Clean-room: no decoder code or captured tables were copied. Where the real value is not known
to us (continual-pilot positions, exact PRBS bit order, the video XOR table) a documented
placeholder is used; none of these change bit-error statistics, only bit-exactness against a
real transmitter.
"""
from __future__ import annotations

import numpy as np

N_FFT = 1024
N_CP = 32
N_SYM = N_FFT + N_CP              # samples per OFDM symbol
FS_WIDE = 27e6                    # wide mode sample rate
FS_NARROW = 17e6                  # narrow mode sample rate

K_MIN, K_MAX = -444, 444
K = np.arange(K_MIN, K_MAX + 1)   # all 889 carrier indices
N_CARRIERS = K.size
HOLE = (K >= -8) & (K <= 3)       # nothing transmitted here (host DC sits inside)
DATALINK = (K >= -11) & (K <= -9) # QPSK + convolutional code, not modelled bit-exactly
VIDEO_MIN_ABS_K = 12

SP_BOOST = 4.0 / 3.0              # scattered-pilot amplitude
SP_CYCLE = 4                      # scattered pilots repeat every 4 symbols
CP_AMPL = 1.0                     # continual-pilot amplitude

CELLS_PER_UNIT_720P60 = 62        # 16x8 DCT unit budget in 720p60
SYMS_PER_FRAME_720P60 = 426       # +1 every 7th frame (ignored here)


def pilot_prbs(n: int = N_CARRIERS, seed: int = 0x2B1) -> np.ndarray:
    """Pilot sign bits, s[n] = s[n-2] xor s[n-11] (the 1 + x^2 + x^11 family), one per carrier.

    The first 11 bits are the seed, LSB first. The bit order is our convention and is NOT verified
    against a capture; any fixed known sequence gives the same statistics in simulation.
    """
    s = np.zeros(n, dtype=np.uint8)
    for i in range(min(11, n)):
        s[i] = (seed >> i) & 1
    for i in range(11, n):
        s[i] = s[i - 2] ^ s[i - 11]
    return s


PRBS = pilot_prbs()
PILOT_SIGN = 1.0 - 2.0 * PRBS.astype(float)       # +1 / -1 per carrier index (K - K_MIN)

# Scattered pilot grid: K = 4 (mod 8), i.e. (K - K_MIN) % 8 == 0  -> 112 places.
SP_GRID = (K - K_MIN) % 8 == 0
SP_INDEX = np.flatnonzero(SP_GRID)                 # carrier indices of the 112 places
SP_J = (K[SP_INDEX] - K_MIN) // 8                  # 0..111


def _continual_pilots() -> np.ndarray:
    """24 continual-pilot places. PLACEHOLDER positions (the real ones live in a GPL table we did
    not copy): asymmetric, off the scattered grid, outside |K| < 12."""
    rng = np.random.default_rng(24)
    ok = np.flatnonzero(~SP_GRID & (np.abs(K) >= VIDEO_MIN_ABS_K))
    return np.sort(rng.choice(ok, 24, replace=False))


CP_INDEX = _continual_pilots()
CP_MASK = np.zeros(N_CARRIERS, bool)
CP_MASK[CP_INDEX] = True


def sp_mask(m: int) -> np.ndarray:
    """Scattered pilots active in symbol m (28 per symbol, 27 when one falls in the hole)."""
    mask = np.zeros(N_CARRIERS, bool)
    idx = SP_INDEX[SP_J % SP_CYCLE == m % SP_CYCLE]
    mask[idx] = True
    mask &= ~HOLE
    return mask


SP_MASKS = np.stack([sp_mask(m) for m in range(SP_CYCLE)])          # (4, 889)
VIDEO_MASKS = np.stack([
    ~SP_MASKS[c] & ~CP_MASK & ~HOLE & ~DATALINK & (np.abs(K) >= VIDEO_MIN_ABS_K)
    for c in range(SP_CYCLE)
])                                                                    # (4, 889)
ACTIVE = ~HOLE                                                        # every non-hole carrier
FFT_BIN = np.mod(K, N_FFT)                                            # carrier -> FFT bin
NOISE_BINS = np.flatnonzero(HOLE & (np.abs(K) >= 3))                  # empty bins away from DC


def describe() -> dict:
    return {
        "carriers": int(N_CARRIERS),
        "hole": int(HOLE.sum()),
        "scattered_places": int(SP_GRID.sum()),
        "scattered_per_symbol": [int(SP_MASKS[c].sum()) for c in range(SP_CYCLE)],
        "continual": int(CP_MASK.sum()),
        "video_cells_per_symbol": [int(VIDEO_MASKS[c].sum()) for c in range(SP_CYCLE)],
        "subcarrier_spacing_hz_wide": FS_WIDE / N_FFT,
    }
