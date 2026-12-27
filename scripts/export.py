"""Usage: export.py READINGS.pkl MARKS.json OUTDIR. Follow-up material for a page: compact JSON and short sound clips.

Ships are numbered, not named. Clips are Ocean Networks Canada data (CC BY 4.0), sped up 30 times.
"""
import datetime as dt
import json
import pickle
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "data" / "lib")]
import shaft_rate  # noqa: E402,F401
import numpy as np  # noqa: E402
import scipy.signal as ss  # noqa: E402
from shaft_rate import analysis as A, mseed, passes, readers as R, score as S, spectra  # noqa: E402

CREDIT = "Seismic data: Ocean Networks Canada, NEPTUNE network NV, doi:10.7914/SN/NV, CC BY 4.0. Ship tracks: NOAA Marine Cadastre AIS."
SPEED, CLIP_S = 30, 24

rs = pickle.load(open(ROOT / "data" / sys.argv[1], "rb"))
marks = json.load(open(ROOT / "results" / sys.argv[2]))
out = Path(sys.argv[3])
(out / "audio").mkdir(parents=True, exist_ok=True)
own = S.usable([r for r in rs if S.eligible(r)])
per_turn = lambda r: r["v"] * passes.KN / r["f"]  # noqa: E731  metres of ground covered per propeller turn
day = lambda r: dt.datetime.fromtimestamp(r["t"], dt.timezone.utc).strftime("%Y-%m-%d")  # noqa: E731

pairs = A.ship_pairs(own)
T = S.table(pairs)
good = [i for i in range(len(pairs)) if T["keep"][i]]
passing = {}
for i in good:
    for r in pairs[i]:
        passing.setdefault(r["mmsi"], {})[r["id"]] = r
order = sorted(passing, key=lambda m: (-len(passing[m]), min(r["t"] for r in passing[m].values())))
label = {m: f"Ship {k + 1}" for k, m in enumerate(order)}


def row(r):
    return {"date": day(r), "rpm": round(r["f"] * 60, 1), "knots": round(r["v"], 1), "heading": "west" if S.west(r) else "east",
            "metres_per_turn": round(per_turn(r), 2)}


ships = [{"ship": label[m], "kind": "tanker" if next(iter(passing[m].values()))["type"] >= 80 else "cargo ship",
          "length_m": int(round(next(iter(passing[m].values()))["L"], -1)),
          "passes": [row(r) for r in sorted(passing[m].values(), key=lambda r: r["t"])]} for m in order]
points = [{"rpm_change": round(float(T["dr"][i]), 4), "speed_change": round(float(T["y"][i]), 4), "turned_round": bool(T["dw"][i])} for i in good]


def tone(r):
    """Clip of one pass: +-6 min, levelled, 30 times faster. Returns the measurements used to check it."""
    half = SPEED * CLIP_S / 2
    t0 = r["t"] - half
    x = mseed.fetch(r["sta"], *spectra.CHANNELS[r["sta"]], t0, r["t"] + half, spectra.FS)
    x = next(iter(x.values()))
    x = np.where(np.isfinite(x), x, np.nanmean(x))
    y = ss.sosfiltfilt(ss.butter(4, [3.5, 45], "band", fs=spectra.FS, output="sos"), x - x.mean())
    f, _, Z = ss.stft(y, spectra.FS, nperseg=2048, noverlap=1536)
    lvl = np.exp(np.interp(f, f[8::16], [np.median(np.log(np.abs(Z[k : k + 16]) + 1e-9)) for k in range(0, len(f) - 1, 16)][: len(f[8::16])]))
    band = (f > 3.5) & (f < 45)
    y = ss.istft(np.where(band[:, None], Z / lvl[:, None], 0), spectra.FS, nperseg=2048, noverlap=1536)[1]
    y = ss.resample_poly(y, 4, 1)  # 6000 Hz -> 24000 Hz after speeding up
    fs = spectra.FS * SPEED * 4
    k = int(0.4 * fs)
    y[:k] *= np.linspace(0, 1, k)
    y[-k:] *= np.linspace(1, 0, k)
    y = np.tanh(y / (3.5 * y.std()))
    y *= 0.84 / np.abs(y).max()
    q, P = ss.welch(y, fs, nperseg=1 << 15)
    db = 10 * np.log10(P + 1e-15)
    best = (-99, 0)
    for h in range(3, 25):
        c = r["f"] * h * SPEED
        if not 150 < c < 1300:
            continue
        near = np.abs(q - c) < 0.006 * c
        side = (np.abs(q - c) < 0.3 * r["f"] * SPEED) & (np.abs(q - c) > 0.012 * c)
        if near.any() and side.any():
            best = max(best, (float(db[near].max() - np.median(db[side])), c))
    return (y * 32767).astype("<i2"), fs, {"seconds": round(len(y) / fs, 1), "peak_dbfs": round(20 * np.log10(np.abs(y).max()), 1),
                                           "rms_dbfs": round(20 * np.log10(y.std()), 1), "clipped_samples": int((np.abs(y) >= 0.999).sum()),
                                           "strongest_tone_hz": round(best[1]), "tone_above_neighbours_db": round(best[0], 1)}


# demonstration pairs: strongest slide score, one per ship, with a clear propeller change
demo, used = [], set()
for i in sorted(good, key=lambda i: -T["z"][i]):
    if T["ship"][i] in used or abs(T["dr"][i]) < 0.04:
        continue
    used.add(T["ship"][i])
    item = {"ship": label[T["ship"][i]], "ln_ratio_comb": round(float(T["dr"][i]), 4), "slide_score": round(float(T["z"][i]), 1), "passes": []}
    item["ln_ratio_slide"] = round(A.ratios(*pairs[i])[1], 4)
    for j, r in enumerate(pairs[i]):
        s, fs, check = tone(r)
        name = f"audio/{label[T['ship'][i]].lower().replace(' ', '-')}-{'ab'[j]}.wav"
        with wave.open(str(out / name), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(fs), w.writeframes(s.tobytes())
        e = r["c"][0].astype(float)[: R.HI]
        e = e[: len(e) // 4 * 4].reshape(-1, 4).max(1)
        item["passes"].append({**row(r), "clip": name, "clip_check": check, "spectrum": [int(v) for v in np.clip(np.round(e * 10), -20, 120)]})
    demo.append(item)
    if len(demo) == 3:
        break

meta = {"credit": CREDIT, "licence": "CC BY 4.0 (sound and spectra)", "note": "Ground speed, so currents and weather are included. Not evidence of hull condition, cargo or fuel use."}
axis = {"first_hz": float(R.FG[0]), "ln_step": R.STEP * 4, "scale": 10}
json.dump({**meta, "marks": marks}, open(out / "marks.json", "w"), indent=1)
json.dump({**meta, "ships": ships}, open(out / "repeat_visits.json", "w"), separators=(",", ":"))
json.dump({**meta, "pairs": points}, open(out / "pairs.json", "w"), separators=(",", ":"))
json.dump({**meta, "axis": axis, "clip_speed": SPEED, "demos": demo}, open(out / "slide_demo.json", "w"), separators=(",", ":"))
for d in demo:
    print(d["ship"], d["ln_ratio_comb"], d["ln_ratio_slide"], d["slide_score"])
    for p in d["passes"]:
        print("  ", {k: v for k, v in p.items() if k != "spectrum"})
