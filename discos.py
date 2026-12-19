"""Two memories kept in indice/: what a disk had, to compare without plugging it in, and the fingerprint of every file, to notice one
that has gone bad. Neither writes in the person's folders."""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from pathlib import Path
from threading import Lock, Thread

import numpy as np

import analisis as an
from memoria import _load, _save, plain


# ---- disks -------------------------------------------------------------------------------------------------------------

def _file(index: Path, name: str) -> Path:
    return index / "discos" / (re.sub(r"[^a-z0-9]+", "-", plain(name)).strip("-") + ".npz")


def _ends(files, ids, pool):
    def one(i):
        try:
            return i, an._ends(files[i]["p"], files[i]["s"])
        except OSError:
            return i, None
    return {i: h for i, h in pool.map(one, ids) if h}


def remember(index: Path, name: str, roots: list[Path], files: list[dict], looks: dict[int, dict], pool) -> int:
    """Names, sizes and fingerprints; no picture is kept. Screenshots are only remembered as files."""
    ends = _ends(files, [i for i, f in enumerate(files) if f["s"] and not f["cloud"]], pool)
    ids = list(ends)
    pics = [n for n, i in enumerate(ids) if i in looks and not an.CAPTURE.search(files[i]["p"])]
    L = [looks[ids[n]] for n in pics]
    meta = {"nombre": name, "fecha": time.strftime("%d/%m/%Y %H:%M"), "raices": [[str(r), os.stat(r).st_dev] for r in roots], "bytes": sum(files[i]["s"] for i in ids),
            "f": [[files[i]["p"], files[i]["s"]] for i in ids], "wh": [[x["w"], x["h"]] for x in L]}
    p = _file(index, name)
    if p.name == ".npz":
        raise ValueError("el nombre del disco necesita alguna letra o número")
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name("nuevo.npz")
    np.savez_compressed(tmp, meta=np.array(json.dumps(meta)), ends=np.frombuffer(b"".join(ends.values()), np.uint8).reshape(-1, 32), pics=np.array(pics, int),
                        gray=np.stack([x["gray"] for x in L]) if L else np.zeros((0, an.G, an.G), np.uint8), rgb=np.stack([x["rgb"] for x in L]) if L else np.zeros((0, 4, 4, 3), np.uint8),
                        bits=np.stack([x["bits"] for x in L]) if L else np.zeros((0, 4), np.uint64))
    os.replace(tmp, p)
    return len(ids)


def known(index: Path) -> list[dict]:
    out = []
    for p in sorted((index / "discos").glob("*.npz")):
        try:
            with np.load(p, allow_pickle=False) as z:
                m = json.loads(str(z["meta"]))
                if m["f"]:
                    out.append({**m, "z": {k: z[k] for k in ("ends", "pics", "gray", "rgb", "bits")}})
        except (OSError, ValueError, KeyError):
            continue
    return out


def forget(index: Path, name: str) -> bool:
    """Empties what was remembered."""
    p = _file(index, name)
    if not p.exists() or p.name == ".npz":
        return False
    tmp = p.with_name("nuevo.npz")
    np.savez(tmp, meta=np.array(json.dumps({"nombre": name, "f": []})))
    os.replace(tmp, p)
    return True


def _here(disk: dict, roots: list[Path]) -> bool:
    """The very folder that is being analysed: it would match itself."""
    for r, dev in disk["raices"]:
        for x in roots:
            try:
                if os.stat(x).st_dev == dev and (x.is_relative_to(r) or Path(r).is_relative_to(x)):
                    return True
            except OSError:
                pass
    return False


def match(index: Path, roots: list[Path], files: list[dict], looks: dict[int, dict], pool) -> list[dict]:
    """For each remembered disk: which of these files it already has. [number, 0 same file | 1 same picture, path there]."""
    out, ends = [], {}
    for d in known(index):
        if _here(d, roots):
            continue
        by = {}
        for (p, s), h in zip(d["f"], d["z"]["ends"]):
            by.setdefault((s, h.tobytes()), p)
        sizes = {s for _, s in d["f"]}
        ends.update(_ends(files, [i for i, f in enumerate(files) if f["s"] in sizes and f["s"] and not f["cloud"] and i not in ends], pool))
        hits = {i: [i, 0, by[files[i]["s"], h]] for i, h in ends.items() if (files[i]["s"], h) in by}
        mine = [i for i in looks if i not in hits and not an.CAPTURE.search(files[i]["p"])]
        n = len(d["wh"])
        if mine and n:
            z, w = d["z"], np.array(d["wh"])
            light = z["gray"].reshape(n, -1).mean(1)
            order = np.argsort(light)
            light, words = light[order], z["bits"][order]
            for i in mine:
                x = looks[i]
                a, b = np.searchsorted(light, (x["mean"] - 3.51, x["mean"] + 3.51))          # another brightness = another picture
                near = np.sort(order[a:b][np.bitwise_count(words[a:b] ^ x["bits"]).sum(1) <= an.SAME_BITS])
                if not len(near):
                    continue
                cat = lambda a, b: np.concatenate([np.asarray(a)[None], b[near]])            # noqa: E731
                ww, hh = cat(x["w"], w[:, 0]), cat(x["h"], w[:, 1])
                A = {"gray": cat(x["gray"], z["gray"]), "rgb": cat(x["rgb"], z["rgb"]), "w": ww, "h": hh, "ratio": ww / hh, "cap": np.zeros(len(ww), bool), "t": np.full(len(ww), np.nan)}
                ok = np.flatnonzero(an.compare(0, np.arange(1, len(ww)), A)[0])
                if len(ok):
                    hits[i] = [i, 1, d["f"][z["pics"][near[ok[0]]]][0]]
        out.append({"nombre": d["nombre"], "fecha": d["fecha"], "raices": [r for r, _ in d["raices"]], "n": len(d["f"]), "s": d["bytes"], "hay": sorted(hits.values())})
    return out


# ---- files gone bad ----------------------------------------------------------------------------------------------------

class Health:
    """Reads every file whole. Same name, size and date as last time but other content = something has damaged it."""
    def __init__(self, folder: Path, files: list[tuple[int, str, int, int]]):                # (number, path, bytes, date)
        self.path, self.files, self.lock = folder / "huellas.json", files, Lock()
        self.known: dict[str, list] = _load(self.path, {})                                   # path: [bytes, date, fingerprint, day]
        self.bad: dict[int, list] = {}
        self.running = self.halt = False
        self.had = sum(p in self.known for _, p, _, _ in files)
        self.bytes = sum(f[2] for f in files)
        self.done, self.read, self.new, self.error, self.finished = 0, 0, 0, "", False

    def status(self) -> dict:
        with self.lock:
            return {"total": len(self.files), "bytes": self.bytes, "conocidos": self.had, "corriendo": self.running, "hechos": self.done, "leido": self.read,
                    "nuevos": self.new, "malos": [[i, *x] for i, x in self.bad.items()], "error": self.error, "acabado": self.finished}

    def start(self):
        with self.lock:
            if self.running:
                return
            self.running, self.halt, self.finished, self.done, self.read, self.new, self.error, self.bad = True, False, False, 0, 0, 0, "", {}
        Thread(target=self.work, daemon=True).start()

    def work(self):
        today, good, saved = time.strftime("%d/%m/%Y"), {}, time.time()
        for i, p, size, date in self.files:
            if self.halt:
                break
            h = hashlib.blake2b(digest_size=16)
            try:
                st = os.stat(p)
                with open(p, "rb") as f:
                    while (b := f.read(1 << 20)) and not self.halt:
                        h.update(b)
                        self.read += len(b)
            except OSError:
                continue
            if self.halt:
                break
            size, date, h = st.st_size, int(st.st_mtime), h.hexdigest()
            with self.lock:
                old = self.known.get(p)
                self.done += 1
                if old and old[0] == size and old[1] == date and old[2] != h:
                    self.bad[i] = [old[3], "", old[2], h]                                    # the good fingerprint stays until the person says so
                else:
                    self.new += not old
                    self.had += not old
                    self.known[p] = [size, date, h, today]
                    good.setdefault(h, p)
                if time.time() - saved > 120:
                    self.save()
                    saved = time.time()
        with self.lock:
            for x in self.bad.values():
                x[1] = good.get(x[2], "")                                                    # a healthy copy of the damaged one
            self.save()
            self.finished, self.running = not self.halt, False

    def save(self):
        try:
            _save(self.path, self.known)
        except OSError as e:
            self.error = str(e)

    def stop(self):
        self.halt = True

    def accept(self, i: int):
        """The person says the change was theirs."""
        with self.lock:
            x, p = self.bad.pop(i, None), next((f[1] for f in self.files if f[0] == i), None)
            if x and p:
                self.known[p][2:] = [x[3], time.strftime("%d/%m/%Y")]
                self.save()
