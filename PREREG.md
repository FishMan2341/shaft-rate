# Pre-registration

Written before any AIS record or waveform from 1 June 2024 onward was downloaded. Tagged `test-freeze`. The only later-dated thing seen is the header line of one 2025 AIS file, read to learn the new file format.

## Claim

A public seafloor earthquake sensor can read a passing ship's propeller speed. For the same ship on two passes, the change in propeller speed, with its track, shows how far it moves per turn each time.

Not claimed: hull fouling, cargo state, fuel use, or anything about a named ship or operator.

## Data

Every pass from 1 June 2024 to 31 December 2025 of a ship at least 130 m long, making at least 6 knots, within 8 km of NV.NCBC or NV.BACME, on a straight track, with sensor data. Days whose source files cannot be fetched after five tries are listed, not replaced. Speed is from AIS positions (15 minutes either side of closest approach), never from sound.

Marks use cargo ships and tankers (AIS types 70-89). Left out by name prefix, decided on development data: POLAR (controllable-pitch propellers) and ALASKAN (diesel-electric), whose shaft speed does not follow ship speed.

Code: `scripts/collect.py`, `scripts/ghosts.py`, `scripts/read.py`, `scripts/score.py`, all at this tag. `scripts/score.py` prints the marks. It is run once.

## Marks

**(a) Halves.** Share of passes whose first and second 15 minutes, read separately, agree on propeller speed within 1%. Chance is the same comparison between different ships of similar length. *Pass:* the lower end of the 95% interval is at least 40% and at least five times chance.

This mark shows that a steady machine was heard. It does not show that it was this ship: on quiet moments with no ship within 12 km, halves still agreed 43% of the time. So a reading counts as the ship's **own** only if the lines also carry 0.6 to 1.4 of the Doppler shift its track predicts. *Reported beside (a), as a condition on the claim:* share of quiet moments accepted as own. If above 5%, the claim of reading "a passing ship's" propeller is withdrawn whatever the marks say.

**(b) Same ship, two passes.** All pairs of own readings of one ship more than 12 hours apart, kept if the two ways of measuring the ratio (comb readings; sliding one spectrum along the other) agree within 1%. Nothing in that rule sees ship speed. Error is the absolute error in ln(speed on pass 2 / speed on pass 1).

- Propeller prediction: ln(propeller ratio) - 0.09 x (change in westbound flag).
- Baseline 1: no change.
- Baseline 2, stronger: -0.01 x (change in westbound flag) + 0.30 x ln(typical speed of the ship's class / speed on pass 1). It is given the first speed, the direction and the class.

All coefficients are fixed from development data in `shaft_rate/score.py`. *Pass:* mean error is lower than **both** baselines, with each 95% interval, from resampling whole ships, above zero. *Inconclusive:* fewer than 45 pairs or fewer than 25 ships.

**(c) Different ships.** Strict match: the pair rule above and a slide score of at least 8. *Pass:* different ships of similar length match at most 5% of the time, and the lower end of the same-ship interval is above that rate.

The looser rule in (b) is **not** an identity test. In development 63% of different-ship pairs passed it, against 80% of same-ship pairs, because any two propeller combs can be lined up. Identity comes from AIS. The loose rates are reported too.

## Absolute propeller speed

The marks concern ratios. Two checks of the absolute value, reported without a pass bar:

1. Published engine data. The POLAR tankers have MAN B&W 7S50MC-C engines of 11,060 kW, rated at 127 rpm and coupled directly to the propeller, and run at constant speed much of the time. Development readings: 126.5 to 127.0 rpm in 16 of 25, others near 106 and 118.
2. Two sensors 15 km apart, one a seismometer and one an accelerometer, reading the same pass. Development: 10 of 10 within 1%.

## Power

From development data (1 July 2021 - 30 June 2022, 94 pairs, 47 ships), resampling whole ships, the chance of passing (b) is about 81% with 20 ships (36 pairs), 88% with 25 ships (45 pairs) and 98% with 40 ships (76 pairs). This is optimistic: the pair rule was chosen on the same data.

## Development results with this exact code

| | Development | Rehearsal, Jan-May 2024 |
|---|---|---|
| Passes read | 1301 | REH_N |
| (a) halves agree | 62.0% [59.2, 64.7], chance 3.3% | REH_A |
| Quiet moments accepted as own | GH_DEV | REH_G |
| (b) pairs, ships | 94, 47 | REH_P |
| Mean error: propeller / no change / stronger baseline | 8.0% / 13.2% / 12.6% | REH_E |
| Gain over no change | 5.2 points [3.6, 6.9] | REH_1 |
| Gain over stronger baseline | 4.6 points [2.5, 6.7] | REH_2 |
| (c) strict match, different / same ship | 3.5% / 11.9% | REH_C |

The rehearsal period was seen during scouting with an earlier method, but the pair rule, coefficients and marks were set before this code ran on it.

## After the test

Scored once and committed whatever comes out, tagged `test-result`. No reruns with changes. If a genuine bug is found, both numbers are published. Anything after the marks is labelled follow-up.
