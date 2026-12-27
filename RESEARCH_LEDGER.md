# Research ledger

Everything tried in this line of work, in order, failures included.

## Terms checked (27 December 2026, before the development download)

- Ocean Networks Canada data policy: "All data solely-owned by ONC are available free of charge through web services, internet downloads ... provided under a Creative Commons CC-BY 4.0 License, open and free for anyone to use with attribution." FDSN page for network NV: "Data is distributed under the CC-BY 4.0 license."
- EarthScope waveform service: "Automated or scripted requests can be made using programs such as wget or curl." Limits: at most 5 concurrent connections and 10 connections per second; "We recommend limiting requests to one station for a 24-hour period at the most." Ours are 41 minutes each. Accounts are needed only for restricted data. We use one connection. Note: the host's robots.txt (redirected to an older IRIS site) disallows crawling of query URLs; we rely on the service's own documentation, which invites scripted requests.
- NOAA Marine Cadastre AIS FAQ: "All content is licensed under the CC0 1.0 Universal and dedicated to the public domain." It also quotes Coast Guard language against retransmitting AIS in other forms, so this repository publishes derived numbers, never AIS tracks.

## Scouting stage (26 December 2026)

1. **Formula 1 team radio (engine pitch behind the voice).** Dropped on terms: F1's guidelines bar text and data mining, AI use and copying of audio without a licence. No audio was downloaded, so whether the engine survives radio filtering is unknown.
2. **Doppler speed gun from one roadside recording.** Not tested. The VS13 dataset's authors have already published speed estimation on it, and it carries no clear open licence.
3. **Oregon hydrophone (OO.HYS14).** Weak. Ships mostly pass about 30 km away.
4. **Barkley Canyon seismometer (NV.NCBC).** Propeller harmonics clearly visible.
5. **Propeller reader, frozen on 78 passes, scored once on 264 (16 March - 31 May 2024).** Halves agree within 1% on 58% of passes; 3.2% when halves of different ships are paired. January 2024: 58% of 97.
6. **Cross-ship model: FAILED.** Across different ships, propeller speed adds almost nothing to length for predicting ship speed (residual 0.181 to 0.179). Propellers differ too much.
7. **First same-ship speed test: FAILED.** 25 pairs. Median error 10.0% against 12.4% for assuming no change, but rms 23.9% against 20.8%.
8. **Slide method**, designed after seeing step 7: compare two passes by shifting one log-frequency spectrum along the other. February-May: median 7.5% against 14.7%, 12 pairs. Frozen, then January 2024: 6.1% against 9.4%, 6 pairs.
9. **False matches.** Different-ship pairs passed the match rule 5.8% of the time, same-ship pairs 16.7%.
10. **Loaded or empty: not shown.** Three bulk carriers fit the idea, a tanker with a 5 m draught change showed nothing.

All of January-May 2024 counts as exploration.

## Development stage (2021-2022 data)
