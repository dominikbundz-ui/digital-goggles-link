# src/ layout

`ofdm-workbench/` holds a working clean-room link simulator (see its README); the rest is not
implemented yet. Most code changes go to the upstream repos
(`fpvdangy/dji-goggles-3-dangy-ofdm`, `earlynerd/tinkerglass-mod-open-ofdm`) as PRs; this tree
holds our glue, notes and experiments. Anything that touches a device stays behind the rules in
[`../AGENTS.md`](../AGENTS.md).

| Path | Roadmap step | Role |
|---|---|---|
| `ofdm-workbench/` | 2–3 | **Working:** clean-room OpenOFDM link simulator (TX, channel, radio model, receivers, broken-unit metric) that puts dB numbers on the engineering plan's fixes. No device. |
| `field-logs/` | 4, 6 | Test procedures and result tables from the G3 (noise floor per gain step, A/B flights). No serials or personal data. |
| `wfb-research/` | 7 | Offline proof that a wfb-ng HT20 capture from the raw-IQ hook decodes on a PC, with per-symbol cost. No device. |

## Rules for anything that runs on a goggle

- Select the device by bus/port **and** verified model identity (`zv902` G3 / `zv300` N3).
- RAM-only; print the rollback plan before running; a reboot must restore stock O4.
- Receive-only: no build that can arm a transmitter.
