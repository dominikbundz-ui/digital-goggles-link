# FEASIBILITY

What is proven, what is new, and where the walls are. Honest by design. Updated 2026-12-20
after a deep multi-source sweep that **overturned an earlier claim** (see the correction box).

> **Correction (2026-12-20).** An earlier version of this file said the on-goggle Sparrow2
> digital-RX route had "no live over-the-air video confirmed" and "requires the goggles to
> transmit to bind". **Both are now false for video reception.** The OpenOFDM mods receive live
> 720p60 over the air on a physical Goggles 3, strictly receive-only (no goggle TX), RAM-only.
> That route is therefore promoted to this project's **main line**.

## The main line: on-goggle OpenOFDM (Route A)

**It flies.** `fpvdangy/dji-goggles-3-dangy-ofdm` (a fork of the canonical
`earlynerd/tinkerglass-mod-open-ofdm`) decodes a real OpenOFDM 5.8 GHz link on the Goggles 3's
own O4/Sparrow2 radio — live 720p60 16:9, three engines, on-goggle DVR, a 65 mm-whoop flight in
its `demo.mp4`. Heavily qualified by the authors: tried on **one** G3 pair, fw `01.00.1600`,
few transmitters, "**Experimental. Do not rely on it for flying.**"

Key properties that make it this project's spine:
- **Receive-only, RAM-only, stock radio restored on exit.** No flash writes, no goggle TX for
  video. This is why it is safe and why it works in principle even on receive-only radios.
- **Fully simulatable off-device.** The upstream ships a synthetic OpenOFDM transmitter
  (`test/ofdm_tx.h`), a host end-to-end decode test (`test/test_ofdm_e2e.cpp`), and a
  strict-timing CEVA-XC DSP simulator (`dsp/ceva_sim.py`) + assembler. The entire decoder/DSP
  stack can be built, run, and bit-exact-verified **on a laptop with no goggles**. Only the
  live-silicon timing gate and flight tests need a physical G3.
- **G3-only, for now.** `mod.json` platforms: `{ zv902: "1.0.1600" }`. No N3 build exists.

### Architecture divergence you must track

Upstream `main` (PLAN.md Stage D2/D2.3) **deleted the entire E3T raw-IQ host pathway** and moved
*all* demod onto the Sparrow2 radio (ap_ofdm/cp_ofdm + clean-room CEVA-XC DSP). The fpvdangy
fork, forked earlier, **keeps E3T as its default** engine (best range today) and adds upstream's
DSP engines as options. The two codebases have diverged. digital-goggles-link must pick a line
to track and a merge strategy — that decision is itself a pure, no-G3 deliverable (ROADMAP
Track O).

## The HDZero / waveform-identity question (settle before buying a VTX)

The common framing "OpenOFDM is a separate, incompatible waveform from HDZero" is **unverified
and most likely wrong**:
- All these DJI mods credit their OFDM/DataLink decoder to **Auburn/fpvDROID + gilankpam/kepyur**.
- fpvDROID's own README says it decodes "analog or **HDZero**", and "HDZero support … is
  kepyur's decoder"; the mods build that decoder against fpvDROID's `dsp/hdz/` folder.
- The mode list (540p90 / 540p60 / 720p60 / 1080p30) matches HDZero's.

Strong inference: **"OpenOFDM" here is an open / trademark-avoiding name for the HDZero (OFDM)
waveform family**, not a different signal. Exact bit-level compatibility is unproven from these
sources, so assert *neither* "same" nor "incompatible" as fact — but do **not** buy transmit
hardware on the assumption they are incompatible. Cheapest ways to settle it: read the
fpvDROID/kepyur sources; ask in the project Discord; or point a real HDZero VTX at a G3 running
the mod (needs a borrowed G3). This is the #1 blocking research item.

*(Note: the two "HDZero-for-DJI" repos that circulate — `0x796935/tinkerglass-mod-hdzero` and
`denis-sher/dji-g3-hdzero` — are a dead end: the first returns 404 / does not exist, the second
is a rename-only fork of the OpenOFDM mod with zero `hdzero`/`divimath` strings in its source.
There is no independent HDZero-for-DJI project to join. The live line is OpenOFDM.)*

## The fallback: external open RX → USB injection (Route B)

The goggles have **no external video input** — no HDMI in, no analog in (DJI Goggles 3 FAQ; N3
same). The only way a foreign picture reaches the panel without the on-goggle radio is a
**software display sink opened on a rooted goggle over USB**. That sink already works, from both
sides, source-agnostic:
- **G3 (fw `01.00.1600`, rooted):** `AndriiShramko/shramko-goggles-link` mirrors a PC screen
  into the goggles over USB (root service mode; third-party USB-leg figure ≈ 46 ms).
- **N3 (fw `0900`, rooted):** `ArmasF31/dji-goggles-n3-pc-stream` streams a desktop/sim into the
  N3 over USB (RNDIS, 1080p60), on `LAP87/OpenDJI` + `shramko-goggles-link`.
- **Shared base `LAP87/OpenDJI` (MIT):** spans N3; exposes `duss_hal_display_push_frame` — a
  generic, model-agnostic ARGB framebuffer sink.

Feed those a live open link (OpenIPC + `wfb-ng` on an SBC) and you have a both-goggle,
no-on-goggle-radio route. Cost: tethered, ~50–70 ms glass-to-glass to start (SBC decode ~10–20 ms
+ USB leg ~46 ms class), worse than native. The win: buildable from proven parts, no goggle TX,
safe, same design for G3 and N3 — and **it is the route you can run on your N3 today** once N3
access exists.

## The N3 front-door wall (read before planning any N3 device work)

The owner's N3 is on fw `01.00.1300`. Verified:
- Public N3 root is confirmed **only on fw `0900`**; patched in fw `1000`.
- fw `1300` has no working public root (`shramko` #309 shows ADB activation failing; `body=d6`
  unresolved).
- **No documented downgrade `1300 → 0900`**; slots are signed + dm-verity (anti-rollback).
- The N3 Sparrow2 is described as ~2 RX chains (vs the G3's 4), receive-only (TXDFE hard-blocked).

So "just downgrade the firmware" is **not supported by any public path** yet. The N3 OpenOFDM
port is therefore gated FIRST on root — near-term N3 work is read-only feasibility + a recon
plan + helping OpenDJI's N3-root research, **not** a demod port. Decision Point 0 must settle
the access path before anything touches the N3.

## Legal note (NL/EU, general info — not legal advice)

On Route A the goggles still never transmit video, and on Route B they never transmit at all —
so the RED "modified transmitter" problem does not attach to the headset. The only transmitter
is the air unit, a compliant SRD unit: 5.8 GHz (5725–5875 MHz) is license-exempt at **25 mW
e.i.r.p.** (CEPT 70-03 / Dutch tables). Keep the VTX within 25 mW and fly VLOS and this stays in
the hobby SRD envelope.
