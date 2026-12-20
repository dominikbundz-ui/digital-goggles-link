# SPDX-License-Identifier: AGPL-3.0-or-later
"""Goggle-radio model between the antennas and the host decoder.

A behavioural model of the chain described in docs/ENGINEERING-PLAN.md, not a copy of the hook:
  8-bit per-antenna dump (floor truncation, clipping)  ->  time-domain combining (wideband MRC
  with block weights, or one antenna)  ->  6-bit packing with a per-frame power-of-two shift.
Every number that the real code fixes (window lengths, thresholds) is a parameter here.
"""
from __future__ import annotations

import numpy as np

from . import phy


def _mix(y: np.ndarray, bins: float) -> np.ndarray:
    n = y.shape[-1]
    return y * np.exp(2j * np.pi * bins * np.arange(n) / phy.N_FFT)


def adc(y: np.ndarray, rms_lsb: float, bits: int = 8, trunc: str = "floor",
        bias_bin: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """Scale each antenna so its per-component rms is `rms_lsb` (an ideal level setting, i.e.
    the gain an AGC would choose), then quantise to signed `bits` with clipping.

    trunc='floor' reproduces the -0.5 LSB bias of a truncating quantiser on I and Q, which is a
    tone at `bias_bin` (0 = host DC; +-18.96 bins if truncation happens before a 500 kHz NCO
    shift, the sign depending on the shift direction, which is unresolved).
    Returns (samples in LSB as complex float, per-antenna scale applied).
    """
    lo, hi = -(2 ** (bits - 1)), 2 ** (bits - 1) - 1
    p = np.mean(np.abs(y) ** 2, axis=-1, keepdims=True) / 2
    scale = rms_lsb / np.sqrt(p)
    z = y * scale
    if bias_bin:
        z = _mix(z, -bias_bin)
    if trunc == "floor":
        q = np.clip(np.floor(z.real), lo, hi) + 1j * np.clip(np.floor(z.imag), lo, hi)
    elif trunc == "round":
        q = np.clip(np.round(z.real), lo, hi) + 1j * np.clip(np.round(z.imag), lo, hi)
    else:
        raise ValueError(trunc)
    if bias_bin:
        q = _mix(q, bias_bin)
    return q, scale[..., 0]


def mrc_weights(x: np.ndarray) -> np.ndarray:
    """Dominant eigenvector of the sample covariance (equal-noise MRC), unit norm."""
    r = x @ x.conj().T / x.shape[1]
    _, v = np.linalg.eigh(r)
    return v[:, -1]


def mrc_time(x: np.ndarray, block: int, window: int, memory: float = 0.0,
             align_phase: bool = False, rng: np.random.Generator | None = None) -> np.ndarray:
    """Wideband MRC in the time domain, one weight per antenna for the whole band.

    Weights for each block come from `window` samples at the start of that block.
      memory=0, align_phase=False: recomputed with no memory. With `rng`, each block's weights get
        a random common phase (worst case for an eigen-solver whose phase is arbitrary); without
        it, LAPACK's convention references the phase to antenna 0.
      memory>0: covariance IIR update weight, R += (R_new - R) * memory (smaller = longer memory).
      align_phase: rotate new weights to the previous ones so the output phase is continuous.
    """
    a, n = x.shape
    out = np.empty(n, complex)
    r_acc = None
    w_prev = None
    for s in range(0, n, block):
        seg = x[:, s: s + window]
        r_new = seg @ seg.conj().T / seg.shape[1]
        r_acc = r_new if (r_acc is None or memory <= 0) else r_acc + (r_new - r_acc) * memory
        _, v = np.linalg.eigh(r_acc)
        w = v[:, -1]
        if align_phase and w_prev is not None:
            w = w * np.exp(-1j * np.angle(np.vdot(w_prev, w)))
        elif not align_phase and rng is not None:
            w = w * np.exp(2j * np.pi * rng.uniform())
        w_prev = w
        out[s: s + block] = w.conj() @ x[:, s: s + block]
    return out


def beams_time(x: np.ndarray, block: int, window: int, n_beams: int = 2) -> np.ndarray:
    """Project the antennas onto the `n_beams` strongest eigen-beams of the covariance, per block
    (a PAIR-like reduction: fewer streams to the host, per-carrier combining done there).
    Beam order and phase may change at block boundaries; the host must know where (markers)."""
    a, n = x.shape
    out = np.empty((n_beams, n), complex)
    for s in range(0, n, block):
        seg = x[:, s: s + window]
        _, v = np.linalg.eigh(seg @ seg.conj().T / seg.shape[1])
        w = v[:, ::-1][:, :n_beams]
        out[:, s: s + block] = w.conj().T @ x[:, s: s + block]
    return out


def pack6(y: np.ndarray, frame: int, method: str = "peak", hi: float = 44.0,
          rms_lo: float = 6.2, bits: int = 6,
          sigma: float = 9.5) -> tuple[np.ndarray, np.ndarray]:
    """Per-frame right shift s and 6-bit truncation; returns (rescaled samples y_q * 2**s, shifts).

    The shift for frame f is chosen from frame f-1 (frame 0 uses itself), on a 1-in-16 subsample.
      method='peak': smallest s with max(|I|,|Q|) >> s <= hi  (hi=44 > full scale 31 by design)
      method='rms' : s with per-component rms >> s inside [rms_lo, 2*rms_lo)
      method='scale': any real scale (a fixed-point multiplier, not a shift) putting the rms at
                      `sigma`; returned "shifts" are then log2 of the divisor (fractional)
    """
    lo_q, hi_q = -(2 ** (bits - 1)), 2 ** (bits - 1) - 1
    out = np.empty_like(y)
    shifts = []
    prev = y[:frame]
    for f in range(0, y.size, frame):
        sub = prev[::16]
        if method == "peak":
            pk = max(np.abs(sub.real).max(), np.abs(sub.imag).max(), 1e-9)
            s = max(0, int(np.ceil(np.log2(pk / hi))))
        elif method == "rms":
            rms = np.sqrt(np.mean(np.abs(sub) ** 2) / 2)
            s = int(np.floor(np.log2(max(rms, 1e-9) / rms_lo)))
            s = max(s, -8)
        elif method == "scale":
            rms = np.sqrt(np.mean(np.abs(sub) ** 2) / 2)
            s = float(np.log2(max(rms, 1e-9) / sigma))
        else:
            raise ValueError(method)
        seg = y[f: f + frame] / 2.0 ** s
        q = np.clip(np.floor(seg.real), lo_q, hi_q) + 1j * np.clip(np.floor(seg.imag), lo_q, hi_q)
        out[f: f + frame] = q * 2.0 ** s
        shifts.append(s)
        prev = y[f: f + frame]
    return out, np.asarray(shifts)


def remove_frame_mean(y: np.ndarray, frame: int) -> np.ndarray:
    """Per-frame DC removal (what the mod calls RX_DC)."""
    out = y.copy()
    for f in range(0, y.size, frame):
        out[f: f + frame] -= out[f: f + frame].mean()
    return out


def cancel_tone(y: np.ndarray, bins: float, frame: int) -> np.ndarray:
    """Estimate a complex tone at a known frequency per frame and subtract it (WP6 sketch)."""
    out = y.copy()
    n = np.arange(y.size)
    e = np.exp(2j * np.pi * bins * n / phy.N_FFT)
    for f in range(0, y.size, frame):
        sl = slice(f, f + frame)
        a = np.vdot(e[sl], y[sl]) / e[sl].size
        out[sl] -= a * e[sl]
    return out
