# Shaft Rate

An earthquake sensor on the seafloor off Vancouver Island feels passing ships. This project reads how fast a ship's propeller is turning from that public signal.

![Black stripes on yellow that lean in, straighten and lean out as a ship passes](site/record.png)

12 minutes of one ship passing. Each line is 8 turns of the propeller, laid under the last one, so the beats stack into stripes. They bend as the ship comes and goes. Sound and picture: Ocean Networks Canada, NEPTUNE seismic stations, CC BY 4.0, filtered and altered.

The page in `site/` plays this pass 30 times faster and lets you slide one pass over another to measure the change in propeller speed. To see it, run `python -m http.server -d site` and open the address it prints.

## Result

The rules were registered first (`PREREG.md`, tag `test-freeze`) and scored once on June 2024 to December 2025 (`results/test.json`, tag `test-result`).

**The strict reading accepted 45.8% of 2,380 ship passes and 4.2% of 1,118 moments with no large ship within 12 km.** It needs two things: the two halves of a pass, read separately, agree on propeller speed within 1%, and the hum carries the Doppler shift that this ship's track predicts. The limit on empty moments (5%) was registered as a condition on the claim. The 45.8% had no pass mark.

The three registered marks:

| Mark | Result | |
|---|---|---|
| (a) Two halves of a pass agree within 1% | 67.3% of 2,380 passes [65.3, 69.2]; halves of different ships 3.3% | pass |
| (b) Propeller change predicts a ship's speed change better than both simple guesses | error 7.5%, against 9.2% for "no change" and 8.9% for a stronger baseline; 265 pairs, 99 ships | **fail** |
| (c) Different ships wrongly matched, strict rule | 2.0% [1.4, 2.5]; same ship 12.1% [7.3, 17.0] | pass |

Mark (a) flatters the method. Halves also agreed in 44.1% of the empty moments, because other machines hum steadily too. That is why the strict reading leads.

## What failed

Mark (b) was the useful one. The propeller prediction beat "no change" by 1.7 points [−0.6, 4.3] and the stronger baseline by 1.4 [−0.2, 3.2]. Both intervals include zero, so it failed. **This cannot show that a ship is working harder, burning more fuel or fouled.**

Afterwards we saw that one ship supplied 45 of the 265 pairs. Counting each ship once, the gain over "no change" is 2.9 [1.3, 4.5] and over the stronger baseline 1.4 [−0.1, 2.8]. That was worked out after seeing the result and changes no mark.

## Limits

- Some readings land on half or another multiple of the true rate. One group of tankers is rated at 127 rpm: of 42 readings, 20 were at 126 to 127 and 8 at half that.
- Two sensors reading the same pass agreed on 13 of 14.
- One stretch of sea, two sensors, cargo ships and tankers of 130 m or more. A pass heard by both sensors counts twice in mark (a). The empty moments all come from one sensor.
- Which ship it is, and how fast it moves, come from AIS (the position signal large ships broadcast), never from the sound.
- The clips and spectra in `export/` are the clearest pairs, so they are not typical. The clips were checked by measurement and spectrogram only.
- Nobody in shipping has been asked whether an outside reading of propeller speed would help them.
- Ships are numbered. Nothing here says any ship or operator is underperforming.

Reading a propeller by sound is decades old in sonar, and ship hum is known on seafloor seismometers. This is a test of how far one public network gets. `RESEARCH_LEDGER.md` lists everything tried, failures included.

## Reproduce

These need no data download:

```sh
pip install numpy scipy pillow pytest
python -m pytest
python scripts/build_site.py          # refills the page and this README from results/ and export/
python scripts/build_site.py --audio  # also rebuilds the two sound clips; needs ffmpeg
```

**The full run is heavy.** NOAA publishes ship positions as one nationwide file per day, and the code streams each file to keep a small box of sea. Across all the periods that came to roughly 400 GB of traffic, plus about 40 minutes of seismic data per pass. Nothing starts it by default. To do it on purpose, give the dates:

```sh
scripts/collect_loop.sh START END
python scripts/read.py START END NAME.pkl
python scripts/score.py NAME.pkl OUT.json
```

It needs `zstandard` for dates from July 2022. Nationwide files and raw waveforms are never stored. Dates from June 2024 stay locked until `results/UNSEALED` exists.

## Sources

- Ocean Networks Canada (2009). *NEPTUNE seismic stations* [Dataset]. International Federation of Digital Seismograph Networks. https://doi.org/10.7914/SN/NV. CC BY 4.0, served by EarthScope. The clips, spectra and pictures here are altered from it.
- Marine Cadastre AIS, https://marinecadastre.gov/ais. U.S. Coast Guard Navigation Center, Bureau of Ocean Energy Management, NOAA Office for Coastal Management. CC0 1.0. Not for navigation. No ship tracks are republished here.
- Hashmi, M. A. R., and Raza, R. H. (2022). Novel DEMON spectra analysis techniques. https://doi.org/10.1007/s42835-022-01167-3
- Pinson, S. (2025). Modeling of a ship sound recorded by an ocean bottom seismometer. https://doi.org/10.61782/fa.2025.0576

Neither data provider has reviewed or endorsed this.

AI agents did the research and coding. Code: MIT. Fonts: Routed Gothic and Overpass, SIL Open Font License (`site/fonts/`).

This README is generated: edit `page/README.template.md`.
