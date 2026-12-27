"""Exploratory, written AFTER the sealed test was scored. Does not change any mark. Usage: after_test.py test.pkl"""
import json
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "data" / "lib")]
import shaft_rate  # noqa: E402,F401
import numpy as np  # noqa: E402
from shaft_rate import analysis as A, score as S  # noqa: E402

rs = S.usable([r for r in pickle.load(open(ROOT / "data" / sys.argv[1], "rb")) if S.eligible(r)])
t = S.table(A.ship_pairs(rs))
k = t["keep"]
y, s = t["y"][k], t["ship"][k]
e = {n: np.abs(y - p[k]) for n, p in t["pred"].items()}
u, c = np.unique(s, return_counts=True)
w = 1 / c[np.searchsorted(u, s)]
big = s == u[c.argmax()]
one = np.ones(len(y))
out = {"note": "exploratory, after the test", "pairs_from_busiest_ship": int(c.max()), "pairs": len(y)}
for b in ("nochange", "typical"):
    g = e[b] - e["propeller"]
    out[f"gain_vs_{b}"] = {"as_scored": S.grouped(g, one, s), "each_ship_counts_once": S.grouped(g * w, w, s),
                           "without_busiest_ship": S.grouped(g[~big], one[~big], s[~big])}
json.dump(out, open(ROOT / "results" / "after_test.json", "w"), indent=1)
print(json.dumps(out, indent=1))
