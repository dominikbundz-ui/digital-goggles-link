# SPDX-License-Identifier: AGPL-3.0-or-later
"""Host receivers: FFT, scattered-pilot channel estimation, equalisation, 16-QAM slicing.

Symbol timing is ideal (genie alignment) and there is no carrier-frequency offset: these models
isolate channel estimation, combining, quantisation and slicing, which is where the plan's
range causes live. Two estimator families:

  est='roots' : squares each comb pilot, fills in time, takes the principal square root and
                resolves the sign by a sequential nearest-neighbour unwrap across the 8-carrier
                grid on each side of the DC hole, with one sign vote per symbol and side on the continual
                pilots (the most favourable version of this method we could build). A model of the 'squared pilots + half-angle roots'
                approach described for the Flown host path and the on-chip DSP demod.
  est='known' : divides each pilot by its known PRBS sign (what v4 does).

Time handling: 'hold' uses the latest measurement of each of the 112 comb places (causal, up
to 3 symbols old); 'interp' interpolates linearly in time between measurements, optionally after
averaging `t_avg` consecutive measurements of the same place (non-causal, a few symbols delay).
Frequency: 'linear' interpolation between the 8-carrier grid, or 'lsfit', a least-squares fit of
a delay-limited channel (an idealised version of FIR/Wiener interpolation tables).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import phy, tx


@dataclass
class RxCfg:
    est: str = "known"         # 'known' | 'roots'
    time: str = "interp"       # 'hold' | 'interp'
    t_avg: int = 1             # measurements of one comb place averaged before interpolation
    eq: str = "zf"             # 'zf' (unbiased) | 'mmse' (biased toward the origin)
    freq: str = "lsfit"        # 'linear' | 'lsfit' (delay-limited least-squares fit)


def fft_grid(y: np.ndarray, n_sym: int) -> np.ndarray:
    """(n_sym*N_SYM,) or (A, n_sym*N_SYM) -> (n_sym, 889) or (A, n_sym, 889)."""
    lead = y.shape[:-1]
    s = y[..., : n_sym * phy.N_SYM].reshape(lead + (n_sym, phy.N_SYM))[..., phy.N_CP:]
    f = np.fft.fft(s, axis=-1, norm="ortho")
    return f[..., phy.FFT_BIN]


def noise_from_hole(Y: np.ndarray) -> float:
    """Noise variance from the empty carriers of the DC hole (away from host DC)."""
    return float(np.mean(np.abs(Y[..., phy.NOISE_BINS]) ** 2))


def _comb_measurements(Y: np.ndarray, sym0: int, est: str) -> np.ndarray:
    """(n_sym, 112) comb samples measured in each symbol, NaN elsewhere.
    est='known': channel samples (pilot / known sign). est='roots': SQUARED channel samples
    (pilot^2), so the sign is lost and must be recovered after time filling."""
    n_sym = Y.shape[0]
    H = np.full((n_sym, phy.SP_INDEX.size), np.nan + 0j)
    for m in range(n_sym):
        c = (sym0 + m) % phy.SP_CYCLE
        sel = (phy.SP_J % phy.SP_CYCLE == c) & ~phy.HOLE[phy.SP_INDEX]
        idx = phy.SP_INDEX[sel]
        r = Y[m, idx] / phy.SP_BOOST
        if est == "known":
            H[m, np.flatnonzero(sel)] = r * phy.PILOT_SIGN[idx]
        elif est == "roots":
            H[m, np.flatnonzero(sel)] = r * r
        else:
            raise ValueError(est)
    return H


def _roots_unwrap(H2: np.ndarray) -> np.ndarray:
    """Principal square root of squared comb samples, sign chosen by a sequential nearest-neighbour
    unwrap across the 8-carrier grid (the most favourable spacing for this method). The unwrap
    runs separately on each side of the DC hole (the hole place is never measured), and each side
    gets its own sign vote later. Inherent to the method: one wrong decision inside a side flips
    every later place on that side until the vote."""
    h = np.sqrt(H2)
    for i in range(1, h.shape[1]):
        if not (_KEEP[i] and _KEEP[i - 1]):
            continue                                 # never compare across the hole
        flip = np.abs(h[:, i] - h[:, i - 1]) > np.abs(h[:, i] + h[:, i - 1])
        h[flip, i] = -h[flip, i]
    return h


def _time_fill(H: np.ndarray, mode: str, t_avg: int) -> np.ndarray:
    """Fill every symbol for each comb place. t_avg (odd) averages that many consecutive
    measurements of a place, centred, normalised by the samples actually present at the edges."""
    if t_avg < 1 or t_avg % 2 == 0:
        raise ValueError("t_avg must be odd")
    if mode == "hold" and t_avg > 1:
        raise ValueError("hold is causal; averaging needs future samples")
    n_sym, P = H.shape
    out = np.empty_like(H)
    half = t_avg // 2
    for p in range(P):
        col = H[:, p]
        have = np.flatnonzero(~np.isnan(col))
        if have.size == 0:
            out[:, p] = np.nan
            continue
        v = col[have]
        if t_avg > 1:
            c = np.concatenate([[0], np.cumsum(v)])
            i = np.arange(v.size)
            lo = np.maximum(i - half, 0)
            hi = np.minimum(i + half + 1, v.size)
            v = (c[hi] - c[lo]) / (hi - lo)
        if mode == "hold":
            pos = np.searchsorted(have, np.arange(n_sym), side="right") - 1
            pos = np.clip(pos, 0, have.size - 1)
            out[:, p] = v[pos]
        elif mode == "interp":
            t = np.arange(n_sym)
            out[:, p] = np.interp(t, have, v.real) + 1j * np.interp(t, have, v.imag)
        else:
            raise ValueError(mode)
    return out


def _time_fill_segments(H: np.ndarray, mode: str, t_avg: int, breaks=()) -> np.ndarray:
    """Time fill restarted at each symbol index in `breaks`, where the effective channel steps
    (a combiner weight change the host has been told about). Without breaks, interpolation runs
    straight across such steps."""
    edges = [0]
    for b in sorted(b for b in breaks if 0 < b < H.shape[0]):
        if b - edges[-1] >= 2 * phy.SP_CYCLE:        # every comb place measured at least twice
            edges.append(b)
    if len(edges) > 1 and H.shape[0] - edges[-1] < 2 * phy.SP_CYCLE:
        edges.pop()                                  # merge a short tail into the previous segment
    edges.append(H.shape[0])
    return np.concatenate([_time_fill(H[a:b], mode, t_avg) for a, b in zip(edges, edges[1:])])


_KEEP = ~phy.HOLE[phy.SP_INDEX]
_XK = phy.K[phy.SP_INDEX][_KEEP]


def _freq_linear(Hc: np.ndarray) -> np.ndarray:
    """(n_sym, 112) -> (n_sym, 889) linear interpolation in frequency (hole place excluded)."""
    out = np.empty((Hc.shape[0], phy.N_CARRIERS), complex)
    for m in range(Hc.shape[0]):
        h = Hc[m, _KEEP]
        out[m] = np.interp(phy.K, _XK, h.real) + 1j * np.interp(phy.K, _XK, h.imag)
    return out


def lsfit_matrix(d_lo: int = 0, d_hi: int = 40, ridge: float = 1e-4) -> np.ndarray:
    """(111, 889) matrix: ridge-regularised least-squares fit of a delay-limited channel
    H(k) = sum_d c_d exp(-j 2 pi k d / N), d in [d_lo, d_hi), to the comb samples, evaluated on
    every carrier. The window assumes genie timing (no pre-echo) and echoes inside the 32-sample
    CP plus margin. Not exact: the band covers 889/1024 of the circle, so the basis is not
    orthogonal; tests pin the noiseless error floor and the noise gain (better mid-band than at
    the band edges)."""
    d = np.arange(d_lo, d_hi)
    A = np.exp(-2j * np.pi * np.outer(_XK, d) / phy.N_FFT)
    B = np.exp(-2j * np.pi * np.outer(phy.K, d) / phy.N_FFT)
    G = A.conj().T @ A
    P = np.linalg.solve(G + ridge * np.trace(G).real / d.size * np.eye(d.size), A.conj().T)
    return (B @ P).T


_LSFIT = lsfit_matrix()


def _freq_interp(Hc: np.ndarray, mode: str) -> np.ndarray:
    if mode == "linear":
        return _freq_linear(Hc)
    if mode == "lsfit":
        return Hc[:, _KEEP] @ _LSFIT
    raise ValueError(mode)


_PLACE_K = phy.K[phy.SP_INDEX]


def _side_sign_vote(Y: np.ndarray, Hp: np.ndarray) -> np.ndarray:
    """Resolve the sign ambiguity of root-based comb estimates with the continual pilots, one vote
    per symbol and per side of the DC hole (the unwrap cannot cross it). Each side's comb places
    are linearly interpolated to that side's continual pilots and correlated with their known
    values; the side's places are flipped when the correlation is negative."""
    out = Hp.copy()
    ref = phy.CP_AMPL * phy.PILOT_SIGN
    for left in (True, False):
        pl = _KEEP & ((_PLACE_K < -8) if left else (_PLACE_K > 3))
        cp = phy.CP_MASK & ((phy.K < -8) if left else (phy.K > 3))
        xk, kc = _PLACE_K[pl], phy.K[cp]
        for m in range(Hp.shape[0]):
            h = Hp[m, pl]
            hc = np.interp(kc, xk, h.real) + 1j * np.interp(kc, xk, h.imag)
            if np.sum((Y[m, cp] * np.conj(hc) * ref[cp]).real) < 0:
                out[m, pl] = -h
    return out


def estimate(Y: np.ndarray, sym0: int, cfg: RxCfg, breaks=()) -> np.ndarray:
    Hm = _time_fill_segments(_comb_measurements(Y, sym0, cfg.est), cfg.time, cfg.t_avg, breaks)
    if cfg.est == "roots":
        Hm = _side_sign_vote(Y, _roots_unwrap(Hm))
    return _freq_interp(Hm, cfg.freq)


def equalise(Y: np.ndarray, H: np.ndarray, nvar: float, eq: str) -> np.ndarray:
    if eq == "zf":
        return Y / np.where(np.abs(H) > 1e-12, H, 1e-12)
    if eq == "mmse":
        return Y * np.conj(H) / (np.abs(H) ** 2 + nvar)
    raise ValueError(eq)


def demod(y: np.ndarray, n_sym: int, sym0: int, cfg: RxCfg, breaks=()) -> np.ndarray:
    """Single stream -> equalised carrier grid (n_sym, 889)."""
    Y = fft_grid(y, n_sym)
    H = estimate(Y, sym0, cfg, breaks)
    return equalise(Y, H, noise_from_hole(Y), cfg.eq)


def demod_pcmrc(ya: np.ndarray, n_sym: int, sym0: int, cfg: RxCfg, breaks=()) -> np.ndarray:
    """Per-carrier MRC over antennas (each antenna FFT'd and estimated separately, noise-weighted
    by its own hole-bin noise). The reference the wideband time-domain combiner is compared to."""
    num = 0
    den = 0
    for a in range(ya.shape[0]):
        Y = fft_grid(ya[a], n_sym)
        H = estimate(Y, sym0, cfg, breaks)
        nv = max(noise_from_hole(Y), 1e-12)
        num = num + np.conj(H) * Y / nv
        den = den + np.abs(H) ** 2 / nv
    return num / np.maximum(den, 1e-12)


def decide(Z: np.ndarray) -> np.ndarray:
    return tx.qam16_demap(Z)
