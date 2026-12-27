"""From stored line spectra to attributed readings and same-ship pairs."""
import datetime as dt
import pickle
from pathlib import Path

import numpy as np

from . import doppler
from . import readers as R

WHOLE, FIRST, SECOND = slice(1, 7), slice(1, 4), slice(4, 7)  # +-15 min, and its two halves
TOL = 0.01        # halves agree within 1%
M_TOL = 0.4       # measured Doppler within 0.6-1.4 of the ship's own
DAYS = 30         # window for estimating shared hum


def _load(folder, days):
    out = []
    for d in days:
        f = Path(folder) / f"{d}.pkl"
        if not f.exists():
            continue
        for p in pickle.load(open(f, "rb")):
            for s, q in p["spec"].items():
                if q is None:
                    continue
                q = q.astype(float)
                out.append({"mmsi": p["mmsi"], "name": p["name"], "type": p["type"], "L": p["L"], "draft": p["draft"],
                            "id": p["id"], "sta": s, **p["sta"][s],
                            "e": np.stack([R.logspec(q[w].mean(0)) for w in (WHOLE, FIRST, SECOND)]).astype(np.float32),
                            "b": np.stack([R.logspec(x) for x in q]).astype(np.float32)})
    return out


def read_one(r, mu):
    """Fill in readings for one pass, given the hum spectra mu (whole, first, second)."""
    c = np.stack([R.remove_common(np.clip(r["e"][j], -1, 8), mu[j]) for j in range(3)])
    (r["f"], r["s"]), (r["f1"], _), (r["f2"], _) = (R.rate(x, r["L"]) for x in c)
    unit = mu[0] / np.sqrt(mu[0] @ mu[0])
    b = np.clip(r["b"], -1, 8)
    r["m"], r["margin"] = doppler.attribute(b - np.outer(b @ unit, unit), r, r["f"])
    r["ok"] = bool(abs(np.log(r["f1"] / r["f2"])) < TOL)
    r["own"] = bool(r["ok"] and abs(r["m"] - 1) <= M_TOL + 1e-6)
    r["c"] = c.astype(np.float16)
    return r


def readings(folder, a: dt.date, b: dt.date, ghosts=None):
    """All readings for a..b. Hum is estimated from other ships at the same station within +-30 days.

    Ghost passes (see scripts/ghosts.py) get the same treatment but never contribute to the hum estimate.
    """
    out, pool, have = [], [], set()
    one = dt.timedelta(1)
    d = a
    while d <= b:
        end = min(d + dt.timedelta(14), b)
        want = [d + one * k for k in range(-DAYS, (end - d).days + DAYS + 1) if a <= d + one * k <= b]
        new = [x for x in want if x not in have]
        pool += _load(folder, new)
        have.update(new)
        lo = (want[0] - dt.date(1970, 1, 1)).days * 86400
        pool = [r for r in pool if r["t"] >= lo]
        d0, d1 = ((x - dt.date(1970, 1, 1)).days * 86400 for x in (d, end + one))
        todo = [r for r in pool if d0 <= r["t"] < d1]
        if ghosts:
            for g in _load(ghosts, [d + one * k for k in range((end - d).days + 1)]):
                todo.append({**g, "ghost": True})
        for s in {r["sta"] for r in todo}:
            x = [r for r in pool if r["sta"] == s]
            t, m = np.array([r["t"] for r in x]), np.array([r["mmsi"] for r in x])
            e = np.stack([np.clip(r["e"], -1, 8) for r in x])
            for r in (q for q in todo if q["sta"] == s):
                k = (np.abs(t - r["t"]) < DAYS * 86400) & (m != r["mmsi"])
                q = read_one(dict(r), e[k].mean(0).astype(float) if k.sum() >= 20 else e[m != r["mmsi"]].mean(0).astype(float))
                q.pop("e"), q.pop("b")
                out.append(q)
        d = end + one
    return sorted(out, key=lambda r: r["t"])


def ship_pairs(rs, gap_h=12.0):
    """All pairs of different passes of the same ship, oldest first; one row per pair of passes.

    When a pass was read at both stations the reading with the stronger comb is used.
    """
    best = {}
    for r in rs:
        if r["id"] not in best or r["s"] > best[r["id"]]["s"]:
            best[r["id"]] = r
    by = {}
    for r in best.values():
        by.setdefault(r["mmsi"], []).append(r)
    out = []
    for x in by.values():
        x.sort(key=lambda r: r["t"])
        out += [(p, q) for i, p in enumerate(x) for q in x[i + 1 :] if q["t"] - p["t"] > gap_h * 3600]
    return out


def different_ships(rs, n, seed=0, tol=0.15):
    """Random pairs of different ships of similar length."""
    rng = np.random.default_rng(seed)
    out = []
    while len(out) < n:
        p, q = (rs[i] for i in rng.integers(0, len(rs), 2))
        if p["mmsi"] != q["mmsi"] and abs(np.log(p["L"] / q["L"])) < tol:
            out.append((p, q) if p["t"] < q["t"] else (q, p))
    return out


def ratios(a, b):
    """ln(rate_b/rate_a) from the two readers, and the slide's z."""
    lag, z = R.slide(a["c"][0].astype(float), b["c"][0].astype(float))
    return float(np.log(b["f"] / a["f"])), lag, z
