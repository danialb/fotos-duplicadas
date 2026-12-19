"""How much every folder takes with everything below it, also what the main analysis skips (node_modules, .git…). READ ONLY."""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from modulos import _link, _long, measure


def weigh(root: Path, progress=lambda n: None) -> tuple[dict[str, list], int]:
    """({folder: [bytes below it, files below it, subfolders directly in it]}, folders that could not be read)."""
    out, order, stack, denied = {}, [], [str(root)], 0
    while stack:
        d = stack.pop()
        if d in out:
            continue
        order.append(d)
        size, n, subs = 0, 0, []
        try:
            with os.scandir(_long(d)) as it:
                for e in it:
                    try:
                        if _link(e):
                            continue
                        if e.is_dir(follow_symlinks=False):
                            subs.append(os.path.join(d, e.name))
                        else:
                            size += e.stat(follow_symlinks=False).st_size
                            n += 1
                    except OSError:
                        continue
        except OSError:
            denied += 1
        out[d] = [size, n, subs]
        stack += subs
        if len(order) % 500 == 0:
            progress(len(order))
    for d in reversed(order):                                        # a folder always comes before the ones inside it
        for s in out[d][2]:
            out[d][0] += out[s][0]
            out[d][1] += out[s][1]
    return out, denied


def draw(tree: dict[str, list], root: str, human, levels: int = 3, top: int = 15) -> list[str]:
    total, lines = tree[root][0] or 1, [f"{human(tree[root][0]):>9}  {root}   ({tree[root][1]} ficheros)"]

    def go(d, lead, level):
        subs = sorted((s for s in tree[d][2] if tree[s][0]), key=lambda s: -tree[s][0])
        here = subs[:top]
        rest = subs[top:]
        for k, s in enumerate(here):
            last = k == len(here) - 1 and not rest
            part = tree[s][0] * 100 / total
            lines.append(f"{human(tree[s][0]):>9} {part:5.1f} % ".replace(".", ",") + f"{lead}{'└─ ' if last else '├─ '}{os.path.basename(s)}")
            if level < levels:
                go(s, lead + ("   " if last else "│  "), level + 1)
        if rest:
            b = sum(tree[s][0] for s in rest)
            lines.append(f"{human(b):>9} {b * 100 / total:5.1f} % ".replace(".", ",") + f"{lead}└─ … y {len(rest)} carpetas más")
    go(root, "", 1)
    return lines


def skipped(paths: list[str], say=lambda t: None, halt=lambda: False) -> list[dict]:
    """The folders the analysis did not enter, measured: [{ruta, bytes, n}]."""
    out = []
    with ThreadPoolExecutor(min(8, os.cpu_count() or 4)) as pool:
        for k, (p, (b, n)) in enumerate(zip(paths, pool.map(lambda p: measure(p, halt), paths))):
            out.append({"ruta": p, "bytes": b, "n": n})
            say(f"Midiendo: {k + 1} de {len(paths)}")
    return out
