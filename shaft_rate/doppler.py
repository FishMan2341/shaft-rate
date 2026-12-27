"""Does the sound belong to this ship? Test whether its Doppler history follows this ship's AIS track.

Spectra are stored after undoing the Doppler shift expected from the track. On a log-frequency axis any other
Doppler history is a small per-block shift. We try sources whose Doppler is `m` times this ship's own:
m = 1 is this ship, m = 0 a source with no Doppler change (far away or fixed). The m that makes the propeller
lines sharpest is the measured one.
"""
import numpy as np

from . import readers as R
from .passes import KN, STATIONS
from .spectra import C

M = np.round(np.arange(-1.0, 3.01, 0.1), 2)


def block_shift(g, blocks=8, half=1200):
    """ln(received/emitted) frequency in each block for a straight track at speed v with closest approach cpa."""
    edges = np.linspace(-half, half, blocks + 1)
    t = (edges[:-1] + edges[1:]) / 2
    v = g["v"] * KN
    r = np.hypot(np.hypot(g["cpa"] * 1000, STATIONS[g["sta"]][2] * 1000), v * t)
    return -(v * v * t / r) / C


def curve(blocks_e, shifts, f0, fmax=45.0, span=0.006):
    """Best comb strength near f0 for each m. blocks_e: blocks x log-frequency."""
    lf = np.log(f0) + np.arange(-span, span + 1e-9, 0.0004)
    k = np.arange(2, int(fmax / f0))
    want = (lf[:, None] + np.log(k)[None]).ravel()
    out = np.zeros(len(M))
    for i, m in enumerate(M):
        s = sum(np.interp(want + (m - 1) * sh, R.LG, e) for e, sh in zip(blocks_e, shifts))
        out[i] = s.reshape(len(lf), len(k)).sum(1).max() / np.sqrt(len(k))
    return out


def attribute(blocks_e, g, f0):
    """(m_hat, margin): the best m, and comb strength at m=1 minus m=0 relative to the mean level."""
    c = curve(blocks_e, block_shift(g, len(blocks_e)), f0)
    at = lambda v: c[int(np.argmin(np.abs(M - v)))]  # noqa: E731
    return float(M[int(c.argmax())]), float((at(1) - at(0)) / (np.abs(c).mean() + 1e-9))
