# ARCHITECTURE

Two signal chains. **Route A (on-goggle OpenOFDM) is the main line**; Route B (external RX →
USB) is the both-goggle fallback.

## Route A — on-goggle OpenOFDM (main line)

```
┌──────────────────────────────────────────────────────────────────────────┐
│ AIR — open digital VTX (OpenOFDM / HDZero-family, fpvOS / Open8030)        │
│   camera → OFDM modulator → 5.8 GHz TX                                     │
└───────────────────────────────────────┬────────────────────────────────────┘
                                         │  5.8 GHz over the air (no SBC, no cable)
┌───────────────────────────────────────▼────────────────────────────────────┐
│ DJI GOGGLE — own O4 / Sparrow2 radio (G3: 4 RX antennas)                   │
│   engine E3T  : raw-IQ hook on the host  ──┐                               │
│   engine DSP  : on-chip CEVA-XC demod      ├─► OFDM demod → H.265 → panel  │
│   engine 4ant : 4-antenna MRC (WIP)      ──┘   + on-goggle DVR, MSP OSD    │
│   receive-only · RAM-only · stock radio restored on exit                   │
└──────────────────────────────────────────────────────────────────────────┘
```

Upstream code (`earlynerd` canonical, `fpvdangy` flown reference). **This project contributes
to Route A off-device**: the whole demod is simulatable on a PC, so the work is DSP kernels,
tooling, OSD, docs, and the architecture decision — not running goggles.

```
digital-goggles-link Route-A workbench (no goggles)
  test/ofdm_tx.h        synthetic OpenOFDM transmitter
  test/test_ofdm_e2e.cpp host end-to-end decode test
  dsp/ceva_sim.py       strict-timing CEVA-XC DSP simulator  (+ ceva_asm.py)
  tools/dvrfix.py …     PC-side DVR/latency repair + regression tests
  test/ofdm_replay_eval  replay saved OTA IQ captures through the demod
```

Only the live-silicon timing gate and flight tests need a physical Goggles 3 (`zv902`,
fw `01.00.1600`). The N3 (`zv300`) has no OpenOFDM build yet — that is Track N, gated on root.

## Route B — external RX → USB display injection (fallback)

```
┌──────────────────────────────────────────────────────────────────────────┐
│ AIR — legal OpenIPC / WFB-ng VTX (5.8 GHz)                                 │
│   camera → H.265/H.264 encoder → wfb-ng TX (WiFi injection)                │
└───────────────────────────────────────┬────────────────────────────────────┘
                                         │  5.8 GHz WiFi broadcast (FEC, no association)
┌───────────────────────────────────────▼────────────────────────────────────┐
│ GROUND SBC (src/ground-rx/)                                                 │
│   WiFi NIC (RTL8812AU/BU) monitor mode → wfb-ng RX+FEC → H.265 stream       │
│     → [optional] MSP-DisplayPort OSD composite → low-latency repacketizer   │
└───────────────────────────────────────┬────────────────────────────────────┘
                                         │  USB cable
┌───────────────────────────────────────▼────────────────────────────────────┐
│ GOGGLE (src/goggle-sink/ — one interface, three backends)                  │
│   N3 (zv300, rooted fw 0900):  RNDIS USB video-in  (ArmasF31-style)        │
│   G3 (zv902, fw 1600):         root USB service-mode display (Shramko)     │
│   either (rooted):             OpenDJI duss_hal_display_push_frame hook     │
│     → goggle H.265 decoder → display plane                                 │
└──────────────────────────────────────────────────────────────────────────┘
```

## Component responsibilities

- **Route A workbench** (`dsp/`, `test/`, `tools/` mirrored/forked from upstream) — PC-only
  decoder/DSP/tooling work; selected backends built from source, `SHA256SUMS` per binary.
- **`src/ground-rx/`** (Route B) — radio-to-frames on the SBC; pure Linux userspace + `wfb-ng`.
- **`src/goggle-sink/`** (Route B) — the USB leg; one `sink` interface, three backends; each
  declares what it writes on the goggle and how it restores stock; selected by verified model
  identity (`zv300` / `zv902`).
- **`tools/latency-bench/`** — glass-to-glass and per-stage latency (camera LED → on-screen,
  high-fps capture), so every optimization is measured.

## Latency, measured where known

| Route / stage | Figure |
|---|---:|
| **A** OpenOFDM on-goggle (fpvdangy, one G3) | ~17–35 ms engine-dependent, vs ~22 ms native |
| **B** Air encode + wfb-ng link | ~10–15 ms (target) |
| **B** SBC RX + FEC + decode | ~10–20 ms (target) |
| **B** USB inject + goggle decode + scanout | ~20–40 ms (Shramko ~46 ms class, to be reduced) |
| **B** glass-to-glass | ~50–70 ms start; drive down in B3 |

## What we deliberately do NOT build

- No video transmitter of any kind on the goggles.
- No radio-firmware, calibration, NVRAM, or bootloader writes.
- No N3 demod bring-up before a reversible N3 root path is proven (Track N / N-DP0).
