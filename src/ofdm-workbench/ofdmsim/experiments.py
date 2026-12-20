# SPDX-License-Identifier: AGPL-3.0-or-later
"""Experiments that put a dB number on the causes ranked in docs/ENGINEERING-PLAN.md.

    python -I -m ofdmsim.experiments            # full run, writes results/ (several minutes)
    python -I -m ofdmsim.experiments --quick    # fewer seeds, coarser grid

Every number is the SNR (per-carrier Es/N0, dB) at which 2 % of 62-cell video units contain at
least one bit error, averaged over seeds. Lower is better; differences between rows are the dB a
change is worth *in this model*. They are not field numbers.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from . import channel, link, rx



def find_threshold(cfg: link.LinkCfg, seeds, lo=8.0, hi=45.0, step=0.5,
                   targets=(0.02, 0.10)) -> tuple[dict, list]:
    """Coarse pass (3 dB steps, mean of the first 3 seeds, always ending at `hi`) to bracket the
    loosest target, then a fine grid with all seeds, widened until every target is crossed inside
    it (or the search limits are reached)."""
    coarse = list(np.arange(lo, hi, 3.0)) + [hi]
    hit = None
    for x in coarse:
        if link.sweep(cfg, [x], seeds[:3])[0]["uer"] < max(targets):
            hit = x
            break
    if hit is None:
        return {t: float("nan") for t in targets}, []
    cache = {}

    def row(x):
        x = round(float(x), 3)
        if x not in cache:
            cache[x] = link.sweep(cfg, [x], seeds)[0]
        return cache[x]

    floor_lo = lo - 12
    a, b = max(floor_lo, hit - 4.5), min(hi, hit + 6.0)
    while True:
        rows = [row(x) for x in np.arange(a, b + 1e-9, step)]
        if rows[0]["uer"] < max(targets) and a > floor_lo:
            a = max(floor_lo, a - 3.0)
            continue
        if rows[-1]["uer"] >= min(targets) and b < hi:
            b = min(hi, b + 3.0)
            continue
        break
    return {t: link.threshold_snr(rows, t) for t in targets}, rows


def bootstrap_ci(rows: list, target: float, n_boot: int = 300, q=(5, 95)) -> tuple[float, float]:
    """Percentile CI of the threshold, resampling seeds (paired across SNR points)."""
    if not rows:
        return float("nan"), float("nan")
    per = np.array([r["uer_seeds"] for r in rows])           # (n_snr, n_seeds)
    rng = np.random.default_rng(12345)
    ths = []
    for _ in range(n_boot):
        pick = rng.integers(0, per.shape[1], per.shape[1])
        rr = [{"snr_db": r["snr_db"], "uer": float(per[i, pick].mean()), "units": r["units"]}
              for i, r in enumerate(rows)]
        ths.append(link.threshold_snr(rr, target))
    ths = np.array(ths)
    if np.isnan(ths).mean() > 0.05:
        return float(np.nanpercentile(ths, q[0])) if np.isfinite(ths).any() else float("nan"), float("nan")
    ths = np.where(np.isnan(ths), np.inf, ths)
    return float(np.percentile(ths, q[0])), float(np.percentile(ths, q[1]))


def _job(args):
    name, cfg, seeds, lo, step = args
    th, rows = find_threshold(cfg, seeds, lo=lo, step=step)
    ci = bootstrap_ci(rows, 0.02)
    return name, th, rows, ci


BASE = link.LinkCfg()
TODAY_RX = rx.RxCfg(est="roots", time="hold", eq="mmse", freq="linear")
KNOWN_RX = rx.RxCfg(est="known", time="hold", eq="mmse", freq="linear")
V4_RX = rx.RxCfg(est="known", time="interp", eq="zf", freq="linear")
BEST_RX = rx.RxCfg(est="known", time="interp", eq="zf", freq="lsfit")
BEST_AVG = rx.RxCfg(est="known", time="interp", t_avg=3, eq="zf", freq="lsfit")


def experiments() -> dict[str, list[tuple[str, link.LinkCfg, float]]]:
    awgn = channel.ChannelCfg()
    notch = channel.ChannelCfg(profile="two_ray")
    deep = channel.ChannelCfg(profile="tdl_long")

    def ric(fd, prof="tdl_short", n=1, k=6.0):
        return channel.ChannelCfg(profile=prof, fading=True, doppler_hz=fd, n_ant=n, k_factor_db=k)

    rx_rows = [("today-model: roots + hold + MMSE + linear", TODAY_RX),
               ("known signs (else same)", KNOWN_RX),
               ("known + time interp + ZF + linear", V4_RX),
               ("known + interp + ZF + LS delay fit", BEST_RX),
               ("  + 3-measurement centred time average", BEST_AVG)]
    E = {}
    E["E1 receiver, AWGN, 1 antenna, ideal front end"] = [
        (n, BASE.with_(ch=awgn, rxc=r), 12) for n, r in rx_rows]
    E["E2 receiver, multipath, 1 antenna"] = []
    for cname, ch in (("static 2-ray 333 ns", notch), ("static TDL to 1 us", deep),
                      ("Rician total K=6 dB, short TDL, 100 Hz", ric(100)),
                      ("Rician total K=6 dB, short TDL, 400 Hz", ric(400))):
        E["E2 receiver, multipath, 1 antenna"] += [
            (f"{cname}: {n}", BASE.with_(ch=ch, rxc=r), 12) for n, r in rx_rows[:4]]
    adc = BASE.with_(ch=awgn, rxc=BEST_RX, front="adc8")
    E["E3 8-bit dump level (per-component rms in LSB), AWGN"] = [
        (f"rms {r} LSB", adc.with_(rms_lsb=r), 12) for r in (0.75, 1.5, 3, 6, 12, 24, 40)
    ] + [("ideal (float)", BASE.with_(ch=awgn, rxc=BEST_RX), 12)]
    one = BASE.with_(ch=awgn, rxc=BEST_RX, front="adc8", rms_lsb=16)
    mrc = BASE.with_(ch=ric(50, n=4), rxc=BEST_RX, front="adc8", rms_lsb=16,
                     combine="mrc_wb", n_frames=2)
    good = mrc.with_(mrc_window=1024, mrc_align=True, mrc_marker=True)
    E["E4 6-bit host link (shift per frame)"] = [
        ("AWGN, 1 antenna: no 6-bit packing", one, 12),
        ("AWGN, 1 antenna: peak target 44 (today)", one.with_(pack="peak"), 12),
        ("AWGN, 1 antenna: rms target [6.2, 12.4)", one.with_(pack="rms"), 12),
        ("AWGN, 1 antenna: fine scale to rms 9.5", one.with_(pack="scale"), 12),
        ("MRC4 Rician total K=6 50 Hz: no 6-bit packing", good, 4),
        ("MRC4 Rician total K=6 50 Hz: peak target 44 (today)", good.with_(pack="peak"), 4),
        ("MRC4 Rician total K=6 50 Hz: rms target [6.2, 12.4)", good.with_(pack="rms"), 4),
        ("MRC4 Rician total K=6 50 Hz: fine scale to rms 9.5 (multiplier, not shift)", good.with_(pack="scale"), 4),
    ]
    key = "E5 antenna combining, 4 antennas, short TDL"
    E[key] = []
    blk8 = dict(mrc_block=8 * 1056, mrc_window=1024)
    for cname, ch in (("Rician total K=6 50 Hz", ric(50, n=4)),
                      ("Rician total K=6 300 Hz", ric(300, n=4)),
                      ("Rician total K=12 50 Hz (strong LOS)", ric(50, n=4, k=12.0)),
                      ("Rayleigh 50 Hz", ric(50, n=4, k=-30.0))):
        m = mrc.with_(ch=ch)
        E[key] += [
            (f"{cname}: one antenna", m.with_(combine="ant0"), 6),
            (f"{cname}: wideband MRC, 64-sample window per half frame, random phase per update", m, 2),
            (f"{cname}: same, phase aligned", m.with_(mrc_align=True), 2),
            (f"{cname}: same, phase aligned + host marker", m.with_(mrc_align=True, mrc_marker=True), 2),
            (f"{cname}: same + IIR memory", m.with_(mrc_align=True, mrc_marker=True, mrc_memory=0.25), 2),
            (f"{cname}: wideband MRC every 8 symbols, aligned, no marker", m.with_(mrc_align=True, **blk8), 2),
            (f"{cname}: wideband MRC every 8 symbols, aligned + marker", m.with_(mrc_align=True, mrc_marker=True, **blk8), 2),
            (f"{cname}: 2 eigen-beams + per-carrier MRC on host (PAIR-like)", m.with_(combine="pair2", **blk8), 2),
            (f"{cname}: per-carrier MRC of all 4 antennas (reference)", m.with_(combine="pcmrc"), 2),
        ]
    E["E6 truncation-bias tone (8-bit floor)"] = []
    for r in (3, 16):
        bias = BASE.with_(ch=awgn, rxc=BEST_RX, front="adc8", rms_lsb=r)
        E["E6 truncation-bias tone (8-bit floor)"] += [
            (f"rms {r}: bias at host DC (inside the hole)", bias, 12),
            (f"rms {r}: bias at bin -18.96 (500 kHz NCO, one sign)", bias.with_(adc_bias_bin=-18.96), 12),
            (f"rms {r}: bias at bin +18.96 (500 kHz NCO, other sign)", bias.with_(adc_bias_bin=18.96), 12),
            (f"rms {r}:   + per-frame DC removal", bias.with_(adc_bias_bin=-18.96, rx_dc=True), 12),
            (f"rms {r}:   + tone canceller at -18.96", bias.with_(adc_bias_bin=-18.96, tone_cancel_bin=-18.96), 12),
            (f"rms {r}: rounding quantiser (no bias)", bias.with_(adc_trunc="round"), 12),
        ]
    return E


def _fmt(v: float) -> str:
    if np.isnan(v):
        return "not reached by 45 dB"
    if np.isinf(v):
        return "below grid"
    return f"{v:.1f}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--out", default="results")
    ap.add_argument("--only", default="", help="substring of experiment names to run")
    a = ap.parse_args(argv)
    seeds = (1, 2, 3) if a.quick else tuple(range(1, 9))
    seeds_fading = tuple(range(1, 7)) if a.quick else tuple(range(1, 17))
    step = 1.0 if a.quick else 0.5
    E = experiments()
    jobs = []
    for ename, rows in E.items():
        if a.only and a.only not in ename:
            continue
        for name, cfg, lo in rows:
            fad = cfg.ch.fading
            jobs.append((f"{ename} | {name}", cfg, seeds_fading if fad else seeds, float(lo),
                         max(step, 1.0) if fad else step))
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as ex:
        res = list(ex.map(_job, jobs))
    os.makedirs(a.out, exist_ok=True)
    out = {}
    lines = ["# Results", "", f"static rows: {len(seeds)} seeds, {step} dB grid; fading rows: {len(seeds_fading)} "
             f"seeds (one channel draw each), 1 dB grid. Thresholds at 2 % and 10 % broken 62-cell "
             "units; CI = 5th..95th percentile of the 2 % threshold over a seed bootstrap.", ""]
    cur = None
    for key, th, rows, ci in res:
        ename, name = key.split(" | ", 1)
        if ename != cur:
            lines += ["", f"## {ename}", "",
                      "| configuration | SNR @ 2 % broken units (dB) | 90 % CI (seed bootstrap) | SNR @ 10 % (dB) |",
                      "|---|---|---|---|"]
            cur = ename
        lines.append(f"| {name} | {_fmt(th[0.02])} | {_fmt(ci[0])} .. {_fmt(ci[1])} | {_fmt(th[0.10])} |")
        out[key] = {"threshold_db": {str(k): v for k, v in th.items()}, "ci90_2pct": ci, "rows": rows}
    with open(os.path.join(a.out, "results.json"), "w") as f:
        json.dump(out, f, indent=1)
    with open(os.path.join(a.out, "RESULTS.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
