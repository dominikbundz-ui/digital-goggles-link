# digital-goggles-link

Bring an **open digital FPV picture** to **DJI Goggles 3** (`zv902`) and **DJI Goggles N3**
(`zv300`) — without analog, without an HDMI capture box, and **without ever making the goggles
transmit**.

The main line is now **OpenOFDM received on the goggles' own Sparrow2 radio** — because, as of
December 2026, that route *actually flies* on a physical Goggles 3 (live 720p60, receive-only).
A second, both-goggle route (external open receiver → USB display injection) is kept as the
fallback that needs no on-goggle radio work and that an N3 owner can run today.

> **One hard rule (owner's):** the goggles must stay usable. No device step runs without a
> backup + restore path proven at the current access level. See [`AGENTS.md`](AGENTS.md).

## Two routes, one goal

### Route A — on-goggle OpenOFDM (the main line) ★

Receive an open digital 5.8 GHz FPV link **on the goggles' own O4/Sparrow2 radio and CEVA-XC
DSP**, decode it on-device, show it on the panel. No SBC, no cable, lowest latency.

```
Open digital VTX (OpenOFDM / fpvOS / Open8030, 5.8 GHz)
   )))  DJI goggle's OWN Sparrow2 O4 radio (4 RX antennas on G3)
     ──► raw-IQ hook (E3T) OR on-chip CEVA-XC DSP demod  ──►  H.265 → panel
                                                              + on-goggle DVR, MSP OSD
```

This is real, working, open-source today — the **tinkerglass OpenOFDM mods**:
- **[earlynerd/tinkerglass-mod-open-ofdm](https://github.com/earlynerd/tinkerglass-mod-open-ofdm)** — the canonical development line (Phase D/E roadmap, on-chip DSP).
- **[fpvdangy/dji-goggles-3-dangy-ofdm](https://github.com/fpvdangy/dji-goggles-3-dangy-ofdm)** — the *flown reference*: live 720p60 16:9 on a real Goggles 3, three engines (E3T / DSP / DSP-4-antenna), latency ~17–35 ms vs ~22 ms native, on-goggle DVR. **Experimental**, RAM-only, strictly receive-only, stock radio restored on exit.

**digital-goggles-link's role on Route A is PC-side / offline contributor and downstream
integrator**, because the whole demod chain is receive-only and *fully simulatable on a laptop*
(synthetic TX, host end-to-end decode test, strict-timing CEVA-XC DSP simulator). You can do
genuine decoder/DSP engineering and tooling that gates the live work **without ever touching a
Goggles 3**. Only the final live-silicon / flight gates need a physical G3.

### Route B — external open RX → USB display injection (fallback, both goggles) 

Receive the open link on a small SBC and push the picture into the goggles over the **proven
USB display path** (the mechanism that already mirrors a PC/sim screen). Avoids all on-goggle
radio work; higher latency (tethered). This is the route an **N3 owner can actually run today**,
and it is model-agnostic.

```
Open VTX ))) WiFi NIC (monitor) on SBC → wfb-ng RX+FEC → H.265 → USB → goggle display sink
                                            G3: root USB service-mode  |  N3: RNDIS USB-in
```

## Where this leaves you (honest, because you own an N3)

**You own a Goggles N3, not a Goggles 3 — and the OpenOFDM mods run on Goggles 3 only**
(`zv902`, fw `01.00.1600`). So on *your* hardware you cannot run or flight-test the main line.
Your real leverage is split three ways:

1. **PC-side OpenOFDM work (no goggles needed)** — DSP kernels in the simulator, the DVR-repair
   tooling, OSD, docs, build/CI, and architecture decisions. This is where you contribute to
   the main line right now. See [`docs/ROADMAP.md`](docs/ROADMAP.md) → *Track O*.
2. **Route B on your N3** — the only end-to-end picture you can bring up on your own hardware,
   once an N3 access path exists (see the wall below).
3. **The N3 OpenOFDM frontier** — porting on-goggle OpenOFDM reception to the N3 is the one
   thing original to your hardware, but it is gated *first* on N3 root. See *Track N*.

## Open questions that gate spending money

- **Is "OpenOFDM" actually the HDZero waveform family?** The decoder in all these mods is
  kepyur's reverse-engineered **HDZero** decoder (via Auburn/fpvDROID). So the common claim
  that "OpenOFDM ≠ HDZero, incompatible" is **unverified and probably wrong**. Settle this
  before buying a transmitter — see [`docs/FEASIBILITY.md`](docs/FEASIBILITY.md).
- **N3 access.** Public N3 root exists only on fw `0900`; your fw `1300` has no public root and
  downgrade is reported blocked. Decision Point 0 must resolve this before any N3 device work.

## Status

Design / scaffold + a contribution plan against the live OpenOFDM upstreams. Nothing in `src/`
runs yet. Not affiliated with DJI, Artosyn, Divimath/HDZero, OpenIPC, or any vendor.

## License

AGPL-3.0-or-later (matching the OpenOFDM mods it builds on; their decoder bits are GPL-2.0, the
OSD font GPL-3.0). Strictly receive-only, RAM-only, clean-room — inherited discipline.
