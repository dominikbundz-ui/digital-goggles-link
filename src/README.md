# src/ layout

Nothing here is implemented yet — these are the module boundaries the ROADMAP fills in, in
order. Keep goggle-side code (anything that touches a device) strictly inside `goggle-sink/`
and behind the device-safety invariants in [`../AGENTS.md`](../AGENTS.md).

### Track O — on-goggle OpenOFDM (main line)

Most Route-A work happens **against the upstream repos** (`earlynerd/tinkerglass-mod-open-ofdm`,
`fpvdangy/dji-goggles-3-dangy-ofdm`) and is contributed there as PRs — it is PC-side and needs
no goggles. What lives *here* is the glue and the decisions:

| Path | Track | Role |
|---|---|---|
| `ofdm-workbench/` | O1–O3 | Notes + scripts to stand up the upstream offline toolchain (synthetic TX, host e2e, `ceva_sim`), our DVR-tooling patches, and saved-capture replay harness. No device. |
| `../docs/` (arch decision) | O2 | The E3T-host vs Sparrow2-only line choice + merge strategy across the upstream divergence. |

### Track B — external RX → USB injection (fallback)

| Path | Track | Role |
|---|---|---|
| `ground-rx/` | B1 | OpenIPC / `wfb-ng` receive + FEC + H.265/H.264 decode on the SBC. No goggle knowledge. |
| `goggle-sink/` | B2 | USB display-sink adapter. One `sink` interface; backends: `n3_rndis/`, `g3_service/`, `opendji_pushframe/`. Each declares its writes + restore. |
| `osd/` | B4 | MSP-DisplayPort OSD/telemetry composite before the USB leg. |
| `../tools/latency-bench/` | B1+ | Per-stage and glass-to-glass latency measurement. |

## Rules for anything under `goggle-sink/`

- Select the device by bus/port **and** verified model identity (`zv300` N3 / `zv902` G3).
- Print the rollback plan before any write; capture original bytes + SHA-256 first.
- Volatile/runtime changes only where possible (service mode, RNDIS, `LD_PRELOAD`); no
  persistent `/vendor` or `/system` writes, no radio firmware, no TX.
- A recorded-stream bench mode must exist so the sink can be developed without a live link.
