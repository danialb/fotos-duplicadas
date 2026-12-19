"""The same song or voice message saved with another quality or format. ffmpeg turns the first 40 seconds into sound samples and they
become a row of bits (does each band of sound rise or fall?), which saving again hardly changes. Nothing is written but the index."""
from __future__ import annotations

import base64
import json
import os
import subprocess
from pathlib import Path

import numpy as np

import pelicula

RATE, FRAME, HOP, SECS, BANDS = 5512, 2048, 512, 40, 33
LIMIT = .30                                      # different sounds differ in half of the bits; the same one saved again, in 2 to 15 %
EDGES = np.round(np.geomspace(60, 2400, BANDS + 1) * FRAME / RATE).astype(int)


def secs(path: str) -> float:
    try:
        r = subprocess.run([pelicula.FFPROBE, "-v", "error", *pelicula.LOCAL, "-show_entries", "format=duration", "-of", "csv=p=0", path],
                           capture_output=True, timeout=20, stdin=subprocess.DEVNULL, **pelicula.QUIET)
        return round(float(r.stdout.split()[0]), 2)
    except (OSError, subprocess.TimeoutExpired, ValueError, IndexError):
        return 0.0


def bits(samples: np.ndarray) -> np.ndarray:
    n = (len(samples) - FRAME) // HOP + 1
    if n < 8:
        return np.zeros(0, np.uint32)
    fr = np.lib.stride_tricks.sliding_window_view(samples, FRAME)[::HOP][:n] * np.hanning(FRAME)
    power = np.abs(np.fft.rfft(fr, axis=1)) ** 2
    e = np.stack([power[:, a:max(a + 1, b)].sum(1) for a, b in zip(EDGES[:-1], EDGES[1:])], 1)
    if e.max() < 1e4:                                                     # silence says nothing
        return np.zeros(0, np.uint32)
    d = e[:, :-1] - e[:, 1:]
    return np.packbits(d[1:] > d[:-1], axis=1).view(np.uint32).ravel()


def listen(path: str) -> np.ndarray:
    try:
        r = subprocess.run([pelicula.FFMPEG, "-v", "error", "-nostdin", *pelicula.LOCAL, "-i", path, "-t", str(SECS), "-vn", "-ac", "1", "-ar", str(RATE), "-f", "s16le", "pipe:1"],
                           capture_output=True, timeout=60, **pelicula.QUIET)
        return bits(np.frombuffer(r.stdout[:len(r.stdout) // 2 * 2], np.int16).astype(np.float32))
    except (OSError, subprocess.TimeoutExpired):
        return np.zeros(0, np.uint32)


def apart(a: np.ndarray, b: np.ndarray) -> float:
    """Share of bits that differ, at the best fit: another format may start a moment later."""
    best = 1.0
    for s in range(-6, 7):
        x, y = a[max(0, s):], b[max(0, -s):]
        n = min(len(x), len(y))
        if n >= 8:
            best = min(best, float(np.bitwise_count(x[:n] ^ y[:n]).sum()) / (n * 32))
    return best


def same_sound(files: list[dict], twins: dict[int, int], pool, index: Path, progress=lambda n: None) -> list[list[int]]:
    if not (pelicula.FFMPEG and pelicula.FFPROBE):
        return []
    path = index / "audios.json"
    try:
        known = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        known = {}
    ids = [i for i, f in enumerate(files) if f["k"] == "audio" and f["s"] and not f["cloud"] and i not in twins]
    key = {i: f"{files[i]['p']}|{files[i]['s']}|{int(files[i]['m'])}" for i in ids}
    before = json.dumps(known)
    for n, (i, s) in enumerate(pool.map(lambda i: (i, known[key[i]][0] if key[i] in known else secs(files[i]["p"])), ids)):
        known.setdefault(key[i], [s, None])
        if s:
            files[i]["secs"] = s
        if n % 50 == 0:
            progress(n * 50 // max(1, len(ids)))
    ids = sorted((i for i in ids if files[i].get("secs", 0) >= 3), key=lambda i: files[i]["secs"])
    near = lambda i, j: abs(files[i]["secs"] - files[j]["secs"]) <= .6    # noqa: E731
    cands = [i for n, i in enumerate(ids) if (n and near(i, ids[n - 1])) or (n + 1 < len(ids) and near(i, ids[n + 1]))]

    def sound(i):
        b = known[key[i]][1]
        return i, np.frombuffer(base64.b64decode(b), np.uint32) if b is not None else listen(files[i]["p"])
    look = {}
    for n, (i, b) in enumerate(pool.map(sound, cands)):
        known[key[i]][1] = base64.b64encode(b.tobytes()).decode()
        if len(b):
            look[i] = b
        if n % 50 == 0:
            progress(50 + n * 50 // max(1, len(cands)))
    if json.dumps(known) != before:
        index.mkdir(exist_ok=True)
        tmp = path.with_suffix(".nuevo")
        tmp.write_text(json.dumps({k: v for k, v in known.items() if os.path.exists(k.split("|")[0])}), encoding="utf-8")
        os.replace(tmp, path)
    out, used, order = [], set(), sorted(look, key=lambda i: files[i]["secs"])
    for n, i in enumerate(order):
        if i in used:
            continue
        g = [i]
        for j in order[n + 1:]:
            if not near(i, j):
                break
            if j not in used and apart(look[i], look[j]) <= LIMIT:
                g.append(j)
        if len(g) > 1:
            used.update(g)
            out.append(g)
    return out
