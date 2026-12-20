# SPDX-License-Identifier: AGPL-3.0-or-later
"""End-to-end link: TX -> channel -> goggle-radio model -> receiver -> metrics."""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np

from . import channel, phy, radio, rx, tx


@dataclass
class LinkCfg:
    ch: channel.ChannelCfg = field(default_factory=channel.ChannelCfg)
    rxc: rx.RxCfg = field(default_factory=rx.RxCfg)
    front: str = "float"          # 'float' (ideal) | 'adc8'
    rms_lsb: float = 16.0         # per-component rms at the 8-bit dump (set by the gain)
    adc_bias_bin: float = 0.0     # where the truncation bias lands (0 = host DC)
    adc_trunc: str = "floor"      # 'floor' (biased) | 'round'
    combine: str = "ant0"         # 'ant0' | 'mrc_wb' | 'pcmrc' | 'pair2'
    mrc_window: int = 64          # samples used per weight update
    mrc_block: int = 213 * phy.N_SYM   # weight update period (half a 720p60 frame)
    mrc_memory: float = 0.0
    mrc_align: bool = False
    mrc_marker: bool = False      # host told where combiner weights change (restart time fill)
    pack: str = "none"            # 'none' | 'peak' | 'rms' | 'scale'  (6-bit host link)
    rx_dc: bool = False           # per-frame mean removal
    tone_cancel_bin: float | None = None
    frame_syms: int = phy.SYMS_PER_FRAME_720P60
    n_frames: int = 1

    def with_(self, **kw) -> "LinkCfg":
        return replace(self, **kw)


def units_broken(err_cells: np.ndarray, cells_per_unit: int = phy.CELLS_PER_UNIT_720P60) -> np.ndarray:
    """err_cells: 1-D bool per video cell in transmission order -> bool per complete unit."""
    n = err_cells.size // cells_per_unit
    return err_cells[: n * cells_per_unit].reshape(n, cells_per_unit).any(axis=1)


def score(Z: np.ndarray, burst: tx.Burst) -> dict:
    bits_hat = rx.decide(Z)
    bit_err = 0
    n_bits = 0
    cell_err = []
    for m in range(burst.n_sym):
        vm = phy.VIDEO_MASKS[(burst.sym0 + m) % phy.SP_CYCLE]
        e = bits_hat[m, vm] != burst.bits[m, vm]
        bit_err += int(e.sum())
        n_bits += e.size
        cell_err.append(e.any(axis=1))
    ce = np.concatenate(cell_err)
    ub = units_broken(ce)
    return {
        "ber": bit_err / max(n_bits, 1),
        "uer": float(ub.mean()) if ub.size else float("nan"),
        "units": int(ub.size),
        "bits": n_bits,
    }


def run(cfg: LinkCfg, snr_db: float, seed: int = 1) -> dict:
    rng = np.random.default_rng(seed)
    n_sym = cfg.frame_syms * cfg.n_frames
    frame = cfg.frame_syms * phy.N_SYM
    burst = tx.make_burst(n_sym, rng, sym0=0)
    ya, _ = channel.apply(burst.x, snr_db, cfg.ch, rng)
    if cfg.front == "adc8":
        ya, _ = radio.adc(ya, cfg.rms_lsb, trunc=cfg.adc_trunc, bias_bin=cfg.adc_bias_bin)
    elif cfg.front != "float":
        raise ValueError(cfg.front)

    breaks = ()
    if cfg.mrc_marker or cfg.combine == "pair2":
        if cfg.mrc_block % phy.N_SYM:
            raise ValueError("markers need symbol-aligned weight updates")
        bs = cfg.mrc_block // phy.N_SYM
        breaks = tuple(range(bs, n_sym, bs))
    if cfg.combine in ("pcmrc", "pair2") and (cfg.pack != "none" or cfg.rx_dc
                                               or cfg.tone_cancel_bin is not None):
        raise ValueError("pack/rx_dc/tone_cancel are single-stream stages; not with pcmrc/pair2")
    if cfg.combine == "pcmrc":
        Z = rx.demod_pcmrc(ya, n_sym, burst.sym0, cfg.rxc)
        return score(Z, burst)
    if cfg.combine == "pair2":
        yb = radio.beams_time(ya, cfg.mrc_block, cfg.mrc_window, 2)
        Z = rx.demod_pcmrc(yb, n_sym, burst.sym0, cfg.rxc, breaks)
        return score(Z, burst)
    if cfg.combine == "ant0":
        y = ya[0]
    elif cfg.combine == "mrc_wb":
        y = radio.mrc_time(ya, cfg.mrc_block, cfg.mrc_window, cfg.mrc_memory, cfg.mrc_align,
                           rng=None if cfg.mrc_align else rng)
    else:
        raise ValueError(cfg.combine)
    if cfg.pack != "none":
        y, _ = radio.pack6(y, frame, cfg.pack)
    if cfg.rx_dc:
        y = radio.remove_frame_mean(y, frame)
    if cfg.tone_cancel_bin is not None:
        y = radio.cancel_tone(y, cfg.tone_cancel_bin, frame)
    Z = rx.demod(y, n_sym, burst.sym0, cfg.rxc, breaks)
    return score(Z, burst)


def sweep(cfg: LinkCfg, snrs, seeds=(1,)) -> list[dict]:
    """Mean BER/UER over seeds (common random numbers: seed k gives the same data, channel and
    noise draw in every configuration). Per-seed UER kept for confidence intervals."""
    rows = []
    for s in snrs:
        per = [run(cfg, s, seed=sd) for sd in seeds]
        rows.append({
            "snr_db": float(s),
            "ber": float(np.mean([r["ber"] for r in per])),
            "uer": float(np.mean([r["uer"] for r in per])),
            "uer_seeds": [r["uer"] for r in per],
            "units": int(sum(r["units"] for r in per)),
        })
    return rows


def threshold_snr(rows: list[dict], target: float = 0.02, key: str = "uer") -> float:
    """SNR where `key` first falls below `target`, log-linear interpolation. A zero is clamped to
    the resolution floor 0.5/units. nan if never crossed; -inf if already below at the first row."""
    def lg(r):
        floor = 0.5 / max(r.get("units", 0), 1) if r.get("units") else 1e-6
        return np.log10(max(r[key], floor))
    for a, b in zip(rows, rows[1:]):
        if a[key] >= target > b[key]:
            la, lb, lt = lg(a), lg(b), np.log10(target)
            if la == lb:
                return a["snr_db"]
            return a["snr_db"] + (b["snr_db"] - a["snr_db"]) * (la - lt) / (la - lb)
    if rows and rows[0][key] < target:
        return float("-inf")
    return float("nan")
