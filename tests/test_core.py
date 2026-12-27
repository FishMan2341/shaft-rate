import datetime as dt
import io
import struct
import zipfile

import shaft_rate  # noqa: F401  (sets limits before numpy)
import numpy as np
import pytest

from shaft_rate import ais, mseed, passes, readers, spectra


def ship(rate, speed_kn=12.0, cpa=5.0, half=600, seed=0, warp=True):
    """Sensor-side recording of a passing ship with a harmonic comb, plus its AIS-style range track."""
    fs = spectra.FS
    rng = np.random.default_rng(seed)
    v = speed_kn * passes.KN / 1000
    tt = np.arange(-half - 40, half + 40, 10.0)
    r = np.hypot(cpa, v * tt)
    t = np.arange(-half - 5, half + 15, 1 / fs)  # receive time
    te = t.copy()
    for _ in range(5):  # invert t = te + R(te)/c
        te = t - np.hypot(np.hypot(cpa, v * te), 0.398) * 1000 / spectra.C
    amp = np.random.default_rng(99).uniform(0.02, 0.2, 40)  # ship "fingerprint" shared by its passes
    x = sum(a * np.sin(2 * np.pi * rate * (k + 1) * te + k) for k, a in enumerate(amp) if rate * (k + 1) < 45)
    return x + rng.normal(0, 1, len(t)), t[0], tt, r, half


def spec(*a, dewarp=True, **k):
    x, t0, tt, r, half = ship(*a, **k)
    y = spectra.dewarp(x, t0, tt, r if dewarp else np.full_like(r, 5.0), 0.398, 0.0, half)
    return spectra.line_spectra(y, 4)


def test_rate_recovered_and_halves_agree():
    q = spec(1.40)
    for part in (q, q[:2], q[2:]):
        f, _ = readers.rate(readers.logspec(part.mean(0)), 200)
        assert abs(np.log(f / 1.40)) < 0.004


def test_dewarp_sharpens_lines():
    k = int(round(1.40 * 20 / spectra.DF))
    on = spec(1.40, speed_kn=20, cpa=1.0).mean(0)
    off = spec(1.40, speed_kn=20, cpa=1.0, dewarp=False).mean(0)
    assert on[k - 3 : k + 4].max() > off[k - 3 : k + 4].max()


def test_slide_measures_ratio_and_is_antisymmetric():
    a = readers.logspec(spec(1.40, seed=1).mean(0))
    b = readers.logspec(spec(1.26, seed=2).mean(0))
    lag, z = readers.slide(a, b)
    assert abs(lag - np.log(1.26 / 1.40)) < 0.003 and z > 6
    assert abs(readers.slide(b, a)[0] + lag) < 0.002


def test_noise_gives_no_strong_match():
    rng = np.random.default_rng(3)
    z = [readers.slide(*(readers.logspec(rng.normal(size=spectra.NF)) for _ in range(2)))[1] for _ in range(20)]
    assert np.median(z) < 5


def _record(samples, day=(2022, 32), rate=200):
    """One 512-byte Steim-2 record, one 30-bit difference per word."""
    d = np.diff(samples, prepend=samples[0])
    words, ctrl = [0, int(samples[0]) & 0xFFFFFFFF, int(samples[-1]) & 0xFFFFFFFF], [0, 0, 0]
    for v in d:
        if len(words) % 16 == 0:
            words.append(0)
            ctrl.append(0)
        words.append((1 << 30) | (int(v) & 0x3FFFFFFF))
        ctrl.append(2)
    words += [0] * (7 * 16 - len(words))
    ctrl += [0] * (7 * 16 - len(ctrl))
    for f in range(7):
        words[f * 16] = sum(ctrl[f * 16 + k] << (30 - 2 * k) for k in range(16))
    h = b"000001D " + b"NCBC " + b"  " + b"HHZ" + b"NV" + struct.pack(">HHBBBBH", *day, 1, 2, 3, 0, 5000)
    h += struct.pack(">HhhBBBBiHH", len(samples), rate, 1, 0, 0, 0, 1, 0, 64, 48)
    h += struct.pack(">HHBBBB", 1000, 0, 11, 1, 9, 0)
    return h.ljust(64, b"\0") + struct.pack(">112I", *words)


def test_miniseed_roundtrip_and_corruption_dropped():
    s = np.random.default_rng(0).integers(-5000, 5000, 60)
    rec = _record(s)
    (t0, rate, got, ch), = mseed.decode(rec)
    assert rate == 200 and ch == "HHZ" and np.array_equal(got, s)
    assert t0 == dt.datetime(2022, 2, 1, 1, 2, 3, 500000, tzinfo=dt.timezone.utc).timestamp()
    bad = bytearray(rec)
    bad[64 + 4 * 20 + 3] ^= 0x40
    assert mseed.decode(bytes(bad)) == []


HEAD = "MMSI,BaseDateTime,LAT,LON,SOG,COG,Heading,VesselName,IMO,CallSign,VesselType,Status,Length,Width,Draft,Cargo,TransceiverClass\r\n"


def _row(mmsi, t, lat, lon, name="SHIP", length=200):
    return f"{mmsi},{t},{lat:.5f},{lon:.5f},12.0,90.0,90,{name},IMO1,C,70,0,{length},32,10.5,70,A\r\n"


def test_ais_filter_streams_zip_across_chunk_edges():
    body = HEAD + _row(1, "2022-01-01T00:00:00", 48.4, -126.1) + _row(2, "2022-01-01T00:00:01", 40.0, -126.1)
    body += _row(3, "2022-01-01T00:00:02", 48.4, -126.1, length=20) + _row(4, "2022-01-01T00:00:03", 48.4, -126.0, '"A, B"')
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        f.writestr("a.csv", body)
    z.seek(0)
    raw = b"".join(ais._unzip(z))
    head, rows = ais.filter_stream(raw[i : i + 7] for i in range(0, len(raw), 7))
    assert [r[0] for r in rows] == ["1", "4"] and rows[1][head.index("vesselname")] == "A, B"


def test_ais_2025_column_order():
    h = "mmsi,base_date_time,longitude,latitude,sog,cog,heading,vessel_name,imo,call_sign,vessel_type,status,length,width,draft,cargo,transceiver\n"
    head, rows = ais.filter_stream([(h + "9,2025-01-01 00:00:00,-126.1,48.4,12,90,90,X,IMO1,C,70,0,200,32,9.5,70,A\n").encode()])
    assert len(rows) == 1 and head.index("lat" if "lat" in head else "latitude") == 3


def test_pass_geometry_and_speed():
    la, lo, _ = passes.STATIONS["NCBC"]
    t = np.arange(0, 7200, 60.0)
    x = (t - 3600) * 12 * passes.KN / 1000
    rows = [(1, float(s), la + 3 / 111.2, lo + a / (111.32 * np.cos(np.radians(la))), "S", "I", 70.0, 200.0, 10.0) for s, a in zip(t, x)]
    p, = passes.find(rows, max_cpa=8)
    g = p["sta"]["NCBC"]
    assert g["cpa"] == pytest.approx(3, abs=0.01) and g["v"] == pytest.approx(12, abs=0.01) and g["cog"] == pytest.approx(90, abs=0.1)


def test_doppler_attributes_sound_to_the_right_track():
    from shaft_rate import doppler

    g = {"v": 14.0, "cpa": 4.0, "sta": "NCBC"}
    half = 1200
    x, t0, tt, r, _ = ship(1.40, speed_kn=14, cpa=4.0, half=half)
    own = spectra.line_spectra(spectra.dewarp(x, t0, tt, r, 0.398, 0.0, half), 8)
    m, margin = doppler.attribute([readers.logspec(b) for b in own], g, 1.40)
    assert abs(m - 1) <= 0.2 and margin > 0
    # same track laid over a source that never moves
    t = np.arange(len(x)) / spectra.FS
    fixed = sum(0.1 * np.sin(2 * np.pi * 1.40 * k * t + k) for k in range(2, 30)) + np.random.default_rng(1).normal(0, 1, len(t))
    q = spectra.line_spectra(spectra.dewarp(fixed, t0, tt, r, 0.398, 0.0, half), 8)
    m, margin = doppler.attribute([readers.logspec(b) for b in q], g, 1.40)
    assert abs(m) <= 0.3 and margin < 0


def test_grouped_interval_resamples_ships():
    from shaft_rate import score

    # one ship with 50 identical gains cannot make a tight interval on its own
    x = np.r_[np.ones(50), -np.ones(3)]
    g = np.r_[np.zeros(50), [1, 2, 3]]
    m, lo, hi = score.grouped(x, np.ones(53), g)
    assert abs(m - 47 / 53) < 1e-9 and lo < 0 < hi


def test_predictions_use_no_second_speed(monkeypatch):
    from shaft_rate import score

    monkeypatch.setattr(score.A, "ratios", lambda a, b: (0.1, 0.1, 9.0))
    a = {"mmsi": 1, "v": 12.0, "cog": 90.0, "type": 70, "L": 190.0}
    p, q = (score.table([(a, {**a, "v": v, "cog": 270.0})])["pred"] for v in (10.0, 14.0))
    assert all(np.allclose(p[k], q[k]) for k in p)
    assert np.isclose(p["propeller_and_direction"][0], 0.1 + score.WEST)


def test_steadiness_sees_a_slowing_ship():
    t = np.arange(-900.0, 901, 60)
    x = np.where(t < 0, 0.006 * t, 0.005 * t)
    a, b = (passes.half_speed(t, x, 0 * t, 0.0, *w) for w in ((-900, 0), (0, 900)))
    assert abs(np.log(b / a) - np.log(5 / 6)) < 1e-6
