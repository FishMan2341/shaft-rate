# shaft-rate

An earthquake sensor on the seafloor off Vancouver Island can feel the propellers of ships passing overhead. This project reads propeller speed from that public signal and, for a ship that passes twice, works out how far it moved per propeller turn each time.

**Status: work in progress.** The test on sealed data has not been run. See `RESEARCH_LEDGER.md` for everything tried so far, including what failed.

It does not detect hull fouling, cargo or fuel use, and nothing here says any named ship is underperforming.

## Data

- Seismic waveforms: Ocean Networks Canada, NEPTUNE network (NV), doi:10.7914/SN/NV, CC BY 4.0, served by EarthScope.
- Ship positions: NOAA Office for Coastal Management, Marine Cadastre AIS, CC0 1.0. Raw AIS is not redistributed here.

Code: MIT.
