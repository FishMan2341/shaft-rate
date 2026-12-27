"""Checks made after the test, by a second reader of the project. They change no mark.

Usage: audit.py READINGS.pkl            (needs the stored data/ folder; downloads nothing)
       audit.py READINGS.pkl --raw 10   (also reads 10 accepted and 10 rejected passes again from raw waveforms, about 60 MB)

1. Counts: how many different passes the readings come from.
2. Other traffic: is a pass accepted more often when another large ship is close? (It should not be.)
3. Made-up sound under real tracks: noise, a fixed machine, and a moving ship.
4. Picture: do stripes appear when noise, or the wrong propeller speed, is cut into lines the same way?
5. Raw: a separate method that never removes the Doppler shift first, and searches propeller speed and Doppler together.
"""
import datetime as dt
import json
import pickle
import sys
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "data" / "lib")]
import shaft_rate  # noqa: E402,F401
import numpy as np  # noqa: E402
import scipy.ndimage as nd  # noqa: E402
import scipy.signal as ss  # noqa: E402
from shaft_rate import analysis as A, mseed, passes, readers as R, score as S, spectra  # noqa: E402

EPOCH, ONE = dt.date(1970, 1, 1), dt.timedelta(1)


def rows_near(r):
    d = EPOCH + dt.timedelta(int(r["t"] // 86400))
    return passes.load(ROOT / "data" / "ais", d - ONE, d + ONE)


def counts(rs):
    ids = {}
    for r in rs:
        ids.setdefault(r["id"], []).append(r["own"])
    return {"readings": len(rs), "passes": len(ids), "heard_by_both_sensors": sum(len(v) == 2 for v in ids.values()),
            "passes_with_an_accepted_reading": sum(any(v) for v in ids.values())}


def traffic(rs, km=12):
    near, day = [], None
    for r in sorted(rs, key=lambda r: r["t"]):
        if r["t"] // 86400 != day:
            day = r["t"] // 86400
            q = rows_near(r)
            m, t, la, lo = (np.array([z[k] for z in q]) for k in range(4))
        x, y = passes.xy(la, lo, r["sta"])
        k = (m != r["mmsi"]) & (np.abs(t - r["t"]) < 1200)
        near.append((bool(k.any() and np.hypot(x, y)[k].min() < km), r["own"]))
    n, own = np.array(near).T
    return {"km": km, "with_another_ship": int(n.sum()), "accepted": int(own[n].sum()),
            "without": int((~n).sum()), "accepted_without": int(own[~n].sum())}


def made_up(rs, trials=160, seed=1):
    """Synthetic sensor data through the real pipeline. Hum is the mean of the other trials, as in the real run."""
    rs, out = [r for r in rs if r["sta"] == "NCBC"], {}
    for kind in ("noise", "fixed_machine", "moving_ship"):
        rng = np.random.default_rng(seed)
        n = 160 if kind == "noise" else 60
        e, b, g = [], [], []
        for _ in range(min(trials, n)):
            r = rs[rng.integers(len(rs))]
            tg = np.arange(-1230, 1231, 10.0)
            rr = np.hypot(r["cpa"], r["v"] * passes.KN / 1000 * tg)
            t = -1205 + np.arange(2425 * spectra.FS) / spectra.FS
            te = t - np.interp(t, tg, np.hypot(rr, 0.398) * 1000 / spectra.C) if kind == "moving_ship" else t
            f, q = np.exp(rng.uniform(np.log(1), np.log(2))), []
            for _ in range(3):
                x = rng.standard_normal(len(t))
                if kind != "noise":
                    x += sum(0.045 * np.cos(2 * np.pi * f * k * te + rng.uniform(0, 6.28)) for k in range(2, 20))
                q.append(spectra.line_spectra(spectra.dewarp(ss.sosfilt(spectra._SOS, x), t[0], tg, rr, 0.398, 0.0, 1200)))
            q = np.mean(q, 0)
            e.append(np.stack([R.logspec(q[w].mean(0)) for w in (A.WHOLE, A.FIRST, A.SECOND)]))
            b.append(np.stack([R.logspec(x) for x in q]))
            g.append(r)
        c = np.clip(e, -1, 8)
        got = [A.read_one({"e": e[i], "b": b[i], **{k: g[i][k] for k in ("L", "v", "cpa", "sta")}}, (c.sum(0) - c[i]) / (len(c) - 1)) for i in range(len(c))]
        out[kind] = {"n": len(got), "halves_agree": sum(o["ok"] for o in got), "accepted": sum(o["own"] for o in got)}
    return out


def picture():
    """Mean likeness of neighbouring lines (0 = unrelated, 1 = the same) after the best small sideways shift."""
    demo = next(x for x in json.loads((ROOT / "export/slide_demo.json").read_text())["demos"] if x["ship"] == "Ship 1")["passes"][1]
    with wave.open(str(ROOT / "export" / demo["clip"])) as w:
        x, fs = np.frombuffer(w.readframes(-1), "<i2") / 32768, w.getframerate() / 30

    def like(x, rpm):
        y = ss.sosfiltfilt(ss.butter(4, [3.5, 14.0], "band", fs=fs, output="sos"), x)
        per = 8 * 60 / rpm
        n = int(len(y) / fs / per)
        z = np.interp(np.arange(n * 320) * per / 320, np.arange(len(y)) / fs, y).reshape(n, 320)
        z = (z - z.mean(1, keepdims=True)) / z.std(1, keepdims=True)
        return round(float(np.mean([max(np.mean(np.roll(a, k) * b) for k in range(-6, 7)) for a, b in zip(z[:-1], z[1:])])), 2)

    rpm = demo["rpm"]
    return {"as_drawn": like(x, rpm), "noise": like(np.random.default_rng(0).standard_normal(len(x)), rpm),
            **{f"rate_x{k}": like(x, rpm * k) for k in (0.5, 1.03, 1.5)}}


LF, M = np.arange(np.log(0.65), np.log(2.45), 0.0008), np.arange(-1, 3.01, 0.2)


def separate_reading(r):
    """Shaft rate and Doppler multiple (1 = this ship, 0 = a fixed source), found together on the untouched signal."""
    a = np.floor(r["t"] - 1205)
    x = mseed.fetch(r["sta"], *spectra.CHANNELS[r["sta"]], a, a + 2420, spectra.FS)
    q = [z[1:4] for z in rows_near(r) if z[0] == r["mmsi"] and abs(z[1] - r["t"]) < 2400]
    t, la, lo = np.array(q).T
    px, py = (np.polyfit(t - r["t"], v, 3) for v in passes.xy(la, lo, r["sta"]))
    g = np.arange(-1300, 1300, 2.0)
    shift = -np.gradient(np.sqrt(np.polyval(px, g) ** 2 + np.polyval(py, g) ** 2 + passes.STATIONS[r["sta"]][2] ** 2) * 1000, g) / 1480
    p = []
    for v in x.values():
        v = np.where(np.isfinite(v), v - np.nanmean(v), 0)
        f, tt, z = ss.spectrogram(v, spectra.FS, "hann", 6400, 3200, nfft=25600, mode="magnitude")
        z = 2 * np.log(z[f < 46] + 1e-6)
        floor = np.repeat(nd.median_filter(z[::4], (int(0.8 / f[1]) // 4, 1)), 4, 0)[: len(z)]
        p.append(np.clip(z - floor, -2, 4))
    p = np.mean(p, 0)
    p -= p.mean(0)
    d, f0, out = np.interp(tt - (r["t"] - a), g, shift), np.exp(LF), np.zeros((len(M), len(LF)))
    for i, m in enumerate(M):
        for k in range(2, 17):
            j = np.clip(np.round(f0[:, None] * k * (1 + m * d) / f[1]).astype(int), 0, len(p) - 1)
            ok = (f0 * k < 42) & np.all([np.abs(f0 * k - h * np.round(f0 * k / h)) > 0.04 for h in (6.0, 7.5)], 0)
            out[i] += np.where(ok, p[j, np.arange(len(tt))].mean(1), 0)
    out /= np.sqrt(np.minimum(15, 42 / f0))
    i, j = np.unravel_index(out.argmax(), out.shape)
    return float(f0[j]), float(M[i])


def raw(rs, n):
    rng, out = np.random.default_rng(20261227), {}
    for name, x in (("accepted", [r for r in rs if r["own"]]), ("rejected", [r for r in rs if not r["own"]])):
        same = other = doppler = 0
        for i in rng.choice(len(x), n, False):
            f, m = separate_reading(x[i])
            time.sleep(1)
            k = f / x[i]["f"]
            same += abs(k - 1) < 0.01
            other += min(abs(k / 2 - 1), abs(k * 2 - 1)) < 0.01
            doppler += abs(m - 1) < 0.41
        out[name] = {"n": n, "same_rate": int(same), "half_or_double": int(other), "doppler_fits_ship": int(doppler)}
    return out


if __name__ == "__main__":
    rs = [r for r in pickle.load(open(ROOT / "data" / sys.argv[1], "rb")) if S.eligible(r)]
    f = ROOT / "results" / "audit.json"
    res = {"note": "after the test; changes no mark", **(json.loads(f.read_text()) if f.exists() else {})}
    steps = {"counts": lambda: counts(rs), "picture_line_likeness": picture, "other_traffic": lambda: traffic(rs), "made_up_sound": lambda: made_up(rs)}
    if "--raw" in sys.argv:
        steps["raw"] = lambda: raw(rs, int(sys.argv[3]))
    for name, step in steps.items():
        res[name] = step()
        f.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(name, json.dumps(res[name]), flush=True)
