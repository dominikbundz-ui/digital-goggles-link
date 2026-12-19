# FEASIBILITY

What is proven, what is new, and where the walls are. Honest by design. Facts below are from a
verified multi-source sweep (2026-12-18); claims re-checked against primary sources are marked.

## The two facts this project stands on

1. **DJI Goggles 3 and N3 have no external video input.** No HDMI in, no analog in (DJI
   Goggles 3 FAQ, verbatim; N3 is the same). The *only* way a foreign picture reaches the
   screen is a **software display sink opened on a rooted goggle over USB** — not a cable.
2. **That software sink already works, independently, from both sides:**
   - **G3 (fw `01.00.1600`, rooted):** `AndriiShramko/shramko-goggles-link` mirrors an arbitrary
     PC screen into the goggles over USB via a root USB service mode. Live-checked, active.
     Third-party USB-leg figure ≈ 46 ms.
   - **N3 (fw `0900`, rooted):** `ArmasF31/dji-goggles-n3-pc-stream` streams a desktop/sim into
     the N3 over USB (RNDIS, 1080p60), built on `LAP87/OpenDJI` + `shramko-goggles-link`.
   - **Shared base — `LAP87/OpenDJI` (MIT):** the common root/SDR layer for DJI-goggle hacks,
     and it **explicitly spans N3**; exposes `mod_display_hook.so` interposing
     `duss_hal_display_push_frame` — a generic ARGB framebuffer sink, model-agnostic.

Both sinks are *source-agnostic*: they display whatever bytes you hand them. Nobody has yet
handed them a **live open digital FPV link**. That gap is this project.

## The open digital source (why OpenIPC/WFB-ng)

OpenIPC + `wfb-ng` is a fully-open 5.8 GHz digital FPV link decoded on a Linux SBC — mature and
flyable, and it hands us a clean H.265/H.264 elementary stream with no capture card. We feed
that into the USB sink. (We do **not** try to decode it on the goggle radio.)

For comparison, the **native open-Artosyn ecosystem** already flies today without DJI goggles:
`gehee/fpvOS` (GPL-3.0, beta) + `mh1412/Open8030` (MIT) replace stock firmware on Caddx Ascent
/ BETAFPV P1 Air air units **and** matching ground gear. It reports ~27.5 ms glass-to-glass
(source URL 404 at re-check → **UNVERIFIABLE**); independent stock-Artosyn latency is ~38–45 ms
(Bardwell). Crucially it works **only when both ends run the open stack** — a stock air unit
"links but its picture has too many artifacts to fly", and **no project reproduces the stock
AR8030 bind/uplink PHY**. So "receive a stock DJI/Artosyn air unit on the goggles" is *not* a
near thing; an open end-to-end link (OpenIPC, or fpvOS on both ends) is.

## Why not the "more elegant" on-goggle route

- **Sparrow2 digital RX (fpvOS/Open8030, OpenOFDM — `bkleiner` / `earlynerd` mods):** lowest
  latency, no SBC, but (a) **no live over-the-air video confirmed** on any goggle (DSP kernels
  simulated only; `bkleiner` repo is 2 days old, 0 stars, review issue "Not tested on a
  device"); (b) requires the goggles to **transmit** an uplink to bind — the one piece
  reverse-engineered **nowhere**; (c) **G3-only**, and **the N3 radio is receive-only (2 RX
  chains, ~10 MHz) and cannot transmit at all**, so this route is physically impossible on N3.
- **HDMI capture box → goggle:** impossible; no HDMI/analog input on either goggle.

## The N3 front-door wall (must be read before planning N3 work)

The owner's N3 is on fw `01.00.1300`. Verified facts:
- Public N3 root is confirmed **only on fw `0900`**; it was **patched in fw `1000`**.
- fw `1300` root is "experimental, one unconfirmed success, `body=d6` unresolved"; a real
  N3/1300 report (`shramko` #309) shows **ADB activation failing**.
- **No documented downgrade `1300 → 0900`**; slots are signed + dm-verity (anti-rollback).
- tinkerglass N3 support is in progress (issue #187, PR #217); analog RX has been demonstrated
  on **one** N3 but pinned to fw `0900`, with poor picture quality and `/vendor` writes.

So the owner's belief that he "can just downgrade/change firmware" is **not yet supported by
any public path** — this is the single biggest risk and the first thing Decision Point 0 must
settle. If no reversible root path for the N3 can be proven, the N3 target is blocked
regardless of everything downstream.

## The honest cost

This is a **tethered ground station**, not a native one-piece goggle. Latency stacks: `wfb-ng`
RX + decode on the SBC (~10–20 ms) **plus** the USB leg (Shramko ~46 ms class, unoptimized) →
**~50–70 ms** to start, worse than native OpenIPC (~20–30 ms) and worse than analog. The win:
**buildable from proven parts, legal to fly, safe for the goggles, no goggle TX, and the same
design serves both G3 and N3.** Driving the USB leg down (OpenDJI push-frame hook, lower
buffering) is the main optimization target.

## Legal note (NL/EU, general info — not legal advice)

Our goggles **never transmit**, so the RED "modified transmitter" problem that dogs the uplink
routes does not apply to the headset here. The only transmitter is the air unit, which must be
a compliant SRD unit: 5.8 GHz (5725–5875 MHz) is license-exempt at **25 mW e.i.r.p.** (CEPT
70-03 / Dutch tables). Flying FPV in NL is allowed under VLOS/spotter rules. Keep the VTX
within the 25 mW limit and this stays inside the hobby SRD envelope.
