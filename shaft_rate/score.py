"""The marks of PREREG.md. Nothing here is fitted: every coefficient is a constant frozen on development data."""
import numpy as np

from . import analysis as A
from . import readers as R

CONSTANT_RATE = ("POLAR ", "ALASKAN ")  # controllable-pitch and diesel-electric fleets: shaft speed does not follow ship speed
PAIR_TOL = 0.01   # comb ratio and slide must agree within 1%
Z_PAIR = 5.0      # and the slide must score at least this
Z_STRICT = 10.0   # strict match score for the different-ship test
CLEAR = 1.0       # a reading must beat every other candidate rate by this much
STEADY = 0.03     # speed before and after closest approach within 3%
# ln(speed2/speed1) = a * (change in westbound flag) + b * ln(class speed / speed1) + c * ln(propeller2/propeller1)
PROPELLER = (-0.07, 0.25, 0.85)
TYPICAL = (-0.06, 0.52, 0.0)     # the same inputs without the sound, fitted the same way
WEST = -0.075                    # secondary: propeller ratio and direction only
CLASS_KN = {(7, 0): 12.5, (7, 1): 12.2, (8, 0): 11.7, (8, 1): 12.6}  # (AIS type decade, length >= 200 m)


def west(r):
    return float(r["cog"] > 180)


def eligible(r):
    return not r.get("ghost") and 70 <= r["type"] < 90 and not r["name"].startswith(CONSTANT_RATE)


def usable(rs):
    """Readings at steady speed that belong to the ship and are unambiguous; only these enter pairs."""
    return [r for r in rs if r["own"] and r["drift"] < STEADY and R.clearness(r["c"][0].astype(float), r["L"], r["f"]) >= CLEAR]


def table(pairs):
    """Per pair: ship, true change y, predictions, error arrays, and whether the pair passes the match rule."""
    x = np.array([A.ratios(a, b) for a, b in pairs]).reshape(-1, 3)
    y = np.array([np.log(b["v"] / a["v"]) for a, b in pairs])
    dw = np.array([west(b) - west(a) for a, b in pairs])
    pull = np.array([np.log(CLASS_KN[a["type"] // 10, int(a["L"] >= 200)] / a["v"]) for a, _ in pairs])
    dr = x[:, 0]
    return {"ship": np.array([a["mmsi"] for a, _ in pairs]), "y": y, "dw": dw, "dr": dr, "z": x[:, 2],
            "agree": np.abs(dr - x[:, 1]) < PAIR_TOL, "keep": (np.abs(dr - x[:, 1]) < PAIR_TOL) & (x[:, 2] >= Z_PAIR),
            "pred": {**{n: k[0] * dw + k[1] * pull + k[2] * dr for n, k in (("propeller", PROPELLER), ("typical", TYPICAL))},
                     "nochange": 0 * y, "propeller_and_direction": dr + WEST * dw, "propeller_only": dr}}


def grouped(num, den, group, n=10000, seed=7):
    """Ratio sum(num)/sum(den) with a 95% interval from resampling whole ships."""
    u, i = np.unique(group, return_inverse=True)
    a, b = np.bincount(i, num), np.bincount(i, den)
    k = np.random.default_rng(seed).integers(len(u), size=(n, len(u)))
    s = a[k].sum(1) / np.maximum(b[k].sum(1), 1e-12)
    return [float(a.sum() / b.sum()), *map(float, np.percentile(s, [2.5, 97.5]))]


def halves(rs):
    f1, f2, m, L = (np.array([r[k] for r in rs], float) for k in ("f1", "f2", "mmsi", "L"))
    other = (m[:, None] != m[None]) & (np.abs(np.log(L[:, None] / L[None])) < 0.15)
    chance = float((np.abs(np.log(f1[:, None] / f2[None])) < A.TOL)[other].mean())
    ok = np.array([r["ok"] for r in rs], float)
    own = np.array([r["own"] for r in rs], float)
    one = np.ones(len(rs))
    return {"n": len(rs), "agree": grouped(ok, one, m), "chance": chance, "own": grouped(own, one, m)}


def score(rs, min_pairs, min_ships):
    al = [r for r in rs if eligible(r)]
    own = usable(al)
    out = {"a_halves": halves(al)}
    g = [r for r in rs if r.get("ghost")]
    out["ghosts"] = {"n": len(g), "agree": sum(r["ok"] for r in g), "own": sum(r["own"] for r in g)}

    t = table(A.ship_pairs(own))
    k = t["keep"]
    y, s, one = t["y"][k], t["ship"][k], np.ones(k.sum())
    e = {n: np.abs(y - p[k]) for n, p in t["pred"].items()}
    b = {"pairs_before_rule": len(k), "pairs": int(k.sum()), "ships": len(set(s)),
         "mean_abs_err": {n: float(v.mean()) for n, v in e.items()},
         "median_abs_err": {n: float(np.median(v)) for n, v in e.items()},
         "gain_vs_nochange": grouped(e["nochange"] - e["propeller"], one, s),
         "gain_vs_typical": grouped(e["typical"] - e["propeller"], one, s),
         "secondary_propeller_and_direction_vs_typical": grouped(e["typical"] - e["propeller_and_direction"], one, s)}
    same_way = t["dw"][k] == 0
    b["same_direction"] = {"pairs": int(same_way.sum()), "corr": float(np.corrcoef(y[same_way], t["dr"][k][same_way])[0, 1]),
                           **{n: float(e[n][same_way].mean()) for n in ("nochange", "propeller_only")}}
    enough = b["pairs"] >= min_pairs and b["ships"] >= min_ships
    b["enough"] = enough
    out["b_speed"] = b

    d = table(A.different_ships(own, 3000, 1))
    strict = lambda q: (q["agree"] & (q["z"] >= Z_STRICT)).astype(float)
    out["c_match"] = {"same": grouped(strict(t), np.ones(len(k)), t["ship"]),
                      "different": grouped(strict(d), np.ones(3000), d["ship"]),
                      "loose_same": float(k.mean()), "loose_different": float(d["keep"].mean())}

    by = {}
    for r in al:
        by.setdefault(r["id"], {})[r["sta"]] = r
    two = [v for v in by.values() if len(v) == 2 and all(r["own"] for r in v.values())]
    polar = [r["f"] * 60 for r in rs if not r.get("ghost") and r["name"].startswith("POLAR ") and r["own"]]
    out["absolute"] = {"two_sensor_passes": len(two),
                       "two_sensor_agree": sum(abs(np.log(v["NCBC"]["f"] / v["BACME"]["f"])) < A.TOL for v in two),
                       "polar_rpm": sorted(round(x, 1) for x in polar)}
    c = out["c_match"]
    out["verdict"] = {
        "a": "pass" if out["a_halves"]["agree"][1] >= 0.40 and out["a_halves"]["agree"][1] >= 5 * out["a_halves"]["chance"] else "fail",
        "b": "inconclusive" if not enough else "pass" if b["gain_vs_nochange"][1] > 0 and b["gain_vs_typical"][1] > 0 else "fail",
        "quiet_moments_at_most_5_percent": bool(g) and out["ghosts"]["own"] <= 0.05 * len(g),
        "c": "pass" if c["different"][2] <= 0.05 and c["same"][1] > c["different"][0] else "fail"}
    return out
