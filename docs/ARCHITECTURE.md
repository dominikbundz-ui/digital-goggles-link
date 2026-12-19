# ARCHITECTURE

## Signal chain

```
┌──────────────────────────────────────────────────────────────────────────┐
│ AIR — legal OpenIPC / WFB-ng VTX (5.8 GHz)                                 │
│   camera → H.265/H.264 encoder → wfb-ng TX (WiFi, injection)               │
└───────────────────────────────────────┬────────────────────────────────────┘
                                         │  5.8 GHz WiFi broadcast (FEC, no association)
┌───────────────────────────────────────▼────────────────────────────────────┐
│ GROUND SBC (src/ground-rx/)                                                 │
│   WiFi NIC (RTL8812AU/BU) in monitor mode                                   │
│     → wfb-ng RX + FEC reassembly                                            │
│       → H.265/H.264 elementary stream                                       │
│         → [optional] OSD composite (MSP-DisplayPort from FC)                │
│           → low-latency repacketizer (src/goggle-sink/ feeder)             │
└───────────────────────────────────────┬────────────────────────────────────┘
                                         │  USB cable
┌───────────────────────────────────────▼────────────────────────────────────┐
│ GOGGLE (src/goggle-sink/ adapter — one interface, three backends)          │
│   N3 (zv300, rooted fw 0900):  RNDIS USB video-in  (ArmasF31-style)        │
│   G3 (zv902, fw 1600):         root USB service-mode display (Shramko)     │
│   either (rooted):             OpenDJI duss_hal_display_push_frame hook     │
│     → goggle hardware H.265/H.264 decoder → VIDEO0 / display plane         │
└──────────────────────────────────────────────────────────────────────────┘
```

## Component responsibilities

- **`src/ground-rx/`** — owns the radio-to-frames path on the SBC. Pure Linux userspace +
  `wfb-ng`; no goggle knowledge. Output: a decoded/elementary stream + timing metadata.
- **`src/goggle-sink/`** — owns the USB leg. One `sink` interface, three backends (N3 RNDIS,
  G3 service mode, OpenDJI push-frame). Every backend declares what it writes on the goggle and
  how it restores stock state; selected by verified model identity (`zv300` / `zv902`).
- **`tools/latency-bench/`** — glass-to-glass and per-stage latency measurement (camera LED →
  on-screen, high-fps phone capture), so every optimization is measured, not guessed.

## Latency budget (target, to be measured)

| Stage | Target |
|---|---:|
| Air encode + wfb-ng link | ~10–15 ms |
| SBC RX + FEC + decode | ~10–20 ms |
| USB inject + goggle decode + scanout | ~20–40 ms (Shramko ~46 ms class, to be reduced) |
| **Glass-to-glass** | **~50–70 ms start; drive down via Phase 3** |

## What we deliberately do NOT build

- No Sparrow2 DSP waveform decoder (that is the fpvOS/OpenOFDM route; unproven, G3-only, needs TX).
- No goggle transmitter of any kind.
- No radio-firmware, calibration, NVRAM, or bootloader writes.
