"""Turn AIS rows into ship passes: closest approach, local range track, straight-line speed."""
import datetime as dt
import gzip
import json
from itertools import groupby
from pathlib import Path

import numpy as np

STATIONS = {"NCBC": (48.4275, -126.1752, 0.398), "BACME": (48.314654, -126.058199, 0.897)}
KN = 0.514444


def load(folder: Path, a: dt.date, b: dt.date):
    rows = []
    for i in range((b - a).days + 1):
        f = folder / f"{a + dt.timedelta(i)}.json.gz"
        if f.exists():
            rows += json.load(gzip.open(f, "rt", encoding="utf8"))
    ep = dt.datetime(1970, 1, 1)
    num = lambda s: float(s) if s not in ("", None) else np.nan  # noqa: E731
    out = [(int(r[0]), (dt.datetime.fromisoformat(r[1].replace(" ", "T")) - ep).total_seconds(), float(r[2]), float(r[3]),
            r[6], r[7], num(r[8]), num(r[9]), num(r[11])) for r in rows]
    out.sort(key=lambda r: r[:2])
    return out


def xy(lat, lon, sta):
    la, lo, _ = STATIONS[sta]
    return (lon - lo) * 111.32 * np.cos(np.radians(la)), (lat - la) * 111.2


def straight(t, x, y, t0, half=900):
    """Speed (kn) and course from a line fit to AIS positions within +-half seconds; NaN if coverage is poor."""
    m = np.abs(t - t0) <= half
    if m.sum() < 6 or np.ptp(t[m]) < half:
        return np.nan, np.nan, np.nan
    s = t[m] - t0
    px, py = np.polyfit(s, x[m], 1), np.polyfit(s, y[m], 1)
    bend = np.hypot(x[m] - np.polyval(px, s), y[m] - np.polyval(py, s)).max()
    return float(np.hypot(px[0], py[0]) * 1000 / KN), float(np.degrees(np.arctan2(px[0], py[0])) % 360), float(bend)


def half_speed(t, x, y, t0, a, b):
    """Speed (kn) from positions between t0+a and t0+b seconds; NaN if coverage is poor."""
    k = (t > t0 + a) & (t < t0 + b)
    if k.sum() < 4 or np.ptp(t[k]) < 300:
        return np.nan
    s = t[k] - t[k].mean()
    return float(np.hypot(s @ x[k], s @ y[k]) / (s @ s) * 1000 / KN)


def add_steadiness(readings, folder):
    """Set r["drift"] = |ln(speed after / speed before closest approach)|, 15 minutes each side."""
    days = {}
    for r in readings:
        days.setdefault(dt.date(1970, 1, 1) + dt.timedelta(int(r["t"] // 86400)), []).append(r)
    one = dt.timedelta(1)
    for d, rs in days.items():
        want = {r["mmsi"] for r in rs}
        by = {}
        for q in load(folder, d - one, d + one):
            if q[0] in want:
                by.setdefault(q[0], []).append(q[1:4])
        for r in rs:
            t, la, lo = np.array(by[r["mmsi"]]).T
            x, y = xy(la, lo, r["sta"])
            r["drift"] = abs(np.log(half_speed(t, x, y, r["t"], 0, 900) / half_speed(t, x, y, r["t"], -900, 0)))


def find(rows, max_cpa=10.0, min_len=130.0, min_kn=6.0, half=1230):
    """List of passes. Each holds, per station within max_cpa km, a 10 s range track around closest approach."""
    out = []
    for m, g in groupby(rows, key=lambda r: r[0]):
        g = list(g)
        t = np.array([r[1] for r in g])
        for idx in np.split(np.arange(len(g)), np.where(np.diff(t) > 1800)[0] + 1):
            if len(idx) < 15:
                continue
            tt, u = np.unique(t[idx], return_index=True)
            r0 = g[idx[len(idx) // 2]]
            if not r0[6] == r0[6] or r0[7] < min_len:
                continue
            la, lo = np.array([g[i][2] for i in idx])[u], np.array([g[i][3] for i in idx])[u]
            grid = np.arange(tt[0], tt[-1], 10.0)
            p = {"mmsi": m, "name": r0[4], "imo": r0[5], "type": r0[6], "L": r0[7], "draft": r0[8], "sta": {}}
            for s in STATIONS:
                x, y = xy(la, lo, s)
                gx, gy = np.interp(grid, tt, x), np.interp(grid, tt, y)
                r = np.hypot(gx, gy)
                i = int(r.argmin()) if len(r) else 0
                if len(r) < 2 or r[i] > max_cpa or grid[i] - half < grid[0] or grid[i] + half > grid[-1]:
                    continue
                v, c, bend = straight(tt, x, y, grid[i])
                if not v >= min_kn:
                    continue
                w = np.abs(grid - grid[i]) <= half
                p["sta"][s] = {"t": float(grid[i]), "cpa": float(r[i]), "v": v, "cog": c, "bend": bend,
                               "tt": grid[w], "r": r[w]}
            if p["sta"]:
                p["t"] = next(iter(p["sta"].values()))["t"]
                p["id"] = f"{m}_{int(p['t'] // 600)}"
                out.append(p)
    return sorted(out, key=lambda p: p["t"])
