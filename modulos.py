"""Every node_modules below some folders: how much it takes, when its project was last touched and whether it can be installed again.
READ ONLY. Goes into folders the main analysis skips, and never inside a node_modules except to measure it."""
from __future__ import annotations

import os
import re
import stat
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock, Thread

NEVER = {"$recycle.bin", "system volume information", ".git"}
LOCKS = (("package-lock.json", "npm ci"), ("npm-shrinkwrap.json", "npm ci"), ("yarn.lock", "yarn install"), ("pnpm-lock.yaml", "pnpm install"), ("bun.lock", "bun install"), ("bun.lockb", "bun install"))
INSIDE = re.compile(r"\\(?:site-packages|\.venv|venv|resources\\app(?:\.asar\.unpacked)?|\.vscode\\extensions|program files[^\\]*)\\", re.I)      # part of another program


def _long(p: str) -> str:
    """Their inner paths are often longer than 260 letters."""
    return "\\\\?\\" + p if os.name == "nt" and not p.startswith("\\\\") else p


def _link(e) -> bool:
    return e.is_symlink() or bool(getattr(e.stat(follow_symlinks=False), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def find(roots: list[Path], progress=lambda folders, found: None) -> tuple[list[str], dict[str, float], int]:
    """(their paths, {folder: date of its newest file, subfolders included}, how many folders could not be read)."""
    out, newest, order, denied, seen = [], {}, [], 0, set()
    stack = [str(r) for r in roots]
    while stack:
        d = stack.pop()
        if os.path.normcase(d) in seen:
            continue
        seen.add(os.path.normcase(d))
        order.append(d)
        t = 0.0
        try:
            with os.scandir(_long(d)) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            low = e.name.lower()
                            if low in NEVER or _link(e):
                                continue
                            p = os.path.join(d, e.name)
                            out.append(p) if low == "node_modules" else stack.append(p)
                        else:
                            t = max(t, e.stat(follow_symlinks=False).st_mtime)
                    except OSError:
                        continue
        except OSError:
            denied += 1
        newest[d] = t
        if len(order) % 500 == 0:
            progress(len(order), len(out))
    for d in sorted(order, key=len, reverse=True):
        up = os.path.dirname(d)
        if up in newest:
            newest[up] = max(newest[up], newest[d])
    return out, newest, denied


def measure(path: str, halt=lambda: False) -> tuple[int, int]:
    size = n = 0
    stack = [_long(path)]
    while stack and not halt():
        try:
            with os.scandir(stack.pop()) as it:
                for e in it:
                    try:
                        if _link(e):
                            continue
                        if e.is_dir(follow_symlinks=False):
                            stack.append(e.path)
                        else:
                            size += e.stat(follow_symlinks=False).st_size
                            n += 1
                    except OSError:
                        continue
        except OSError:
            continue
    return size, n


def describe(path: str, roots: list[str]) -> dict:
    """Can it be installed again? Only with package.json; exactly the same, only with the list of versions next to it (or in the main
    folder of a project with several packages)."""
    home = os.path.dirname(path)
    has = lambda d, n: os.path.isfile(_long(os.path.join(d, n)))                 # noqa: E731
    if INSIDE.search(path + "\\"):
        return {"estado": "programa", "orden": "", "donde": home}
    if not has(home, "package.json"):
        return {"estado": "sin", "orden": "", "donde": home}
    d = home
    while True:
        for n, order in LOCKS:
            if has(d, n):
                return {"estado": "igual", "orden": order, "donde": d}
        up = os.path.dirname(d)
        if up == d or os.path.normcase(d) in roots:
            return {"estado": "versiones", "orden": "npm install", "donde": home}
        d = up


def rows(roots: list[Path], progress=lambda text: None, halt=lambda: False) -> tuple[list[dict], int]:
    paths, newest, denied = find(roots, lambda a, b: progress(f"Buscando: {a} carpetas miradas, {b} encontrados"))
    low, out = [os.path.normcase(str(r)) for r in roots], []
    with ThreadPoolExecutor(min(8, os.cpu_count() or 4)) as pool:
        for k, (p, (size, n)) in enumerate(zip(paths, pool.map(lambda p: measure(p, halt), paths))):
            out.append({"ruta": p, "bytes": size, "n": n, "uso": int(newest.get(os.path.dirname(p), 0)), "pnpm": os.path.isdir(_long(os.path.join(p, ".pnpm"))), **describe(p, low)})
            progress(f"Midiendo: {k + 1} de {len(paths)}")
    return sorted(out, key=lambda x: -x["bytes"]), denied


class Job:
    """A search in the background, when the person asks for it in the viewer. `work(say, halt)` gives (rows, folders not read)."""
    def __init__(self, work, first: str = "Buscando…"):
        self.work, self.first, self.lock = work, first, Lock()
        self.running = self.halt = self.ready = False
        self.text, self.error, self.rows, self.denied = "", "", [], 0

    def status(self) -> dict:
        with self.lock:
            return {"corriendo": self.running, "listo": self.ready, "texto": self.text, "error": self.error, "sinLeer": self.denied,
                    "lista": [{**x, "esta": os.path.isdir(_long(x["ruta"]))} for x in self.rows] if self.ready else []}

    def start(self) -> None:
        with self.lock:
            if self.running:
                return
            self.running, self.halt, self.ready, self.text, self.error = True, False, False, self.first, ""
        Thread(target=self._work, daemon=True).start()

    def _work(self):
        def say(t):
            self.text = t
        try:
            found, denied = self.work(say, lambda: self.halt)
            with self.lock:
                self.rows, self.denied, self.ready = found, denied, not self.halt
        except Exception as e:                                                   # noqa: BLE001
            self.error = str(e)[:200]
        self.running = False

    def stop(self):
        self.halt = True


WORDS = {"igual": "se instala igual", "versiones": "se instala, quizá con otras versiones", "sin": "OJO: sin package.json al lado", "programa": "NO TOCAR: es de otro programa"}


def csv(found: list[dict]) -> str:
    import time
    cell = lambda v: '"' + (("'" + str(v)) if re.match(r"[=+\-@\t]", str(v)) else str(v)).replace('"', '""') + '"'      # noqa: E731
    out = ["carpeta;MB;ficheros;proyecto usado por última vez;se puede reinstalar;orden;dónde"]
    for x in found:
        out.append(";".join(cell(v) for v in (x["ruta"], str(round(x["bytes"] / 2 ** 20, 1)).replace(".", ","), x["n"], time.strftime("%d/%m/%Y", time.localtime(x["uso"])) if x["uso"] else "", WORDS[x["estado"]], x["orden"], x["donde"])))
    return "\ufeff" + "\r\n".join(out)
