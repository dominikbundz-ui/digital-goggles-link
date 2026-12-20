# ROADMAP

Ordered plan for the owner's hardware: Goggles 3 on `01.00.1600`, Goggles N3 on `01.00.1300`,
no transmitter yet. Every step is receive-only; anything on a device is RAM-only and states what
it writes and how it is undone. **The goggles must stay usable.** No external receivers.

## 0. Freeze firmware (now)
Turn off auto-update and refuse DJI update prompts: G3 stays on `01.00.1600`, N3 on `01.00.1300`.
Never write `cali`, `env` or modem NVRAM. Every G3 radio mod is gated to 1600; an update can close
the access path, and a downgrade path is unverified.

## 1. Join the community (now, no hardware)
Read the fork's README, `docs/TECHNICAL.md`, `SETTINGS.md`, `MEASUREMENTS.md` and the tinkerglass
install docs. Join the Discord linked in the fork README and send the introduction. GitHub has no
issues on either repo; Reddit has no audience for this yet.

## 1b. Off-device backup and the safety fixes come first
Detailed, ranked plan: [`ENGINEERING-PLAN.md`](ENGINEERING-PLAN.md). Before **any** further G3
session: `adb pull` the calibration and firmware-set `amt.bin` / `rf_nvram.bin` / `cp_nvram.bin`
and record SHA-256 off-device (WP00), then the fail-closed restore ladder (WP2). Biggest cheap
range win once a harness proves it: make the existing `v4` receiver the default instead of `Flown`
(WP4) — it already has known-sign pilots, SEQ, `agc_step` and per-frame DC removal.

## 2. Offline PR — known-sign comb pilots in the on-chip demod (no hardware)
Port the pilot PRBS (1 + x² + x¹¹, seed `0x2b1`, `view/ofdm_channel.c`) into
`hook/s2/s2_ofdm_demod.h`, replacing the square / root / naive unwrap ([`REVIEW.md`](REVIEW.md)
#1). Prove it in the host DSP simulator on replayed or synthetic IQ before proposing it. Read the
harness before running it. Ask fpvdangy first whether he wants it.

## 3. Offline PRs #2–#n — small, separate, reviewable (no hardware)
(a) rebase `ant4/` onto upstream `1d34efe`; (b) fix the manifest wording and mark modes untested
on real TX; (c) one I/Q unpack path so replay honours the shift; (d) SHA256SUMS for radio images;
(e) restore-path hardening (REVIEW #6); (f) docs: install, restore, troubleshooting; dvrfix and
OSD polish. Ask which ones the author wants before starting.

## 4. Safe G3 checks without a transmitter (G3)
Install tinkerglass + the mod (RAM-only). Repeat start → BACK → O4 works → reboot → stock, with
all three engines. With antennas on and no TX, record the noise floor (RMS LSB) at each gain step
and the scan behaviour — data for the 35 vs 45 dB question (REVIEW #3).

## 5. Buy a transmitter — only on the author's recommendation (transmitter)
Ideally the same model he tests with, so results compare. Set it to 25 mW e.i.r.p. on a legal
channel. Do not buy fpvOS or OpenIPC hardware yet.

## 6. Structured A/B field tests (G3 + transmitter)
E3T vs DSP vs DSP-4ant; "Flown" AGC vs newer; fixed distances (e.g. 50/100/200/400 m), same
antennas each time, stock-DJI reference flights where possible. Log broken-block share, gain,
clip count, latency, DVR fps. Save E3T raw-IQ captures and share them for offline regression.
This is the project's biggest missing piece — a second Goggles 3 with careful logs.

## 7. Second HD system on the same radio (later)
- **fpvOS / Open8030:** follow `bkleiner/tinkerglass-mod-fpvos`; help only with receive-only work
  (offline LDPC / H.265 host tests, IQ replay). Never run a goggle-side TX build. Consider an
  fpvOS air unit only once on-chip decode shows a picture.
- **OpenIPC / wfb-ng (research):** capture a wfb-ng HT20 transmission through the E3T raw-IQ hook,
  decode it offline on a PC (e.g. gr-ieee802-11) to prove feasibility and measure per-symbol
  cost before writing any goggle code. Configure the TX `ldpc=0 stbc=0`.

## 8. N3 (frontier, gated)
Leave it stock on `01.00.1300`. Watch OpenDJI / tinkerglass for a public root on 1300 or a
verified safe downgrade, and raven's N3 bring-up. Do not try unverified root or downgrade tools.
When access exists: read-only recon first (RX chains, sample rates, register map vs G3), then a
2-antenna port of the receive path.

## Non-goals (permanent)
- No transmission from the goggles. No external receiver / SBC / USB injection.
- No persistent radio-firmware, calibration, NVRAM or bootloader writes.
- No prebuilt device binaries without a from-source build and SHA256SUMS.
