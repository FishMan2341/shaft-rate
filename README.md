# shaft-rate

An earthquake sensor on the seafloor off Vancouver Island can feel the propellers of ships passing overhead. This project reads propeller speed from that public signal.

**The main speed test failed.** Rules were registered first (`PREREG.md`, tag `test-freeze`) and scored once on June 2024 - December 2025 (`results/test.json`, tag `test-result`).

| Mark | Result | |
|---|---|---|
| (a) Two halves of a pass agree on propeller speed within 1% | 67% of 2,380 passes [65, 69]; chance 3% | pass |
| (b) Propeller change predicts a ship's speed change better than simple guesses | error 7.5%, against 9.2% for no change (gain 1.7 points [-0.6, 4.3]) and 8.9% for a stronger baseline (gain 1.4 [-0.2, 3.2]); 265 pairs, 99 ships | **fail** |
| (c) Different ships wrongly matched, strict rule | 2.0% [1.4, 2.5]; same ship 12.1% [7.3, 17.0] | pass |

Agreement between halves is not enough by itself: it also happened in 44% of quiet moments with no ship nearby. Requiring the ship's own Doppler shift cut that to 4.2%, and 46% of real passes met it. So the sensor can read many ships' propeller speed, but this test did not show that the reading tells you how far a ship moves per turn.

It does not detect hull fouling, cargo or fuel use, and nothing here says any ship or operator is underperforming. `RESEARCH_LEDGER.md` lists everything tried, failures included.

## Run

`scripts/collect_loop.sh START END`, then `scripts/read.py START END NAME.pkl`, then `scripts/score.py NAME.pkl OUT.json`. Needs numpy and scipy, and zstandard for dates from July 2022. Raw waveforms and nationwide AIS files are streamed, never stored.

## Data

- Seismic waveforms: Ocean Networks Canada, NEPTUNE network (NV), doi:10.7914/SN/NV, CC BY 4.0, served by EarthScope. The clips and spectra in `export/` are derived from these.
- Ship positions: NOAA Office for Coastal Management, Marine Cadastre AIS, CC0 1.0. Raw AIS is not redistributed here.

Code: MIT.
