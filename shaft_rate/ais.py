"""Stream NOAA MarineCadastre daily AIS files and keep only large ships near the sensor.

The nationwide file is never written to disk.
"""
import csv
import datetime as dt
import gzip
import io
import json
import re
import struct
import urllib.request
import zlib
from pathlib import Path

NEW_FORMAT = dt.date(2022, 7, 1)  # from here on use NOAA's smaller zstd files; January-June 2024 zips now return 404
BOX = (47.95, 48.90, -126.90, -125.40)
UA = {"User-Agent": "research-script/1.0"}
# cheap byte-level prefilter on latitude/longitude columns; exact limits applied after parsing
ROW = re.compile(rb"^(\d+),([^,\n]+),(4[78]\.\d+),(-12[56]\.\d+),([^\n]*)$", re.M)
ROW25 = re.compile(rb"^(\d+),([^,\n]+),(-12[56]\.\d+),(4[78]\.\d+),([^\n]*)$", re.M)


def url(day: dt.date) -> str:
    if day >= NEW_FORMAT:
        return f"https://noaaocm.blob.core.windows.net/ais/csv2/csv{day.year}/ais-{day}.csv.zst"
    return f"https://coast.noaa.gov/htdata/CMSP/AISDataHandler/{day.year}/AIS_{day:%Y_%m_%d}.zip"


def _unzip(resp):
    """Yield decompressed chunks of the first member of a streamed zip."""
    h = resp.read(30)
    if h[:4] != b"PK\x03\x04":
        raise ValueError("not a zip stream")
    method = struct.unpack("<H", h[8:10])[0]
    n, m = struct.unpack("<HH", h[26:30])
    resp.read(n + m)
    if method != 8:
        raise ValueError(f"zip method {method}")
    d = zlib.decompressobj(-15)
    while not d.eof:
        b = resp.read(1 << 20)
        if not b:
            raise EOFError("truncated zip")
        yield d.decompress(b)


def _unzstd(resp):
    import zstandard

    with zstandard.ZstdDecompressor().stream_reader(resp, read_across_frames=True) as r:
        while b := r.read(1 << 22):
            yield b


def filter_stream(chunks, min_length=100):
    """Return (header, rows). Rows are lists of strings inside BOX with length >= min_length."""
    tail, header, rows, rx = b"", None, [], ROW
    il = None

    def take(block):
        for m in rx.finditer(block):
            r = next(csv.reader(io.StringIO(m.group(0).decode("utf8", "replace").rstrip("\r"))))
            lat, lon = float(r[ila]), float(r[ilo])
            if BOX[0] <= lat <= BOX[1] and BOX[2] <= lon <= BOX[3]:
                try:
                    if float(r[il] or 0) >= min_length:
                        rows.append(r)
                except (ValueError, IndexError):
                    pass

    for c in chunks:
        b = tail + c
        if header is None:
            k = b.find(b"\n")
            if k < 0:
                tail = b
                continue
            header = b[:k].decode("utf-8-sig").strip().lower().split(",")
            low = [h.replace("_", "") for h in header]
            il = low.index("length")
            ila = low.index("lat") if "lat" in low else low.index("latitude")
            ilo = low.index("lon") if "lon" in low else low.index("longitude")
            if (ila, ilo) == (3, 2):
                rx = ROW25
            elif (ila, ilo) != (2, 3):
                raise ValueError(f"unexpected columns {header}")
            b = b[k + 1 :]
        k = b.rfind(b"\n")
        take(b[: k + 1])
        tail = b[k + 1 :]
    take(tail)
    return low, rows


ALIAS = {"basedatetime": "t", "draught": "draft", "vesselname": "name", "vesseltype": "type",
         "latitude": "lat", "longitude": "lon"}
KEEP = ("mmsi", "t", "lat", "lon", "sog", "cog", "name", "imo", "type", "length", "width", "draft")


def fetch_day(day: dt.date, out: Path):
    f = out / f"{day}.json.gz"
    if f.exists():
        return f
    with urllib.request.urlopen(urllib.request.Request(url(day), headers=UA), timeout=120) as r:
        head, rows = filter_stream(_unzstd(r) if day >= NEW_FORMAT else _unzip(r))
    cols = [ALIAS.get(h, h) for h in head]
    ix = [cols.index(k) for k in KEEP]
    tmp = f.with_suffix(".part")
    with gzip.open(tmp, "wt", encoding="utf8") as g:
        json.dump([[r[i] for i in ix] for r in rows], g)
    tmp.replace(f)
    return f
