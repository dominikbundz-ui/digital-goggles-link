# OpenOFDM — what the waveform is

Reading notes from the decoder code (fpvdangy `ccef188`, earlynerd `3edb1b3` / `1d34efe`,
fpvDROID `81a07e2`), checked by a second pass. No code was run. File:line refers to fpvdangy
unless stated.

## Identity

"OpenOFDM" is the community name for a **reverse-engineered commercial 5.8 GHz digital FPV air
interface** designed by a VTX-chip vendor. There is no public specification. The decoder lineage
is `gilankpam/kepyur` → `Auburn/fpvDROID` (an RTL8812BU Wi-Fi card used as an SDR on Android) →
the earlynerd and fpvdangy Goggles 3 ports (`view/ofdm_tables.h:2`, `test/test_ofdm_e2e.cpp:4,21`).
That whole chain is GPL-2.0. Open8030 / fpvOS (Artosyn AR8030) is a **different** system.

## PHY

| Item | Value |
|---|---|
| FFT / CP | N = 1024, CP = 32 (1/32), 1056 samples per symbol |
| Wide mode | 27 MS/s → 26.367 kHz spacing, 39.11 µs symbols, 25 568 symbols/s, 23.41 MHz occupied |
| Narrow mode | 17 MS/s → 16.60 kHz spacing, 62.12 µs symbols, 14.74 MHz occupied |
| Carriers | 889, K = −444…+444; nothing at K = −8…+3; video cells only at \|K\| ≥ 12 |
| Continual pilots | 24 at fixed K, fixed signs, amplitude 1, placed asymmetrically (used to detect a mirrored spectrum) — `view/ofdm_tables.c:36-43` |
| Scattered pilots | K ≡ 4 (mod 8) grid, 112 places; 28 per symbol, 32 carriers apart, shifting 8 carriers per symbol over a 4-symbol cycle; boosted to 4/3 → 823/823/823/824 data cells per symbol |
| Pilot signs | one PRBS, s[n] = s[n−2] ⊕ s[n−11] (1 + x² + x¹¹, the DVB-T pilot polynomial), seed `0x2b1` at K = −444 (`view/ofdm_channel.c:29-44`); the 24 continual-pilot signs match it 24/24 |
| Video cells | Gray-like 16-QAM, XOR-scrambled with a captured 4-phase table (not a generator). **No FEC, no interleaving.** Clean picture needs EVM below about −14 dB; −10 dB is blocky (`docs/TECHNICAL.md:95`) |
| Data link | carriers K = −9…−11, QPSK, K = 7 rate-1/2 convolutional code (133/171 octal), ~77 kbit/s. Packets `0x56 0x80 type len payload`, CRC-8 poly `0xD5`, ≤ 74 bytes. Type `0xFF` = 15-byte VTX status; other types = MSP DisplayPort OSD rows |
| Mode signalling | byte 0 of the status packet |

## Frames and video coding

| Mode | Symbols per frame | Rate |
|---|---|---|
| 720p60 | 426, every 7th frame 427 | 59.9991 Hz (not exactly 60) |
| 540p90 | 284, +1 every 11th | 90.000 Hz |
| 1080p30 | 852, +1 about every 4th | — |
| 540p60 (narrow) | 268, +1 about every 3rd | — |

The picture starts at symbol 17; each frame's stream ends in the next frame's symbol 2. The video
is **not** H.264/H.265 on the air: it is an intra DCT code in 16×8-pixel units with a fixed cell
budget per unit (720p60: 62 cells per unit, 1280 wide scaled to 960 on the air, ~80 Mbit/s raw).
That is why errors show up as isolated "broken blocks" instead of smearing.

No decoder layout exists yet for 720p30 or 1080p24; 720p50 has a known unit size (74 cells) but
unknown frame timing.

## Channels

R1–R8 5658–5917 MHz, plus E1/F1/F2/F4 and L4–L8. L1–L3 lie below the Sparrow2 Band 4 range
(5470.5–5969.5 MHz). The X.5 MHz LO is moved onto integer-MHz channels with a +500 kHz NCO.

## Unknowns worth chasing

- The vendor spec, and the rule behind the XOR table.
- Whether the PRBS seed is the same on every VTX model (only two VTX classes are cited).
- 960×720p60 long-frame period: 8 in fpvdangy vs 12 in fpvDROID.
- How the stock receiver differs (RX chains, noise figure) — and so the real root cause of the
  range gap.
