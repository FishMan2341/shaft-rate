"""From stored line spectra to readings, same-ship pairs and the three marks."""
import pickle
from pathlib import Path

import numpy as np

from . import readers as R

WHOLE, FIRST, SECOND = slice(1, 7), slice(1, 4), slice(4, 7)  # +-15 min, and its two halves
TOL = 0.01


def load(folder: Path, a: str, b: str):
    """Readings: one per pass and station. Spectra become log-frequency line spectra."""
    out = []
    for f in sorted(Path(folder).glob("*.pkl")):
        if not a <= f.stem <= b:
            continue
        for p in pickle.load(open(f, "rb")):
            for s, d in p["spec"].items():
                if d is None:
                    continue
                g = p["sta"][s]
                e = np.stack([R.logspec(d[w].astype(float).mean(0)) for w in (WHOLE, FIRST, SECOND)]).astype(np.float32)
                be = np.stack([R.logspec(x.astype(float)) for x in d]).astype(np.float32)
                out.append({"mmsi": p["mmsi"], "name": p["name"], "type": p["type"], "L": p["L"], "draft": p["draft"],
                            "id": p["id"], "sta": s, "e": e, "b": be, **g})
    return out


def remove_common(rs, days=30):
    """Take out lines shared by other ships at the same station within +-days (sensor hum, platform machinery)."""
    for s in {r["sta"] for r in rs}:
        x = sorted((r for r in rs if r["sta"] == s), key=lambda r: r["t"])
        t = np.array([r["t"] for r in x])
        m = np.array([r["mmsi"] for r in x])
        e = np.stack([np.clip(r["e"], -1, 8) for r in x])
        for i, r in enumerate(x):
            k = (np.abs(t - t[i]) < days * 86400) & (m != m[i])
            if k.sum() < 20:
                k = m != m[i]
            mu = e[k].mean(0)
            mb = mu[0] / np.sqrt(mu[0] @ mu[0])
            r["b"] = np.clip(r["b"], -1, 8)
            r["b"] = (r["b"] - np.outer(r["b"] @ mb, mb)).astype(np.float32)
            r["c"] = np.stack([R.remove_common(e[i, j], mu[j]) for j in range(3)]).astype(np.float32)
    return rs


def read_rates(rs, key="c"):
    for r in rs:
        (r["f"], r["s"]), (r["f1"], _), (r["f2"], _) = (R.rate(np.asarray(x, float), r["L"]) for x in r[key])
        r["ok"] = abs(np.log(r["f1"] / r["f2"])) < TOL
    return rs


def pair_features(a, b):
    l, z = R.slide(a["c"][0], b["c"][0])
    l1, z1 = R.slide(a["c"][1], b["c"][1])
    l2, z2 = R.slide(a["c"][2], b["c"][2])
    return {"lag": l, "z": z, "l1": l1, "l2": l2, "zh": min(z1, z2), "comb": float(np.log(b["f"] / a["f"]))}


def ship_pairs(rs, gap_h=12.0):
    """All same-ship pairs of different passes, oldest first."""
    by = {}
    for r in rs:
        by.setdefault(r["mmsi"], []).append(r)
    out = []
    for x in by.values():
        x.sort(key=lambda r: r["t"])
        out += [(a, b) for i, a in enumerate(x) for b in x[i + 1 :] if b["t"] - a["t"] > gap_h * 3600]
    return out


def different_ships(rs, n, seed=0, tol=0.15):
    """Random pairs of different ships of similar length: the false-match population."""
    rng = np.random.default_rng(seed)
    out = []
    while len(out) < n:
        i, j = rng.integers(0, len(rs), 2)
        a, b = rs[i], rs[j]
        if a["mmsi"] != b["mmsi"] and abs(np.log(a["L"] / b["L"])) < tol:
            out.append((a, b) if a["t"] < b["t"] else (b, a))
    return out
