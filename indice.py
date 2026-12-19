"""What was already learnt about each file, so that no analysis starts from zero: kept in indice/ (a small database and a file with the
64x64 grey thumbnails). Saved every few seconds: closing the window in the middle only loses the last moments.
A file counts as the same while its path, size and date do not change."""
from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path

import numpy as np

import analisis as an

GRAY = an.G * an.G
META = ("w", "h", "when", "cam", "gps", "sharp", "light")
TABLES = """CREATE TABLE IF NOT EXISTS fichero(id INTEGER PRIMARY KEY AUTOINCREMENT, ruta TEXT UNIQUE, bytes INT, fecha INT);
CREATE TABLE IF NOT EXISTS contenido(id INTEGER PRIMARY KEY, extremos BLOB, igual INT);
CREATE TABLE IF NOT EXISTS foto(id INTEGER PRIMARY KEY, fila INT, datos TEXT, rgb BLOB, bits BLOB, media REAL, cuerpo REAL, bloques BLOB);
CREATE TABLE IF NOT EXISTS tipo(id INTEGER PRIMARY KEY, real TEXT);
CREATE TABLE IF NOT EXISTS video(id INTEGER PRIMARY KEY, segundos REAL, ancho INT, alto INT, imagen BLOB, forma REAL);
CREATE TABLE IF NOT EXISTS suma(id INTEGER PRIMARY KEY, crc INT);
CREATE TABLE IF NOT EXISTS estado(id INTEGER PRIMARY KEY, motivo TEXT);
CREATE TABLE IF NOT EXISTS par(a INT, b INT, igual INT, PRIMARY KEY(a, b)) WITHOUT ROWID;"""
WIDTH = {"contenido": 3, "foto": 8, "tipo": 2, "video": 6, "suma": 2, "estado": 2, "par": 3}


class Rows:
    """The grey thumbnails of the pictures being compared, read from disk only when needed: with 200,000 they would not fit in memory."""
    def __init__(self, path: Path, rows: np.ndarray):
        self.m, self.rows = np.memmap(path, np.uint8, "r").reshape(-1, an.G, an.G), rows

    def __getitem__(self, k):
        return np.asarray(self.m[self.rows[k]])


class Index:
    def __init__(self, folder: Path, waiting=lambda: None):
        folder.mkdir(exist_ok=True)
        self.folder, self.gray = folder, folder / "grises.bin"
        self.lock = open(folder / "en-uso", "a+b")                        # two analyses at once would write on top of each other
        while not self._mine():
            waiting()
            time.sleep(1)
        fresh = not (folder / "indice.db").exists()
        self.db = sqlite3.connect(folder / "indice.db")
        self.db.executescript("PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;" + TABLES)
        self.gray.touch()
        self.ids: list[int] = []
        if fresh:
            self._from_before(folder / "fotos-2.npz")
        used = {r for r, in self.db.execute("SELECT fila FROM foto")}
        self.end = max(used, default=-1) + 1
        self.free = [r for r in range(self.end) if r not in used]

    def _mine(self) -> bool:
        if os.name != "nt":
            return True
        import msvcrt
        try:
            self.lock.seek(0)
            msvcrt.locking(self.lock.fileno(), msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False

    def close(self):
        self.db.commit()
        self.db.close()
        self.lock.close()                                                # Windows frees the lock too

    def _from_before(self, old: Path):
        """The index of the previous version, so that nobody has to wait again."""
        try:
            with np.load(old, allow_pickle=False) as z:
                meta = json.loads(str(z["meta"]))
                gray, rgb, bits = z["gray"], z["rgb"], z["bits"]
        except (OSError, ValueError, KeyError):
            return
        self.end, self.free = 0, []
        with open(self.gray, "wb") as f:
            f.write(gray.tobytes())
        means, bodies = gray.reshape(len(gray), -1).mean(1), gray[:, 4:].reshape(len(gray), -1).mean(1)
        for n, (k, m) in enumerate(meta):
            p, s, d = k.rsplit("|", 2)
            c = self.db.execute("INSERT OR IGNORE INTO fichero(ruta, bytes, fecha) VALUES(?,?,?)", (p, int(s), int(d)))
            if c.rowcount:
                self.db.execute("INSERT INTO foto VALUES(?,?,?,?,?,?,?,?)", (c.lastrowid, n, json.dumps(m, ensure_ascii=False), rgb[n].tobytes(), bits[n].tobytes(), float(means[n]), float(bodies[n]), an.blocks(gray[n]).tobytes()))
        self.db.commit()
        open(old, "wb").close()                                          # already in the new one: its space is given back

    # ---- which files are known ----
    def attach(self, roots: list[Path], files: list[dict]) -> None:
        """Gives every file its number. Those that changed get a new one; those that are gone from these folders are forgotten."""
        here = {f["p"]: i for i, f in enumerate(files)}
        self.ids, gone, self.lost = [0] * len(files), [], []
        for r in roots:
            a = str(r).rstrip(os.sep) + os.sep
            for n, p, s, d in self.db.execute("SELECT id, ruta, bytes, fecha FROM fichero WHERE ruta >= ? AND ruta < ?", (a, a[:-1] + chr(ord(os.sep) + 1))):
                i = here.get(p)
                if i is not None and files[i]["s"] == s and int(files[i]["m"]) == d:
                    self.ids[i] = n
                elif i is None and os.path.exists(p):                     # not looked at this time (only pictures, a folder left out…): still known
                    continue
                else:
                    gone.append((n,))
                    if i is None:
                        self.lost.append((p, s, *(self.db.execute("SELECT extremos, igual FROM contenido WHERE id=?", (n,)).fetchone() or (None, None))))
        if gone:
            back = []
            for n, in gone:
                back += [r for r, in self.db.execute("SELECT fila FROM foto WHERE id=?", (n,))]
            for t in ("fichero", "contenido", "foto", "tipo", "video", "suma", "estado"):
                self.db.executemany(f"DELETE FROM {t} WHERE id=?", gone)
            self.free += back
        new = [i for i, n in enumerate(self.ids) if not n]
        top = self.db.execute("SELECT seq FROM sqlite_sequence WHERE name='fichero'").fetchone()
        top = (top[0] if top else 0) + 1
        self.db.executemany("INSERT INTO fichero VALUES(?,?,?,?)", ((top + k, files[i]["p"], files[i]["s"], int(files[i]["m"])) for k, i in enumerate(new)))
        for k, i in enumerate(new):
            self.ids[i] = top + k
        self.db.commit()
        self.where = {n: i for i, n in enumerate(self.ids)}

    def load(self, table: str) -> dict[int, tuple]:
        """{position in files: what is known of it}."""
        return {i: r[1:] for r in self.db.execute(f"SELECT * FROM {table}") if (i := self.where.get(r[0])) is not None}

    def save(self, table: str, rows) -> None:
        """rows: (position in files, …)."""
        self.db.executemany(f"REPLACE INTO {table} VALUES({','.join('?' * WIDTH[table])})", [(self.ids[r[0]], *r[1:]) for r in rows])
        self.db.commit()

    # ---- pictures ----
    def keep_pictures(self, batch: list[tuple[int, dict]]) -> list[tuple[int, int]]:
        """Saves their fingerprints; gives back [position, row]."""
        out, rows = [], []
        with open(self.gray, "r+b") as f:
            for i, x in batch:
                r = self.free.pop() if self.free else self.end
                self.end = max(self.end, r + 1)
                f.seek(r * GRAY)
                f.write(x["gray"].tobytes())
                rows.append((i, r, json.dumps([x[m] for m in META], ensure_ascii=False), x["rgb"].tobytes(), x["bits"].tobytes(), float(x["gray"].mean()), float(x["gray"][4:].mean()), an.blocks(x["gray"]).tobytes()))
                out.append((i, r))
        self.save("foto", rows)
        return out

    # ---- pairs already looked at closely ----
    def pairs(self) -> dict[tuple[int, int], int]:
        return {(a, b): v for a, b, v in self.db.execute("SELECT a, b, igual FROM par") if a in self.where and b in self.where}

    def keep_pairs(self, rows) -> None:
        self.db.executemany("REPLACE INTO par VALUES(?,?,?)", rows)
        self.db.commit()


class Looks:
    """{position: fingerprint} without having them all in memory."""
    def __init__(self, shot: dict[int, int], A: dict):
        self.at, self.A = shot, A

    def __contains__(self, i):
        return i in self.at

    def __iter__(self):
        return iter(self.at)

    def __getitem__(self, i):
        k, A = self.at[i], self.A
        return {"gray": A["gray"][k], "rgb": A["rgb"][k], "bits": A["bits"][k], "w": int(A["w"][k]), "h": int(A["h"][k]), "mean": float(A["mean"][k])}
