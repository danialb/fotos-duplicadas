"""Core: walk folders, find identical files, same pictures in other files, look-alikes, and what takes the space.
READ ONLY: nothing here writes, renames or deletes inside the folders that are analysed."""
from __future__ import annotations

import hashlib
import os
import random
import re
import stat
import struct
import warnings
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = 400_000_000
warnings.simplefilter("ignore")
IMG = {".jpg", ".jpeg", ".jfif", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
IMG_NO = {".heic", ".heif", ".avif", ".dng", ".cr2", ".cr3", ".nef", ".arw", ".raf", ".orf", ".rw2"}        # only compared as files
VID = {".mp4", ".mov", ".avi", ".mkv", ".3gp", ".wmv", ".m4v", ".mpg", ".mpeg", ".webm", ".mts", ".flv"}
AUD = {".mp3", ".ogg", ".opus", ".m4a", ".wav", ".flac", ".aac", ".wma", ".amr"}
DOC = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".csv", ".odt", ".ods", ".epub", ".rtf"}
ZIP = {".zip", ".rar", ".7z", ".iso", ".tar", ".gz", ".apk", ".exe", ".msi"}
SKIP_DIRS = {"$recycle.bin", "system volume information", "windows", "node_modules", ".git", ".venv", "__pycache__"}
SMALL = 131072                                   # bytes: these are read whole at once
CLOUD = 0x400000 | 0x40000 | 0x1000             # recall on data access / on open / offline: reading would DOWNLOAD it (OneDrive)
CAPTURE = re.compile(r"screenshot|captura|screen[ _-]?shot|pantallazo", re.I)
NAME_DATE = re.compile(r"(?<!\d)(20[0-3]\d|19[89]\d)[-_.]?([01]\d)[-_.]?([0-3]\d)[-_. T]?(?:at )?([0-2]\d)[-_.h:]?([0-5]\d)[-_.m:]?([0-5]\d)")
COPY_NAME = re.compile(r"\(\d+\)|\bcopia\b|\bcopy\b|[-_ ]\d{1,2}$", re.I)
POOR_DIR = re.compile(r"whatsapp|telegram|facebook|twitter|download|descarga|\bborrar\b|\bte?mp\b|papelera|\bcopias?\b|\bcopy\b|backup|respaldo", re.I)
G = 64                                           # thumbnail side used to compare


def kind(ext: str) -> str:
    return ("imagen" if ext in IMG or ext in IMG_NO else "vídeo" if ext in VID else "audio" if ext in AUD else
            "documento" if ext in DOC else "comprimido" if ext in ZIP else "otro")


# ---- 1. walk ---------------------------------------------------------------------------------------------------------

def walk(roots: list[Path], own: set[str], errors: list[str], skip: set[str] = frozenset(), only: set[str] | None = None, skipped: list | None = None, progress=lambda n: None) -> tuple[list[dict], list[str]]:
    """Every file below the roots. Links are not followed (no loops, nothing counted twice). Folders of programs (node_modules…) and those
    named in `skip` are left out and noted in `skipped`; `only`: kinds of file wanted."""
    files, folders, seen = [], [], set()
    stack = [str(r) for r in reversed(roots)]
    while stack:
        d = stack.pop()
        key = os.path.normcase(os.path.abspath(d))
        if key in seen or key in own:
            continue
        seen.add(key)
        folders.append(d)
        subs = []
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        st = e.stat(follow_symlinks=False)
                        attr = getattr(st, "st_file_attributes", 0)
                        if e.is_symlink() or (attr & stat.FILE_ATTRIBUTE_REPARSE_POINT and e.is_dir(follow_symlinks=False) and not attr & CLOUD):
                            continue
                        if e.is_dir(follow_symlinks=False):
                            if e.name.lower() not in SKIP_DIRS and e.name.lower() not in skip:
                                subs.append(e.path)
                            elif skipped is not None:
                                skipped.append(e.path)
                        elif e.is_file(follow_symlinks=False):
                            ext = os.path.splitext(e.name)[1].lower()
                            if only and kind(ext) not in only:
                                continue
                            files.append({"p": e.path, "d": d, "n": e.name, "s": st.st_size, "m": st.st_mtime, "x": ext,
                                          "k": kind(ext), "cloud": bool(attr & CLOUD)})
                    except OSError as exc:
                        errors.append(f"{e.path}: {exc.strerror or exc}")
        except OSError as exc:
            errors.append(f"{d}: {exc.strerror or exc}")
        stack += sorted(subs, reverse=True)
        if len(folders) % 200 == 0:
            progress(len(files))
    return files, folders


# ---- 2. identical files (byte by byte) -------------------------------------------------------------------------------

def _ends(path: str, size: int) -> bytes:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        if size <= SMALL:
            h.update(f.read())
        else:
            h.update(f.read(65536))
            f.seek(-65536, 2)
            h.update(f.read(65536))
    return h.digest()


def same_bytes(a: str, b: str) -> bool:
    with open(a, "rb") as fa, open(b, "rb") as fb:
        while True:
            x, y = fa.read(1 << 20), fb.read(1 << 20)
            if x != y:
                return False
            if not x:
                return True


def identical(files: list[dict], errors: list[str], pool: ThreadPoolExecutor, known: dict | None = None, learnt=lambda rows: None, progress=lambda n, of: None) -> list[list[int]]:
    """Groups of indexes whose whole content is equal. Size first, then both ends, then EVERY byte, compared one to one.
    `known` is {i: (ends, class)} from other days: files of one class were compared byte by byte and have not changed since."""
    known = known if known is not None else {}
    by_size = defaultdict(list)
    for i, f in enumerate(files):
        if f["s"] and not f["cloud"]:
            by_size[f["s"]].append(i)
    todo = sorted((s, g) for s, g in by_size.items() if len(g) > 1)
    total, done, out = sum(len(g) for _, g in todo), 0, []

    def read(i):
        """A small file is opened only once: its content stays in memory until its group is decided."""
        try:
            if files[i]["s"] > SMALL:
                return i, _ends(files[i]["p"], files[i]["s"]), None
            with open(files[i]["p"], "rb") as f:
                b = f.read()
            return i, hashlib.sha256(b).digest(), b
        except OSError as exc:
            errors.append(f"{files[i]['p']}: {exc.strerror or exc}")
            return i, None, None

    def batch(groups):
        ends, held, rows = {}, {}, {}
        for i, h, b in pool.map(read, [i for _, g in groups for i in g if i not in known]):
            if h:
                ends[i], rows[i] = h, None
                if b is not None:
                    held[i] = b
        by_key = defaultdict(list)
        for s, g in groups:
            for i in g:
                h = ends.get(i) or (known[i][0] if i in known else None)
                if h:
                    by_key[s, h].append(i)

        def equal(i, j):
            if i in held and j in held:
                return held[i] == held[j]
            return same_bytes(files[i]["p"], files[j]["p"])

        def confirm(g):
            sets: list[list[int]] = []
            classes: dict[int, list[int]] = {}
            for i in g:
                c = known[i][1] if i in known else None
                if c and c in classes:
                    classes[c].append(i)
                    continue
                for s in sets:
                    try:
                        if equal(s[0], i):
                            s.append(i)
                            break
                    except OSError as exc:
                        errors.append(f"{files[i]['p']}: {exc.strerror or exc}")
                        break
                else:
                    sets.append([i])
                if c:
                    classes[c] = next((s for s in sets if i in s), [i])
            return [s for s in sets if len(s) > 1]
        for sets in pool.map(confirm, [g for g in by_key.values() if len(g) > 1]):
            for s in sets:
                out.append(s)
                c = next((known[i][1] for i in s if i in known and known[i][1]), None) or random.getrandbits(62) + 1
                for i in s:
                    if i in rows or known[i][1] != c:
                        rows[i] = c
        learnt([(i, ends.get(i) or known[i][0], c) for i, c in rows.items()])
    part, weight = [], 0
    for s, g in todo:
        part.append((s, g))
        done += len(g)
        weight += sum(min(s, SMALL) + 2000 for i in g if i not in known)
        if weight > 96 << 20 or done == total:
            batch(part)
            part, weight = [], 0
            progress(done, total)
    return sorted(out, key=lambda g: (by_size[files[g[0]]["s"]][0], g[0]))      # always in the same order


# ---- 3. pictures: a small fingerprint of what they SHOW --------------------------------------------------------------

def _flat(im: Image.Image) -> Image.Image:
    if im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, "white")
        bg.paste(im, mask=im.getchannel("A"))
        return bg
    return im.convert("RGB")


def open_small(path: str, side: int, info: dict | None = None, full: bool = False) -> tuple[Image.Image, tuple[int, int], str | None]:
    """(upright picture of at least `side`, real size, capture date). JPEGs are decoded already reduced: much faster.
    `info` gets the camera and whether the file carries the place where it was taken (only yes/no, never the place)."""
    with Image.open(path) as im:
        exif = im.getexif()
        when = exif.get_ifd(0x8769).get(0x9003) or exif.get(0x0132)
        if info is not None:
            make, model = (str(exif.get(t) or "").strip(" \0") for t in (0x010F, 0x0110))
            info["cam"] = (model if model.lower().startswith(make.lower()) else f"{make} {model}").strip()[:60]
            info["gps"] = bool(exif.get_ifd(0x8825).get(2))
            info["real"] = {"JPEG": ".jpg", "MPO": ".jpg", "PNG": ".png", "GIF": ".gif", "WEBP": ".webp"}.get(im.format, "?")
        w, h = im.size
        if exif.get(0x0112) in (5, 6, 7, 8):
            w, h = h, w
        if im.format == "JPEG" and not full:
            im.draft("RGB", (side, side))
        im.load()
        up = ImageOps.exif_transpose(im)
        return _flat(up), (w, h), str(when) if when else None


def bits(gray: np.ndarray) -> np.ndarray:
    """256 bits: is each cell clearly brighter than the one on its right? (tiny differences count as «no»: compression noise)."""
    a = np.asarray(Image.fromarray(gray).resize((17, 16), Image.Resampling.BOX), dtype=np.int16)
    return np.packbits((a[:, 1:] - a[:, :-1] > 2).ravel()).view(np.uint64)


def features(path: str) -> dict:
    info: dict = {}
    im, (w, h), when = open_small(path, 512, info)
    small = im.resize((G, G), Image.Resampling.BOX)
    gray = np.asarray(small.convert("L"))
    k = 512 / max(im.size)
    fine = np.asarray(im.convert("L").resize((max(8, int(im.width * k)), max(8, int(im.height * k))), Image.Resampling.BOX), dtype=np.int16)
    edge = 4 * fine[1:-1, 1:-1] - fine[:-2, 1:-1] - fine[2:, 1:-1] - fine[1:-1, :-2] - fine[1:-1, 2:]
    return {"w": w, "h": h, "when": when, **info, "sharp": round(float(edge.std()), 1), "light": round(float(gray.mean())), "gray": gray, "rgb": np.asarray(small.resize((4, 4), Image.Resampling.BOX)), "bits": bits(gray)}


def detail(a: str, b: str) -> int:
    """Biggest local difference (0-255) between two pictures seen four times finer: a changed clock or one more line of text
    shows up here, saving the photo again at another size or quality does not."""
    (x, size, _), (y, _, _) = open_small(a, 600, full=True), open_small(b, 600, full=True)      # whole: a JPG read reduced and a PNG differ a little
    k = 480 / max(size)
    to = (max(2, round(size[0] * k / 2) * 2), max(2, round(size[1] * k / 2) * 2))
    p, q = (np.asarray(im.convert("L").resize(to, Image.Resampling.BOX), dtype=np.int16) for im in (x, y))
    d = p - q
    return int(np.abs(d[::2, ::2] + d[1::2, ::2] + d[::2, 1::2] + d[1::2, 1::2]).max() // 4)


def moment(f: dict) -> float | None:
    """When it was taken: EXIF, or the date in the file name (cameras, WhatsApp, screenshots)."""
    if f.get("when"):
        try:
            return datetime.strptime(f["when"][:19], "%Y:%m:%d %H:%M:%S").timestamp()
        except (ValueError, OSError):
            pass
    m = NAME_DATE.search(f["n"])
    if m:
        try:
            return datetime(*map(int, m.groups())).timestamp()
        except (ValueError, OSError):
            pass
    return None


def day(f: dict) -> float | None:
    """Only the day, from names such as IMG-20240802-WA0001 (never used to decide what is a burst)."""
    m = re.search(r"(?<!\d)(20[0-3]\d|19[89]\d)[-_.]?([01]\d)[-_.]?([0-3]\d)(?!\d)", f["n"])
    try:
        return datetime(*map(int, m.groups()), 12).timestamp() if m and f["k"] in ("imagen", "vídeo") else None
    except (ValueError, OSError):
        return None


# Limits measured on 150 real pictures saved again (`pruebas.py --medir`). At the SAME size, saving again hardly moves anything (detail
# <= 6, p99 <= 2) while another clock on a screenshot gives 30: that is how they are told apart. At another size the edges move more
# (detail <= 79, p99 <= 20), and two different screenshots of one phone never have different sizes.
SAME_P99, SAME_MEAN, SAME_RGB, SAME_BITS, SAME_DETAIL = (8, 20), (1.5, 3.5), (6, 9), 40, (14, 95)         # (same size, other size)
BURST_S = 20


def compare(i: int, others: np.ndarray, A: dict) -> tuple[np.ndarray, np.ndarray]:
    """For picture i against `others`: (mask «same picture», mask «looks alike»)."""
    diff = np.abs(A["gray"][others].astype(np.int16) - A["gray"][i].astype(np.int16)).reshape(len(others), G, G)
    flat = diff.reshape(len(others), -1)
    mean = flat.mean(1)
    p99 = np.partition(flat, int(G * G * .99), axis=1)[:, int(G * G * .99)]
    rgb = np.abs(A["rgb"][others].astype(np.int16) - A["rgb"][i].astype(np.int16)).reshape(len(others), -1).max(1)
    shape = np.abs(A["ratio"][others] / A["ratio"][i] - 1) < 0.02
    other = ((A["w"][others] != A["w"][i]) | (A["h"][others] != A["h"][i])).astype(int)
    same = shape & (p99 <= np.array(SAME_P99)[other]) & (mean <= np.array(SAME_MEAN)[other]) & (rgb <= np.array(SAME_RGB)[other])
    cap = A["cap"][others] | A["cap"][i]
    # two photos: alike if very close, or fairly close and taken within seconds (a burst)
    near = np.abs(A["t"][others] - A["t"][i]) <= BURST_S                    # NaN (no date) compares false
    photo = ~cap & shape & (((mean <= 7) & (rgb <= 24)) | (near & (mean <= 18)))
    # screenshots: two different chats look very much alike, so nearly every cell must match (the clock bar is ignored)
    body = diff[:, 4:, :].reshape(len(others), -1)
    shots = A["cap"][others] & A["cap"][i] & shape & ((body > 10).mean(1) <= 0.012)
    return same, same | photo | shots


def blocks(gray: np.ndarray) -> np.ndarray:
    """Sums of the 64 squares of 8x8 cells: a rough copy, 32 times smaller."""
    g = gray.reshape(-1, 8, 8, 8, 8)
    return g.sum((2, 4), dtype=np.int16).reshape(-1, 64)


def possible(i: int, rest: np.ndarray, A: dict, only_same: bool) -> np.ndarray:
    """Takes out of `rest` those that `compare` would surely refuse, looking only at the rough copy: the squares never differ more than
    the cells inside them, so nothing that would match is lost."""
    d = np.abs(A["blocks"][rest] - A["blocks"][i])
    least = d.sum(1, dtype=np.int32) / 4096                              # the real average difference is this or more
    ok = least <= max(SAME_MEAN)
    if not only_same:
        if A["cap"][i]:                                                  # a square that differs more than 640 needs cells above 10
            over = np.maximum(d[:, 8:].astype(np.int32) - 640, 0).sum(1)
            ok |= A["cap"][rest] & (over <= 245 * 47)
        else:
            ok |= ~A["cap"][rest] & ((least <= 7) | ((least <= 18) & (np.abs(A["t"][rest] - A["t"][i]) <= BURST_S)))
    return rest[ok]


class Shelf:
    """Pictures in order of shape and brightness, so that the ones that could match lie together: two pictures whose average
    brightness differs more than the limit can never pass the comparison, and need not be looked at."""
    STEP = .0203                                                             # wider than the 2 % of difference allowed in the shape

    def __init__(self, ids: np.ndarray, value: np.ndarray, A: dict):
        shape = np.floor(np.log(A["ratio"][ids]) / self.STEP)
        key = shape * 1000 + value[ids]
        o = np.argsort(key, kind="stable")
        self.ids, self.key = ids[o], key[o]
        self.words = [A["bits"][self.ids, k].copy() for k in range(A["bits"].shape[1])]

    def near(self, i: int, value: float, width: float, limit: int, A: dict) -> np.ndarray:
        s, out = np.floor(np.log(A["ratio"][i]) / self.STEP), []
        for k in (s - 1, s, s + 1):
            a, b = np.searchsorted(self.key, (k * 1000 + value - width, k * 1000 + value + width))
            for a in range(a, b, 1 << 15):                                   # in pieces that fit in the processor's cache
                z = min(b, a + (1 << 15))
                ham = np.zeros(z - a, np.uint16)
                for w, x in zip(self.words, A["bits"][i]):
                    ham += np.bitwise_count(w[a:z] ^ x)
                hit = np.flatnonzero(ham <= limit)
                if len(hit):
                    out.append(self.ids[a + hit])
        return np.concatenate(out) if out else np.zeros(0, int)


def group_pictures(idx: list[int], A: dict, confirm=lambda i, js: [True] * len(js), progress=lambda n: None, only_first: bool = False) -> tuple[list[list[int]], list[list[int]]]:
    """(same picture in different files, look-alikes), as positions in A. Each member is compared with the group's first
    (the biggest one), so a chain of small changes never joins two pictures that have nothing to do with each other."""
    n = len(idx)
    order = np.argsort(-A["px"], kind="stable")
    everyone, cap = np.arange(n), A["cap"]
    if "blocks" not in A:
        A = {**A, "blocks": np.concatenate([blocks(A["gray"][k:k + 1000]) for k in range(0, n, 1000)]) if n else np.zeros((0, 64), np.int16)}
    mean = A["mean"] if "mean" in A else np.array([A["gray"][i].mean() for i in range(n)])
    body = A["body"] if "body" in A else np.array([A["gray"][i][4:].mean() for i in range(n)])
    e = .01                                                                   # the averages are rounded
    whole, photos = Shelf(everyone, mean, A), Shelf(everyone[~cap], mean, A)
    shots, shots_mean = Shelf(everyone[cap], body, A), Shelf(everyone[cap], mean, A)
    dated = everyone[~cap & ~np.isnan(A["t"])]
    dated = dated[np.argsort(A["t"][dated], kind="stable")]
    times = A["t"][dated]
    top = max(SAME_MEAN) + e

    def candidates(i, only_same):
        if only_same:
            return whole.near(i, mean[i], top, SAME_BITS, A)
        if cap[i]:                                                            # 1.2 % of the cells may be anything, the rest differ 10 at most
            return np.concatenate([shots.near(i, body[i], 12.95, 24, A), photos.near(i, mean[i], top, 24, A)])
        a, b = np.searchsorted(times, (A["t"][i] - BURST_S, A["t"][i] + BURST_S), "left") if A["t"][i] == A["t"][i] else (0, 0)
        near = dated[a:min(len(dated), b + 1)] if b > a else dated[:0]
        near = near[np.bitwise_count(A["bits"][near] ^ A["bits"][i]).sum(1) <= 80]
        return np.concatenate([photos.near(i, mean[i], 7 + e, 80, A), shots_mean.near(i, mean[i], top, 24, A), near])
    out = []
    for only_same in (True, False):
        free = np.ones(n, bool)
        if not only_same:
            for g in out[0]:
                free[g[1:]] = False
        groups = []
        for step, i in enumerate(order):
            if step % 500 == 0:
                progress((0 if only_same else n) + step)
            if not free[i]:
                continue
            free[i] = False
            rest = candidates(i, only_same)
            rest = rest[free[rest]]
            if len(rest):
                rest = np.unique(possible(i, rest, A, only_same))
            if not len(rest):
                continue
            same, alike = compare(i, rest, A)
            hit = rest[same if only_same else alike]
            if only_same and len(hit):
                hit = hit[np.array(confirm(int(i), [int(j) for j in hit]), bool)]
            if len(hit):
                free[hit] = False
                groups.append([int(i), *map(int, hit)])
        out.append(groups)
        if only_first:
            return groups, []
    return out[0], out[1]


# ---- 4. which one to keep (a suggestion, never an order) -------------------------------------------------------------

def best(group: list[int], files: list[dict], burst: bool = False) -> tuple[int, str]:
    """(the one to keep, why). In a burst all have the same size: the sharpest wins, unless it came out dark or burnt."""
    if burst:
        fine = [i for i in group if 20 <= (files[i].get("light") or 0) <= 238] or group
        top = max(files[i].get("sharp") or 0 for i in fine)
        clear = [i for i in fine if (files[i].get("sharp") or 0) >= top * .95]
        if len(clear) < len(group):
            return best(clear, files)[0], "es la más nítida" if len(clear) == 1 else "es de las más nítidas"
    def score(i):
        f = files[i]
        stem = os.path.splitext(f["n"])[0]
        return (f.get("w", 0) * f.get("h", 0), bool(f.get("when")), f["s"], not POOR_DIR.search(os.sep.join(f["d"].split(os.sep)[-3:])), not COPY_NAME.search(stem), -f["m"], -len(f["p"]))
    win = max(group, key=score)
    a, rest = score(win), [score(i) for i in group if i != win]
    for pos, why in enumerate(("tiene más resolución", "conserva la fecha de la foto", "pesa más: menos comprimida", "está en la carpeta original",
                               "su nombre no parece el de una copia", "es la más antigua", "tiene la ruta más corta")):
        if any(a[:pos] == r[:pos] and a[pos] > r[pos] for r in rest) or all(a[pos] > r[pos] for r in rest):
            return win, why
    return win, "son iguales: da lo mismo cuál"


# ---- 5. videos: same length and size of picture, different file -------------------------------------------------------

def video_info(path: str) -> tuple[float, int, int] | None:
    """(seconds, width, height) from an MP4/MOV header, reading only the boxes (no decoding, nothing to install)."""
    def boxes(f, start, end):
        pos = start
        while pos + 8 <= end:
            f.seek(pos)
            size, name = struct.unpack(">I4s", f.read(8))
            head = 8
            if size == 1:
                size, head = struct.unpack(">Q", f.read(8))[0], 16
            size = size or end - pos
            if size < head:
                return
            yield name, pos + head, min(pos + size, end)
            pos += size
    try:
        with open(path, "rb") as f:
            for name, a, b in boxes(f, 0, os.path.getsize(path)):
                if name != b"moov":
                    continue
                secs, best = 0.0, (0, 0)
                for n, x, y in boxes(f, a, b):
                    if n == b"mvhd":
                        f.seek(x)
                        d = f.read(32)
                        scale, dur = struct.unpack(">IQ", d[20:32]) if d[0] else struct.unpack(">II", d[12:20])
                        secs = dur / scale if scale else 0.0
                    elif n == b"trak":
                        for m, p, q in boxes(f, x, y):
                            if m == b"tkhd":
                                f.seek(q - 8)
                                w, h = (v >> 16 for v in struct.unpack(">II", f.read(8)))
                                best = max(best, (w, h), key=lambda v: v[0] * v[1])
                return round(secs, 2), *best
    except (OSError, struct.error):
        pass
    return None


def similar_videos(files: list[dict], twins: dict[int, int], pool: ThreadPoolExecutor, still=None, info=None, known: dict | None = None, learnt=lambda rows: None, progress=lambda n, of: None) -> list[list[int]]:
    """Videos that last the same (to 0.08 s) AND show the same still, the one Windows draws. Without a still there is no way to be
    sure, so they are left out: many clips last exactly 15 or 30 seconds. `known`: {i: (seconds, width, height, still, shape)} from other days."""
    known = known if known is not None else {}
    vids = [i for i, f in enumerate(files) if f["k"] == "vídeo" and not f["cloud"] and i not in twins]
    new = [i for i in vids if i not in known]
    for i, v in zip(new, pool.map(lambda i: video_info(files[i]["p"]) or (info(files[i]["p"]) if info else None), new)):
        known[i] = (*(v or (0, 0, 0)), None, 0)
    learnt([(i, *known[i]) for i in new])
    for i in vids:
        if known[i][0]:
            files[i].update(secs=known[i][0], w=known[i][1], h=known[i][2])
    vids = sorted((i for i in vids if files[i].get("secs", 0) >= 2), key=lambda i: files[i]["secs"])
    near = lambda i, j: abs(files[i]["secs"] - files[j]["secs"]) <= 0.08                     # noqa: E731
    cands = [i for n, i in enumerate(vids) if (n and near(i, vids[n - 1])) or (n + 1 < len(vids) and near(i, vids[n + 1]))]
    look = {}
    for n, i in enumerate(cands):
        s, w, h, img, shape = known[i]
        if img is None:
            im = still(files[i]["p"], 256) if still else None
            img = b""
            if im is not None and min(im.size) > 8:
                img, shape = np.asarray(im.convert("L").resize((32, 32), Image.Resampling.BOX)).tobytes(), im.width / im.height
            known[i] = (s, w, h, img, shape)
            if img:                                                                          # a still that failed is asked for again next time
                learnt([(i, *known[i])])
            progress(n, len(cands))
        if img:
            g = np.frombuffer(img, np.uint8).reshape(32, 32).astype(np.int16)
            if g.std() > 4:                                                                  # an all-black first frame says nothing
                look[i] = (g, shape)
    out, used = [], set()
    line = [i for i in cands if i in look]
    at = {i: n for n, i in enumerate(line)}
    for i in sorted(look, key=lambda i: -files[i]["w"] * files[i]["h"]):
        if i in used:
            continue
        a = b = at[i]
        while a and near(i, line[a - 1]):
            a -= 1
        while b + 1 < len(line) and near(i, line[b + 1]):
            b += 1
        g = [i] + [j for j in line[a:b + 1] if j != i and j not in used and abs(look[j][1] / look[i][1] - 1) < .04
                   and np.abs(look[i][0] - look[j][0]).mean() <= 8]
        if len(g) > 1:
            used.update(g)
            out.append(g)
    return out


# ---- 6. odd things worth a look --------------------------------------------------------------------------------------

MAGIC = [(b"\xff\xd8\xff", {".jpg", ".jpeg", ".jfif"}), (b"\x89PNG\r\n\x1a\n", {".png"}), (b"GIF8", {".gif"}), (b"%PDF", {".pdf"}),
         (b"Rar!", {".rar"}), (b"7z\xbc\xaf", {".7z"}), (b"PK\x03\x04", {".zip", ".docx", ".xlsx", ".pptx", ".apk", ".odt", ".ods", ".epub", ".jar", ".aab"}),
         (b"MZ", {".exe", ".dll", ".msi", ".scr", ".sys"})]
KNOWN = set().union(*(e for _, e in MAGIC)) | {".webp", ".bmp", ".mp4", ".mov"}
TEMP = re.compile(r"\.(tmp|temp|bak|old|crdownload|part|partial|download|log|dmp|chk)$|^~\$|^thumbs\.db$|^desktop\.ini$|^\.ds_store$|^\.thumb|\.thumbdata", re.I)


def wrong_extension(path: str, ext: str) -> str | None:
    """The real type when the name says another one (a JPG called .png, a program called .pdf)."""
    if ext not in KNOWN:
        return None
    with open(path, "rb") as f:
        head = f.read(16)
    real = next((e for m, e in MAGIC if head.startswith(m)), None)
    if real is None and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        real = {".webp"}
    return None if real is None or ext in real else min(real, key=lambda e: (e not in (".jpg", ".zip", ".exe"), e))


def repeated_folders(files: list[dict], groups: list[list[int]]) -> list[dict]:
    """Pairs of folders that share files: «these 180 of A are also in B». Only what is directly inside each one."""
    total, pair = defaultdict(int), defaultdict(lambda: [0, 0])
    for f in files:
        total[f["d"]] += 1
    for g in groups:
        dirs: dict[str, int] = {}
        for i in g:
            dirs.setdefault(files[i]["d"], files[i]["s"])
        ds = sorted(dirs)[:40]
        for a in range(len(ds)):
            for b in range(a + 1, len(ds)):
                pair[ds[a], ds[b]][0] += 1
                pair[ds[a], ds[b]][1] += min(dirs[ds[a]], dirs[ds[b]])
    out = [{"a": a, "b": b, "n": n, "s": s, "pa": round(n * 100 / total[a]), "pb": round(n * 100 / total[b])} for (a, b), (n, s) in pair.items()]
    return sorted(out, key=lambda x: (-max(x["pa"], x["pb"]) if x["n"] >= 3 else 0, -x["n"]))[:3000]
