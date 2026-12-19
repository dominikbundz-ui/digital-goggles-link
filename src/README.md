# src/ layout

Nothing here is implemented yet — these are the module boundaries the ROADMAP fills in, in
order. Keep goggle-side code (anything that touches a device) strictly inside `goggle-sink/`
and behind the device-safety invariants in [`../AGENTS.md`](../AGENTS.md).

| Path | Phase | Role |
|---|---|---|
| `ground-rx/` | 1 | OpenIPC / `wfb-ng` receive + FEC + H.265/H.264 decode on the SBC. No goggle knowledge. |
| `goggle-sink/` | 2 | USB display-sink adapter. One `sink` interface; backends: `n3_rndis/`, `g3_service/`, `opendji_pushframe/`. Each declares its writes + restore. |
| `osd/` | 4 | MSP-DisplayPort OSD/telemetry composite before the USB leg. |
| `../tools/latency-bench/` | 1+ | Per-stage and glass-to-glass latency measurement. |

## Rules for anything under `goggle-sink/`

- Select the device by bus/port **and** verified model identity (`zv300` N3 / `zv902` G3).
- Print the rollback plan before any write; capture original bytes + SHA-256 first.
- Volatile/runtime changes only where possible (service mode, RNDIS, `LD_PRELOAD`); no
  persistent `/vendor` or `/system` writes, no radio firmware, no TX.
- A recorded-stream bench mode must exist so the sink can be developed without a live link.
