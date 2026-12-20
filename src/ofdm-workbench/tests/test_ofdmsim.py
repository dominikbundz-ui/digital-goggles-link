# SPDX-License-Identifier: AGPL-3.0-or-later
import os
import sys

import numpy as np
import pytest
from scipy.special import erfc

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from ofdmsim import channel, link, phy, radio, rx, tx  # noqa: E402


def test_prbs_period_and_balance():
    s = phy.pilot_prbs(4094)
    assert np.array_equal(s[:2047], s[2047:])            # maximal length 2^11 - 1
    for p in range(1, 2047):
        if np.array_equal(s[:200], s[p:p + 200]):
            pytest.fail(f"shorter period {p}")
    assert int(s[:2047].sum()) == 1024                    # m-sequence balance


def test_carrier_map():
    d = phy.describe()
    assert d["carriers"] == 889 and d["hole"] == 12 and d["scattered_places"] == 112
    assert d["scattered_per_symbol"] == [28, 28, 28, 27]   # K=-4 lies in the hole
    assert d["continual"] == 24
    spaced = np.diff(phy.K[phy.SP_MASKS[0]])
    assert set(spaced) == {32}
    for c in range(4):
        assert not (phy.VIDEO_MASKS[c] & (phy.SP_MASKS[c] | phy.CP_MASK | phy.HOLE)).any()
        assert (np.abs(phy.K[phy.VIDEO_MASKS[c]]) >= 12).all()


def test_qam_roundtrip_and_power():
    rng = np.random.default_rng(0)
    b = rng.integers(0, 2, (10000, 4), dtype=np.uint8)
    z = tx.qam16_map(b)
    assert np.array_equal(tx.qam16_demap(z), b)
    assert abs(np.mean(np.abs(z) ** 2) - 1) < 0.02
    # Gray: nearest neighbours differ by one bit
    pts = tx.qam16_map(np.array([[i >> 3 & 1, i >> 2 & 1, i >> 1 & 1, i & 1] for i in range(16)], np.uint8))
    d = np.abs(pts[:, None] - pts[None])
    dmin = d[d > 0].min()
    for i in range(16):
        for j in range(16):
            if abs(d[i, j] - dmin) < 1e-9:
                assert bin(i ^ j).count("1") == 1


@pytest.mark.parametrize("est", ["known", "roots"])
def test_noiseless_is_error_free(est):
    cfg = link.LinkCfg(rxc=rx.RxCfg(est=est), frame_syms=60)
    r = link.run(cfg, 80.0)
    assert r["ber"] == 0.0 and r["uer"] == 0.0


def test_noiseless_multipath_known_signs():
    cfg = link.LinkCfg(ch=channel.ChannelCfg(profile="tdl_short"), frame_syms=60)
    assert link.run(cfg, 80.0)["ber"] == 0.0


def test_genie_ber_matches_theory():
    rng = np.random.default_rng(3)
    b = tx.make_burst(200, rng)
    for snr in (12.0, 15.0):
        y, _ = channel.apply(b.x, snr, channel.ChannelCfg(), rng)
        Y = rx.fft_grid(y[0], 200)
        th = 3 / 8 * erfc(np.sqrt(10 ** (snr / 10) / 10))
        ber = link.score(Y, b)["ber"]
        assert abs(ber - th) / th < 0.1, (snr, ber, th)


def test_hole_noise_estimate():
    rng = np.random.default_rng(4)
    b = tx.make_burst(200, rng)
    y, nv = channel.apply(b.x, 10.0, channel.ChannelCfg(), rng)
    est = rx.noise_from_hole(rx.fft_grid(y[0], 200))
    assert abs(est / nv[0] - 1) < 0.1


def test_deterministic():
    cfg = link.LinkCfg(frame_syms=60)
    assert link.run(cfg, 18.0, seed=7) == link.run(cfg, 18.0, seed=7)


def test_floor_bias_and_round():
    rng = np.random.default_rng(5)
    y = (rng.standard_normal(200000) + 1j * rng.standard_normal(200000))[None]
    qf, _ = radio.adc(y, 4.0, trunc="floor")
    qr, _ = radio.adc(y, 4.0, trunc="round")
    assert abs(qf.mean().real + 0.5) < 0.03 and abs(qf.mean().imag + 0.5) < 0.03
    assert abs(qr.mean()) < 0.03


def test_bias_moves_with_nco():
    rng = np.random.default_rng(6)
    n = 1056 * 50
    y = (rng.standard_normal(n) + 1j * rng.standard_normal(n))[None]
    q, _ = radio.adc(y, 4.0, bias_bin=-19.0)
    spec = np.abs(np.fft.fft(q[0][: 1024 * 50].reshape(50, 1024), axis=1)).mean(0)
    assert np.argmax(spec) == 1024 - 19


def test_pack6_rms_range_and_peak_rule():
    rng = np.random.default_rng(8)
    y = 37.0 * (rng.standard_normal(40000) + 1j * rng.standard_normal(40000))
    _, s = radio.pack6(y, 10000, "rms")
    rms = 37.0 / 2.0 ** s
    assert ((rms >= 6.2 * 0.95) & (rms < 12.4 * 1.05)).all()
    _, s = radio.pack6(y, 10000, "peak")
    sub = y[:10000][::16]
    pk = max(np.abs(sub.real).max(), np.abs(sub.imag).max())
    assert pk / 2.0 ** s[0] <= 44 < pk / 2.0 ** (s[0] - 1)


def test_mrc_gain_four_antennas():
    """4 equal-SNR antennas with random fixed phases: wideband MRC gives ~6 dB."""
    rng = np.random.default_rng(9)
    b = tx.make_burst(100, rng)
    y, nv = channel.apply(b.x, 0.0, channel.ChannelCfg(n_ant=4), rng)
    y = y * np.exp(1j * rng.uniform(0, 2 * np.pi, 4))[:, None]
    yc = radio.mrc_time(y, block=y.shape[1], window=y.shape[1], align_phase=True)
    s_in = np.mean(np.abs(b.x) ** 2)
    noise_in = nv[0]
    # project combined output on the clean signal to separate signal and noise
    a = np.vdot(b.x, yc) / np.vdot(b.x, b.x)
    noise_out = np.mean(np.abs(yc - a * b.x) ** 2)
    gain_db = 10 * np.log10((abs(a) ** 2 * s_in / noise_out) / (s_in / noise_in))
    assert 5.5 < gain_db < 6.5


def test_tone_canceller_removes_tone():
    rng = np.random.default_rng(10)
    b = tx.make_burst(100, rng)
    cfg = channel.ChannelCfg(tone_db=10.0, tone_bin=-18.96)
    y, _ = channel.apply(b.x, 60.0, cfg, rng)
    yc = radio.cancel_tone(y[0], -18.96, y.shape[1])
    resid = np.mean(np.abs(yc - b.x) ** 2)
    assert resid < 1e-4


def test_threshold_interpolation():
    rows = [{"snr_db": 10, "uer": 0.2}, {"snr_db": 11, "uer": 0.02}, {"snr_db": 12, "uer": 0.002}]
    assert abs(link.threshold_snr(rows) - 11.0) < 1e-9
    rows = [{"snr_db": 10, "uer": 0.1}, {"snr_db": 11, "uer": 0.001}]
    exp = 10 + (np.log10(0.1) - np.log10(0.02)) / (np.log10(0.1) - np.log10(0.001))
    assert abs(link.threshold_snr(rows) - exp) < 1e-9
    # zero is clamped to the resolution floor, not to 1e-9
    rows = [{"snr_db": 16, "uer": 0.05, "units": 1000}, {"snr_db": 16.5, "uer": 0.0, "units": 1000}]
    th = link.threshold_snr(rows)
    assert 16.05 < th < 16.5


def test_find_threshold_on_synthetic_curve(monkeypatch):
    from ofdmsim import experiments

    def fake_run(cfg, snr, seed=1):
        return {"ber": 0.0, "uer": float(10 ** (-(snr - 20.0) / 2)) if snr > 20 else 1.0, "units": 10 ** 6}
    monkeypatch.setattr(link, "run", fake_run)
    th, rows = experiments.find_threshold(link.LinkCfg(), (1, 2), lo=8, hi=45, step=0.5)
    exp2 = 20 + 2 * np.log10(50)        # uer = 0.02
    assert abs(th[0.02] - exp2) < 0.05 and abs(th[0.10] - 22.0) < 0.05

    monkeypatch.setattr(link, "run", lambda cfg, snr, seed=1: {"ber": 0, "uer": 0.03, "units": 10})
    th, _ = experiments.find_threshold(link.LinkCfg(), (1,), lo=8, hi=45)
    assert np.isnan(th[0.02])            # error floor above 2 %: reported as not reached


def test_time_fill_centred_average_on_ramp():
    n = 41
    H = np.full((n, 1), np.nan + 0j)
    H[::4, 0] = np.arange(0, n, 4)
    for t_avg in (1, 3, 5):
        out = rx._time_fill(H, "interp", t_avg)[:, 0].real
        assert np.allclose(out[8:33], np.arange(8, 33)), t_avg
    with pytest.raises(ValueError):
        rx._time_fill(H, "interp", 4)
    with pytest.raises(ValueError):
        rx._time_fill(H, "hold", 3)


def test_segments_merge_short_tail():
    H = np.full((426, 112), np.nan + 0j)
    for m in range(426):
        H[m, phy.SP_J % 4 == m % 4] = 1.0
    out = rx._time_fill_segments(H, "interp", 1, breaks=tuple(range(8, 426, 8)))
    assert np.isfinite(out).all()


def test_roots_on_noiseless_multipath():
    """Roots + unwrap is exact on a mild echo, but fails without any noise when the channel phase
    turns by more than 90 degrees between neighbouring comb places (steep phase near a notch of
    the static long TDL): the sign cannot be recovered there. Known signs have no such limit."""
    r = lambda prof, est: link.run(link.LinkCfg(ch=channel.ChannelCfg(profile=prof), frame_syms=40,
                                                rxc=rx.RxCfg(est=est)), 90.0)["ber"]
    assert r("two_ray", "roots") < 1e-4
    assert r("tdl_long", "known") < 1e-4
    hk = np.zeros(phy.N_CARRIERS, complex)
    d, pdb = channel.PROFILES["tdl_long"]
    p = 10 ** (np.asarray(pdb) / 10); p /= p.sum()
    ph = np.exp(1j * np.linspace(0, np.pi, len(d), endpoint=False))
    for di, pi, phi in zip(d, p, ph):
        hk += np.sqrt(pi) * phi * np.exp(-2j * np.pi * phy.K * di / phy.N_FFT)
    hp = hk[phy.SP_INDEX][rx._KEEP]
    steep = np.abs(np.angle(hp[1:] / hp[:-1])) > np.pi / 2
    assert steep.any() and r("tdl_long", "roots") > 1e-2


def test_lsfit_floor_and_noise_gain():
    M = rx._LSFIT
    xk = rx._XK
    worst = 0
    for d in (0, 9, 28):
        h = np.exp(-2j * np.pi * xk * d / phy.N_FFT)
        Hf = h @ M
        true = np.exp(-2j * np.pi * phy.K * d / phy.N_FFT)
        worst = max(worst, np.abs(Hf - true)[phy.ACTIVE].max())
    assert worst < 0.02                       # about -34 dB or better, not exact
    g = 10 * np.log10(np.sum(np.abs(M) ** 2, axis=0))
    mid = g[np.abs(phy.K) < 300]
    assert mid.max() < -3.0                   # noise averaging mid-band


def test_rician_total_k_and_power():
    rng = np.random.default_rng(11)
    cfg = channel.ChannelCfg(profile="tdl_short", fading=True, doppler_hz=100, n_ant=1, k_factor_db=6.0)
    pw, los = [], []
    for _ in range(300):
        g = channel._tap_gains(cfg, 50, phy.FS_WIDE, rng)
        pw.append(np.mean(np.sum(np.abs(g) ** 2, axis=1)))
    assert abs(np.mean(pw) - 1) < 0.05
    cfg0 = channel.ChannelCfg(profile="flat", fading=True, doppler_hz=300, n_ant=1, k_factor_db=40.0)
    g = channel._tap_gains(cfg0, 2000, phy.FS_WIDE, np.random.default_rng(1))[0, 0]
    assert np.std(np.angle(g[1:] * np.conj(g[:-1]))) > 0 or abs(np.angle(g[-1] / g[0])) > 0.1


def test_mrc_raw_phase_is_random_per_block():
    rng = np.random.default_rng(12)
    x = (rng.standard_normal((2, 4000)) + 1j * rng.standard_normal((2, 4000)))
    x[1] = x[0] * np.exp(0.3j)
    y1 = radio.mrc_time(x, 1000, 1000, rng=np.random.default_rng(1))
    ratios = [np.angle(np.vdot(x[0, s:s + 1000], y1[s:s + 1000])) for s in range(0, 4000, 1000)]
    assert np.std(np.unwrap(ratios)) > 0.3
    y2 = radio.mrc_time(x, 1000, 1000, align_phase=True)
    ratios = [np.angle(np.vdot(x[0, s:s + 1000], y2[s:s + 1000])) for s in range(0, 4000, 1000)]
    assert np.std(ratios) < 1e-6


def test_pack6_scale_hits_sigma():
    rng = np.random.default_rng(13)
    y = 37.0 * (rng.standard_normal(40000) + 1j * rng.standard_normal(40000))
    _, s = radio.pack6(y, 10000, "scale")
    assert np.allclose(37.0 / 2.0 ** s, 9.5, rtol=0.05)


def test_single_stream_stages_rejected_with_pcmrc():
    cfg = link.LinkCfg(combine="pcmrc", pack="peak", frame_syms=20)
    with pytest.raises(ValueError):
        link.run(cfg, 30.0)
