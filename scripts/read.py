"""Usage: read.py START END OUT. Turn stored spectra (and ghosts) into readings."""
import datetime as dt
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "data" / "lib")]
import shaft_rate  # noqa: E402,F401
from shaft_rate import analysis, passes  # noqa: E402

a, b = (dt.date.fromisoformat(s) for s in sys.argv[1:3])
rs = analysis.readings(ROOT / "data" / "spec", a, b, ROOT / "data" / "ghost")
passes.add_steadiness([r for r in rs if not r.get("ghost")], ROOT / "data" / "ais")
pickle.dump(rs, open(ROOT / "data" / sys.argv[3], "wb"))
for g in (False, True):
    for s in ("NCBC", "BACME"):
        x = [r for r in rs if r["sta"] == s and bool(r.get("ghost")) == g]
        if x:
            print("ghost" if g else "pass ", s, len(x), *(f"{k} {sum(r[k] for r in x) / len(x):.3f}" for k in ("ok", "own")))
