"""Usage: build_site.py [--audio]. Fills page/ templates from results/ and export/, so no result is typed by hand.

Writes site/index.html, site/data.js, site/pairs.csv, site/record.png and README.md. With --audio it also rebuilds
the two sound clips (needs ffmpeg). Reads only files in this repository: it downloads nothing.
"""
import base64
import datetime as dt
import json
import math
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import shaft_rate  # noqa: E402,F401  (idle priority, two cores)
import numpy as np  # noqa: E402
import scipy.signal as ss  # noqa: E402

SITE, PAGE = ROOT / "site", ROOT / "page"
TURNS, SAMPLES, LOW, HIGH = 8, 320, 3.5, 14.0  # drum record: turns per line, points per line, band drawn (Hz)
GAIN_DB = -7.0   # clips are played about 7 dB quieter than exported (near -20 LUFS)
MAXSHIFT = 100   # slide range, in steps of the exported axis


def load(p):
    return json.loads((ROOT / p).read_text(encoding="utf-8"))


def day(s, year=True):
    d = dt.date.fromisoformat(s)
    return f"{d.day} {d:%b %Y}" if year else f"{d.day} {d:%b}"


def pct(x, n=1):
    return f"{100 * x:.{n}f}"


def ci(v, n=1):
    """'1.7 points, range -0.6 to 4.3' pieces, with a real minus sign."""
    return [pct(x, n).replace("-", "\u2212") for x in v]


# ---------------------------------------------------------------- drum record
def record(clip, rpm, clip_speed):
    """The clip cut into lines of TURNS propeller turns each, laid under one another like a drum seismograph."""
    with wave.open(str(ROOT / "export" / clip)) as w:
        x, fs = np.frombuffer(w.readframes(-1), "<i2") / 32768, w.getframerate() / clip_speed
    x = ss.sosfiltfilt(ss.butter(4, [LOW, HIGH], "band", fs=fs, output="sos"), x)
    per = TURNS * 60 / rpm
    rows = int(len(x) / fs / per)
    t = np.arange(rows * SAMPLES) * per / SAMPLES
    y = np.interp(t, np.arange(len(x)) / fs, x).reshape(rows, SAMPLES)
    y = np.clip(np.round(60 * y / (1.4 * y.std(1, keepdims=True))), -127, 127).astype(np.int8)
    return {"rows": rows, "seconds": round(len(x) / fs / clip_speed, 2), "drawn": round(rows * per / clip_speed, 3),
            "b64": base64.b64encode(y.tobytes()).decode()}, y


def record_png(y, out, width=1600, height=760):
    from PIL import Image, ImageDraw

    k = 2
    im = Image.new("RGB", (width * k, height * k), "#F6CF1F")
    d = ImageDraw.Draw(im)
    step = height * k / (len(y) + 3)
    xs = np.linspace(0, width * k, y.shape[1] * 4)
    for i, r in enumerate(y):
        v = np.interp(np.linspace(0, len(r) - 1, len(xs)), np.arange(len(r)), r) / 60
        b = (i + 2.5) * step
        top = b - np.clip(v, 0, 2) * step * 0.95
        edge = np.flatnonzero(np.diff(np.r_[0, (v > 0.08).astype(int), 0]))
        for s, e in edge.reshape(-1, 2):  # each beat on its own, so no hairline joins them
            if e - s > 1:
                d.polygon([(xs[s], b), *zip(xs[s:e].tolist(), top[s:e].tolist()), (xs[e - 1], b)], fill="#17150C")
    im.resize((width, height), Image.LANCZOS).quantize(32).save(out, optimize=True)


# ---------------------------------------------------------------- slide
def slide_scores(a, b):
    """Match score for sliding b right by -MAXSHIFT..MAXSHIFT steps: shaft_rate.readers.slide, on the exported spectra."""
    a, b = np.array(a, float), np.array(b, float)
    a, b, n = a - a.mean(), b - b.mean(), len(a)
    lags = np.arange(-225, 226)
    s = np.array([a[max(0, -k): n - max(0, k)] @ b[max(0, k): n + min(0, k)] / math.sqrt(n - abs(k)) for k in lags])
    z = (s - np.median(s)) / (1.4826 * np.median(np.abs(s - np.median(s))))
    return z[225 - MAXSHIFT: 225 + MAXSHIFT + 1][::-1]  # a positive lag means b must move left


# ---------------------------------------------------------------- small charts, drawn as traces
def ticks(share):
    """100 marks on one line; the accepted share stands up from it like spikes on a record."""
    n = round(100 * share)
    up = "".join(f"M{5 + 10 * i} 39V3" for i in range(n))
    down = "".join(f"M{5 + 10 * i} 39V31" for i in range(n, 100))
    return (f'<svg viewBox="0 0 1000 40" preserveAspectRatio="none" aria-hidden="true">'
            f'<path class="down" d="{down}"/><path class="up" d="{up}"/></svg>')


def lead_rows(rows, lo=-2.0, hi=6.0):
    at = lambda v: round(100 * (100 * v - lo) / (hi - lo), 2)  # noqa: E731
    out = []
    for name, v in rows:
        m, a, b = ci(v)
        out.append(f'<div class="lead-row"><p>{name}<strong>{m} points <span>({a} to {b})</span></strong></p>'
                   f'<div class="lead-line"><i class="zero" style="left:{at(0)}%"></i>'
                   f'<i class="span" style="left:{at(v[1])}%;width:{round(at(v[2]) - at(v[1]), 2)}%"></i>'
                   f'<i class="dot" style="left:{at(v[0])}%"></i></div></div>')
    axis = "".join(f'<span style="left:{at(k / 100)}%">{str(k).replace("-", chr(0x2212))}</span>' for k in (-2, 0, 2, 4, 6))
    return "\n".join(out) + f'\n<div class="lead-axis" aria-hidden="true">{axis}</div>'


def rated_dots(rpm, lo=60, hi=130, step=2):
    counts = [sum(a <= r < a + step for r in rpm) for a in range(lo, hi, step)]
    assert sum(counts) == len(rpm)
    top, n = max(counts), len(counts)
    dots = "".join(f'<circle cx="{10 * i + 5}" cy="{10 * (top - j) - 5}" r="4"/>' for i, c in enumerate(counts) for j in range(c))
    axis = "".join(f'<span style="left:{100 * (v - lo) / (hi - lo):.2f}%">{v}</span>' for v in (60, 70, 80, 90, 100, 110, 120, 130))
    return f'<svg viewBox="0 0 {10 * n} {10 * top}" aria-hidden="true">{dots}</svg><div class="rated-axis" aria-hidden="true">{axis}</div>'


def scatter(points, mine, lim=40.0, up=35.0, down=55.0):
    """Both changes in percent (100 x log change). Points outside the frame would fail the build, not vanish."""
    s = 10
    lo = max(abs(100 * p["rpm_change"]) for p in points)
    y = [100 * p["speed_change"] for p in points]
    assert lo < lim and max(y) < up and min(y) > -down
    px = lambda p: (round(s * (100 * p["rpm_change"] + lim), 1), round(s * (up - 100 * p["speed_change"]), 1))  # noqa: E731
    W, T = 2 * lim * s, (up + down) * s
    dots = "".join('<circle cx="{}" cy="{}" r="7"/>'.format(*px(p)) for p in points if p is not mine)
    x, y = px(mine)
    return (f'<svg id="scatter" viewBox="0 0 {W:.0f} {T:.0f}" data-lim="{lim:.0f}" data-up="{up:.0f}" role="img" aria-labelledby="scatter-title">'
            f'<path class="grid" d="M{W / 2} 0V{T}M0 {s * up}H{W}"/>'
            f'<path class="same" d="M0 {s * (up + lim)}L{s * (lim + up)} 0"/><g>{dots}</g>'
            f'<circle class="mine" cx="{x}" cy="{y}" r="13"/></svg>'), round(100 * x / W, 2), round(100 * y / T, 2)


# ---------------------------------------------------------------- facts
def facts():
    t, a = load("results/test.json"), load("results/after_test.json")
    d, ps = load("export/slide_demo.json"), load("export/pairs.json")["pairs"]
    h, g, b, c, ab = t["a_halves"], t["ghosts"], t["b_speed"], t["c_match"], t["absolute"]
    e = b["mean_abs_err"]
    demo = next(x for x in d["demos"] if x["ship"] == "Ship 1")
    one, two = demo["passes"]
    lo, hi = math.log((two["knots"] - .05) / (one["knots"] + .05)), math.log((two["knots"] + .05) / (one["knots"] - .05))
    mine = [p for p in ps if p["rpm_change"] == demo["ln_ratio_comb"] and lo <= p["speed_change"] <= hi]
    assert len(mine) == 1 and len(ps) == b["pairs"]
    rpm = ab["polar_rpm"]
    rated, half = [r for r in rpm if 126 <= r < 127.5], [r for r in rpm if 63 <= r < 63.75]
    chart, mx, my = scatter(ps, mine[0])
    au = load("results/audit.json")
    n, tr, mu, raw = au["counts"], au["other_traffic"], au["made_up_sound"], au["raw"]["accepted"]
    assert n["readings"] == h["n"] and tr["with_another_ship"] + tr["without"] == h["n"]
    assert tr["accepted"] / tr["with_another_ship"] < tr["accepted_without"] / tr["without"]
    mu["noise"] = {k: mu["noise"][k] + au["earlier_noise_run"][k] for k in ("n", "accepted")}
    pic = au["picture_line_likeness"]
    assert pic["noise"] < 0.25 < pic["rate_x0.5"] and pic["rate_x1.5"] > 0.25 and pic["as_drawn"] > pic["rate_x1.03"]
    f = {
        "own": pct(h["own"][0]), "own0": pct(h["own"][0], 0), "own_n": f"{round(h['own'][0] * h['n']):,}",
        "own_lo": pct(h["own"][1]), "own_hi": pct(h["own"][2]), "passes": f"{h['n']:,}",
        "agree": pct(h["agree"][0]), "agree0": pct(h["agree"][0], 0), "agree_n": f"{round(h['agree'][0] * h['n']):,}",
        "agree_lo": pct(h["agree"][1]), "agree_hi": pct(h["agree"][2]), "chance": pct(h["chance"]),
        "quiet": f"{g['n']:,}", "quiet_own_n": g["own"], "quiet_agree_n": g["agree"],
        "quiet_own": pct(g["own"] / g["n"]), "quiet_own0": pct(g["own"] / g["n"], 0), "quiet_agree": pct(g["agree"] / g["n"]),
        "quiet_agree0": pct(g["agree"] / g["n"], 0),
        "pairs": b["pairs"], "ships": b["ships"],
        "err_prop": pct(e["propeller"]), "err_same": pct(e["nochange"]), "err_strong": pct(e["typical"]),
        "same_ship": pct(c["same"][0]), "diff_ship": pct(c["different"][0]),
        "same_lo": pct(c["same"][1]), "same_hi": pct(c["same"][2]), "diff_lo": pct(c["different"][1]), "diff_hi": pct(c["different"][2]),
        "two_n": ab["two_sensor_passes"], "two_ok": ab["two_sensor_agree"],
        "rated_n": len(rpm), "rated_on": len(rated), "rated_half": len(half), "rated_rest": len(rpm) - len(rated) - len(half),
        "busy": a["pairs_from_busiest_ship"],
        "one_in": round(h["own"][0] / (g["own"] / g["n"])),
        "unique": f"{n['passes']:,}", "twice": n["heard_by_both_sensors"],
        "busy_share": pct(tr["with_another_ship"] / h["n"], 0), "busy_own": pct(tr["accepted"] / tr["with_another_ship"], 0),
        "clear_own": pct(tr["accepted_without"] / tr["without"], 0),
        "raw_n": raw["n"], "raw_same": raw["same_rate"], "raw_other": raw["half_or_double"],
        **{f"{k}_{s}": mu[m][v] for k, m in (("noise", "noise"), ("fixed", "fixed_machine"), ("moving", "moving_ship")) for s, v in (("n", "n"), ("own", "accepted"))},
        "d1": day(one["date"]), "d2": day(two["date"]), "rpm1": one["rpm"], "rpm2": two["rpm"],
        "speed": d["clip_speed"], "clip_s": round(one["clip_check"]["seconds"]), "real_min": round(one["clip_check"]["seconds"] * d["clip_speed"] / 60),
        "turns": TURNS, "slow_prop": pct(1 - math.exp(demo["ln_ratio_slide"])), "slow_ship": pct(1 - math.exp(mine[0]["speed_change"]), 0),
        "band_lo": LOW, "band_hi": round(HIGH),
        "ticks_own": ticks(h["own"][0]), "ticks_quiet_own": ticks(g["own"] / g["n"]),
        "ticks_agree": ticks(h["agree"][0]), "ticks_quiet_agree": ticks(g["agree"] / g["n"]),
        "lead_chart": lead_rows([("Lead over assuming no change", b["gain_vs_nochange"]), ("Lead over the stronger guess", b["gain_vs_typical"])]),
        "rated_chart": rated_dots(rpm), "scatter": chart, "mine_x": mx, "mine_y": my,
    }
    for k, v in (("lead_same", b["gain_vs_nochange"]), ("lead_strong", b["gain_vs_typical"]),
                 ("after_same", a["gain_vs_nochange"]["each_ship_counts_once"]), ("after_strong", a["gain_vs_typical"]["each_ship_counts_once"])):
        f[k], f[k + "_lo"], f[k + "_hi"] = ci(v)
    # the words on the page depend on these staying true
    assert t["verdict"] == {"a": "pass", "b": "fail", "quiet_moments_at_most_5_percent": True, "c": "pass"}
    assert b["gain_vs_nochange"][1] < 0 and b["gain_vs_typical"][1] < 0 < a["gain_vs_nochange"]["each_ship_counts_once"][1]
    return f


def fill(name, f):
    s = (PAGE / name).read_text(encoding="utf-8")
    s = re.sub(r"\{\{(\w+)\}\}", lambda m: str(f[m[1]]), s)
    assert "{{" not in s
    return s


def data_js(d):
    demo = next(x for x in d["demos"] if x["ship"] == "Ship 1")
    recs = []
    for p in demo["passes"]:
        r, _ = record(p["clip"], p["rpm"], d["clip_speed"])
        recs.append({**r, "date": day(p["date"]), "rpm": p["rpm"], "src": p["clip"].replace(".wav", ".mp3")})
    slides = []
    for x in sorted(d["demos"], key=lambda x: int(x["ship"].split()[1])):
        a, b = x["passes"]
        z = slide_scores(a["spectrum"], b["spectrum"])
        slides.append({"ship": x["ship"], "ln": x["ln_ratio_slide"], "z": [round(float(v), 1) for v in z],
                       "a": {"date": day(a["date"]), "rpm": a["rpm"], "knots": a["knots"], "s": a["spectrum"]},
                       "b": {"date": day(b["date"]), "rpm": b["rpm"], "knots": b["knots"], "s": b["spectrum"]}})
    return "window.SHAFT=" + json.dumps({"samples": SAMPLES, "axis": d["axis"], "maxShift": MAXSHIFT, "records": recs, "slides": slides},
                                        separators=(",", ":")) + ";\n"


def audio(d):
    demo = next(x for x in d["demos"] if x["ship"] == "Ship 1")
    for p in demo["passes"]:
        out = SITE / p["clip"].replace(".wav", ".mp3")
        subprocess.run([shutil.which("ffmpeg"), "-y", "-v", "error", "-threads", "1", "-i", str(ROOT / "export" / p["clip"]),
                        "-af", f"volume={GAIN_DB}dB", "-c:a", "libmp3lame", "-b:a", "80k", "-map_metadata", "-1",
                        "-metadata", "copyright=Data: Ocean Networks Canada, CC BY 4.0. Filtered and sped up 30 times.", str(out)], check=True)


def share(f):
    """page/share.html, the picture behind site/share.png: open it from the repository root at 1200 x 627 and save it."""
    (PAGE / "share.html").write_text(fill("share.template.html", f), encoding="utf-8", newline="\n")


def main():
    d, f = load("export/slide_demo.json"), facts()
    (SITE / "audio").mkdir(parents=True, exist_ok=True)
    put = lambda p, s: p.write_text(s, encoding="utf-8", newline="\n")  # noqa: E731
    put(SITE / "index.html", fill("index.template.html", f))
    put(ROOT / "README.md", fill("README.template.md", f))
    put(SITE / "data.js", data_js(d))
    share(f)
    rows = "".join(f"{100 * p['rpm_change']:.2f},{100 * p['speed_change']:.2f},{'yes' if p['turned_round'] else 'no'}\n" for p in load("export/pairs.json")["pairs"])
    put(SITE / "pairs.csv", "propeller_change_pct,ship_speed_change_pct,opposite_direction\n" + rows)
    last = next(x for x in d["demos"] if x["ship"] == "Ship 1")["passes"][1]
    record_png(record(last["clip"], last["rpm"], d["clip_speed"])[1], SITE / "record.png")
    if "--audio" in sys.argv:
        audio(d)


if __name__ == "__main__":
    main()
