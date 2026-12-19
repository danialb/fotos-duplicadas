"""What the viewer remembers between runs (marks, groups set aside, looks) and the text read in the screenshots. Everything lives in
indice/, next to the program, never in the person's folders."""
from __future__ import annotations

import json
import os
import re
import time
import unicodedata
from pathlib import Path
from threading import Lock, Thread

import texto

class Diary:
    """What is no longer where it was, since when, and where an equal one stays. Only a note: it brings nothing back."""
    SMALL, MOST = 10240, 50_000                                              # tiny files come and go all the time

    def __init__(self, folder: Path):
        self.path, self.lock = folder / "diario.json", Lock()
        self.rows: list[dict] = [x for x in _load(self.path, []) if isinstance(x, dict) and {"r", "b", "d", "c", "i"} <= x.keys()]

    def add(self, rows: list[dict]) -> int:
        """[{r: where it was, b: bytes, c: where one stays or "", i: is it identical, u: names of the remembered disks that have it}]."""
        day = time.strftime("%Y-%m-%d %H:%M")
        with self.lock:
            had = {(x["r"], x["b"]): x for x in self.rows}
            new = []
            for x in rows:
                r, b, c = x.get("r"), x.get("b"), x.get("c", "")
                if not (isinstance(r, str) and isinstance(c, str) and type(b) is int) or b < self.SMALL or len(r) > 2000 or len(c) > 2000:
                    continue
                if (old := had.get((r, b))) and not old.get("v"):
                    if c and not old["c"]:
                        old["c"], old["i"] = c, bool(x.get("i"))
                    continue
                new.append({"r": r, "b": b, "d": day, "c": c, "i": bool(x.get("i")), **({"u": x["u"]} if x.get("u") else {})})
            self.rows = (new + self.rows)[:self.MOST]
            _save(self.path, self.rows)
            return len(new)

    def back(self, paths: set[str]) -> None:
        """These are in their place again."""
        with self.lock:
            for x in self.rows:
                if x["r"] in paths:
                    x["v"] = 1
            _save(self.path, self.rows)


EMPTY = {"cuantos": 15, "menu": "facil", "proyectos": "no", "buenas": [], "estrellas": [], "si": [], "noes": [], "borrado": 0, "cribadas": [], "objetivo": 20, "marcas": [], "no": [], "vistos": [], "tema": "", "previa": True}


def _save(path: Path, obj) -> None:
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix(".nuevo")
    tmp.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def _load(path: Path, empty):
    try:
        x = json.loads(path.read_text(encoding="utf-8"))
        return x if isinstance(x, type(empty)) else empty
    except (OSError, ValueError):
        return empty


class State:
    def __init__(self, folder: Path):
        self.path, self.lock = folder / "estado.json", Lock()
        self.now = {**EMPTY, **_load(self.path, {})}

    def change(self, d: dict) -> None:
        with self.lock:
            for k, v in d.items():
                if k in ("marcas", "no", "vistos", "buenas", "estrellas", "si", "noes", "cribadas") and isinstance(v, list) and len(v) <= 500_000 and all(isinstance(x, str) and len(x) < 2000 for x in v):
                    self.now[k] = v
                elif k == "cuantos" and type(v) is int and 15 <= v <= 1000:
                    self.now[k] = v
                elif k == "proyectos" and v in ("no", "todo", "solo") or k in ("borrado", "objetivo") and type(v) in (int, float) and 0 <= v < 1e16:
                    self.now[k] = v
                elif k == "menu" and v in ("facil", "todo"):
                    self.now[k] = v
                elif k == "tema" and v in ("light", "dark") or k == "previa" and isinstance(v, bool):
                    self.now[k] = v
            _save(self.path, self.now)


def plain(t: str) -> str:
    """Without accents, case or odd spaces."""
    t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t)


KINDS = {"importes": re.compile(r"\d[\d.]*[.,]\d{2} ?(?:€|eur|e\b)|€ ?\d|\d ?€|\d euros"), "telefonos": re.compile(r"(?<!\d)(?:\+?34[ .-]?)?[6789]\d{2}[ .-]?(?:\d{3}[ .-]?\d{3}|\d{2}[ .-]?\d{2}[ .-]?\d{2})(?!\d)"),
         "saludos": re.compile(r"\bfeli[zc]|felicidades|buen[oa]s (?:dias|tardes|noches)|feliz|bendicion|reenvia|compartelo|pasalo|comparte (?:con|esto)|dia de la (?:madre|mujer)|dia del padre|amig[oa]s"),
         "codigos": re.compile(r"(?=.*(?<!\d)\d{3}[ -]?\d{1,5}(?!\d)).*(?:codigo de (?:verificacion|seguridad|confirmacion|acceso|un solo uso)|tu codigo|codigo es|verification code|your code|clave (?:temporal|de un solo uso|de firma)|no (?:lo )?compartas|\botp\b)"),
         "entradas": re.compile(r"\b(?:asiento|butaca|localizador|embarque|boarding|check-?in|billete|tarjeta de embarque|puerta de embarque|entradas? (?:para|general|de)|fila \d|reserva (?:confirmada|numero|n)|codigo de reserva|confirmacion de reserva)\b"),
         "envios": re.compile(r"\b(?:tu (?:pedido|paquete|envio)|numero de (?:seguimiento|envio|pedido)|seguimiento del|en reparto|repartidor|fecha de entrega|entrega (?:prevista|estimada|hoy)|punto de recogida|correos express|\bseur\b|\bmrw\b|\bdhl\b|\bgls\b|\bups\b|nacex|glovo|aliexpress)\b"),
         "citas": re.compile(r"\b(?:tu cita|cita (?:previa|medica|confirmada|para)|recordatorio de|tiene (?:una )?cita|fecha de la cita|consulta (?:el|con)|te esperamos|cita el)\b"),
         "enlaces": re.compile(r"https?:|www\.|\b[a-z0-9-]+\.(?:com|es|org|net)\b")}


def loose(word: str) -> re.Pattern | None:
    """The same word with one letter misread: the reader confuses ñ and accents («contrasega», «mgdico»)."""
    if len(word) < 5:
        return None
    return re.compile("|".join(re.escape(word[:i]) + "." + re.escape(word[i + 1:]) for i in range(len(word))))


class Texts:
    """Only starts when the person presses the button: what screenshots say is very private."""
    def __init__(self, folder: Path, files: list[tuple[int, str, str, bool]]):              # (number, path, key, is a screenshot)
        self.path, self.files, self.lock = folder / "textos.json", files, Lock()
        self.by_path = {p: k for _, p, k, _ in files}
        self.raw: dict[str, str] = _load(self.path, {})
        self.flat = {k: plain(v) for k, v in self.raw.items()}
        self.running = self.halt = self.wiped = False
        self.error, self.todo, self.done = "", 0, 0

    def status(self) -> dict:
        shots = [k for _, _, k, s in self.files if s]
        return {"capturas": len(shots), "capturasLeidas": sum(k in self.raw for k in shots), "fotos": len(self.files), "leidas": sum(k in self.raw for _, _, k, _ in self.files),
                "corriendo": self.running, "hechas": self.done, "pendientes": self.todo, "error": self.error}

    def start(self, everything: bool) -> None:
        with self.lock:
            if self.running:
                return
            paths = [p for _, p, k, s in self.files if (s or everything) and k not in self.raw]
            self.running, self.halt, self.wiped, self.error, self.todo, self.done = bool(paths), False, False, "", len(paths), 0
        if paths:
            Thread(target=self._work, args=(paths,), daemon=True).start()

    def _work(self, paths):
        def got(p, t):
            with self.lock:
                if self.wiped:
                    return
                k = self.by_path[p]
                self.raw[k] = t or ""
                self.flat[k] = plain(t or "")
                self.done += 1
                if self.done % 2000 == 0:
                    _save(self.path, self.raw)
        try:
            self.error = texto.read_all(paths, got, lambda: self.halt, 5)
        except Exception as e:                                                               # noqa: BLE001
            self.error = str(e)[:200]
        with self.lock:
            try:
                if not self.wiped:
                    _save(self.path, self.raw)
            except OSError as e:
                self.error = str(e)
            self.running = False

    def stop(self):
        self.halt = True

    def forget(self):
        with self.lock:
            self.halt = self.wiped = True
            self.raw.clear()
            self.flat.clear()
            _save(self.path, {})

    def search(self, q: str, kind: str = "") -> dict:
        words = plain(q).split()[:12]
        rx = KINDS.get(kind)
        guess = [loose(w) for w in words]
        with self.lock:
            have = [(i, k, self.flat[k]) for i, _, k, _ in self.files if k in self.flat]
        out = []
        for i, k, t in have:
            if kind == "nada":
                if not t.strip():
                    out.append((0, i, k, 0))
                continue
            if rx and not rx.search(t):
                continue
            rough, at = 0, 0
            for w, g in zip(words, guess):
                p = t.find(w)
                if p < 0:
                    m = g.search(t) if g else None
                    if not m:
                        break
                    rough, p = 1, m.start()
                at = at or p
            else:
                if words or rx:
                    if rx and not words:
                        at = rx.search(t).start()
                    out.append((rough, i, k, at))
        out.sort(key=lambda x: x[0])
        res = [{"i": i, "t": ("…" if a > 40 else "") + self.flat[k][max(0, a - 40):a + 110].strip() + "…" if kind != "nada" else "", "r": r} for r, i, k, a in out[:3000]]
        return {"total": len(out), "res": res}
