"""Usage: ghosts.py START END. Control: a real ship's track laid over sensor data from a quiet moment.

A quiet moment has no AIS ship of 100 m or more within 12 km of the sensor for +-20 minutes. Whatever the
reader accepts there is a false reading.
"""
import datetime as dt
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "data" / "lib")]
import shaft_rate  # noqa: E402,F401
import numpy as np  # noqa: E402
from shaft_rate import passes, spectra  # noqa: E402

a, b = (dt.date.fromisoformat(s) for s in sys.argv[1:3])
if b >= dt.date(2024, 6, 1) and not (ROOT / "results" / "UNSEALED").exists():
    raise SystemExit("sealed dates: PREREG.md must be tagged first")
A, G = ROOT / "data" / "ais", ROOT / "data" / "ghost"
G.mkdir(parents=True, exist_ok=True)
one = dt.timedelta(1)
for i in range((b - a).days + 1):
    d = a + dt.timedelta(i)
    f = G / f"{d}.pkl"
    if f.exists() or not (A / f"{d}.json.gz").exists():
        continue
    rng = np.random.default_rng(d.toordinal())
    rows = passes.load(A, max(a, d - one), min(b, d + one))
    lo = (d - dt.date(1970, 1, 1)).days * 86400
    ps = [p for p in passes.find(rows, max_cpa=8.0) if "NCBC" in p["sta"] and lo <= p["t"] < lo + 86400]
    out = []
    if ps and rows:
        t = np.array([r[1] for r in rows])
        x, y = passes.xy(np.array([r[2] for r in rows]), np.array([r[3] for r in rows]), "NCBC")
        near = np.sort(t[np.hypot(x, y) < 12])
        for t0 in rng.permutation(np.arange(lo + 1800, lo + 84600, 600.0)):
            k = np.searchsorted(near, t0 - 1200)
            if k < len(near) and near[k] < t0 + 1200:
                continue
            p = ps[rng.integers(len(ps))]
            g = dict(p["sta"]["NCBC"])
            g["tt"] = g["tt"] - g["t"] + t0
            g["t"] = float(t0)
            try:
                s = spectra.for_pass("NCBC", g)
            except Exception as e:
                print(d, repr(e)[:100], flush=True)
                break
            if s is not None:
                g.pop("tt"), g.pop("r")
                out.append({**{k: p[k] for k in ("mmsi", "name", "type", "L", "draft", "id")}, "sta": {"NCBC": g}, "spec": {"NCBC": s}})
            if len(out) >= 2:
                break
    pickle.dump(out, open(f, "wb"))
print("ghosts done", a, b)
