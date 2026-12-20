# FEASIBILITY

What is proven, what is new, and where the walls are. Updated 2026-12-20 after a verified
multi-agent sweep (static reading of the code, no code from other repos was run).

**Scope rule:** only routes where the **goggles' own radio** receives the signal. External
receivers, SBCs and USB display injection are excluded by the owner's choice.

## Main line: OpenOFDM on Goggles 3 — works today (alpha)

`fpvdangy/dji-goggles-3-dangy-ofdm` receives live 720p60 on the Goggles 3's own Sparrow2 radio,
receive-only and RAM-only (a reboot restores the stock O4 radio). Engines:

| Engine | Where it runs | State |
|---|---|---|
| E3T (default) | raw 6-bit I/Q over the internal USB, decoded on the A55 host; 4-antenna MRC when the CP hook is ready | the only engine flown for range |
| DSP | on-chip CEVA-XC demodulator (earlynerd) | flown a few times; loses weak signal earlier than E3T (in simulation) |
| DSP 4 antennas | hand copy of upstream branch `phase-d/4ant-mrc-preflight` @ `8d7c166` | simulated, flown once; upstream fixes in `1d34efe` not yet carried |

Known limits (self-reported, one goggles pair, goggles ~1 m apart with different antennas):
far-range broken blocks 18.6–22.2 % vs 1.5–1.8 % stock; latency ~35–38 ms vs ~22–25 ms stock;
DVR 41–49 fps, 8–12 % slow (the DJI panel-capture recorder, not the decoder); modes other than
720p60 only tested against a synthetic transmitter. **The root cause of the range gap is
unknown** — there are no per-frame gain/clip/antenna logs from the range flights. See
[`REVIEW.md`](REVIEW.md) for the concrete suspects.

Platform facts: tinkerglass validates G3 `01.00.1600`; N3 `0900` is experimental. Upstream
`main` (`3edb1b3`) deleted the E3T host path; the fork keeps it as default. The E3T origin repo
(0x796935) now returns 404, so the fork is its only maintained home.

## Other HD systems on the goggles' own radio

| System | Route | Feasibility | Blockers | G3 | N3 |
|---|---|---|---|---|---|
| **OpenOFDM** (this waveform) | tinkerglass mod, E3T / DSP engines | **works, alpha** | range gap, one test pair, fw 1600 only | ✅ | ✗ |
| **fpvOS / Open8030** (open AR8030 air units: Caddx Ascent, BETAFPV P1) | Sparrow2 IQ → resample to 5.6/11.2 MS/s → OFDM sync/FFT/MRC → 802.16e QC-LDPC → H.265 → hardware decoder (`bkleiner/tinkerglass-mod-fpvos`) | medium-low | on-chip LDPC throughput unproven, no picture yet; a standalone link needs goggle-side uplink TX — **refused** (receive-only rule, EU law). Open8030 reports a receive-only spectator mode | ✅ (future) | ✗ |
| **OpenIPC / wfb-ng** | wfb-ng HT20 (~17.5–17.8 MHz) captured by the existing raw-IQ hook at 27 / 30.72 MS/s → software 802.11n RX → wfb FEC → H.265 → hardware decoder. The TX side is ours, so it can be set `ldpc=0 stbc=0` to simplify the receiver | low, research | nobody has started; compute budget unmeasured; bursty packets, unlike today's engines; 40 MHz does not fit | ✅ (research) | ✗ |
| **Walksnail / Avatar** | — | blocked | closed MAC, bind, likely encryption; AR8030 identity unverified | ✗ | ✗ |
| **DJI O3/O4** | native, not a mod | native only | encrypted, bind-locked. G3 receives O4 and O3; N3 receives O4 only | native | native O4 |

Note the name collision: `jhshi/openofdm` is an unrelated open 802.11 OFDM FPGA decoder — useful
as a reference for the wfb-ng route, nothing to do with the FPV waveform.

## The N3 wall

- Public N3 root exists only on fw `0900` (patched in `1000`); the owner's fw `1300` has no
  public root; no documented `1300 → 0900` downgrade; slots signed + dm-verity.
- The N3 Sparrow2 has ~2 RX chains (G3: 4), receive-only. The only N3 Sparrow2 receive code
  (yi5/AnalG3N, AP path at 10.24 MS/s) was archived 2026-12-12; raven's N3 port is in bring-up.
- No N3 OFDM work exists anywhere. **Leave the N3 stock on `1300`** and watch for a public root
  or a verified safe downgrade; do not try unverified tools.

## Legal (NL/EU, general info — not legal advice)

The goggles never transmit. The only transmitter is the air unit: 5.8 GHz (5725–5875 MHz) is
licence-exempt at 25 mW e.i.r.p. (CEPT 70-03 / Dutch tables). Any goggle-side TX build (such as
fpvOS's planned `--live-tx`) is out of bounds.
