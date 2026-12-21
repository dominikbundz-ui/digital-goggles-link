# Simulation results — first full run of `src/ofdm-workbench`

Clean-room model, not the mod's code, no device. Numbers are the per-carrier SNR (dB) at which 2 %
of 62-cell video units have a bit error (no FEC). Lower is better; a difference between rows is
what a change is worth **in this model**. Static rows: 8 seeds; fading rows: 16 channel draws,
90 % bootstrap CI in the raw table ([`sim/RESULTS-2026-12-21.md`](sim/RESULTS-2026-12-21.md)).
"Today" rows model the behaviour described in [`ENGINEERING-PLAN.md`](ENGINEERING-PLAN.md).

## What the numbers say

1. **Time tracking of the channel matters more than the pilot signs.** At 400 Hz Doppler (Rician,
   1 antenna) holding the last pilot never reaches 2 % (signs known or not); interpolating in time
   reaches it at 26.1 dB. At 100 Hz: roots 29.1, known signs 28.5 (CIs overlap), time interpolation
   26.2 dB. In AWGN roots = known exactly. → The v4 gain in fading comes mostly from its channel
   tracking; known-sign pilots matter where the roots unwrap breaks (steep phase near notches,
   see the test `test_roots_on_noiseless_multipath`).
2. **Frequency interpolation decides long echoes.** Static TDL to 1 µs: only the least-squares delay
   fit reaches 2 % (40.4 dB); linear interpolation between pilots never does. Receiver total in
   AWGN: 19.7 → 18.5 dB (1.2 dB).
3. **8-bit level (AGC):** rms 3 LSB costs 4.2 dB, 6 LSB 0.7 dB, ≥ 12 LSB < 0.1 dB; ≤ 1.5 LSB never
   works. → `G_FLOOR` should keep the noise at ≥ 6–12 LSB rms per component.
4. **Truncation-bias tone at ±18.96 bins** (if truncation happens before the 500 kHz NCO): 2 % is
   never reached at any SNR or level (one carrier always wrong → the same blocks break every
   frame); the 10 % point moves only ~0.6–1.8 dB. Per-frame DC removal does **nothing**; a tone
   canceller at that frequency restores the baseline exactly. → Measuring where the tone sits
   (plan WP3b) is worth doing first.
5. **6-bit host link:** 0.3 dB in AWGN, 0.8 dB after MRC4. Peak target and rms target choose the same
   shift here (identical numbers); a fine multiplier instead of a power-of-two shift saves ~0.3 dB.
   Small.
6. **Antenna combining (4 antennas, short TDL):**
   - MRC4 vs one antenna: ~13 dB (K = 6), ~8 dB (K = 12).
   - An arbitrary eigenvector phase per weight update costs ~1.1 dB vs phase-aligned weights (only
     matters if the real combiner does not align).
   - Per-carrier combining vs wideband MRC: ~1.5 dB at K = 6, ~0.2 dB at K = 12 (strong LOS), but
     in Rayleigh multipath wideband MRC barely works (≥ 36 dB) while 2 eigen-beams with per-carrier
     MRC on the host reach 19.8 dB and full per-carrier MRC 17.1 dB. → PAIR-like combining (plan
     WP15) is insurance for reflective sites, not a big gain in open-field LOS.
   - Updating weights every 8 symbols helps ~0.7 dB at K = 6; the host marker does not help at this
     update rate (restarting interpolation every 8 symbols costs ~1.6 dB at 300 Hz).

## Caveats

Ideal timing, no CFO, no AGC loop yet, placeholder continual-pilot positions, simple TDL channels,
one-burst draws per seed. Use these to rank changes and to choose what to measure on the G3, not as
range predictions.
