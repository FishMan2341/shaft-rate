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
Sensor NV.NCBC (seismometer, 398 m) and, for ships that pass it, NV.BACME (accelerometer, 897 m, 15 km away). Window 1 July 2021 - 30 June 2022, chosen because both sensors were recording. All three components averaged.

11. **Shared hum.** In summer 2021 many ships "read" 84-91 rpm: sensor or platform lines. Removing the average line spectrum of other ships within 30 days fixes this (July-August: 63% to 66% of passes readable at NCBC, cluster gone).
12. **Ghost control, and it hurt.** Laying real ship tracks over moments with no ship within 12 km, the reader still accepted 43% of windows, because the sensor hears distant ships. So agreement between two halves shows a steady machine was heard, not that it was this ship. The earlier "3% by chance" figure flattered the method.
13. **Doppler attribution** (`doppler.py`). Measure how much of the ship's own expected Doppler the lines really carry: 1 is this ship, 0 a distant or fixed source. Requiring 0.6-1.4 cuts ghost acceptance from 43% to 1% and keeps 52% of real passes (July-August 2021).
14. **"False matches" between different ships.** The slide aligns any two harmonic combs and agrees with the independent reading in over half of different-ship pairs. It measures a speed ratio, not identity, so passing it is not a false reading. An identity score from relative line strengths is weak (AUC 0.71). Ship identity comes from AIS.
15. **Direction.** On 113 early pairs, propeller change alone predicted speed change worse than assuming no change (median 9% against 6%). Pairs going the same way repeat to about 2-5%, but westbound passes cover roughly 10-25% less per turn, plausibly loaded ships meeting ocean weather. Direction must be in both the model and the baseline.
16. **Pair rule chosen on 2021-2022.** Requiring the two ratio readings to agree within 1% keeps 94 of 118 pairs (47 ships) and removes most wrong-harmonic errors. Mean error 8.0%, against 13.2% for no change and 12.6% for a baseline given first speed, direction and class.
17. **Rehearsal on January-May 2024: did NOT pass.** 17 pairs from 12 ships: 13.6% against 14.7% (no change) and 12.1% (stronger baseline); different ships passed the strict match 7.3% of the time against a planned 5% bar. Halves agreed on 67%. So nothing was frozen on this version.
18. **What went wrong.** Two or three pairs had a wrong harmonic in one reading. Most other large errors are real: same propeller speed, different ground speed, mostly bulk carriers going west. Changes, set on 2021-22 plus January-May 2024: readings must beat the next-best rate by a margin of 1; pairs need a slide score of 5; the strict different-ship test needs 9. A third untouched development year (July 2022 - July 2023) was then collected to check this version.
19. **NOAA file change.** On 27 December 2026 NOAA's January-June 2024 zip files returned 404 although still listed. Dates from July 2022 onward use NOAA's own newer zstd files.
20. **Ghosts, larger sample.** 23 of 665 quiet moments (3.5%) accepted as own in 2021-22, 8 of 290 (2.8%) in January-May 2024.
21. **Third development year with the step 18 version: did NOT pass.** 123 pairs, 72 ships. Median error 5.8% against 10.3% (no change) and 8.3% (stronger baseline). Mean error 11.6% against 14.8% and 13.4%: better than no change, not reliably better than the stronger baseline (gain 1.8 points, interval -0.8 to 4.5). Different ships passed the strict match 5.4% of the time. Two-sensor passes agreed 8 of 9.
22. **Why.** The largest errors are ships with nearly the same propeller speed but very different ground speed (one covered 2.6 m per turn on one pass and 6.2 m on another). Some were slowing down or speeding up during the pass.
23. **Final version, set on all development data (2021-07 to 2023-07 and January-May 2024).** (i) Speed must be steady within 3% between the two 15-minute halves of the track. (ii) The baseline was refitted to be as strong as possible under the same error measure (class speeds, direction, first speed). (iii) The propeller prediction gets those same inputs plus the propeller ratio, so the only difference is the sound. Holding out ships in five folds: 7.8% against 11.2%, gain 3.4 points [1.9, 4.8]. Propeller ratio and direction alone, without the first speed: 8.4%, gain 2.7 points [0.9, 4.5]. (iv) Strict match score 10. These numbers come after seeing the data and are optimistic.

## Sealed test (1 June 2024 - 31 December 2025), scored once

24. **Mark (a) PASS, mark (b) FAIL, mark (c) PASS.** All 579 days fetched. 265 pairs from 99 ships.
    - (a) Halves agreed on 67.3% of 2,380 passes [65.3, 69.2]; chance 3.3%. Quiet moments accepted as own: 47 of 1,118 (4.2%), under the 5% limit.
    - (b) Mean error 7.5%, against 9.2% for no change (gain 1.7 points [-0.6, 4.3]) and 8.9% for the stronger baseline (gain 1.4 points [-0.2, 3.2]). Both intervals include zero, so it fails.
    - (c) Different ships passed the strict match 2.0% of the time [1.4, 2.5]; same-ship pairs 12.1% [7.3, 17.0].

## After the test (exploratory, changes no mark)

25. **One ship gave 45 of the 265 pairs**, and the propeller prediction did worse than "no change" on it. Counting each ship once: gain 2.9 points over no change [1.3, 4.5], 1.4 over the stronger baseline [-0.1, 2.8], still not clear of zero. Leaving that ship out, both intervals clear zero (2.9 [1.0, 4.8] and 2.0 [0.3, 3.5]), but that choice was made after seeing the result and does not count. Settling it needs new data and a fresh registration that weights ships equally.
26. **Test ships changed speed less** than development ships: "no change" was wrong by 9.2% on average, against 13.1% in development. When speed barely changed (under 5%), the propeller prediction was worse (5.2% error against 2.2%). When it changed by 10-20%, it was better (6.5% against 13.5%).
27. **Not done:** distance per turn over time and the fuel arithmetic. Both depended on mark (b) passing.
28. **Clips and spectra** in `export/` are picked for the clearest matches, so they are not typical. Checked by measurement only: peak -1.5 dBFS, no clipped samples, strongest tone 10 to 29 dB above its neighbours at 173 to 402 Hz. Nobody has listened to them.

## Audit before release (a second AI agent, changes no mark)

`scripts/audit.py`, results in `results/audit.json`.

29. **Marks recomputed** with separately written code: 265 pairs, 99 ships, errors 7.52%, 9.17%, 8.88%; gains 1.7 [-0.6, 4.4] and 1.4 [-0.2, 3.1]; 45.8% and 67.3% of 2,380. Same as registered.
30. **Accepted is not the same as correct.** The page used to say the propeller was "read on 46% of passes". It now says a reading passed both checks. If passes fool the code as often as empty moments do (4.2%), up to about 1 in 11 accepted readings came from something else, and some of the rest sit at half the true rate. The 2,380 are readings of 2,322 passes.
31. **Raw waveforms read again** with a method that never removes the Doppler shift first. 10 random accepted passes: 8 at the same rate, 2 at exactly double, where the odd multiples present and the length of the ships (235 m and 349 m) favour the lower rate. The sound fitted the ship's own Doppler on 8, and was unclear on 2. 10 random rejected passes: 3 at the same rate, and at least one clear propeller that the code missed.
32. **Agreement is not built in.** Noise under real ship tracks: accepted 2 of 320. A fixed machine: halves agreed 58 of 60, accepted 0. A moving ship: accepted 58 of 60.
33. **Control.** The empty moments leave out anything within 12 km, so they cannot show what a second ship nearby does. That was checked separately: with another large ship within 12 km, 41% of 813 readings were accepted, against 48% of 1,567 without.
34. **The striped picture.** Noise gives no stripes and a rate 3% off breaks them up, but half or 1.5 times the rate gives stripes too, so the picture cannot prove the rate.
35. **Freeze.** GitHub logged the freeze commit at 15:01:47 UTC on 27 December 2026. The first sealed file was written at 15:02:16 UTC.
