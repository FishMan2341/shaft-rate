"""Usage: collect.py START END. One process: AIS day by day, then seismic spectra for that day's passes.

Resumable. Nationwide AIS files and raw waveforms are streamed and never stored.
"""
import datetime as dt
import pickle
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "data" / "lib")]
import shaft_rate  # noqa: E402,F401
from shaft_rate import ais, passes, spectra  # noqa: E402

FREEZE = dt.date(2024, 6, 1)
a, b = (dt.date.fromisoformat(s) for s in sys.argv[1:3])
if b >= FREEZE and not (ROOT / "results" / "UNSEALED").exists():
    raise SystemExit("sealed dates: PREREG.md must be tagged first")
A, S = ROOT / "data" / "ais", ROOT / "data" / "spec"
A.mkdir(parents=True, exist_ok=True)
S.mkdir(parents=True, exist_ok=True)
one = dt.timedelta(1)


def get_ais(d):
    for k in range(5):
        try:
            return ais.fetch_day(d, A)
        except Exception as e:
            print(d, "ais retry", k, repr(e)[:120], flush=True)
            time.sleep(15 * (k + 1))
    print(d, "AIS MISSING", flush=True)


def spectra_for(d):
    f = S / f"{d}.pkl"
    if f.exists():
        return
    lo = (d - dt.date(1970, 1, 1)).days * 86400
    out = []
    for p in passes.find(passes.load(A, d - one, d + one), max_cpa=8.0):
        if not lo <= p["t"] < lo + 86400:
            continue
        p["spec"] = {s: spectra.for_pass(s, g) for s, g in p["sta"].items()}
        for g in p["sta"].values():  # tracks can be rebuilt from the AIS extract
            g.pop("tt"), g.pop("r")
        out.append(p)
    tmp = f.with_suffix(".part")
    pickle.dump(out, open(tmp, "wb"))
    tmp.replace(f)
    print(d, "passes", len(out), "with spectra", sum(any(v is not None for v in p["spec"].values()) for p in out), flush=True)


def safe(d):
    try:
        spectra_for(d)
    except Exception as e:
        print(d, "SPECTRA FAILED", repr(e)[:200], flush=True)


with ThreadPoolExecutor(1) as ex:
    jobs = []
    if a - one < FREEZE <= a:
        pass  # do not reach back across the freeze
    d = a
    while d <= b:
        t = time.time()
        if not (S / f"{d}.pkl").exists():
            for q in (d - one, d, d + one):
                if a <= q <= b and not (A / f"{q}.json.gz").exists():
                    get_ais(q)
            while len(jobs) > 3:
                jobs.pop(0).result()
            jobs.append(ex.submit(safe, d))
        d += one
