# ROADMAP

Three tracks. **Track O (on-goggle OpenOFDM) is the main line**; Track B (external RX → USB) is
the both-goggle fallback; Track N (N3 OpenOFDM port) is the frontier gated on N3 root. Every
phase is offline/safe unless it says "live device". The owner's hard rule holds throughout:
**the goggles must stay usable.**

A note on who can do what: the owner has a **Goggles N3, not a Goggles 3**, and the OpenOFDM
mods are **G3-only**. So the owner's hands-on work is the no-G3 items in Track O and the Track N
research; every "needs G3" item is contributed as analysis/code for a G3 owner to run (recruit
via the project Discord), unless a G3 is borrowed or bought.

---

## Track O — on-goggle OpenOFDM (MAIN LINE)

Upstreams: `earlynerd/tinkerglass-mod-open-ofdm` (canonical), `fpvdangy/dji-goggles-3-dangy-ofdm`
(flown reference). Both have **0 open GitHub issues** — the backlog lives in upstream
`PLAN.md` + `DEBUG_LOG.md` and the Discord (`discord.gg/aSwK5FFeAu`), so the entry point is
joining there and opening PRs, not claiming issues.

### O0 — settle the waveform identity (BLOCKING, no G3)
Is "OpenOFDM" the HDZero (OFDM) family? Read fpvDROID/kepyur sources, ask in Discord, confirm
what VTX transmits a receivable signal. Nothing else (hardware spend especially) proceeds on a
guess. See [`FEASIBILITY.md`](FEASIBILITY.md).

### O1 — stand up the offline toolchain (no G3)
Clone both upstreams; get green on the laptop: `dsp/build_dsp.py --check`, `dsp/ceva_asm.py
selftest`, `dsp/ceva_sim.py selftest`, build `test/test_ofdm_e2e.cpp` (synthetic TX via
`test/ofdm_tx.h`), `test/test_nv12_qa.c`. This proves decoder/DSP work with no goggles and
unlocks everything below. Deliverable: a reproducible dev-env doc.

### O2 — PC-side contributions (no G3; highest impact-to-effort first)
- **DVR-repair tooling.** On-goggle DVR records ~41–49 fps of 60 and plays 8–12 % too slow;
  `tools/dvrfix.py` repairs it on a PC but guesses missing-frame positions on broken footage.
  Improve interpolation/detection; harden `sidebyside.py`, `latency.py`, `latency_spill.py`,
  `cells.c`; extend `test/test_ab.py`, `test/test_lat.py` (need only your own 60 fps footage).
- **Port newer upstream 4-ant fixes** into the fork's `ant4/`: diff `8d7c166..1d34efe` on branch
  `phase-d/4ant-mrc-preflight` ("Fix weak-signal breakup, 28-sym reseed glitches, default 4-ant
  L1C"). Pure source/merge + offline bit-exact sim. Good first PR.
- **Phase-D 4-antenna MRC CEVA-XC kernels** (`OP_OFDM_UNPACK_4ANT`, `OP_OFDM_MRC4_COMBINE`,
  4-ant pilot gather): write/optimise and prove the 1251.6 µs / 32-symbol budget in
  `dsp/ceva_sim.py`. Only the live timing gate needs a G3.
- **Host-side OSD/UI:** draw the Betaflight custom glyph icons (`view/osd_font_bf.h`,
  `test/osd_font_test.c`); give the OPENOFDM Select-Aircraft row its missing icon
  (`assets/icon.rgba`, `test/aircraft_test.c`).
- **Docs / translation / build / CI** (you are multilingual; `.github/workflows/ci.yml` exists).
- **Architecture decision (defines this project):** E3T host pathway vs upstream's Sparrow2-only
  direction — pick a line to track and a merge strategy across the divergence. Pure analysis.

### O3 — offline PHY analysis gated on captures (no G3 to run, needs IQ data)
- **Stage-D0.4 Viterbi comb-pilot** (`unwrap_pilots` + `MOVE_MAX=6.0`) replay analysis via
  `test/ofdm_replay_eval.py --local-iq` on multipath/fade OTA captures. Blocker: real IQ
  captures — source from G3 owners in Discord, or capture yourself (wideband SDR ≥27 MS/s +
  an open air unit; verify the SDR bandwidth before buying).

### O4 — live-silicon / flight gates (REQUIRE a physical G3)
Contributed as code for a G3 owner to run, unless a G3 is obtained:
- `docs/TESTING.md` tester matrix (setups A/B/C: does-it-work, 240 fps latency, 3-flight
  reception vs a reference VRX) — the project's #1 explicit ask.
- Stage D0.1–D0.3 silicon/compute budgets; D3 live acceptance (60 s+ live 4-ant 720p60).
- Standalone L1C AMT Lite (`--l1c-lite`) live bring-up; non-720p60 modes on real VTXs; on-goggle
  DVR true-speed/record-all-60; untested-live HUD overlays; confirm the DEBUG_LOG diagonal-
  blockies / DC-LO spur fix on the bench; grow the measurement base beyond one G3 + few VTXs.

---

## Track N — N3 (zv300) OpenOFDM frontier (gated on root)

The only thing original to the owner's hardware. Gated FIRST on N3 root.

### N-DP0 — a reversible N3 access path (BEFORE any N3 device work)
The N3 is on fw `1300`, which has no working public root (root is `0900`-only, patched at
`1000`; `shramko` #309 ADB activation fails). Required before anything touches the N3:
1. A **reversible** path to a root-capable N3 firmware (is `1300 → 0900` possible at all? the
   anti-rollback/dm-verity reality on this exact unit?), stock image off-device, restore
   **proven on this unit**.
2. If no reversible root path exists → the N3 device track stops; do not downgrade on hope.

### N1 — feasibility + read-only recon plan (no device, do now)
Written deliverable: does the N3 use the same Sparrow2/CEVA-XC radio? how many RX chains (~2 vs
4)? what register maps / L1C addresses / USB IDs differ? Mirror this ecosystem's read-only
recon discipline and the brick-safety rules. Explicitly **defer** any demod bring-up.

### N2 — help OpenDJI's N3-root research for fw `1300`
The hard prerequisite. Most useful near-term frontier move; a demod port is not attemptable
until root exists.

---

## Track B — external open RX → USB injection (fallback, both goggles)

The route that needs no on-goggle radio work and that an **N3 owner can run today** (once N3
access exists). Model-agnostic.

- **B-DP0** — rooted goggle with proven stock restore (G3 available today via tinkerglass/
  OpenDJI/Shramko; N3 gated on Track N / N-DP0).
- **B1 (no goggle)** — OpenIPC/`wfb-ng`: air unit + SBC + WiFi NIC monitor mode → FEC → H.265
  frames; measure air→SBC latency + loss. `src/ground-rx/`.
- **B2 (bench, recorded source)** — goggle USB display sink, one `sink` interface, backends:
  G3 service mode, N3 RNDIS, OpenDJI `duss_hal_display_push_frame`. Every step states what it
  writes and restores it. `src/goggle-sink/`.
- **B3 (live)** — join B1+B2: live link → SBC decode → USB sink → screen; measure
  glass-to-glass; optimise the USB leg.
- **B4** — OSD/telemetry/usability.

---

## Non-goals (permanent)

- No video transmission from the goggles (and the N3 cannot transmit at all).
- No calibration / NVRAM / modem-firmware / bootloader writes.
- No FCC/region/TX-power unlock of anything.
- No prebuilt device binaries shipped or run on a device without building from source +
  `SHA256SUMS`.
