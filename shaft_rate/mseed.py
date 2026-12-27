"""Small miniSEED 2 (Steim-2) reader plus a polite EarthScope client. Checked against each record's own last-sample value."""
import datetime as dt
import struct
import time
import urllib.error
import urllib.request
from collections import defaultdict

import numpy as np

URL = "https://service.earthscope.org/fdsnws/dataselect/1/query"
UA = {"User-Agent": "research-script/1.0"}


def _signed(v, bits):
    v = v & ((1 << bits) - 1)
    return np.where(v >= (1 << (bits - 1)), v - (1 << bits), v)


def _headers(buf):
    p = 0
    while p + 64 <= len(buf):
        h = buf[p : p + 48]
        yr, doy, hh, mm, ss, _, fr, ns, srf, srm = struct.unpack(">HHBBBBHHhh", h[20:36])
        doff, b = struct.unpack(">HH", h[44:48])
        enc, size, us = None, 512, 0
        while b:
            t, nx = struct.unpack(">HH", buf[p + b : p + b + 4])
            if t == 1000:
                enc, size = buf[p + b + 4], 1 << buf[p + b + 6]
            elif t == 1001:
                us = struct.unpack(">b", buf[p + b + 5 : p + b + 6])[0]
            b = nx
        day = (dt.date(yr, 1, 1) - dt.date(1970, 1, 1)).days + doy - 1
        t0 = day * 86400 + hh * 3600 + mm * 60 + ss + fr * 1e-4 + us * 1e-6
        rate = float(srf) * srm if srm > 0 else srf / -srm
        if ns:
            if enc != 11:
                raise ValueError(f"unsupported encoding {enc}")
            yield t0, ns, p + doff, size - doff, rate, h[15:18].decode()
        p += size


def decode(buf):
    """Return [(epoch_start, rate, samples, channel)]; records failing their integrity check are dropped."""
    out, groups = [], defaultdict(list)
    for r in _headers(buf):
        groups[r[3]].append(r)
    k = np.arange(16)
    for n, rs in groups.items():
        w = np.stack([np.frombuffer(buf, ">u4", n // 4, r[2]) for r in rs]).astype(np.int64).reshape(len(rs), -1, 16)
        c = (w[:, :, :1] >> (30 - 2 * k)) & 3
        c[:, :, 0] = 0
        x0, xn = _signed(w[:, 0, 1], 32), _signed(w[:, 0, 2], 32)
        c[:, 0, 1:3] = 0
        dn = (w >> 30) & 3
        d = np.zeros(w.shape + (7,), np.int64)
        v = np.zeros(w.shape + (7,), bool)
        for m, cnt, bits in (
            (c == 1, 4, 8),
            ((c == 2) & (dn == 1), 1, 30), ((c == 2) & (dn == 2), 2, 15), ((c == 2) & (dn == 3), 3, 10),
            ((c == 3) & (dn == 0), 5, 6), ((c == 3) & (dn == 1), 6, 5), ((c == 3) & (dn == 2), 7, 4),
        ):
            for i in range(cnt):
                d[..., i] = np.where(m, _signed(w >> (bits * (cnt - 1 - i)), bits), d[..., i])
                v[..., i] |= m
        for i, r in enumerate(rs):
            s = d[i][v[i]][: r[1]].copy()
            if len(s) != r[1]:
                continue
            s[0] = x0[i]
            s = np.cumsum(s)
            if s[-1] == xn[i]:
                out.append((r[0], r[4], s, r[5]))
    return sorted(out, key=lambda z: z[0])


def fetch(sta, loc, cha, t0, t1, fs=200, net="NV"):
    """{channel: samples on a regular grid from t0 to t1 (epoch seconds, NaN in gaps)}; empty when nothing is archived."""
    iso = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")  # noqa: E731
    q = f"{URL}?net={net}&sta={sta}&loc={loc or '--'}&cha={cha}&start={iso(t0)}&end={iso(t1)}"
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(q, headers=UA), timeout=90) as r:
                if r.status == 204:
                    return {}
                buf = r.read()
            break
        except urllib.error.HTTPError as e:
            if e.code in (204, 404):
                return {}
            if k == 3:
                raise
        except (OSError, TimeoutError):
            if k == 3:
                raise
        time.sleep(5 * (k + 1))
    out = {}
    for a, rate, s, ch in decode(buf):
        if abs(rate - fs) > 0.01:
            continue
        x = out.setdefault(ch, np.full(int(round((t1 - t0) * fs)), np.nan))
        i = int(round((a - t0) * fs))
        j, e = max(i, 0), min(i + len(s), len(x))
        if e > j:
            x[j:e] = s[j - i : e - i]
    return out
