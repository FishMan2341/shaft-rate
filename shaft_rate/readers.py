"""Two readers. `rate` finds the shaft frequency of one pass; `slide` finds the ratio between two passes."""
import numpy as np
import scipy.ndimage as nd

from .spectra import DF

STEP = 0.0005
LG = np.arange(np.log(1.4), np.log(45), STEP)
FG = np.exp(LG)
FR = np.arange(np.log(40 / 60), np.log(145 / 60), STEP)
F0 = np.exp(FR)
HI = int((np.log(32) - LG[0]) / STEP)
MAXLAG = int(0.45 / STEP)

MASK = np.zeros(len(FG), bool)
for _b in (6.0, 7.5):  # ship generator sets at 720 and 900 rpm (60 Hz supply)
    for _k in range(1, 9):
        MASK |= np.abs(FG - _b * _k) < 0.05
MASK |= (FG > 42.2) & (FG < 43.8)  # sensor artefact


def _mad(x):
    return 1.4826 * np.median(np.abs(x - np.median(x))) + 1e-9


def logspec(d, sm=3):
    d = np.asarray(d, float)
    d = (d - np.median(d)) / _mad(d)
    e = np.interp(LG, np.log(np.maximum(np.arange(len(d)) * DF, 1e-6)), np.clip(d, -3, 10))
    e[MASK] = 0
    return nd.gaussian_filter1d(e, sm) * np.sqrt(sm)


def comb(e, kmax=20, fmax=20.0):
    out, n = np.zeros(len(F0)), np.zeros(len(F0))
    for k in range(1, kmax + 1):
        i = np.round((FR + np.log(k) - LG[0]) / STEP).astype(int)
        ok = (i >= 0) & (i < len(e)) & (F0 * k < fmax)
        out[ok] += np.clip(e[i[ok]], -3, 8)
        n[ok] += 1
    s = out / np.sqrt(np.maximum(n, 1))
    return (s - np.median(s)) / _mad(s)


def prior(length, width=0.35):
    """Weak expectation from hull length (longer ships turn slower). Never sees speed."""
    return -((FR - np.log(92 / 60 * (180 / length) ** 0.7)) ** 2) / (2 * width**2)


def rate(e, length):
    s = comb(e) + prior(length)
    i = int(s.argmax())
    j = i - int(round(np.log(2) / STEP))
    if j - 8 >= 0:
        jj = j - 8 + int(s[j - 8 : j + 9].argmax())
        if np.sqrt(2) * s[jj] - s[i] > 1.5:  # odd half-orders are present, so the true rate is half
            i = jj
    return float(F0[i]), float(s[i])


def clearness(e, length, f, near=0.02):
    """How far the chosen rate's score stands above the best alternative more than 2% away."""
    s = comb(e) + prior(length)
    i = int(np.abs(F0 - f).argmin())
    return float(s[i] - s[np.abs(FR - FR[i]) > near].max())


def slide(a, b):
    """ln(rate_b / rate_a) and its z-score, from the shift that best lines the two spectra up."""
    a, b = a[:HI] - a[:HI].mean(), b[:HI] - b[:HI].mean()
    n = 16384  # >= twice the spectrum length, and fast
    x = np.fft.irfft(np.fft.rfft(b, n) * np.conj(np.fft.rfft(a, n)), n)
    lags = np.arange(-MAXLAG, MAXLAG + 1)
    x = np.r_[x[-MAXLAG:], x[: MAXLAG + 1]] / np.sqrt(len(a) - np.abs(lags))
    z = (x - np.median(x)) / _mad(x)
    i = int(z.argmax())
    return float(lags[i] * STEP), float(z[i])


def remove_common(e, mu):
    return e - mu * (e @ mu) / (mu @ mu)
