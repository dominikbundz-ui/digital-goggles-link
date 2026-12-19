# ROADMAP

Phases, and the decision points that gate real-device work. **G3 and N3 are parallel, equal
targets**; where a phase differs per goggle it says so. Each phase is offline/safe unless it
says "live device". The owner's hard rule holds throughout: **the goggles must stay usable.**

## Decision Point 0 — a reversible goggle access path (BEFORE anything else)

Run the two tracks independently; whichever clears first proceeds. A goggle whose root cannot
be restored to stock on demand is out until it can.

### DP0-G3 (available today)
- Confirm root / USB service mode on G3 fw `01.00.1600` (tinkerglass / OpenDJI / Shramko),
  restore proven, DJI firmware **not** updated past 1600.
- Exit: rooted G3, stock restorable. → G3 track may enter Phase 1.

### DP0-N3 (currently blocked — resolve first)
- The owner's N3 is on fw `1300`, which has **no working public root** (root is `0900`-only,
  patched at `1000`; `shramko` #309 shows ADB activation failing on 1300).
- Required findings before ANY N3 device work:
  1. A **reversible** path to a root-capable N3 firmware (is `1300 → 0900` downgrade possible
     at all? anti-rollback/dm-verity reality on this unit?), with a stock image off-device and
     the restore **proven on this exact unit**.
  2. If no reversible root path exists → **N3 track stops here**; do not downgrade on hope.
     Track tinkerglass N3 progress (#187, PR #217) instead.
- Exit: rooted N3, stock restorable. → N3 track may enter Phase 1.

## Phase 1 — Ground receive + decode (no goggle, shared by both tracks)

- Stand up OpenIPC / `wfb-ng`: air unit + SBC + WiFi NIC in monitor mode.
- Receive, FEC-decode, decode H.265/H.264 to frames. Measure **air→SBC-frame** latency + loss.
- Deliverable: `src/ground-rx/` → clean elementary stream + latency number.
- Gate: hit latency/loss target on recorded + live-air captures before touching a goggle.

## Phase 2 — Goggle USB display sink (bench, recorded source)

Developed per goggle, same `sink` interface, fed a **recorded** stream (not the live link):
- **G3:** root USB service-mode display (Shramko-style), or OpenDJI `duss_hal_display_push_frame`.
- **N3:** rooted RNDIS USB-video path (ArmasF31-style), or the same OpenDJI hook.
- Every step states what it writes and restores it; verify hashes unchanged on read-only steps.
- Deliverable: `src/goggle-sink/` showing a recorded clip on each goggle, restore proven.
- Gate: stable at target resolution/fps, no dropouts, stock state restorable. (N3 screen is
  60 Hz — cap modes accordingly.)

## Phase 3 — End-to-end bridge (live link → goggle)

- Join Phase 1 + 2 per goggle: live OpenIPC → SBC decode → USB sink → screen.
- Measure **glass-to-glass**. Optimize the USB leg (buffering, push-frame hook).
- Deliverable: live digital FPV picture in each goggle, with a measured latency budget.

## Phase 4 — OSD, telemetry, usability

- Composite MSP-DisplayPort OSD from the FC before the USB leg; channel/bitrate control,
  DVR passthrough, start/stop UI, status row.

## Phase 5 — Optional sources

- HDZero / Walksnail via an HDMI/USB capture front-end on the SBC (worse latency; convenience
  path, not the main one).

## Non-goals (permanent)

- No transmission from the goggles (and the N3 cannot anyway). No Sparrow2 radio-firmware
  decode. No calibration/NVRAM/bootloader writes. No FCC/region/TX-power unlock of anything.
