# Pre-registration

Written before any AIS record or waveform from 1 June 2024 onward was downloaded. Tagged `test-freeze`. The only later-dated things seen are the header line of one 2025 AIS file, read to learn the new file format, and HTTP headers (status and size) of a few later AIS files.

## Claim

A public seafloor earthquake sensor can read a passing ship's propeller speed. For the same ship on two passes, the change in propeller speed, with its track, shows how far it moves per turn each time.

Not claimed: hull fouling, cargo state, fuel use, or anything about a named ship or operator.

## Data

Every pass from 1 June 2024 to 31 December 2025 of a ship at least 130 m long, making at least 6 knots, within 8 km of NV.NCBC or NV.BACME, on a straight track, with sensor data. Days whose source files cannot be fetched after five tries are listed, not replaced. Speed is from AIS positions (15 minutes either side of closest approach), never from sound.

Marks use cargo ships and tankers (AIS types 70-89). Left out by name prefix, decided on development data: POLAR (controllable-pitch propellers) and ALASKAN (diesel-electric), whose shaft speed does not follow ship speed.

Code: `scripts/collect.py`, `scripts/ghosts.py`, `scripts/read.py`, `scripts/score.py`, all at this tag. `scripts/score.py` prints the marks. It is run once.

## Marks

**(a) Halves.** Share of passes whose first and second 15 minutes, read separately, agree on propeller speed within 1%. Chance is the same comparison between different ships of similar length. *Pass:* the lower end of the 95% interval is at least 40% and at least five times chance.

This mark shows that a steady machine was heard. It does not show that it was this ship: on quiet moments with no ship within 12 km, halves still agreed 39% of the time (662 of 1,693). So a reading counts as the ship's **own** only if the lines also carry 0.6 to 1.4 of the Doppler shift its track predicts. *Reported beside (a), as a condition on the claim:* share of quiet moments accepted as own. If above 5%, the claim of reading "a passing ship's" propeller is withdrawn whatever the marks say.

**(b) Same ship, two passes.** All pairs of own, unambiguous readings, at steady speed, of one ship more than 12 hours apart. Steady: speed in the 15 minutes before and after closest approach within 3%. Unambiguous: the chosen rate beats every rate more than 2% away by at least 1 score unit. A pair is kept if the two ways of measuring the ratio (comb readings; sliding one spectrum along the other) agree within 1% and the slide scores at least 5. The size of the speed change plays no part in any of these rules; the track enters only through the Doppler and steadiness checks. Reported, no pass bar: R - 0.075 D, which ignores the first speed, against baseline 2; median errors; pairs going the same way.

Error is the absolute error in ln(speed on pass 2 / speed on pass 1).

Write D for the change in the westbound flag (second pass minus first), T for ln(typical speed of the ship's class / speed on pass 1) and R for ln(propeller speed 2 / propeller speed 1).

- Propeller prediction: -0.07 D + 0.25 T + 0.85 R.
- Baseline 1: no change.
- Baseline 2, stronger: -0.06 D + 0.52 T. Same inputs, fitted the same way on the same data, without the sound.

All coefficients are fixed from development data in `shaft_rate/score.py`. *Pass:* mean error is lower than **both** baselines, with each 95% interval, from resampling whole ships, above zero. *Inconclusive:* fewer than 80 pairs or fewer than 40 ships.

**(c) Different ships.** Strict match: the pair rule above and a slide score of at least 10. *Pass:* the upper end of the 95% interval for different ships of similar length is at most 5%, and the lower end of the same-ship interval is above that rate.

The looser rule in (b) is **not** an identity test: in development 43% of different-ship pairs met the two rules in (b), against 71% of same-ship pairs, because any two propeller combs can be lined up. Identity comes from AIS. The loose rates are reported too.

## Absolute propeller speed

The marks concern ratios. Two checks of the absolute value, reported without a pass bar:

1. Published engine data. The POLAR tankers have MAN B&W 7S50MC-C engines of 11,060 kW, rated at 127 rpm and coupled directly to the propeller, and run at constant speed much of the time. Development readings: 126.2 to 127.0 rpm in 43 of 64. Five read 63 rpm, exactly half, which is a known failure of the reader. The rest are lower speeds, mostly near 106.
2. Two sensors 15 km apart, one a seismometer and one an accelerometer, reading the same pass. Development: 21 of 22 within 1%.

## Development results with this exact code

1 July 2021 - 31 July 2023 and 1 January - 31 May 2024. The rules and coefficients were set on these data, so expect the test to come out somewhat worse. Two earlier versions did not hold up on the next development period (ledger items 17 and 21).

| | Development |
|---|---|
| (a) halves agree | 65.7% of 3,389 [64.0, 67.3]; chance 3.3% |
| Passes with an own reading | 44.5% [42.7, 46.3] |
| Quiet moments accepted as own | 63 of 1,693 (3.7%) |
| (b) pairs, ships | 292, 141 |
| Mean error: propeller, stronger baseline, no change | 7.8%, 11.1%, 13.1% |
| Gain over no change | 5.4 points [4.1, 6.7] |
| Gain over stronger baseline | 3.3 points [1.9, 4.7]; ships held out in five folds: 3.4 [1.9, 4.8] |
| (c) strict match | different ships 1.4% [1.0, 2.0]; same ship 10.6% [6.3, 15.2] |

## Power

Resampling whole ships from development data, the chance of passing (b) is 77% with 40 ships (82 pairs), 85% with 50 (103 pairs), 89% with 60 (124 pairs) and 98% with 100 (205 pairs). Below 80 pairs or 40 ships the result is called inconclusive. These figures are optimistic for the reason above.

## After the test

Scored once and committed whatever comes out, tagged `test-result`. No reruns with changes. If a genuine bug is found, both numbers are published. Anything after the marks is labelled follow-up.
