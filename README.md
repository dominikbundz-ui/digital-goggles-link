# digital-goggles-link

Receive an **open digital 5.8 GHz FPV picture on the DJI goggles' own radio** — DJI Goggles 3
(`zv902`) today, DJI Goggles N3 (`zv300`) as the frontier — with **no external receiver, no
extra box, no cable**, and **without ever making the goggles transmit**.

> **One hard rule (owner's):** the goggles must stay usable. Everything here is receive-only and
> RAM-only; a reboot returns the stock DJI radio. No device step runs without a restore path
> proven at the current access level. See [`AGENTS.md`](AGENTS.md).

## What already works

The **OpenOFDM** mods for the tinkerglass platform receive a digital FPV link on the Goggles 3's
own Sparrow2 / O4 radio and show it on the panel:

- **[fpvdangy/dji-goggles-3-dangy-ofdm](https://github.com/fpvdangy/dji-goggles-3-dangy-ofdm)** —
  the flown reference: live 720p60 16:9, three engines (E3T host decode, on-chip DSP, DSP 4
  antennas), on-goggle DVR, MSP OSD. Alpha, tried on one Goggles 3 pair.
- **[earlynerd/tinkerglass-mod-open-ofdm](https://github.com/earlynerd/tinkerglass-mod-open-ofdm)** —
  the upstream: on-chip CEVA-XC demodulator and the 4-antenna work.

Both run on Goggles 3 firmware `01.00.1600` only. Self-reported limits today: the picture breaks
up earlier than the stock receiver at range, latency is ~35–38 ms vs ~22–25 ms stock, and the
DVR records ~41–49 fps and plays 8–12 % slow.

## What this project does

1. **Contribute to the OpenOFDM line** — offline fixes (DSP, decoder, tooling, docs) and careful,
   logged hardware testing on a Goggles 3. See [`docs/ROADMAP.md`](docs/ROADMAP.md).
2. **Understand the waveform properly** — [`docs/OPENOFDM-PHY.md`](docs/OPENOFDM-PHY.md).
3. **Review what exists and fix what is wrong** — [`docs/REVIEW.md`](docs/REVIEW.md), and the
   ranked, measurable plan to reach stock-level range and latency —
   [`docs/ENGINEERING-PLAN.md`](docs/ENGINEERING-PLAN.md).
4. **Find the path to other HD systems on the same radio** (open fpvOS/Open8030 air units, OpenIPC
   / wfb-ng through the raw-IQ hook) and, later, to the **N3** —
   [`docs/FEASIBILITY.md`](docs/FEASIBILITY.md).

**Not in scope, by the owner's choice:** any external receiver, SBC, capture box or USB display
injection. The goggles' own radio does the receiving, or it is not this project.

## Owner's hardware

Goggles 3 on `01.00.1600` (kept there), Goggles N3 on `01.00.1300` (stock, no public root), no
transmitter yet. Netherlands: 5.8 GHz at 25 mW e.i.r.p.

## Status

Plan, knowledge and review documents; contributions go upstream as PRs. Nothing in `src/` runs
yet. Not affiliated with DJI, the VTX vendors, or the upstream authors.

## License

AGPL-3.0-or-later, matching the mods it builds on. Note: their decoder descends from a GPL-2.0
chain (fpvDROID / kepyur) — license compatibility is on the review list.
