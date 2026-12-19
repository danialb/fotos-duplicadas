r"""Fotos repetidas: analiza carpetas (solo lectura) y enseña el resultado en una página de este PC.

Uso:  python repetidas.py [carpeta …] [opciones]
  --contra COPIA      qué trae de nuevo la carpeta: COPIA es otra carpeta o un disco recordado
  --recordar NOMBRE   guarda qué hay, para comparar otro día con el disco desenchufado
  --discos            los discos recordados · --olvidar NOMBRE
  --integridad        lee todo entero y avisa si algo se ha estropeado desde la última vez
  --enviar-a          pone «Buscar repetidas» en el menú Enviar a del Explorador (pregunta antes)
  --arbol             solo el árbol de carpetas con lo que ocupa cada una · --niveles N (por defecto 3)
  --node-modules      solo localiza todos los node_modules, con lo que ocupan; no analiza nada más
  --informe           guarda el resultado en una página y un PDF, en informes\
  --solo-fotos        solo fotos y vídeos: mucho más rápido en carpetas con de todo
  --saltar NOMBRE     no entra en las carpetas que se llamen así (se puede repetir)
  --solo-texto · --sin-abrir · --puerto N
Sin carpetas: analiza la carpeta actual. No acepta un disco entero. Nunca borra, mueve ni cambia nada."""
from __future__ import annotations

import io
import json
import os
import secrets
import subprocess
import sys
import time
import webbrowser
from collections import OrderedDict, defaultdict
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

import numpy as np
from PIL import Image

import analisis as an
import arbol
import discos
import documentos
import extras
import indice
import informe
import memoria
import modulos
import pelicula
import repos
import sonido
import ventana

HERE = Path(__file__).resolve().parent
INDEX = HERE / "indice"                        # fingerprints of pictures already seen, so the next run is quick
META = indice.META
AUDIO = {".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".opus": "audio/ogg", ".m4a": "audio/mp4", ".aac": "audio/aac", ".wav": "audio/wav", ".flac": "audio/flac"}
SIDES = {"mini": 360, "medio": 1000, "grande": 2000}
TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".jfif": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".gif": "image/gif",
         ".bmp": "image/bmp", ".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/mp4", ".webm": "video/webm"}


def human(n: float) -> str:
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f} {u}" if u in ("B", "KB") else f"{n:.1f} {u}".replace(".", ",")
        n /= 1024


def say(text: str, end: bool = False) -> None:
    print("\r" + text.ljust(max(78, say.last)), end="\n" if end else "", flush=True)      # covers the whole previous line
    say.last = 0 if end else len(text)


say.last = 0


class Pace:
    """«12.000 de 300.000 · quedan unos 8 min», without printing more than twice a second."""
    def __init__(self, what: str):
        self.what, self.t0, self.last, self.first = what, time.time(), 0.0, None

    def __call__(self, done: int, total: int) -> None:
        now = time.time()
        if now - self.last < .5 and done < total:
            return
        if self.first is None:
            self.first = (done, now)
        d0, t0 = self.first
        self.last, left = now, ""
        if done > d0 and now - self.t0 > 8:
            s = (total - done) * (now - t0) / (done - d0)
            left = f" · queda menos de un minuto" if s < 60 else f" · quedan unos {round(s / 60)} min"
        say(f"{self.what}: {done:,} de {total:,}".replace(",", ".") + left)


# ---- the whole analysis ----------------------------------------------------------------------------------------------

def analyse(roots: list[Path], remember: str = "", skip: set[str] = frozenset(), only: set[str] | None = None) -> dict:
    t0, errors, skipped = time.time(), [], []
    say("Recorriendo carpetas…")
    files, folders = an.walk(roots, {os.path.normcase(str(HERE))}, errors, skip, only, skipped, lambda n: say(f"Recorriendo carpetas: {n:,} ficheros".replace(",", ".")))
    say(f"{len(files)} ficheros en {len(folders)} carpetas ({human(sum(f['s'] for f in files))})", True)
    ix = indice.Index(INDEX, lambda: say("Esperando: hay otro análisis en marcha en otra ventana…"))
    try:
        return _analyse(roots, files, folders, errors, skipped, ix, t0, remember, bool(only))
    except KeyboardInterrupt:
        say("Parado. Lo que ya estaba mirado queda apuntado: la próxima vez sigue desde ahí.", True)
        raise SystemExit(1) from None
    finally:
        ix.close()


def _analyse(roots, files, folders, errors, skipped, ix, t0, remember, partial) -> dict:
    lost = [os.path.normcase(os.path.dirname(p)) for p in skipped] + [os.path.normcase(e.rsplit(": ", 1)[0]) for e in errors]      # not looked inside, or not allowed
    lost = {*lost, *(os.path.dirname(p) for p in lost[len(skipped):])}
    incomplete = [n for n, d in enumerate(folders) if os.path.normcase(d) in lost]
    ix.attach(roots, files)
    pool = ThreadPoolExecutor(min(8, (os.cpu_count() or 4)))
    ident = an.identical(files, errors, pool, ix.load("contenido"), lambda rows: ix.save("contenido", rows), Pace("Buscando ficheros idénticos"))
    say(f"Idénticos: {len(ident)} grupos", True)
    diary = memoria.Diary(INDEX)
    if ix.lost or diary.rows:                                           # what is not where it was the last time, and where an equal one stays
        by_class, by_ends = {}, {}
        for i, (ends, c) in ix.load("contenido").items():
            by_ends.setdefault((files[i]["s"], ends), i)
            if c:
                by_class.setdefault(c, i)
        note, usb = [], {}
        for d in discos.known(INDEX) if ix.lost else []:
            for (_, s), h in zip(d["f"], d["z"]["ends"]):
                usb.setdefault((s, h.tobytes()), []).append(d["nombre"])
        for p, s, ends, c in ix.lost:
            i = by_class.get(c) if c else None
            i = by_ends.get((s, ends)) if i is None and ends else i
            note.append({"r": p, "b": s, "c": files[i]["p"] if i is not None else "", "i": i is not None, "u": sorted(set(usb.get((s, ends), [])))})
        diary.add(note)
        here = {f["p"] for f in files}
        diary.back({x["r"] for x in diary.rows if x["r"] in here})

    twins = {i: g[0] for g in ident for i in g[1:]}                     # of identical files, only the first is looked at
    pics = [i for i, f in enumerate(files) if f["x"] in an.IMG and not f["cloud"] and f["s"] and i not in twins]
    old, broken, rows, kinds = ix.load("foto"), [], {}, []
    for i in pics:
        if i in old:
            rows[i] = old[i][0]
            files[i].update(zip(META, json.loads(old[i][1])))

    def feat(i):
        try:
            return i, an.features(files[i]["p"])
        except Exception as exc:                                        # noqa: BLE001 - any damaged file must not stop the rest
            return i, str(exc)[:120] or "no se puede abrir"
    new, pace = [i for i in pics if i not in rows], Pace("Mirando fotos")
    for at in range(0, len(new), 400):                                  # saved every 400: if the window is closed, it goes on from there
        good = []
        for n, (i, r) in enumerate(pool.map(feat, new[at:at + 400])):
            if isinstance(r, str):
                broken.append((i, r))
            else:
                files[i].update({m: r[m] for m in META})
                good.append((i, r))
                kinds.append((i, r["real"]))
            pace(at + n + 1, len(new))
        rows.update(ix.keep_pictures(good))
    say(f"Fotos miradas: {len(rows)}" + (f" ({len(new)} nuevas)" if len(new) < len(pics) and new else "") + (f" · {len(broken)} no se pueden abrir" if broken else ""), True)
    del old
    same, alike, looks = [], [], {}
    if rows:
        idx = [i for i in pics if i in rows]
        more = ix.load("foto")
        A = {"gray": indice.Rows(ix.gray, np.array([rows[i] for i in idx])), "rgb": np.frombuffer(b"".join(more[i][2] for i in idx), np.uint8).reshape(-1, 4, 4, 3), "bits": np.frombuffer(b"".join(more[i][3] for i in idx), np.uint64).reshape(-1, 4),
             "mean": np.array([more[i][4] for i in idx]), "body": np.array([more[i][5] for i in idx]), "blocks": np.frombuffer(b"".join(more[i][6] for i in idx), np.int16).reshape(-1, 64),
             "w": np.array([files[i]["w"] for i in idx]), "h": np.array([files[i]["h"] for i in idx]),
             "cap": np.array([bool(an.CAPTURE.search(files[i]["p"])) for i in idx]),
             "t": np.array([an.moment(files[i]) or np.nan for i in idx], dtype=float)}
        del more
        A["ratio"], A["px"] = A["w"] / A["h"], A["w"] * A["h"]
        seen, fresh = ix.pairs(), []

        def look(pair):                                                 # a second, finer look before saying «the same picture»
            i, j = pair
            k = tuple(sorted((ix.ids[idx[i]], ix.ids[idx[j]])))
            if k not in seen:
                try:
                    a, b = files[idx[i]], files[idx[j]]
                    seen[k] = int(an.detail(a["p"], b["p"]) <= an.SAME_DETAIL[(a["w"], a["h"]) != (b["w"], b["h"])])
                    fresh.append((*k, seen[k]))
                except Exception:                                       # noqa: BLE001
                    return False
            return bool(seen[k])
        confirm = lambda i, js: [look((i, j)) for j in js]              # noqa: E731
        ahead = []                                                      # first which pairs will be asked for, to look at several at once
        an.group_pictures(idx, A, lambda i, js: ahead.extend((i, j) for j in js) or [True] * len(js), only_first=True)
        ahead, pace = [p for p in ahead if tuple(sorted((ix.ids[idx[p[0]]], ix.ids[idx[p[1]]]))) not in seen], Pace("Comprobando las que parecen la misma")
        for at in range(0, len(ahead), 200):
            for n, _ in enumerate(pool.map(look, ahead[at:at + 200])):
                pace(at + n + 1, len(ahead))
            ix.keep_pairs(fresh)
            fresh.clear()
        pace = Pace("Comparando fotos")
        s, a = an.group_pictures(idx, A, confirm, lambda n: pace(n // 2, len(idx)))
        ix.keep_pairs(fresh)
        same = [[idx[j] for j in g] for g in s]
        alike = [([idx[j] for j in g], bool(A["cap"][g[0]])) for g in a]
        looks = {i: k for k, i in enumerate(idx)}
        looks.update({i: looks[j] for i, j in twins.items() if j in looks})
        looks = indice.Looks(looks, A)
    for i, j in twins.items():
        for k in META:
            if k in files[j]:
                files[i][k] = files[j][k]
    say(f"Misma foto en otro fichero: {len(same)} grupos · parecidas: {len(alike)} grupos", True)
    say("Mirando vídeos y rarezas…")
    vids = an.similar_videos(files, twins, pool, ventana.still, pelicula.info, ix.load("video"), lambda rows: ix.save("video", rows), Pace("Mirando vídeos"))
    for i, j in twins.items():
        if "secs" in files[j]:
            files[i].update(secs=files[j]["secs"], w=files[j]["w"], h=files[j]["h"])

    sounds = sonido.same_sound(files, twins, pool, INDEX, lambda n: say(f"Escuchando audios: {n} %"))
    for i, j in twins.items():
        if files[i]["k"] == "audio" and "secs" in files[j]:
            files[i]["secs"] = files[j]["secs"]
    say("Mirando ZIP, documentos y otros discos…")
    zips, docs = extras.unpacked(files, pool, ix.load("suma"), lambda rows: ix.save("suma", rows), Pace("Comparando con los ZIP")), extras.versions(files, twins, pool)
    disks = discos.match(INDEX, roots, files, looks, pool)
    if remember:
        say(f"Recordado «{remember}»: {discos.remember(INDEX, remember, roots, files, looks, pool)} ficheros", True)

    def wrong(i):
        try:
            return i, an.wrong_extension(files[i]["p"], files[i]["x"])
        except OSError:
            return i, None
    say("Comprobando extensiones…")
    real = {i: e for i, (e,) in ix.load("tipo").items()}                # "": as its name says · "?": of a kind that is not checked
    family = {e: g for _, g in an.MAGIC for e in g} | {".webp": {".webp"}}
    for i, e in kinds:
        real[i] = "" if e == "?" or files[i]["x"] not in an.KNOWN or files[i]["x"] in family[e] else e
    ask = [i for i, f in enumerate(files) if f["x"] in an.KNOWN and f["s"] and not f["cloud"] and i not in real]
    for at in range(0, len(ask), 5000):
        got = [(i, e or "") for i, e in pool.map(wrong, ask[at:at + 5000])]
        real.update(got)
        ix.save("tipo", got)
    ix.save("tipo", [(i, real[i]) for i, _ in kinds])
    bad_ext = [(i, e) for i, e in sorted(real.items()) if e and e != "?"]
    say(f"Mismo vídeo en otro fichero: {len(vids)} grupos", True)

    hurt = {i: w for i, (w,) in ix.load("estado").items()}

    def bad(i):
        try:
            return i, extras.damage(files[i]["p"], files[i]["x"], files[i]["s"])
        except OSError:
            return i, None                                              # in use or not allowed: asked again next time
    odd = {i for i, _ in broken}
    ask = [i for i, f in enumerate(files) if f["s"] and not f["cloud"] and i not in hurt and i not in odd and f["k"] != "otro" and f["x"] not in an.IMG]
    pace = Pace("Buscando ficheros dañados")
    for at in range(0, len(ask), 2000):
        got = [(i, w) for i, w in pool.map(bad, ask[at:at + 2000]) if w is not None]
        hurt.update(got)
        ix.save("estado", got)
        pace(min(at + 2000, len(ask)), len(ask))
    if pelicula.FFPROBE:
        for i, f in enumerate(files):
            if f["k"] in ("vídeo", "audio") and f["s"] and not f["cloud"] and not hurt.get(i) and i not in twins and not f.get("secs"):
                hurt[i] = "no se puede leer: no se sabe ni cuánto dura"
    for i, j in twins.items():
        if hurt.get(j) and not hurt.get(i):
            hurt[i] = hurt[j]
    pool.shutdown()

    # ---- what the viewer needs: every file, in short rows ----
    num = {d: n for n, d in enumerate(folders)}
    groups = []
    for cat, gs in (("identicas", ident), ("misma", same), ("videos", vids), ("audios", sounds), ("parecidas", [g for g, c in alike if not c]),
                    ("capturas", [g for g, c in alike if c])):
        for g in gs:
            win, why = an.best(g, files, cat == "parecidas")
            if cat == "identicas" and why.startswith("pesa"):
                why = "son iguales: da lo mismo cuál"
            rest = sorted((i for i in g if i != win), key=lambda i: -files[i]["s"])
            groups.append({"c": cat, "f": [win, *rest], "why": why, "b": sum(files[i]["s"] for i in rest)})
    groups.sort(key=lambda g: -g["b"])
    used = {os.path.normcase(f["d"]) for f in files} | {os.path.normcase(os.path.dirname(d)) for d in folders}
    data = {"programa": str(HERE / "comprobar.py"), "raices": [str(r) for r in roots], "fecha": time.strftime("%d/%m/%Y %H:%M"), "segundos": round(time.time() - t0), "miradas": len(rows), "saltadas": [len(skipped), skipped[:300]], "incompletas": incomplete, "parcial": partial,
            "danados": [[i, w] for i, w in sorted(hurt.items()) if w], "enlaces": extras.broken_links(files), "proyectos": extras.projects(files, folders, skipped), "arranques": extras.projects(files, folders, skipped, True), "_saltadas": skipped, "libre": ventana.free(str(roots[0])),
            "zips": zips, "versiones": docs, "delicados": extras.delicate(files), "discos": disks,
            "carpetas": folders, "padre": [num.get(os.path.dirname(d), -1) for d in folders],
            "grupos": groups, "iguales": an.repeated_folders(files, ident + same),
            "rotas": [[i, w] for i, w in broken], "extension": [[i, e] for i, e in bad_ext],
            "vacias": [n for n, d in enumerate(folders) if os.path.normcase(d) not in used],
            "temporales": [i for i, f in enumerate(files) if an.TEMP.search(f["n"])],
            "nube": [i for i, f in enumerate(files) if f["cloud"]], "raras": [i for i, f in enumerate(files) if f["x"] in an.IMG_NO], "errores": errors[:500]}
    cams = sorted({f.get("cam") for f in files if f.get("cam")})
    cam = {c: n for n, c in enumerate(cams)}
    data["camaras"], data["tiras"] = cams, pelicula.MOMENTS if pelicula.FFMPEG else 0
    # folder, name, bytes, changed, kind, width, height, taken, camera, flags (1 picture, 2 video that plays, 4 carries the place, 8 screenshot,
    # 16 video the browser needs converted, 32 document we can read, 64 PDF, 128 audio), sharpness, light, seconds
    data["f"] = [[num[f["d"]], f["n"], f["s"], int(f["m"]), f["k"], f.get("w") or 0, f.get("h") or 0, int(an.moment(f) or an.day(f) or 0), cam.get(f.get("cam"), -1),
                  (f["x"] in an.IMG and "w" in f) | (f["k"] == "vídeo" and (f["x"] in TYPES or bool(pelicula.FFMPEG))) << 1 | (f["k"] == "vídeo" and f["x"] not in TYPES) << 4 | bool(f.get("gps")) << 2 | bool(an.CAPTURE.search(f["p"]) and f["k"] == "imagen") << 3 | (f["x"] in documentos.SHOWN) << 5 | (f["x"] == ".pdf") << 6 | (f["x"] in AUDIO) << 7,
                  f.get("sharp") or 0, f.get("light") if f.get("light") is not None else -1, f.get("secs") or 0] for f in files]
    data["antes"], data["historia"] = history(data)
    return data


def history(data: dict) -> tuple[dict | None, list]:
    """(the previous analysis of these same folders, totals of all of them), to say what has grown; and saves today's."""
    INDEX.mkdir(exist_ok=True)
    path = INDEX / "historial.json"
    try:
        h = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        h = {}
    key = "|".join(data["raices"])
    runs = h.get(key, [])
    sizes: dict[str, int] = defaultdict(int)
    for f in data["f"]:
        sizes[data["carpetas"][f[0]]] += f[2]
    for x in runs[:-1]:
        x.pop("c", None)                                                # folder by folder, only the last one is compared
    h[key] = (runs + [{"fecha": data["fecha"], "n": len(data["f"]), "s": sum(sizes.values()), "c": {k: v for k, v in sizes.items() if v >= 1 << 18}}])[-12:]
    try:
        path.write_text(json.dumps(h, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return runs[-1] if runs else None, [[r["fecha"], r["n"], r["s"]] for r in h[key]]


# ---- the page (only this PC, read only) ------------------------------------------------------------------------------

class Mini:
    """Small pictures made when the page asks for them and kept in memory, never on disk."""
    def __init__(self, limit=1500):
        self.c, self.limit, self.lock = OrderedDict(), limit, Lock()

    def get(self, path: str, side: int) -> bytes:
        k = (path, side)
        with self.lock:
            if k in self.c:
                self.c.move_to_end(k)
                return self.c[k]
        if os.path.splitext(path)[1].lower() in an.IMG:
            im = an.open_small(path, side)[0]
        else:
            im = ventana.still(path, min(side, 1024))
            if im is None and os.path.splitext(path)[1].lower() in an.VID and (j := pelicula.still(path)):
                im = Image.open(io.BytesIO(j))
            if im is None:
                raise OSError("sin miniatura")
        im.thumbnail((side, side))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=82)
        return self.keep(k, b.getvalue())

    def keep(self, k, b: bytes) -> bytes:
        with self.lock:
            self.c[k] = b
            while len(self.c) > self.limit:
                self.c.popitem(last=False)
        return b

    def strip(self, path: str, secs: float) -> bytes:
        k = (path, "tira")
        with self.lock:
            if k in self.c:
                return self.c[k]
        b = pelicula.strip(path, secs)
        if not b:
            raise OSError("sin tira")
        return self.keep(k, b)


def make_handler(data: dict, token: str):
    mini, paths = Mini(), [os.path.join(data["carpetas"][f[0]], f[1]) for f in data["f"]]
    static = {n: ((HERE / "visor" / n).read_bytes(), t) for n, t in (("visor.html", "text/html; charset=utf-8"), ("visor.css", "text/css; charset=utf-8"),
                                                                      ("visor.js", "text/javascript; charset=utf-8"))}
    state, diary, on_disk = memoria.State(INDEX), memoria.Diary(INDEX), [{h[0] for h in d["hay"]} for d in data["discos"]]
    texts = memoria.Texts(INDEX, [(i, p, f"{p}|{f[2]}|{f[3]}", bool(f[9] & 8)) for i, (p, f) in enumerate(zip(paths, data["f"])) if f[9] & 1])
    cloud = set(data["nube"])
    health = discos.Health(INDEX, [(i, p, f[2], f[3]) for i, (p, f) in enumerate(zip(paths, data["f"])) if f[2] and i not in cloud])
    body = json.dumps({k: v for k, v in data.items() if k[0] != "_"}, ensure_ascii=False, separators=(",", ":")).encode("utf-8", "replace")      # a file name may be impossible to write
    csp = "default-src 'none'; img-src 'self'; media-src 'self'; connect-src 'self'; frame-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"

    def sure(pairs) -> list[int]:
        """[marked, copy that stays, must be identical]: gives back the marked ones whose copy is not there or is not the same any more."""
        def wrong(x):
            try:
                i, j, exact = x
                if i == j or not (0 <= i < len(paths) and 0 <= j < len(paths)):
                    return True
                return not os.path.isfile(paths[j]) or (os.path.isfile(paths[i]) and (not an.same_bytes(paths[i], paths[j]) if exact else os.path.getsize(paths[j]) == 0))
            except (OSError, ValueError, TypeError):
                return True
        with ThreadPoolExecutor(4) as e:
            return [x[0] for x, w in zip(pairs, e.map(wrong, pairs)) if w]

    mods = modulos.Job(lambda say, halt: modulos.rows([Path(r) for r in data["raices"]], say, halt))
    away = data.get("_saltadas", [])
    gits = modulos.Job(lambda say, halt: (repos.rows([os.path.dirname(p) for p in away if os.path.basename(p).lower() == ".git"], say, halt), 0), "Mirando repositorios…")
    rest = modulos.Job(lambda say, halt: (arbol.skipped(away, say, halt), 0), "Midiendo…")
    jobs = {"modulos": mods, "repos": gits, "resto": rest}

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def out(self, code, b=b"", kind="text/plain; charset=utf-8", extra=()):
            self.send_response(code)
            for k, v in (("Content-Type", kind), ("Content-Length", str(len(b))), ("Content-Security-Policy", csp), ("X-Content-Type-Options", "nosniff"),
                         ("Referrer-Policy", "no-referrer"), ("Cache-Control", "no-store"), *extra):
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(b)

        def parts(self):
            """Only our own address and only with the secret of this session; files only by number, never by path."""
            port = self.server.server_address[1]
            if self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
                return None
            p = self.path.split("?")[0].strip("/").split("/")
            return p[1:] if p and secrets.compare_digest(p[0], token) else None

        def number(self, s):
            return int(s) if s.isdigit() and int(s) < len(paths) else None

        def do_GET(self):
            p = self.parts()
            try:
                if p is None:
                    self.out(403, b"no")
                elif not p or p == [""]:
                    self.out(200, *static["visor.html"])
                elif len(p) == 1 and p[0] in static:
                    self.out(200, *static[p[0]])
                elif p == ["datos.json"]:
                    self.out(200, body, "application/json; charset=utf-8")
                elif p == ["estado"]:
                    self.out(200, json.dumps(state.now, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
                elif p == ["textos"]:
                    self.out(200, json.dumps(texts.status(), ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
                elif p == ["salud"]:
                    self.out(200, json.dumps(health.status(), ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
                elif p == ["papelera"]:
                    self.out(200, json.dumps(ventana.trash(data["raices"][0])).encode(), "application/json")
                elif p == ["diario"]:
                    self.out(200, json.dumps(diary.rows, ensure_ascii=False).encode("utf-8", "replace"), "application/json; charset=utf-8")
                elif len(p) == 1 and p[0] in jobs:
                    self.out(200, json.dumps(jobs[p[0]].status(), ensure_ascii=False).encode("utf-8", "replace"), "application/json; charset=utf-8")
                elif p == ["informe"]:
                    self.out(200, informe.page(data).encode("utf-8"), "text/html; charset=utf-8", (("Content-Disposition", f'attachment; filename="informe-{time.strftime("%Y-%m-%d")}.html"'),))
                elif len(p) == 3 and p[0] == "cambios" and (i := self.number(p[1])) is not None and (j := self.number(p[2])) is not None and data["f"][i][9] & data["f"][j][9] & 32:
                    self.out(200, json.dumps(extras.changes(paths[i], paths[j]), ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
                elif len(p) == 2 and p[0] == "texto" and (i := self.number(p[1])) is not None:
                    self.out(200, texts.raw.get(texts.by_path.get(paths[i], ""), "").encode("utf-8"))
                elif len(p) == 2 and p[0] in SIDES and (i := self.number(p[1])) is not None:
                    if p[0] != "mini" and paths[i].lower().endswith(".gif") and data["f"][i][2] < 40 << 20:            # as it is: it may move
                        with open(paths[i], "rb") as f:
                            self.out(200, f.read(), "image/gif")
                    else:
                        self.out(200, mini.get(paths[i], SIDES[p[0]]), "image/jpeg")
                elif len(p) == 2 and p[0] == "tira" and (i := self.number(p[1])) is not None and data["f"][i][4] == "vídeo":
                    self.out(200, mini.strip(paths[i], data["f"][i][12]), "image/jpeg")
                elif len(p) == 2 and p[0] == "doc" and (i := self.number(p[1])) is not None and data["f"][i][9] & 32:
                    self.out(200, json.dumps(documentos.read(paths[i]), ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
                elif len(p) == 2 and p[0] == "pdf" and (i := self.number(p[1])) is not None and data["f"][i][9] & 64:
                    self.pdf(paths[i])
                elif len(p) == 2 and p[0] == "audio" and (i := self.number(p[1])) is not None and data["f"][i][9] & 128:
                    self.video(paths[i])
                elif len(p) == 3 and p[0] == "convertido" and (i := self.number(p[1])) is not None and data["f"][i][4] == "vídeo" and p[2].isdigit():
                    self.converted(paths[i], int(p[2]))
                elif len(p) == 2 and p[0] == "video" and (i := self.number(p[1])) is not None and data["f"][i][4] == "vídeo":
                    self.video(paths[i])
                else:
                    self.out(404, b"no")
            except (ConnectionError, TimeoutError):
                pass
            except Exception:                                           # noqa: BLE001 - a file deleted meanwhile, or damaged
                self.out(404, b"no")

        def pdf(self, path):
            """For the browser's own PDF reader, inside our page only."""
            with open(path, "rb") as f:
                if b"%PDF" not in f.read(1024):
                    return self.out(404, b"no")
                f.seek(0)
                self.send_response(200)
                for k, v in (("Content-Type", "application/pdf"), ("Content-Length", str(os.path.getsize(path))), ("Content-Disposition", "inline"), ("X-Content-Type-Options", "nosniff"),
                             ("Content-Security-Policy", "frame-ancestors 'self'"), ("Cache-Control", "no-store"), ("Referrer-Policy", "no-referrer")):
                    self.send_header(k, v)
                self.end_headers()
                while b := f.read(1 << 20):
                    self.wfile.write(b)

        def converted(self, path, start):
            """Sent while it is being made; when the viewer stops watching, ffmpeg stops too."""
            job = pelicula.playable(path, start)
            if job is None:
                return self.out(404, b"no")
            self.close_connection = True
            try:
                self.send_response(200)
                for k, v in (("Content-Type", "video/mp4"), ("Content-Security-Policy", csp), ("Cache-Control", "no-store"), ("Connection", "close")):
                    self.send_header(k, v)
                self.end_headers()
                while b := job.stdout.read(65536):
                    self.wfile.write(b)
            finally:
                job.kill()
                job.stdout.close()
                job.wait()

        def video(self, path):
            size = os.path.getsize(path)
            a, b = 0, size - 1
            rng = self.headers.get("Range", "")
            if rng.startswith("bytes="):
                x, _, y = rng[6:].partition("-")
                a = int(x or 0)
                b = min(int(y) if y else size - 1, size - 1)
            b = min(b, a + (4 << 20) - 1)
            with open(path, "rb") as f:
                f.seek(a)
                self.out(206, f.read(b - a + 1), (TYPES | AUDIO).get(os.path.splitext(path)[1].lower(), "video/mp4"),
                         (("Content-Range", f"bytes {a}-{b}/{size}"), ("Accept-Ranges", "bytes")))

        def order(self, what, sent):
            """Things the viewer asks to remember or to look for. None of them touches the person's files."""
            try:
                d = json.loads(sent or b"{}")
                if not isinstance(d, dict):
                    raise ValueError
                if what == "guardar":
                    state.change(d)
                    return self.out(200, b"{}", "application/json")
                if what == "buscar":
                    r = texts.search(str(d.get("q", ""))[:200], str(d.get("tipo", "")))
                    return self.out(200, json.dumps(r, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
                if what in ("leer", "parar", "olvidar"):
                    texts.start(bool(d.get("todas"))) if what == "leer" else texts.stop() if what == "parar" else texts.forget()
                    return self.out(200, json.dumps(texts.status(), ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
                if what == "salud":
                    do = d.get("orden")
                    health.start() if do == "mirar" else health.stop() if do == "parar" else health.accept(int(d.get("i", -1))) if do == "aceptar" else None
                    return self.out(200, json.dumps(health.status(), ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
                if what in jobs:
                    do, j = d.get("orden"), jobs[what]
                    j.start() if do == "buscar" else j.stop() if do == "parar" else None
                    return self.out(200, json.dumps(j.status(), ensure_ascii=False).encode("utf-8", "replace"), "application/json; charset=utf-8")
                if what == "diario":                                        # only about files of this analysis that are really gone
                    rows = []
                    for x in d.get("filas", [])[:20000]:
                        i, j, same = x
                        if all(type(n) is int and -1 <= n < len(paths) for n in (i, j)) and i >= 0 and not os.path.exists(paths[i]):
                            rows.append({"r": paths[i], "b": data["f"][i][2], "c": paths[j] if j >= 0 else "", "i": bool(same), "u": [k["nombre"] for k, have in zip(data["discos"], on_disk) if i in have]})
                    return self.out(200, json.dumps(diary.add(rows)).encode(), "application/json")
                if what == "existen":                                       # rows of the diary: is it back?, is the other one still there?
                    ids = [n for n in d.get("n", [])[:500] if type(n) is int and 0 <= n < len(diary.rows)]
                    return self.out(200, json.dumps([[os.path.exists(diary.rows[n]["r"]), bool(diary.rows[n]["c"]) and os.path.exists(diary.rows[n]["c"])] for n in ids]).encode(), "application/json")
                if what == "asegurar":                                      # before deleting: is there still a good copy of each one?
                    return self.out(200, json.dumps(sure(d.get("pares", []))).encode(), "application/json")
                if what == "seleccionar":
                    ids = [i for i in d.get("i", [])[:2000] if type(i) is int and 0 <= i < len(paths) and os.path.exists(paths[i])]
                    ok = bool(ids) and len({data["f"][i][0] for i in ids}) == 1 and ventana.reveal([paths[i] for i in ids])
                    return self.out(200 if ok else 404, json.dumps(len(ids)).encode(), "application/json")
                if what == "faltan":                                        # only the ones on screen: with 300.000 it would take minutes
                    ids = [i for i in d.get("i", [])[:5000] if type(i) is int and 0 <= i < len(paths)]
                    return self.out(200, json.dumps([i for i in ids if not os.path.exists(paths[i])]).encode(), "application/json")
                if what == "olvidar-disco":
                    return self.out(200 if discos.forget(INDEX, str(d.get("nombre", ""))) else 404, b"{}", "application/json")
            except (ValueError, OSError, TypeError):
                return self.out(400, b"no")
            self.out(404, b"no")

        def do_POST(self):
            p = self.parts()
            i = self.number(p[1]) if p and len(p) == 2 and p[0] == "abrir" else None
            n = self.headers.get("Content-Length") or "0"
            if self.headers.get("X-Fotos") != "1" or not p or not n.isdigit() or int(n) > 60 << 20:
                self.close_connection = True
                if n.isdigit():
                    self.rfile.read(min(int(n), 1 << 16))                # or Windows cuts the line before our «no» arrives
                return self.out(403, b"no")
            sent = self.rfile.read(int(n))
            if len(p) == 1:
                return self.order(p[0], sent)
            if len(p) != 2:
                return self.out(403, b"no")
            if p == ["abrir-papelera", "0"]:
                subprocess.Popen(["explorer", "shell:RecycleBinFolder"])
                return self.out(200, b"ok")
            if p[0] == "diario" and p[1].isdigit() and int(p[1]) < len(diary.rows):      # the one that stays
                c = diary.rows[int(p[1])]["c"]
                return self.out(200, b"ok") if c and os.path.exists(c) and ventana.reveal([c]) else self.out(404, b"no")
            if p[0] == "repo" and p[1].isdigit() and int(p[1]) < len(gits.rows):
                return self.out(200, b"ok") if ventana.reveal([gits.rows[int(p[1])]["ruta"]]) else self.out(404, b"no")
            if p[0] == "modulo" and p[1].isdigit() and int(p[1]) < len(mods.rows):      # its project, with node_modules selected
                return self.out(200, b"ok") if ventana.reveal([mods.rows[int(p[1])]["ruta"]]) else self.out(404, b"no")
            if p[0] in ("carpeta", "carpeta-sel") and p[1].isdigit() and int(p[1]) < len(data["carpetas"]):
                d = data["carpetas"][int(p[1])]
                if not os.path.isdir(d):
                    return self.out(404, b"no")
                if p[0] == "carpeta-sel":                                   # its parent, with the folder itself selected
                    return self.out(200, b"ok") if ventana.reveal([d]) else self.out(404, b"no")
                subprocess.Popen(["explorer" if os.name == "nt" else "xdg-open", d])
                return self.out(200, b"ok")
            if p[0] != "abrir" or i is None:
                return self.out(403, b"no")
            if not os.path.exists(paths[i]):
                return self.out(404, b"no")
            if len(paths[i]) >= 260 and ventana.reveal([paths[i]]):           # «explorer /select» gets lost with paths this long
                return self.out(200, b"ok")
            subprocess.Popen(f'explorer /select,"{paths[i]}"' if os.name == "nt" else ["xdg-open", os.path.dirname(paths[i])])
            self.out(200, b"ok")
    return H


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):              # the browser closed a connection: nothing to tell
            super().handle_error(request, client_address)


def serve(data: dict, port: int = 0) -> tuple[ThreadingHTTPServer, str]:
    token = secrets.token_urlsafe(16)
    s = Server(("127.0.0.1", port), make_handler(data, token))
    return s, f"http://127.0.0.1:{s.server_address[1]}/{token}/"


def too_big(r: Path) -> str | None:
    """One chosen folder, never the whole PC (asked by the user)."""
    low = os.path.normcase(str(r))
    system = [os.path.normcase(os.environ.get(v, "")) for v in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData")]
    if r.parent == r:
        return "es un disco entero."
    if low in (os.path.normcase(str(Path.home())), os.path.normcase(str(Path.home().parent))):
        return "es toda la carpeta de usuario."
    if any(s and (low == s or low.startswith(s + os.sep)) for s in system):
        return "es una carpeta de Windows o de programas."
    return None


def send_to(folder: str = "", ask=input) -> int:
    """A shortcut in «Enviar a», only if the person says yes."""
    run = lambda script, **e: subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True, text=True, env={**os.environ, **e}, stdin=subprocess.DEVNULL)      # noqa: E731
    folder = folder or run("[Environment]::GetFolderPath('SendTo')").stdout.strip()
    if os.name != "nt" or not os.path.isdir(folder):
        print("No encuentro el menú «Enviar a» de este Windows.")
        return 2
    to = os.path.join(folder, "Buscar repetidas.lnk")
    if os.path.exists(to):
        print(f"Ya está puesto: {to}")
        return 0
    print(f"Voy a crear un acceso directo:\n  {to}\nDespués: botón derecho sobre una o varias carpetas › Enviar a › Buscar repetidas.\nPara quitarlo, borra ese acceso directo (Windows + R, shell:sendto).")
    try:
        yes = ask("¿Lo creo? (s/n): ").strip().lower() in ("s", "si", "sí")
    except EOFError:
        yes = False
    if not yes:
        print("No he creado nada.")
        return 1
    run("$l=(New-Object -ComObject WScript.Shell).CreateShortcut($env:FD_A); $l.TargetPath=$env:FD_B; $l.WorkingDirectory=$env:FD_C; $l.IconLocation='imageres.dll,67'; $l.Description='Busca ficheros repetidos. No borra nada.'; $l.Save()", FD_A=to, FD_B=str(HERE / "Buscar repetidas.bat"), FD_C=str(HERE))
    print("Hecho." if os.path.exists(to) else "Windows no ha dejado crearlo.")
    return 0 if os.path.exists(to) else 2


def node_modules(roots: list[Path]) -> int:
    found, denied = modulos.rows(roots, say)
    say(f"node_modules encontrados: {len(found)} · {human(sum(x['bytes'] for x in found))} en {sum(x['n'] for x in found)} ficheros", True)
    for state, title in (("igual", "SE PUEDEN VOLVER A INSTALAR IGUAL"), ("versiones", "SE PUEDEN VOLVER A INSTALAR, QUIZÁ CON OTRAS VERSIONES"), ("sin", "OJO: NO HAY package.json AL LADO"), ("programa", "NO TOCAR: SON DE OTRO PROGRAMA")):
        part = [x for x in found if x["estado"] == state]
        if part:
            print(f"\n{title}  ({len(part)}, {human(sum(x['bytes'] for x in part))})")
            for x in part:
                print(f"  {human(x['bytes']):>9}  {time.strftime('%d/%m/%Y', time.localtime(x['uso'])) if x['uso'] else '    --    '}  {x['ruta']}{'   (pnpm: puede liberar menos)' if x['pnpm'] else ''}")
    if denied:
        print(f"\n{denied} carpetas no se han podido leer.")
    if found:
        to = HERE / "informes"
        to.mkdir(exist_ok=True)
        to /= f"node_modules-{time.strftime('%Y-%m-%d-%H%M%S')}.csv"
        to.write_text(modulos.csv(found), encoding="utf-8", newline="")
        print(f"\nLa fecha es la última vez que se tocó el proyecto. Lista para Excel: {to}")
    return 0


def main(argv: list[str], report=None, top: int = 15) -> int:
    for st in (sys.stdout, sys.stderr):
        st.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    if {"-h", "--help", "--ayuda"} & set(argv):
        print(__doc__)
        return 0
    want, roots, against, skip, args = {}, [], [], set(), iter(argv)
    for a in args:
        if a in ("--puerto", "--recordar", "--olvidar", "--contra", "--saltar", "--niveles"):
            v = next(args, "").strip('"')
            if not v or v.startswith("--") or (a in ("--puerto", "--niveles") and not v.isdigit()):
                print(f"Detrás de {a} falta {'un número' if a in ('--puerto', '--niveles') else 'un nombre o una carpeta'}.")
                return 2
            want[a] = v
            if a == "--saltar":
                skip.add(v.lower())
        elif a in ("--sin-abrir", "--solo-texto", "--integridad", "--informe", "--discos", "--solo-fotos", "--node-modules", "--arbol", "--enviar-a"):
            want[a] = True
        elif a.startswith("--"):
            print(f"No conozco {a}. Las opciones se ven con --ayuda.")
            return 2
        else:
            r = Path(a.strip('"')).resolve()
            if not r.is_dir():
                print(f"No es una carpeta: {r}")
                return 2
            roots.append(r)
    if "--enviar-a" in want:
        return send_to()
    if "--olvidar" in want:
        print("Olvidado." if discos.forget(INDEX, want["--olvidar"]) else "No recuerdo ningún disco con ese nombre.")
        return 0
    if "--discos" in want:
        for d in (ds := discos.known(INDEX)):
            print(f"{d['nombre']}: {len(d['f'])} ficheros, {human(d['bytes'])}, visto el {d['fecha']} en {', '.join(r for r, _ in d['raices'])}")
        if not ds:
            print("No recuerdo ningún disco. Se guardan con --recordar NOMBRE.")
        return 0
    if "--contra" in want and not roots:
        print("Falta la carpeta nueva, antes de --contra.")
        return 2
    new, disk = roots[0] if roots else None, ""
    if "--contra" in want:
        v = want["--contra"]
        disk = next((d["nombre"] for d in discos.known(INDEX) if memoria.plain(d["nombre"]) == memoria.plain(v)), "")
        if not disk:
            if not Path(v).is_dir():
                print(f"«{v}» no es una carpeta ni un disco recordado.")
                return 2
            against = [Path(v).resolve()]
            if against[0] == new:
                print("Las dos carpetas son la misma.")
                return 2
            roots += against
    roots = roots or [Path.cwd()]
    for r in roots:
        why = too_big(r)
        if why:
            print(f"No analizo {r}: {why}\nElige una carpeta concreta, por ejemplo la de tus fotos o una copia del móvil.")
            return 2
    roots = [r for r in dict.fromkeys(roots) if not any(r != o and r.is_relative_to(o) for o in roots)]      # one inside another: once
    print("FOTOS REPETIDAS · solo mira, no borra ni cambia nada\n")
    for r in roots:
        print("  Carpeta:", r)
    print()
    if "--arbol" in want:
        for r in roots:
            t, denied = arbol.weigh(r, lambda n: say(f"Midiendo: {n:,} carpetas".replace(",", ".")))
            say("", True)
            print("\n".join(arbol.draw(t, str(r), human, max(1, int(want.get("--niveles", 3))), top)))
            if denied:
                print(f"\n{denied} carpetas no se han podido leer.")
        return 0
    if "--node-modules" in want:
        return node_modules(roots)
    data = analyse(roots, want.get("--recordar", ""), skip, {"imagen", "vídeo"} if "--solo-fotos" in want else None)
    if "--contra" in want:
        at = lambda p: data["carpetas"].index(str(p))                                           # noqa: E731
        d = next((d for d in data["discos"] if d["nombre"] == disk), None)
        if disk and not d:
            print(f"«{disk}» es esta misma carpeta: no hay con qué comparar.")
            return 2
        have = {h[0] for h in d["hay"]} if d else set()
        data["contra"] = {"a": at(new), "b": at(against[0]) if against else -1, "disco": disk, "nombre": disk or str(against[0])}
        data["nuevo"] = [i for i, f in enumerate(data["f"]) if f[2] and i not in have] if d else extras.missing(data, at(new), at(against[0]))
    if report:                                                          # comprobar.py: the result in words
        report(data)
    if "--integridad" in want:
        paths, cloud = [os.path.join(data["carpetas"][f[0]], f[1]) for f in data["f"]], set(data["nube"])
        h = discos.Health(INDEX, [(i, paths[i], f[2], f[3]) for i, f in enumerate(data["f"]) if f[2] and i not in cloud])
        h.start()
        while (st := h.status())["corriendo"]:
            say(f"Leyendo entero: {st['hechos']} de {st['total']} · {human(st['leido'])}")
            time.sleep(.3)
        say(f"Leídos {st['hechos']} ficheros enteros · {st['nuevos']} por primera vez · {len(st['malos'])} estropeados", True)
        for i, when, copy, *_ in st["malos"]:
            print(f"  ESTROPEADO desde el {when}: {paths[i]}" + (f"\n    hay una copia sana en {copy}" if copy else ""))
    if "--informe" in want:
        print("\nInforme guardado:", *(f"\n  {p}" for p in informe.save(data, HERE / "informes")))
    if "--solo-texto" in want:
        return 0
    s, url = serve(data, int(want.get("--puerto", 0)))
    print(f"\nListo en {data['segundos']} s. Resultado: {url}\nDeja esta ventana abierta mientras lo miras. Para terminar, ciérrala.")
    if "--sin-abrir" not in want:
        webbrowser.open(url)
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
