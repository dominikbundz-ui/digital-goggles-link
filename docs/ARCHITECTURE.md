# ARCHITECTURE

One signal chain: the goggles' own radio receives, the goggles decode, the panel shows it.

```
┌──────────────────────────────────────────────────────────────────────────┐
│ AIR — 5.8 GHz digital VTX (OpenOFDM today; fpvOS / OpenIPC later)          │
└───────────────────────────────────────┬────────────────────────────────────┘
                                         │  over the air — no external receiver
┌───────────────────────────────────────▼────────────────────────────────────┐
│ DJI GOGGLE — own Sparrow2 / O4 radio (G3: 4 RX chains; N3: ~2)              │
│   L1C / RXDFE capture (27 MS/s wide, 17 MS/s narrow)                        │
│   ├─ E3T  : 6-bit I/Q over internal USB → A55 host OFDM demod (+MRC4)       │
│   ├─ DSP  : on-chip CEVA-XC demod (AP + CP + DSP)                           │
│   └─ 4ant : on-chip 4-antenna MRC (WIP)                                     │
│   → DCT video cells → frame → panel   + DVR, MSP DisplayPort OSD, HUD      │
│   receive-only · RAM-only · stock O4 restored on exit or reboot            │
└──────────────────────────────────────────────────────────────────────────┘
```

## Where this project works

Most work happens against the upstream repos and goes back as PRs. Off-device workbench (no
goggles needed):

| Tool (upstream) | Use |
|---|---|
| `test/ofdm_tx.h` | synthetic transmitter |
| `test/test_ofdm_e2e.cpp` | host end-to-end decode |
| `dsp/ceva_sim.py`, `dsp/ceva_asm.py` | strict-timing CEVA-XC simulator + assembler |
| `test/ofdm_replay_eval.py` | replay saved E3T IQ captures through a demod |
| `tools/dvrfix.py` etc. | PC-side DVR / latency repair |

On-device (G3, RAM-only): install / exit / restore checks, noise-floor per gain step, logged A/B
flights, E3T IQ captures.

## Future receive paths on the same chain

- **fpvOS / Open8030:** capture at 15.36 MS/s → resample to 5.6/11.2 MS/s → OFDM sync/FFT/MRC →
  802.16e QC-LDPC → H.265 → goggle hardware decoder. Receive-only spectator only.
- **OpenIPC / wfb-ng:** HT20 captured at 27/30.72 MS/s → software 802.11n RX → wfb FEC → H.265 →
  hardware decoder. Research; prove offline first.

## What we deliberately do NOT build

- No transmitter of any kind on the goggles.
- No external receiver, SBC, capture box or USB display injection.
- No persistent radio-firmware, calibration, NVRAM or bootloader writes.
