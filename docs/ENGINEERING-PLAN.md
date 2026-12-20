# ENGINEERING PLAN — making the OpenOFDM Goggles 3 mod work as well as stock

Code read (only read; nothing built or run) at
[fpvdangy/dji-goggles-3-dangy-ofdm](https://github.com/fpvdangy/dji-goggles-3-dangy-ofdm) `ccef188`.
File:line references below are relative to that repo. **All dB/ms figures are estimates** until the
harness (WP1) and the noise-only campaign (WP3) measure them. The plan went through an adversarial
critique; the points it got wrong in its first draft are listed at the end.

Rules that hold for every step: receive-only from the goggles; RAM-only (a reboot gives stock O4);
no writes to calibration, NVRAM, `env` or the bootloader; every device step states what it writes,
how it is undone, and re-checks the calibration hashes. No external receiver (owner's choice).

## 1. The single most important finding

The **default receiver is still the old `Flown` build** (`view/view.c:238`). The newer `v4`
receiver already in the same tree fixes most of what `Flown` gets wrong, and switching the default
brings all of it at once:

- comb-pilot signs from the **known PRBS** instead of squaring + half-angle roots;
- **SEQ symbol classification** and header fallback (in `Flown` one misclassified symbol shifts
  every later cell, and a missed header drops the whole picture);
- `agc_step` (cuts only on sustained clipping, 24 of 48 frames) instead of `agc_flown` (one loud
  frame cuts 9 dB; recovery judged once per 1.5 s; capped at 35 dB) — `view/view.c:2031-2050`;
- per-frame DC removal, which is on by default but deliberately skipped for `Flown`
  (`view/view.c:247`, `settings.c:46`).

Estimated 1–5 dB effective in fading. It is a one-line change, but it must be gated: harness proof
that v4 ≥ Flown on every channel profile, and a check that v4 does not build a ring backlog (it ran
+7.5 ms over Flown on one bench) or run out of CPU next to DVR + genlock.

## 2. Root causes, ranked

| # | Goal | Cause | Confidence | Size (est.) |
|---|---|---|---|---|
| 1 | range | Default is `Flown` (above) | differences confirmed in code | 1–5 dB in fading |
| 2 | range | MRC4 weights recomputed every half-frame from 32–64 samples, no memory; gain steps land at an unknown instant (`hook/ap_mrc4.h:172-177, 291-305`) | mechanism confirmed | 0.4–0.8 dB + transients |
| 3 | range | Wideband combining only (one weight per antenna for 889 carriers); 17 MS/s narrow band uses per-ms selection, no MRC (`view/view.c:1719`). No FEC → a notched carrier breaks blocks every symbol | structure confirmed | 0 dB LOS, 1–3 dB multipath |
| 4 | range | `Flown` AGC re-cuts; in MRC4 the header peak is max(4-chain `rf_peak`, output peak) so one hot chain or a WiFi burst triggers a cut (`hook/hook.c:1662`) | mechanism confirmed, far-range share unknown | 0–2.5 dB in episodes |
| 5 | range | Where the receiver's own DC/LO tone lands is **unresolved** — the code points both ways (`hook/hook.c:172-175` vs `view/ofdm_resample.c:369-373`) | unresolved | 0–1 dB, fixed-position broken blocks |
| 6 | range | 6-bit shift targets above full scale (hi=44 vs ±32), from a 1-in-16 subsampled peak (`view/iq_pack.h:223-256`) | thresholds confirmed | 0.3–1 dB |
| 7 | range | MMSE-biased equaliser feeds fixed 16-QAM thresholds; faded carriers shrink inward | bias confirmed | 0.3–0.8 dB, 1–3 dB on faded carriers |
| 8 | range | Test confounds: different antennas 1 m apart, one pair, 6–7 samples, no concealment, grey rows | confirmed in docs | 0–6 dB apparent, sign unknown |
| L1 | latency | Genlock accepts a panel phase up to 5 ms late; fixed margins not driven by its own late counter (`view/genlock.h`) | confirmed | 0–5 ms per session + ~1 ms |
| L2 | latency | Full radio ring drops the *newest* frame; consumer never skips ahead → standing backlog up to 96 × 0.78 ms (`view/radio.c:318-340`) | policy confirmed, effect is a hypothesis | 0–7 ms |
| L3 | latency | Whole-buffer flushes, 4-row wake-ups, URB granularity, 15-symbol look-ahead | confirmed | ~2–3 ms total |
| D1 | DSP engine | Squared comb pilots, root/unwrap sign recovery, stale 8-symbol estimate, ANT2+ANT3 only, ~81 % load, frozen `ant4/` copy without upstream `1d34efe` fixes | confirmed | 2–4 dB to E3T parity |
| V1 | DVR | DJI's recorder takes every second refresh of the 100 Hz panel; true-60 path off and untested | confirmed | 41–49 fps today |
| S1 | safety | Restore ladder unproven: `reset()` uses first-match `usb_find` (stock and hooked radio share `2ca3:1020`) and returns ok even if the device never leaves; E3T exit prints success on failure; nothing restores after SIGKILL (`view/load.c:84, 275-288, 370-385`) | confirmed | — |
| S2 | safety | CP idle hook runs OFDM kernels on the stock idle task's stack (no stack switch; `hook/cp_hook.c:80-84`) | confirmed; corruption likely by analogy | possible unexplained restarts |
| S3 | safety | Receive-only = a 2-range denylist, unmeasured; DSP path has no firmware check; binaries unhashed; no tests in CI | confirmed | — |

S1 matters most: the code's own route to a **lasting** change is the stock radio service starting
next to a still-hooked radio and writing a blank pairing over the `cp_nvram` copy. Every device
run exercises that path.

## 3. Order of work

Everything that needs **no transmitter** comes first — the owner has none yet.

| Step | Package | Needs | Effort |
|---|---|---|---|
| 0 | **WP00** off-device backup: `adb pull` + SHA-256 of `amt.bin`, `rf_nvram.bin`, `cp_nvram.bin` (calibration + firmware-set dirs), firmware hold, N3 off | G3, read-only | S |
| 1 | **WP1** bit-true synthetic TX + channel + radio model + CI regression gate (fail if the 2 %-broken point regresses > 0.5 dB) | nothing | L |
| 1 | **WP0** per-frame telemetry (64 B/frame, ~82 KB/s), bounded 2–3 s I/Q ring, replay that honours the per-frame shift, log re-binning script | nothing (G3 check later) | M |
| 1 | **WP2** fail-closed restore: device pinned by bus path, two-mode `radio_stock`, tmpfs journal tagged with `boot_id`, `cali_guard`, digital word store, DSP firmware check, own CP stack carved inside page `0x611fe000` | nothing (G3 check later) | M |
| 1 | **WP16a** SHA256SUMS for every binary + CI running the existing host tests | nothing | S |
| 2 | **WP3** noise-only G3 campaign: locate the DC/LO tone **first**, then noise vs gain (fit `G_FLOOR`/`G_TOP`), then the stall baseline | G3, after WP2 | S |
| 3 | **WP4** v4 as default · **WP5** AGC floor + change budget, RMS-based 6-bit scaling · **WP7** consumer-side ring skip, display trims, closed-loop genlock · **WP6** tone canceller *only if WP3 says so* · **WP10** unbiased slicing, adaptive interpolation · **WP13** concealment (no grey rows; temporal as an option) | harness; G3 for CPU/lag | S–L |
| 4 | **WP8** direct RFIC gain writes (exact-address allowlist, read-back) with a sample-exact gain marker · **WP9** MRC weights with memory (after measuring CP idle cycles) | G3 | M–L |
| 5 | **WP11/12** DSP engine parity + budget + 4 antennas · **WP14** true 60 fps DVR · **WP15** per-carrier and narrow-band combining · **WP16** write allowlist | G3 (+TX for gains) | L |
| 6 | **WP17** fair measurement campaign — the gate for claiming any gain | G3 + TX | S–M |

**WP-T (optional, owner's decision):** a small SDR used as a *test transmitter* playing the WP1
waveform through attenuators at SRD power. It is not a receiver and the goggles stay receive-only,
but it is extra hardware, so it happens only with explicit owner consent.

### Quick wins (small, low-risk, mostly no device)
1. WP00 backup now.
2. E3T exit honours `radio_stock()`'s return value; never start the stock agent until the hooked
   radio is proven gone on its pinned bus path (`view/view.c:2155, 2165`; `view/load.c:279-287`).
3. Copy the `START_SLOT` firmware check (`view/load.c:310-312`) into `start_s2`.
4. v4 as default once WP1 + a CPU/lag check pass; if `Flown` stays selectable, route it through
   `agc_step`.
5. `ap_mrc4_pick_shift` 6.5..14 → 6.2..12.4 rms; single-path shift aims at σ ≈ 9 steps.
6. Consumer-side `radio_skip_to()` when lag > 2 ms between pictures (reader stays non-overwriting).
7. Own CP stack inside the existing page (linker ASSERT, canary, `mov sp` entry).
8. Missing rows drawn from the previous picture, not flat grey.
9. `rec_all` on automatically at camera rate.
10. SHA256SUMS + CI.

## 4. Definition of "working"

- **Sensitivity** (G3 + TX, fixed geometry): 2 %-broken point ≥ 3 dB better than the `ccef188`
  Flown baseline on the same G3, same session (stretch 6 dB), only above the measured leakage floor.
- **Field**: far-range broken area ≤ 2× the stock receiver's (today ~12×), positions swapped,
  ≥ 3 flights per band, concealment reported OFF and ON.
- **AGC**: < 1 % of weak-signal frames below `G_FLOOR`; recovery ≤ 300 ms; no −9 dB cut from a
  single frame or a single chain.
- **Stalls**: before WP8 no worse than baseline; after WP8, 0 per hour.
- **Link**: 6-bit SNDR ≥ 26 dB; the receiver's tone ≥ 10 dB below one carrier after RX_DC / WP6.
- **Latency** (same 240 fps rig, both goggles in frame, ≥ 50 flashes, interleaved): ≤ +2 ms vs
  stock (stretch 0); ring lag p95 < 2 ms.
- **DSP engine**: DSP2 within 1 dB of E3T on the same two antennas, DSP4 within 0.5 dB of MRC4,
  0 overruns in 10 min, on-chip replay bit-identical to the host model.
- **DVR**: ffprobe 60.00 fps, ≥ 99 % unique counter values, stock recorder unchanged after exit.
- **Safety** (G3, no TX): 100 enter/exit cycles incl. 30 random SIGKILLs, stopping at the first
  hash mismatch; after each, stock `2ca3:1020` on the pinned path, agent running, calibration
  hashes unchanged, radio words back to stock. UI shows red whenever restore is unverified. A
  reboot with a stale journal never resets the radio.
- **Build**: every binary in SHA256SUMS and checked in CI; SNR regression gate; DSP path refuses
  firmware other than `01.00.1600`.

## 5. Measurement plan

- **Phase 0** — WP00. Re-check hashes at the start and end of every session.
- **Phase A** (G3, no TX, only after WP2 passes its fake-sysfs tests): restore cycling → tone
  geometry on a quiet channel (MRC4 and hw27, NCO on/off, RX_DC on/off, both mirror states) →
  noise vs gain (+20..+35 first; +38..+45 last, session-only) → stall baseline in blocks of 500
  toggles, stop on first anomaly → telemetry sanity → Flown vs v4 lag comparison → re-bin existing
  logs to size the AGC cause.
- **Phase B** (G3 + 25 mW TX or WP-T): VTX at lowest power in a shielded box, fixed SMA
  attenuators, leakage floor measured with the port terminated, G3 mounted high; 30 s per build
  per step, builds alternated; the horizontal distance at 2 % broken is the receiver gain in dB.
- **Phase C** (field): out-and-back 50/100/200/400/800 m, 20 s hover per marker; attribute every
  burst of broken units to a telemetry event.
- **Phase D** (vs stock): same mast, positions swapped, antenna types recorded.

## 6. What not to do

- No further G3 session before WP00 and WP2.
- Don't use `view/gain.h` for OFDM numbers — it is the analog FM model (15.36 MS/s).
- Don't build a spur canceller or claim RX_DC fixes a specific carrier before WP3 locates the tone.
- Don't make the ring reader overwrite the oldest slot — the consumer decodes in place.
- Don't allocate a multi-second I/Q ring (20 s IQ66 ≈ 810 MB → OOM kill with the radio hooked).
- Don't keep the restore journal on `/data` or SD; don't let a watchdog act without matching
  `boot_id`, free `view.lock` and a hooked device actually present.
- Don't speed up the SEARCH_STATE gain path (each change risks an L1C stall, ~1 in 500–1000, and
  lands 44–81 ms late) until WP8.
- Don't port raven's per-antenna SNR weighting (assumes a constant FM envelope); don't move MRC to
  the CP before measuring idle cycles.
- Don't copy GPL host code into the MIT DSP headers; don't build or run fork code or prebuilt
  binaries blindly.
- Don't claim gains from the 1 m different-antenna tests, cross-rig latency numbers, or attenuator
  steps below the leakage floor.
- Don't shorten channel-estimation windows for latency (the demod adds only ~0.6 ms).
- Don't make temporal concealment the silent default.
- Don't transmit from the goggles; don't keep developing on the frozen `ant4/` copy; don't make
  the DSP engine default before parity and 0 overruns.

## 7. Open unknowns

Which configuration produced the published far-range numbers · where the DC/LO tone lands · whether
the Flown cuts happened at range · real per-antenna noise vs gain at 27 MHz · whether an L1C assert
writes anything but logs · when the stock radio service writes `cp_nvram` back · which registers
show TX/PA enable · whether direct RFIC gain writes fit the OFDM hook on 1600 · the CP clock (416 vs
624 MHz) and idle cycles · whether the v4 latency excess is backlog, CPU or genlock · whether the
pilot PRBS and SEQ tables hold for the owner's future transmitter and for 17 MS/s.

## 8. What the critique changed

- The biggest "AGC parks gain low, 0–5 dB" claim came from the FM gain model; demoted to a
  0–2.5 dB hypothesis to be sized from logs.
- The K≈±19 spur and "RX_DC repairs −19" contradicted each other; the tone location is now an
  open measurement and the canceller is conditional.
- The proposed CP stack page was already the hook's `.bss`; the stack is now carved inside it.
- Per-antenna clip counts are not on the host; they arrive with WP8's header.
- The I/Q ring shrank from 20 s (810 MB) to 2–3 s.
- Overwrite-oldest ring replaced by a consumer-side skip.
- Off-device backup and the restore fixes now come before **any** device run.
