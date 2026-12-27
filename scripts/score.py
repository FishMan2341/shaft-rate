"""Usage: score.py READINGS.pkl[,MORE.pkl] OUT.json. Applies PREREG.md; prints and saves the marks."""
import json
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "data" / "lib")]
from shaft_rate import score  # noqa: E402

MIN_PAIRS, MIN_SHIPS = 80, 40
r = score.score(sum((pickle.load(open(ROOT / "data" / f, "rb")) for f in sys.argv[1].split(",")), []), MIN_PAIRS, MIN_SHIPS)
(ROOT / "results").mkdir(exist_ok=True)
json.dump(r, open(ROOT / "results" / sys.argv[2], "w"), indent=1, default=lambda x: x.item())
print(json.dumps(r, indent=1, default=lambda x: x.item()))
