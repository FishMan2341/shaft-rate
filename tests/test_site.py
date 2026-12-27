"""The page must say what the result files say, and the files it ships must be in step with the generator."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site as B  # noqa: E402

TEST = json.loads((ROOT / "results/test.json").read_text())
HTML = (ROOT / "site/index.html").read_text(encoding="utf-8")
DATA = json.loads((ROOT / "site/data.js").read_text()[len("window.SHAFT="):-2])
DEMO = json.loads((ROOT / "export/slide_demo.json").read_text())


def test_generated_files_are_current():
    f = B.facts()
    assert HTML == B.fill("index.template.html", f)
    assert (ROOT / "README.md").read_text(encoding="utf-8") == B.fill("README.template.md", f)


def test_result_numbers_come_from_the_generator():
    src = (ROOT / "page/index.template.html").read_text(encoding="utf-8")
    for typed in ("45.8", "46%", "67.3", "44.1", "4.2%", "2,380", "1,118", "265", "7.5%", "8.9%", "9.2%", "99 ships", "8.5%"):
        assert typed not in src, typed


def test_failure_is_on_the_page():
    assert TEST["verdict"]["b"] == "fail"
    assert "It failed to predict how much a ship's speed changed" in HTML
    assert "cannot show that a ship is working harder" in HTML


def test_accepted_is_not_sold_as_correct():
    share = (ROOT / "page/share.template.html").read_text(encoding="utf-8")
    assert "Accepted doesn't mean correct" in HTML
    for s in (HTML, share, (ROOT / "README.md").read_text(encoding="utf-8")):
        assert "ropeller read on" not in s and "read the propeller on" not in s


def test_lock_position_is_the_researchs_own_ratio():
    step, m = DATA["axis"]["ln_step"], DATA["maxShift"]
    by = {d["ship"]: d for d in DEMO["demos"]}
    for s in DATA["slides"]:
        assert s["ln"] == by[s["ship"]]["ln_ratio_slide"]
        assert abs((int(np.argmax(s["z"])) - m) * step + s["ln"]) <= 0.0021   # the drawn peak sits where the page locks
        assert abs(np.log(s["b"]["rpm"] / s["a"]["rpm"]) - s["ln"]) < 0.01


def test_no_trackers_or_outside_files():
    for f in ("index.html", "style.css", "app.js"):
        s = (ROOT / "site" / f).read_text(encoding="utf-8")
        assert not re.findall(r'(?:src|url\()\s*=?\s*["\']?(?:https?:)?//', s), f
    assert "autoplay" not in HTML and "googletagmanager" not in HTML


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
@pytest.mark.parametrize("k", [0, 1])
def test_clip_is_quiet_unclipped_and_carries_the_propeller(k):
    r = DATA["records"][k]
    raw = subprocess.run(["ffmpeg", "-v", "error", "-threads", "1", "-i", str(ROOT / "site" / r["src"]), "-f", "s16le", "-ac", "1", "-ar", "24000", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, "<i2") / 32768
    assert abs(len(x) / 24000 - r["seconds"]) < 0.2
    assert 0.1 < np.abs(x).max() < 0.5                 # about -8 dB at the loudest
    assert np.abs(x[:2400]).max() < 0.15               # fades in
    p = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    f = np.fft.rfftfreq(len(x), 1 / 24000)
    turn = r["rpm"] / 60 * DEMO["clip_speed"]
    lift = []
    for h in range(4, 20):
        on = np.abs(f - h * turn) < 0.006 * h * turn
        off = (np.abs(f - h * turn) < 0.4 * turn) & (np.abs(f - h * turn) > 0.2 * turn)
        lift.append(10 * np.log10(p[on].max() / np.median(p[off])))
    assert np.median(lift) > 10                        # propeller notes stand out at 30 times their real pitch


def test_2024_line_length_is_about_a_tenth_of_a_percent_low():
    """The page says so, to explain why that record bends late."""
    import wave
    with wave.open(str(ROOT / "export/audio/ship-1-a.wav")) as w:
        fs = w.getframerate() / DEMO["clip_speed"]
        x = np.frombuffer(w.readframes(-1), "<i2") / 32768
    x = x[len(x) // 2 - int(60 * fs): len(x) // 2 + int(60 * fs)]   # two minutes round closest approach
    p = np.log(np.abs(np.fft.rfft(x * np.hanning(len(x)), 8 * len(x))) + 1e-9)
    f = np.fft.rfftfreq(8 * len(x), 1 / fs)
    said = DATA["records"][0]["rpm"]
    r = np.arange(said * 0.99, said * 1.01, 0.01)
    best = r[int(np.argmax([np.interp(q / 60 * np.arange(3, 16), f, p).sum() for q in r]))]
    assert 0.0005 < best / said - 1 < 0.0016
