"""Waveform -> line spectrum in the ship's own time.

The AIS range track says when each instant of ship noise reached the sensor. Undoing that delay
removes the Doppler shift for that ship only; other ships and hum stay smeared.
"""
import numpy as np
import scipy.ndimage as nd
import scipy.signal as ss

from . import mseed
from .passes import STATIONS

FS, C = 200, 1480.0
SEG = FS * 64
DF = FS / SEG / 2
NF = int(50 / DF)
BLOCKS = 8  # five-minute blocks, -20..+20 min
_SOS = ss.butter(4, [1.2, 70], "band", fs=FS, output="sos")


def dewarp(x, t0, tt, rng_km, depth_km, tc, half):
    te = np.arange(tc - half, tc + half, 1 / FS)
    r = np.sqrt(np.interp(te, tt, nd.gaussian_filter1d(rng_km, 3)) ** 2 + depth_km**2) * 1000
    up = ss.resample_poly(x, 4, 1)
    pos = (te + r / C - t0) * FS * 4
    i = np.clip(np.floor(pos).astype(int), 0, len(up) - 2)
    w = pos - i
    return ((1 - w) * up[i] + w * up[i + 1]).astype(np.float32)


def line_spectra(y, blocks=BLOCKS):
    """Per block: mean over 64 s segments of log power minus a local (+-0.5 Hz) floor, each segment clipped."""
    hop = SEG // 4
    win = np.hanning(SEG).astype(np.float32)
    starts = np.arange(0, len(y) - SEG + 1, hop)
    acc, n = np.zeros((blocks, NF)), np.zeros(blocks)
    bw = 128
    cen = (np.arange(NF // bw) + 0.5) * bw
    for s in starts:
        z = np.fft.rfft(y[s : s + SEG] * win, 2 * SEG)[:NF]
        p = np.log(z.real**2 + z.imag**2 + 1e-3)
        floor = np.interp(np.arange(NF), cen, np.median(p[: len(cen) * bw].reshape(-1, bw), 1))
        b = min(int((s + SEG / 2) / len(y) * blocks), blocks - 1)
        acc[b] += np.clip(p - floor, -3, 3)
        n[b] += 1
    return acc / np.maximum(n, 1)[:, None]


CHANNELS = {"NCBC": ("", "HHZ,HHN,HHE"), "BACME": ("W1", "HNZ,HNN,HNE")}


def for_pass(sta, g, half=1200):
    """Mean line spectrum over the three components, blocks x freq, int8 (value x 20). None if data are missing.

    The raw waveform is discarded.
    """
    t0, t1 = float(np.floor(g["t"] - half - 5)), float(np.ceil(g["t"] + half + 15))
    acc = []
    for x in mseed.fetch(sta, *CHANNELS[sta], t0, t1, FS).values():
        bad = ~np.isfinite(x)
        if bad.mean() > 0.02:
            continue
        x = np.where(bad, 0, x - x[~bad].mean())
        acc.append(line_spectra(dewarp(ss.sosfilt(_SOS, x), t0, g["tt"], g["r"], STATIONS[sta][2], g["t"], half)))
    if len(acc) < 3:
        return None
    return np.clip(np.round(np.mean(acc, 0) * 20), -127, 127).astype(np.int8)
