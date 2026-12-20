# REVIEW — reading notes and improvement ideas

Static reading of fpvdangy `ccef188`, earlynerd `3edb1b3` / `1d34efe`, bkleiner `1fdb0c6`
(2026-12-20). A second agent tried to refute each item; the "verified" column says what held.
These are offered constructively, to be raised with the authors and sent upstream as PRs — the
mods are days old and the authors did remarkable work getting a picture at all.

## Code-level findings

| # | Where | Finding | What we would do | Verified |
|---|---|---|---|---|
| 1 | upstream + fork DSP engines: `hook/s2/s2_ofdm_demod.h@1d34efe:553-579` | The on-chip channel estimate squares the comb pilots, takes half-angle roots and unwraps with a sequential sign flip. One wrong root in a notch rotates the rest of the band by 180°. The pilot signs are known (PRBS, `view/ofdm_channel.c:29-44`) and only the host E3T decoder uses them. | Multiply out the known signs before averaging; drop the square / root / unwrap. Validate in the host DSP simulator on replayed IQ, then A/B on air. | code confirmed; effect on range / diagonal blockies not measured |
| 2 | fork `ant4/` (= upstream `8d7c166`): `s2_auto_fe.h:873,1022,967-968`; `s2_ofdm_demod.h:732-735` | Frozen copy of an unfinished branch. Lock gate at 5 LSB sits at the noise floor, so tracking drops at range; each VGA step reseeds the pilot reference (~28-symbol blackout). Fixed upstream in `1d34efe`, branch only. | Rebase onto `1d34efe`; replace the copy with a pinned submodule/subtree plus a CI diff check. | confirmed |
| 3 | fork E3T AGC: `view/agc_flown.h:2-3,13-21`; `view/view.c:2031-2044` | Default "Flown" AGC looks at one 0.78 ms frame peak every 1.5 s; one peak ≥ 1850 cuts 9 dB, recovery +6 dB per 1.5 s; hard cap 35 dB while `RADIO_GAIN_MAX` is 40 and stock tables reach 45. The fork's own `agc.h` says flights spent up to a minute at too little gain. | Measure noise RMS per gain step with no signal; replace the literal 35 with a measured ceiling; make an RMS/percentile AGC default only after a paired A/B flight; log gain and peak per frame. | code confirmed; range benefit needs hardware |
| 4 | fork E3T link: `view/iq_pack.h:223-242,486-491`; `hook/hook.c:902-904` | 6-bit I/Q; scale chosen per frame in 6 dB steps from a 1-in-16 subsampled peak; target peak 44 is above saturation (31), so clipping is designed in. | Count clipping on every sample, cap the hysteresis at saturation, change scale on symbol boundaries, evaluate 8+8-bit transport. | confirmed; probably minor at range |
| 5 | fork `hook/hook.c:270-276,2123-2143` | Receive-only is enforced by a denylist of two ranges; RFIC SPI, front-end switch, RFC sequencer and AFE TX blocks stay writable; `READ_MEM` reads any address. | Allowlist the exact words the mod writes; deny `0x52000000–0x520fffff` and `0x48058000` entirely; bound `READ_MEM`. | confirmed |
| 6 | fork `view/radio.c:595`, `view/load.c:378-379`, `radio.c:428-437` | Restore path has silent gaps: after a failure the DJI radio service can stay stopped or keep the mod's gain/DC until reboot. Not a brick (RAM-only). | Unconditional exit: always restart the radio agent, reset to stock, verify, and show "reboot to restore O4" if the check fails. | confirmed |
| 7 | `assets/*.bin`, `mod.json` | Some radio-side images ship as blobs without SHA256SUMS (`ap_ofdm.bin` = upstream `3edb1b3`; `ap_ofdm4/cp_ofdm4` = `8d7c166`; the `4f` ones built from the fork's sources but unhashed). | Build every radio image in the mod build; commit SHA256SUMS with source rev + toolchain; CI rebuild-and-compare. | confirmed |
| 8 | fork `record.c:4-17`, `rec_times.c`, `mod.json:173-186` | DVR encodes every second 100 Hz panel refresh (50/s) of a 60 fps stream; the 20 ms muxer grid makes files 8–12 % slow; the fix-ups are off by default. | Encode decoded frames at 60 fps with PTS from the frame counter, or make lossless "cells" recording + PC transcode the recommended path. | confirmed |
| 9 | fork `view/ofdm_iq.c:6-55` vs `ofdm_resample.c:410-415` | Probe / scan / file replay ignore the per-frame shift that the live path honours, so replay cannot reproduce live amplitude steps. | One unpack function everywhere; replay through the exact live path; a test vector with a mid-symbol shift change. | confirmed |
| 10 | fork `view/ofdm_mode.h:79`, `mod.json:21-22` | 960×720p60 long-frame period 8 vs 12 in fpvDROID; manifest still says "switched diversity" and lists synthetic-only modes as "decoded". | Resolve from a real capture; fix the wording; mark modes "untested on real TX". | confirmed (static) |
| 11 | fork `view/radio.c:393-425` | OFDM inherits the analog-FM DC policy (slow tracking only). | Mode-dependent DC policy; A/B on recorded IQ with a deliberate gain step. | code confirmed; harm is a hypothesis |
| 12 | fork `view/radio.c:443-467` | Every gain change pokes L1C `SEARCH_STATE` mid-stream; ~1 in 500–1000 stalls L1C and restarts the radio, so the AGC is built around few big steps. | On-chip VGA control with small steps on symbol boundaries (as `s2_auto_fe.h` does). | confirmed |
| 13 | fork DSP engines: `view/load.c:178,426-436` | Modem images, including calibration blobs, are staged with the boot loader verb `flash:`, assumed to target RAM; the only gate is the firmware string. | Verify the modem loader identity first; document that the modem has no persistent storage; keep hashed off-device backups of the calibration blobs. | unverified risk |

## Design-level mistakes and what to do instead

1. **The range-tested engine was deleted upstream before its replacement was compared.** Keep
   the reference engine behind a flag until the new one wins a paired A/B flight; keep raw-IQ
   capture as ground truth for regression forever.
2. **Range claims rest on one pair, ~1 m apart, different antennas, no per-frame telemetry.**
   Log gain, peak, clip count, per-antenna RSSI/weights, EVM and broken blocks per frame; same
   antennas or a splitter for stock vs mod; 3+ goggles and 3+ VTX models.
3. **Defaults ship before validation** (the "Flown" AGC, the 35 dB cap, synthetic-only modes
   labelled "decoded"). Default to the measured-best setting; label the rest experimental.
4. **Upstream code is hand-copied, and fork improvements never flow back**; no issues or PRs on
   either repo, knowledge stuck in Discord. Pin upstream with submodules/subtrees, send patches
   as PRs, track bugs in issues.
5. **Insights are not carried between engines** (known pilot signs: host yes, on-chip no). A
   shared reference model plus replay tests for every engine.
6. **Receive-only by denylist.** Allowlist instead, TX blocks denied by construction, TX compiled
   out of release builds. fpvOS plans goggle-side TX before its receiver even decodes video —
   receive-only spectator must come first.
7. **Blobs without reproducible builds.** Build from source in CI with SHA256SUMS.
8. **DVR as a screen capture with times patched afterwards.** Encode decoded frames with real PTS.
9. **Licensing unaudited**: a GPL-2.0(-only) decoder chain mixed with AGPL / GPL-3.0 code.

Lessons available next door: raven's CP-FUSION notes show that cache / shared-memory mapping
took its CP job from ~200k to 28k cycles and overruns to 0 — directly relevant to the on-chip
OFDM budget overruns (one fork reports ~4.2 ms of AP+DSP per 1.25 ms chunk).
