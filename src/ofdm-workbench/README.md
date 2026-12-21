# ofdm-workbench — clean-room OpenOFDM link simulator

Puts a dB number on each change proposed in [`../../docs/ENGINEERING-PLAN.md`](../../docs/ENGINEERING-PLAN.md)
before anyone touches a goggle (that plan's WP1). Pure Python + NumPy, runs on a PC, **no device, no
radio, nothing transmitted**.

Written only from the PHY description in [`../../docs/OPENOFDM-PHY.md`](../../docs/OPENOFDM-PHY.md):
no decoder code or captured tables from the GPL mods were copied. Where a real value is unknown to
us (continual-pilot positions, PRBS bit order, the video XOR table) a documented placeholder is
used; these change bit-exactness against a real transmitter, not the error statistics.

## What it models

```
TX (889 carriers, 16-QAM, scattered + continual pilots, PRBS signs)
 -> channel per antenna (fixed taps / Rician / Rayleigh, Jakes Doppler, AWGN, optional tone)
 -> radio: 8-bit dump (floor or round, clipping, bias tone at DC or behind a +500 kHz NCO)
 -> combining: one antenna | wideband MRC (block weights, window, IIR memory, phase align,
               host marker) | 2 eigen-beams | per-carrier MRC of all antennas
 -> 6-bit host link: per-frame shift (peak target / rms target) or a fine multiplier
 -> optional per-frame DC removal, tone canceller
 -> host receiver: comb pilots by squared roots or known signs; hold or time interpolation
    (optional averaging); linear or least-squares delay-fit frequency interpolation; MMSE or ZF
 -> metrics: bit errors, and broken 62-cell video units (no FEC: any bit error breaks a unit)
```

Symbol timing is ideal and there is no frequency offset: the model isolates channel estimation,
combining, quantisation and slicing. The "today" rows are a **model** of the described behaviour,
not the mod's code; they show the size of a mechanism, not a measured gap.

## Run

```bash
cd src/ofdm-workbench
python3 -m pytest -q tests
python3 -m ofdmsim.experiments --quick
python3 -m ofdmsim.experiments
```

The full run writes `results/RESULTS.md` and `results/results.json` (about 1.5 h on 4 cores). Findings of the first run: [`../../docs/SIMULATION-RESULTS.md`](../../docs/SIMULATION-RESULTS.md).
