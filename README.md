# digital-goggles-link

Show an **open digital FPV link** on **DJI Goggles 3** (`zv902`) **and DJI Goggles N3**
(`zv300`) over USB — without analog, without an HDMI capture box on the goggle side, and
without ever making the goggles transmit.

**Both goggles are first-class targets.** They share one architecture; only the goggle-side
USB sink backend differs (G3 service mode vs N3 RNDIS). See the parity note under *Status*.

> **One hard rule (owner's):** the goggles must stay usable. No step runs without a backup +
> restore path that is known to work at the current access level. See
> [`AGENTS.md`](AGENTS.md).

## What it is

A pocket **ground pipeline** that receives a fully-open digital FPV video link on a small
single-board computer (SBC), decodes it, and pushes the picture into the DJI goggles through
the goggles' **existing, proven USB display path** — the same mechanism that already works
for PC/simulator mirroring.

```
Open digital VTX (OpenIPC / WFB-ng, 5.8 GHz)
   )))  WiFi NIC in monitor mode on a ground SBC (Radxa Zero 3 / Pi Zero 2 W class)
     ──► wfb-ng RX + FEC  ──►  H.265/H.264 elementary stream
       ──► low-latency repacketizer  ──USB──►  DJI goggle display sink
                                                 ├── G3  (fw 1600, rooted): USB service-mode display
                                                 └── N3  (fw 0900, rooted): RNDIS USB video in
```

The **novel software** is only the ground pipeline and the goggle-side sink adapter. The two
hardest things other projects fight — decoding a foreign waveform on the Sparrow2 DSP, and
transmitting an uplink from the goggles — are **avoided entirely**. (This also means the route
fits the **N3, which is receive-only and cannot transmit at all**.)

## Why this route (not the others)

| Route | Non-analog? | Works today? | Goggle TX? | Firmware-radio risk | Both goggles? |
|---|---|---|---|---|---|
| **This (external RX → USB inject)** | ✅ digital | halves proven, integration new | **no** | **none** (volatile root, USB only) | ✅ G3 + N3 |
| Sparrow2 digital RX (fpvOS/OpenOFDM) | ✅ digital | alpha, **no live video** | **yes** (bind) | high (encrypted CP wall) | ✗ G3-only; N3 can't TX |
| Analog on Sparrow2 (Shramko/Visor/raven) | ✗ analog | yes (G3); N3 demoed on fw 0900 | no | medium (N3 needs /vendor writes) | partial |
| HDMI capture box → goggle | ✅ digital | **impossible** (no HDMI/analog-in) | no | — | ✗ |

## Target hardware

- **Goggles (display):** DJI Goggles 3 **or** DJI Goggles N3 — equal targets.
- **Air (source):** any OpenIPC / WFB-ng air unit. HDZero / Walksnail possible later via an
  HDMI/USB capture source (worse latency).
- **Ground SBC:** a small Linux board with a WFB-capable WiFi NIC (RTL8812AU/BU class).

## Status

Design / scaffold. Nothing here runs yet. See [`docs/ROADMAP.md`](docs/ROADMAP.md) and
[`docs/FEASIBILITY.md`](docs/FEASIBILITY.md).

**Readiness is asymmetric, and honesty about it is the point:**
- **G3** — the enabling step (root via DJI USB service mode on fw `01.00.1600`) **exists today**
  (tinkerglass / OpenDJI / Shramko). G3 can be worked on now.
- **N3** — public root is confirmed only on fw `0900`, was **patched in fw `1000`**, and the
  owner's fw `1300` has **no working root** (a real N3/1300 report shows ADB activation
  failing; the `body=d6` step is unresolved). **No documented downgrade `1300 → 0900`** exists,
  and the slots are signed + dm-verity. So the N3 target is gated on an access path that does
  not exist publicly yet — Decision Point 0 must resolve it before any N3 work.

Both remain first-class in the design; N3 simply has a harder front door right now.

## License

AGPL-3.0-or-later (matching the surrounding DJI-goggle open ecosystem). Not affiliated with,
authorized, or endorsed by DJI, Artosyn, OpenIPC, or any vendor.
